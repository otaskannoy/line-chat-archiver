from __future__ import annotations

import io
import json
import re
import tracemalloc
import zlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from stitcher import pdf_writer
from stitcher.assembler import SegmentRenderer, assemble_session
from stitcher.cli import main
from stitcher.config import StitchConfig
from stitcher.pdf_writer import (
    StreamingPdfWriter,
    compute_page_breaks,
    make_unjoined_band,
    write_pages_and_pdf,
)
from stitcher.session_loader import load_session
from stitcher.synthetic import SyntheticSpec, export_session_to_zips, generate_synthetic_session

SPEC = SyntheticSpec()
BACKGROUND = (140, 171, 216)
# 改ページの単体テスト用。探索は [200, 350]、延長は 390 まで
SMALL = StitchConfig(page_target_height_px=300, page_search_before_px=100, page_search_after_px=50)


# --- PDF の読み取り（テスト用の最小実装） ---


def _read_objects(data: bytes) -> dict[int, tuple[bytes, bytes]]:
    """xref をたどって {番号: (辞書, ストリーム)} を返す。offset と Length も検証する。"""
    assert data.startswith(b"%PDF-1.7\n")
    assert data.endswith(b"%%EOF\n")
    start = int(re.search(rb"startxref\n(\d+)\n%%EOF\n\Z", data)[1])
    header = re.compile(rb"xref\n0 (\d+)\n").match(data, start)
    count = int(header[1])
    entries = data[header.end() : header.end() + 20 * count]
    assert entries[:20] == b"0000000000 65535 f \n"
    assert data[header.end() + 20 * count :].startswith(b"trailer\n<< /Size %d /Root 1 0 R" % count)
    objects = {}
    for number in range(1, count):
        entry = entries[20 * number : 20 * number + 20]
        assert re.fullmatch(rb"\d{10} 00000 n \n", entry)
        offset = int(entry[:10])
        prefix = b"%d 0 obj\n" % number
        assert data[offset:].startswith(prefix)
        body_start = offset + len(prefix)
        line_end = data.index(b"\n", body_start)
        dictionary, stream = data[body_start:line_end], b""
        if data[line_end + 1 :].startswith(b"stream\n"):
            stream_start = line_end + len(b"\nstream\n")
            stream_end = stream_start + int(re.search(rb"/Length (\d+)", dictionary)[1])
            stream = data[stream_start:stream_end]
            assert data[stream_end:].startswith(b"\nendstream\nendobj\n")
        else:
            assert data[line_end:].startswith(b"\nendobj\n")
        objects[number] = dictionary, stream
    return objects


def _pdf_pages(path: Path) -> list[tuple[bytes, bytes, bytes]]:
    """ページ順に (Page 辞書, 画像辞書, 画像ストリーム) を返す。"""
    objects = _read_objects(path.read_bytes())
    assert b"/Type /Catalog /Pages 2 0 R" in objects[1][0]
    kids = [int(n) for n in re.findall(rb"(\d+) 0 R", objects[2][0].split(b"/Kids")[1])]
    assert int(re.search(rb"/Count (\d+)", objects[2][0])[1]) == len(kids)
    pages = []
    for number in kids:
        page = objects[number][0]
        assert b"/Type /Page /Parent 2 0 R" in page
        pages.append((page, *objects[int(re.search(rb"/Im0 (\d+) 0 R", page)[1])]))
    return pages


def _decode_png_predictor(stream: bytes, width: int, height: int) -> np.ndarray:
    """zlib 展開後、PNG の行フィルタ 0〜4 を仕様どおりに戻す。"""
    raw = zlib.decompress(stream)
    stride = width * 3
    assert len(raw) == (stride + 1) * height
    previous = bytearray(stride)
    rows = []
    for y in range(height):
        line_start = y * (stride + 1)
        kind = raw[line_start]
        row = bytearray(raw[line_start + 1 : line_start + 1 + stride])
        for x in range(stride):
            left = row[x - 3] if x >= 3 else 0
            up = previous[x]
            corner = previous[x - 3] if x >= 3 else 0
            if kind == 0:
                predicted = 0
            elif kind == 1:
                predicted = left
            elif kind == 2:
                predicted = up
            elif kind == 3:
                predicted = (left + up) // 2
            else:
                assert kind == 4
                estimate = left + up - corner
                predicted = min((left, up, corner), key=lambda value: abs(estimate - value))
            row[x] = (row[x] + predicted) & 0xFF
        rows.append(bytes(row))
        previous = row
    return np.frombuffer(b"".join(rows), np.uint8).reshape(height, width, 3)


def _decode_page(image_dictionary: bytes, stream: bytes) -> np.ndarray:
    width, height = (
        int(re.search(rb"/%s (\d+)" % key, image_dictionary)[1]) for key in (b"Width", b"Height")
    )
    assert (
        b"/Filter /FlateDecode /DecodeParms << /Predictor 15 /Colors 3"
        b" /BitsPerComponent 8 /Columns %d >>" % width
    ) in image_dictionary
    return _decode_png_predictor(stream, width, height)


# --- StreamingPdfWriter ---


def _varied_image(width: int, height: int) -> np.ndarray:
    """行フィルタがいろいろ選ばれるよう、単色・勾配・乱数を混ぜた画像。"""
    rng = np.random.default_rng(0)
    y, x = np.mgrid[:height, :width]
    pixels = np.stack([x * 2, y * 3, x + y], axis=2).astype(np.uint8)
    pixels[: height // 4] = BACKGROUND
    pixels[height // 2 : height * 3 // 4] = rng.integers(0, 256, (1, width, 3))
    pixels[height * 3 // 4 :] = rng.integers(0, 256, (height - height * 3 // 4, width, 3))
    return pixels


def test_lossless_pages_round_trip_exactly(tmp_path: Path) -> None:
    images = [_varied_image(61, 80), _varied_image(61, 47)]
    path = tmp_path / "new" / "out.pdf"
    with StreamingPdfWriter(path, 144) as pdf:
        for pixels in images:
            pdf.add_page(Image.fromarray(pixels))
    pages = _pdf_pages(path)
    assert len(pages) == 2
    for (page, dictionary, stream), pixels in zip(pages, images, strict=True):
        np.testing.assert_array_equal(_decode_page(dictionary, stream), pixels)
        assert b"/MediaBox [0 0 30.5 %s]" % (b"40" if len(pixels) == 80 else b"23.5") in page
    assert [file.name for file in path.parent.iterdir()] == ["out.pdf"]


def test_multiple_idat_chunks_are_joined(tmp_path: Path) -> None:
    pixels = np.random.default_rng(0).integers(0, 256, (200, 300, 3), np.uint8)
    chunks = pdf_writer._encode_png_idat(Image.fromarray(pixels))
    assert len(chunks) > 1
    assert all(type(chunk) is bytes for chunk in chunks)
    with StreamingPdfWriter(tmp_path / "out.pdf", 72) as pdf:
        pdf.add_page(Image.fromarray(pixels))
    ((_, dictionary, stream),) = _pdf_pages(tmp_path / "out.pdf")
    np.testing.assert_array_equal(_decode_page(dictionary, stream), pixels)


def test_jpeg_pages(tmp_path: Path) -> None:
    pixels = _varied_image(64, 80)
    path = tmp_path / "out.pdf"
    with StreamingPdfWriter(path, 420, config=StitchConfig(pdf_compression="jpeg")) as pdf:
        pdf.add_page(Image.fromarray(pixels))
    ((_, dictionary, stream),) = _pdf_pages(path)
    assert b"/Filter /DCTDecode" in dictionary
    with Image.open(io.BytesIO(stream)) as image:
        assert (image.format, image.size) == ("JPEG", (64, 80))
        assert image.layer[0][1:3] == (1, 1)  # 色差を間引かない


@pytest.mark.parametrize("compression", ["lossless", "jpeg"])
def test_peak_memory_does_not_grow_with_pages(tmp_path: Path, compression: str) -> None:
    width, height = 200, 300
    noise = np.random.default_rng(0).integers(0, 256, (height, width, 3), np.uint8)
    config = StitchConfig(pdf_compression=compression)

    def write(count: int) -> int:
        tracemalloc.start()
        try:
            with StreamingPdfWriter(tmp_path / f"{count}.pdf", 420, config=config) as pdf:
                for index in range(count):
                    pdf.add_page(Image.fromarray(np.roll(noise, index, axis=0)))
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    write(1)  # 初回だけの確保を除く
    few, many = write(10), write(50)
    assert (tmp_path / "50.pdf").stat().st_size > 4 * (tmp_path / "10.pdf").stat().st_size
    assert many - few < width * height * 3


def test_failure_keeps_existing_pdf(tmp_path: Path) -> None:
    path = tmp_path / "out.pdf"
    path.write_bytes(b"old")
    with pytest.raises(RuntimeError), StreamingPdfWriter(path, 420) as pdf:
        pdf.add_page(Image.new("RGB", (10, 10)))
        raise RuntimeError
    with pytest.raises(ValueError), StreamingPdfWriter(path, 420):
        pass  # ページなし
    assert path.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [path]


class _FailingClose(io.BytesIO):
    def close(self) -> None:
        super().close()
        raise OSError("disk full")


def test_failing_close_still_removes_temporary_file(tmp_path: Path) -> None:
    path = tmp_path / "out.pdf"
    path.write_bytes(b"old")
    for leave_early in (False, True):
        pdf = StreamingPdfWriter(path, 420)
        pdf.add_page(Image.new("RGB", (10, 10)))
        pdf._file.close()
        pdf._file = _FailingClose()
        if leave_early:
            pdf.abort()  # 元の例外を隠さないよう、クローズの失敗は送出しない
        else:
            with pytest.raises(OSError, match="disk full"):
                pdf.close()
        assert pdf._file is None
        assert list(tmp_path.iterdir()) == [path]
        assert path.read_bytes() == b"old"


# --- 改ページ ---


def _breaks(
    pixels: np.ndarray, config: StitchConfig = SMALL
) -> tuple[list[tuple[int, int, bool]], list[str]]:
    spans, warnings = compute_page_breaks(
        len(pixels), lambda top, bottom: pixels[top:bottom], config=config
    )
    assert [span.page_number for span in spans] == list(range(1, len(spans) + 1))
    assert spans[0].top_px == 0
    assert spans[-1].bottom_px == len(pixels)
    assert all(a.bottom_px == b.top_px for a, b in zip(spans, spans[1:], strict=False))
    return [(span.top_px, span.bottom_px, span.forced_break) for span in spans], warnings


def _canvas(height: int, blocks: list[tuple[int, int, int, int]]) -> np.ndarray:
    """単色背景に、(上, 下, 左, 右) の模様付きブロックを置いた幅 200px の画像。"""
    pixels = np.empty((height, 200, 3), np.uint8)
    pixels[:] = BACKGROUND
    rng = np.random.default_rng(0)
    for top, bottom, left, right in blocks:
        pixels[top:bottom, left:right] = rng.integers(0, 100, (bottom - top, right - left, 3))
    return pixels


@pytest.mark.parametrize("height", [1, 300, 350])
def test_short_image_is_single_page(height: int) -> None:
    assert _breaks(_canvas(height, [])) == ([(0, height, False)], [])


def test_break_uses_blank_nearest_to_target() -> None:
    # 余白は 210〜220 と 310〜340
    pixels = _canvas(600, [(0, 210, 0, 200), (220, 310, 0, 200), (340, 600, 0, 200)])
    assert _breaks(pixels) == ([(0, 320, False), (320, 600, False)], [])


@pytest.mark.parametrize("block_height", [35, 60, 90])
def test_date_separator_is_moved_to_next_page(block_height: int) -> None:
    # 日付区切りのすぐ下が目標位置でも、日付だけをページ末に残さない
    top = 290 - block_height
    pixels = _canvas(540, [(0, top - 20, 0, 180), (top, 290, 60, 140), (320, 540, 20, 200)])
    assert _breaks(pixels) == ([(0, top - 10, False), (top - 10, 540, False)], [])


@pytest.mark.parametrize("block", [(230, 290, 10, 90), (150, 290, 60, 140), (230, 290, 0, 200)])
def test_other_blocks_stay_above_break(block: tuple[int, int, int, int]) -> None:
    # 左寄せ、高すぎる、幅いっぱいのブロックは日付区切りではない
    pixels = _canvas(600, [(0, block[0] - 20, 0, 180), block, (320, 600, 20, 200)])
    assert _breaks(pixels)[0][0] == (0, 300, False)


def test_break_never_cuts_date_separator_at_target() -> None:
    pixels = _canvas(600, [(0, 250, 0, 180), (270, 330, 60, 140), (345, 600, 20, 200)])
    ((_, bottom, forced), *_), warnings = _breaks(pixels)
    assert bottom <= 270 and not forced and warnings == []


def test_page_is_extended_up_to_limit() -> None:
    pixels = _canvas(800, [(0, 370, 0, 200), (384, 800, 0, 200)])
    spans, warnings = _breaks(pixels)
    assert spans[0] == (0, 377, False)
    assert len(warnings) == sum(forced for *_, forced in spans)


def test_forced_break_uses_weakest_edge_and_warns() -> None:
    pixels = np.random.default_rng(0).integers(0, 256, (600, 200, 3), np.uint8)
    pixels[361] = pixels[360]  # 361 行目だけ上の行と差がない
    spans, warnings = _breaks(pixels)
    assert spans == [(0, 361, True), (361, 600, False)]
    assert len(warnings) == 1
    assert "強制分割" in warnings[0]


def test_unbroken_tail_within_limit_is_single_page() -> None:
    pixels = np.random.default_rng(0).integers(0, 256, (390, 200, 3), np.uint8)
    assert _breaks(pixels) == ([(0, 390, False)], [])


@pytest.mark.parametrize(
    ("changes", "bottom"),
    [
        ({}, 220),
        ({"break_padding_px": 4}, 226),
        ({"break_blank_max_variance": 1e9}, 300),
        ({"date_block_max_width_ratio": 0.3}, 300),
        ({"date_block_max_center_ratio": 0.01}, 300),
        ({"date_block_min_difference": 255}, 300),
    ],
)
def test_break_thresholds_come_from_config(changes: dict[str, float], bottom: int) -> None:
    # 中心が 4px（2%）ずれた、幅 40% の日付区切り
    pixels = _canvas(540, [(0, 210, 0, 180), (230, 290, 64, 144), (320, 540, 20, 200)])
    if "break_padding_px" in changes:
        changes = {**changes, "page_target_height_px": 296}
    assert _breaks(pixels, replace(SMALL, **changes))[0][0] == (0, bottom, False)


def test_thin_blank_line_below_min_gap_is_ignored() -> None:
    # 240..260 は本物の 20px 余白、299..300(1px) と 310..314(4px) は細い単色線
    pixels = _canvas(600, [(0, 240, 0, 200), (260, 600, 0, 200)])
    pixels[299:300] = (255, 255, 255)
    pixels[310:314] = (255, 255, 255)

    assert _breaks(pixels) == ([(0, 250, False), (250, 600, False)], [])
    assert _breaks(pixels, replace(SMALL, break_min_gap_px=1))[0][0] == (0, 300, False)


@pytest.mark.parametrize(("gap_height", "expected_bottom"), [(7, 250), (8, 304)])
def test_break_min_gap_boundary(gap_height: int, expected_bottom: int) -> None:
    pixels = _canvas(
        600, [(0, 240, 0, 200), (260, 300, 0, 200), (300 + gap_height, 600, 0, 200)]
    )
    assert _breaks(pixels)[0][0] == (0, expected_bottom, False)


def test_real_gap_starting_near_extension_limit_is_not_dropped() -> None:
    # 延長上限 390 の直前（384..394、高さ 10px）の余白を、読み取り窓の端で切り落とさない
    # （旧読み取り上限 391 では 384..391 = 7px に切断され break_min_gap_px=8 で落ちていた）
    pixels = _canvas(600, [(0, 384, 0, 200), (394, 600, 0, 200)])
    spans, warnings = _breaks(pixels)
    assert spans[0] == (0, 389, False)
    assert warnings == []


def test_default_window_reads_only_around_breaks() -> None:
    pixels = _canvas(20000, [(top, top + 80, 20, 180) for top in range(0, 20000, 100)])
    reads = []

    def read(top: int, bottom: int) -> np.ndarray:
        reads.append(bottom - top)
        return pixels[top:bottom]

    spans, warnings = compute_page_breaks(len(pixels), read, start_page_number=5)
    assert warnings == []
    assert spans[0].page_number == 5
    assert all(2600 <= span.height_px <= 3100 for span in spans[:-1])
    assert max(reads) < 700


# --- ページ出力 ---


def test_unjoined_band_draws_text() -> None:
    band = make_unjoined_band(270, 12, 13)
    assert (band.mode, band.size) == ("RGB", (270, 48))
    pixels = np.asarray(band)
    columns = np.flatnonzero((pixels == 255).all(axis=2).any(axis=0))
    assert 0 < columns[0] and columns[-1] < 269
    assert abs(columns[0] + columns[-1] - 269) < 20
    assert not np.array_equal(pixels, np.asarray(make_unjoined_band(270, 12, 14)))


def test_pages_reproduce_joined_image(tmp_path: Path) -> None:
    session_dir = generate_synthetic_session(tmp_path, replace(SPEC, frame_count=6))
    pages_dir = tmp_path / "pages"
    with load_session([session_dir]) as session:
        assembly = assemble_session(session)
        (segment,) = assembly.segments
        spans, _ = write_pages_and_pdf(
            session, assembly, tmp_path / "out.pdf",
            config=SMALL, pages_dir=pages_dir, pages_format="webp",
        )  # fmt: skip
        expected = np.asarray(SegmentRenderer(session).render_crop(segment, 0, segment.height_px))
    assert len(spans) > 2
    pages = [_decode_page(*page[1:]) for page in _pdf_pages(tmp_path / "out.pdf")]
    np.testing.assert_array_equal(np.concatenate(pages), expected)
    names = [f"page_{span.page_number:04d}.webp" for span in spans]
    assert sorted(path.name for path in pages_dir.iterdir()) == names
    for name, page in zip(names, pages, strict=True):
        with Image.open(pages_dir / name) as image:
            np.testing.assert_array_equal(np.asarray(image.convert("RGB")), page)


def test_peak_memory_does_not_grow_with_session_length(tmp_path: Path) -> None:
    def write(frame_count: int) -> tuple[int, int, int]:
        spec = replace(SPEC, frame_count=frame_count, dys=(182,) * (frame_count - 1))
        base = tmp_path / str(frame_count)
        with load_session([generate_synthetic_session(base, spec)]) as session:
            assembly = assemble_session(session)
            tracemalloc.start()
            try:
                spans, _ = write_pages_and_pdf(
                    session, assembly, base / "out.pdf", config=SMALL, pages_dir=base / "pages"
                )
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
        (segment,) = assembly.segments
        return peak, len(spans), segment.height_px * segment.width_px * 3

    write(2)  # 初回だけの確保を除く
    # どちらも、描画用に保持するフレーム数の上限（6 枚）を超える長さ
    few, few_pages, few_bytes = write(10)
    many, many_pages, many_bytes = write(40)
    assert many_pages > 3 * few_pages > 6
    frame_bytes = 270 * 480 * 3
    assert many_bytes - few_bytes > 10 * frame_bytes
    assert many - few < frame_bytes


def test_failed_page_output_leaves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    add_page: Callable = StreamingPdfWriter.add_page

    def fail_on_second_page(self: StreamingPdfWriter, image: Image.Image) -> None:
        if self._page_offsets:
            raise OSError("disk full")
        add_page(self, image)

    monkeypatch.setattr(StreamingPdfWriter, "add_page", fail_on_second_page)
    out = tmp_path / "out"
    with load_session([session_dir]) as session, pytest.raises(OSError, match="disk full"):
        write_pages_and_pdf(
            session, assemble_session(session), out / "out.pdf", config=SMALL, pages_dir=out / "p"
        )
    assert [path for path in out.rglob("*") if path.is_file()] == []
    assert list((out / "p").iterdir()) == []


# --- CLI ---


def _snapshot(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("as_zip", [False, True])
def test_cli_success(tmp_path: Path, as_zip: bool, capsys: pytest.CaptureFixture[str]) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    if as_zip:
        config = StitchConfig(frames_per_part=2)
        source = export_session_to_zips(source, tmp_path / "in", config=config)[0]
    before = _snapshot(tmp_path / "in")
    out = tmp_path / "out"
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
         "--seam-previews", str(out / "seams"), "--pages-dir", str(out / "pages"),
         "--pages-format", "png"]
    )  # fmt: skip
    assert code == 0
    assert _snapshot(tmp_path / "in") == before
    # 継ぎ目に問題がなければプレビューは作られない
    assert set(_snapshot(out)) == {"chat.pdf", "r.json", "pages/page_0001.png"}
    ((page, _, _),) = _pdf_pages(out / "chat.pdf")
    # 高さは baseRoi 480 + 182 * 3、解像度は 420dpi
    assert b"/MediaBox [0 0 46.2857 175.8857]" in page
    report = json.loads((out / "r.json").read_text("utf-8"))
    assert (report["exitCode"], report["summary"]["pageCount"]) == (0, 1)
    assert [(p["topPx"], p["bottomPx"]) for p in report["pages"]] == [(0, 1026)]
    assert "手動微調整: なし" in capsys.readouterr().err


def test_cli_low_confidence_is_success_with_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 模様が少なく、正しくつながるが LOW になる組み合わせ
    spec = replace(
        SPEC, seed=203, frame_count=2, dys=(135,), content=("bubbles", "solid", "solid")
    )
    source = generate_synthetic_session(tmp_path, spec)
    out = tmp_path / "out"
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--seam-previews", str(out / "seams"),
         "--pdf-compression", "jpeg"]
    )  # fmt: skip
    assert code == 0
    assert set(_snapshot(out)) == {"chat.pdf", "seams/seam_00000_00001.png"}
    assert b"/DCTDecode" in (out / "chat.pdf").read_bytes()
    assert "警告: フレーム 0->1 は LOW" in capsys.readouterr().err


def test_cli_unresolved_failure_writes_draft(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = generate_synthetic_session(tmp_path, replace(SPEC, dys=(182, 400, 182)))
    out = tmp_path / "out"
    out.mkdir()
    (out / "chat.pdf").write_bytes(b"old")
    arguments = [str(source), "-o", str(out / "chat.pdf"), "--pages-dir", str(out / "pages")]
    assert main(arguments) == 1
    files = _snapshot(out)
    assert set(files) == {
        "chat.pdf", "chat.draft.pdf", "chat.report.json", "chat_seams/seam_00001_00002.png",
    }  # fmt: skip
    assert files["chat.pdf"] == b"old"
    assert not (out / "pages").exists()

    first, second = (_decode_page(*page[1:]) for page in _pdf_pages(out / "chat.draft.pdf"))
    assert (len(first), len(second)) == (662, 662 + 48)
    np.testing.assert_array_equal(second[:48], np.asarray(make_unjoined_band(270, 1, 2)))
    report = json.loads(files["chat.report.json"])
    assert (report["exitCode"], report["summary"]["pageCount"]) == (1, 2)
    failed = [t for t in report["transitions"] if t["confidence"] == "FAILED"]
    assert [t["previewFile"] for t in failed] == ["seam_00001_00002.png"]
    assert "chat.draft.pdf" in capsys.readouterr().err

    # adjustments.json で dy を指定すれば完成する
    adjustments = tmp_path / "adjustments.json"
    now = "2026-12-21T21:10:00+09:00"
    override = {"fromIndex": 1, "toIndex": 2, "dy": 400, "reason": "手動", "updatedAt": now}
    adjustments.write_text(
        json.dumps({"formatVersion": "0.2", "updatedAt": now, "overrides": [override]}), "utf-8"
    )
    assert main([*arguments, "--adjustments", str(adjustments)]) == 0
    assert len(_pdf_pages(out / "chat.pdf")) == 1
    assert (out / "pages" / "page_0001.webp").exists()


def test_cli_failure_uses_explicit_diagnostic_paths(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path, replace(SPEC, frame_count=2, dys=(-150,)))
    out = tmp_path / "out"
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
         "--seam-previews", str(out / "seams")]
    )  # fmt: skip
    assert code == 1
    assert set(_snapshot(out)) == {"chat.draft.pdf", "r.json", "seams/seam_00000_00001.png"}


def test_cli_rejects_invalid_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    base = ["-o", str(out / "chat.pdf"), "--report", str(out / "r.json")]
    assert main([str(tmp_path / "none"), *base]) == 2
    assert main([str(source), *base, "--adjustments", str(tmp_path / "none.json")]) == 2

    frame = source / "frames" / "00001.webp"
    frame.rename(tmp_path / "moved.webp")
    frame.symlink_to(tmp_path / "moved.webp")
    assert main([str(source), *base]) == 2
    frame.unlink()

    (source / "session.json").write_text("{}", "utf-8")
    assert main([str(source), *base]) == 2
    assert not out.exists()
    assert capsys.readouterr().err.count("エラー: ") == 4


def test_cli_never_overwrites_input(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    archive = export_session_to_zips(source, tmp_path / "in")[0]
    before = _snapshot(tmp_path / "in")
    out = str(tmp_path / "out.pdf")
    for arguments in (
        [str(source), "-o", str(source / "capture.jsonl")],
        [str(source), "-o", out, "--report", str(source / "session.json")],
        [str(source), "-o", out, "--pages-dir", str(source / "frames")],
        [str(source), "-o", out, "--seam-previews", str(source / "frames" / "seams")],
        [str(archive), "-o", str(archive)],
        [str(source), "-o", out, "--report", out],
        [str(source), "-o", str(source)],
    ):
        assert main(arguments) == 2, arguments
    assert _snapshot(tmp_path / "in") == before
    assert [path.name for path in tmp_path.iterdir()] == ["in"]


def test_cli_reports_output_error(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path, SPEC)
    blocker = tmp_path / "file"
    blocker.write_text("x", "utf-8")
    assert main([str(source), "-o", str(blocker / "chat.pdf")]) == 2
    assert blocker.read_text("utf-8") == "x"


@pytest.mark.parametrize("option", ["-o", "--report", "--seam-previews", "--pages-dir"])
@pytest.mark.parametrize("listed", [1, 2])
def test_cli_protects_auto_detected_parts(tmp_path: Path, option: str, listed: int) -> None:
    session_dir = generate_synthetic_session(tmp_path / "work", replace(SPEC, frame_count=5))
    config = StitchConfig(frames_per_part=2)
    parts = export_session_to_zips(session_dir, tmp_path / "in", config=config)
    before = _snapshot(tmp_path / "in")
    # 引数に書いていない最後のパートを出力先にする
    arguments = [*map(str, parts[:listed]), option, str(parts[-1])]
    if option != "-o":
        arguments += ["-o", str(tmp_path / "out.pdf")]
    assert main(arguments) == 2
    assert _snapshot(tmp_path / "in") == before
    assert not (tmp_path / "out.pdf").exists()


def test_cli_detects_hard_linked_input(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    link = tmp_path / "report.json"
    link.hardlink_to(source / "session.json")
    before = _snapshot(tmp_path)
    assert main([str(source), "-o", str(tmp_path / "out.pdf"), "--report", str(link)]) == 2
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("option", ["--report", "--seam-previews", "--pages-dir"])
def test_cli_leaves_no_pdf_when_parent_is_file(tmp_path: Path, option: str) -> None:
    source = generate_synthetic_session(tmp_path, SPEC)
    (tmp_path / "file").write_text("x", "utf-8")
    before = _snapshot(tmp_path)
    target = str(tmp_path / "file" / "sub" / "target")
    assert main([str(source), "-o", str(tmp_path / "out.pdf"), option, target]) == 2
    assert _snapshot(tmp_path) == before


def test_cli_leaves_nothing_when_page_name_is_directory(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path, SPEC)
    pages = tmp_path / "pages"
    (pages / "page_0001.webp").mkdir(parents=True)
    before = _snapshot(tmp_path)
    code = main(
        [str(source), "-o", str(tmp_path / "out.pdf"), "--pages-dir", str(pages),
         "--report", str(tmp_path / "r.json")]
    )  # fmt: skip
    assert code == 2
    assert _snapshot(tmp_path) == before
    assert [path.name for path in pages.iterdir()] == ["page_0001.webp"]


@pytest.mark.parametrize("dys", [(182, 182, 182), (182, 400, 182)])
def test_cli_leaves_no_pdf_when_report_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dys: tuple[int, ...]
) -> None:
    source = generate_synthetic_session(tmp_path, replace(SPEC, dys=dys))
    out = tmp_path / "out"
    out.mkdir()
    for name in ("chat.pdf", "chat.draft.pdf", "r.json"):
        (out / name).write_bytes(b"old")

    def fail(report: object, path: Path) -> None:
        path.write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr("stitcher.cli.write_report_json", fail)
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
         "--pages-dir", str(out / "pages")]
    )  # fmt: skip
    assert code == 2
    files = {name: data for name, data in _snapshot(out).items() if "chat_seams" not in name}
    assert files == {"chat.pdf": b"old", "chat.draft.pdf": b"old", "r.json": b"old"}


# --- CLI: 出力先の検査 ---

FAILING_DYS = (182, 400, 182)


def test_cli_ignores_unused_draft_paths_on_success(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    (out / "chat.draft.pdf").mkdir(parents=True)
    (out / "chat.report.json").mkdir()
    (out / "chat_seams").write_text("x", "utf-8")
    assert main([str(source), "-o", str(out / "chat.pdf")]) == 0
    assert set(_snapshot(out)) == {"chat.pdf", "chat_seams"}


def test_cli_ignores_unused_final_paths_on_failure(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", replace(SPEC, dys=FAILING_DYS))
    out = tmp_path / "out"
    (out / "chat.pdf").mkdir(parents=True)
    (out / "pages").write_text("x", "utf-8")
    code = main([str(source), "-o", str(out / "chat.pdf"), "--pages-dir", str(out / "pages")])
    assert code == 1
    assert {"chat.draft.pdf", "chat.report.json", "pages"} <= set(_snapshot(out))
    assert (out / "pages").read_text("utf-8") == "x"


@pytest.mark.parametrize(
    ("dys", "blocker", "is_directory"),
    [
        (SPEC.dys, "chat.pdf", True),
        (SPEC.dys, "pages", False),
        (FAILING_DYS, "chat.draft.pdf", True),
        (FAILING_DYS, "chat.report.json", True),
        (FAILING_DYS, "chat_seams", False),
    ],
)
def test_cli_rejects_blocked_paths_in_use(
    tmp_path: Path, dys: tuple[int, ...], blocker: str, is_directory: bool
) -> None:
    source = generate_synthetic_session(tmp_path / "in", replace(SPEC, dys=dys))
    out = tmp_path / "out"
    out.mkdir()
    if is_directory:
        (out / blocker).mkdir()
    else:
        (out / blocker).write_text("x", "utf-8")
    code = main([str(source), "-o", str(out / "chat.pdf"), "--pages-dir", str(out / "pages")])
    assert code == 2
    assert [path.name for path in out.rglob("*")] == [blocker]


@pytest.mark.parametrize(
    "options",
    [
        {"--pages-dir": "pages", "--report": "pages/page_0001.webp"},
        {"--pages-dir": "pages", "--report": "pages/PAGE_0001.WEBP"},
        {"--pages-dir": "pages", "--report": "pages/page_0001.webp/r.json"},
        {"--pages-dir": "pages", "-o": "pages/page_0001.webp"},
        {"--seam-previews": "seams", "--report": "seams/seam_00001_00002.png"},
        {"--seam-previews": "pages/seams", "--pages-dir": "pages"},
        {"--seam-previews": "seams", "--pages-dir": "seams/sub/pages"},
        {"-o": "a.pdf", "--report": "a.pdf/r.json"},
        {"-o": "a.pdf", "--pages-dir": "a.pdf/pages"},
    ],
)
def test_cli_rejects_nested_outputs(tmp_path: Path, options: dict[str, str]) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    arguments = [
        text
        for option, name in {"-o": "chat.pdf", **options}.items()
        for text in (option, str(out / name))
    ]
    assert main([str(source), *arguments]) == 2
    assert not out.exists()


def test_cli_allows_files_beside_pages(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
         "--pages-dir", str(out)]
    )  # fmt: skip
    assert code == 0
    assert set(_snapshot(out)) == {"chat.pdf", "r.json", "page_0001.webp"}


def test_cli_failure_never_writes_report_over_final_pdf(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", replace(SPEC, dys=FAILING_DYS))
    pdf = tmp_path / "chat.pdf"
    pdf.write_bytes(b"old")
    assert main([str(source), "-o", str(pdf), "--report", str(pdf)]) == 2
    assert pdf.read_bytes() == b"old"


# --- CLI: 確定途中の失敗と警告 ---


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failing", ["page_0001.webp", "chat.pdf", "r.json"])
def test_cli_restores_outputs_when_commit_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failing: str, existing: bool
) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    (out / "pages").mkdir(parents=True)
    if existing:
        for name in ("chat.pdf", "r.json", "pages/page_0001.webp"):
            (out / name).write_bytes(b"old")
    before = _snapshot(out)
    replace_file: Callable = Path.replace

    def fail(self: Path, target: Path) -> Path:
        # 新しい出力への置き換えだけを失敗させ、退避と復元は通す
        if Path(target).name == failing and self.suffix != ".bak":
            raise OSError("locked")
        return replace_file(self, target)

    monkeypatch.setattr(Path, "replace", fail)
    code = main(
        [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
         "--pages-dir", str(out / "pages")]
    )  # fmt: skip
    assert code == 2
    assert _snapshot(out) == before


def test_cli_overwrites_previous_outputs(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    arguments = [str(source), "-o", str(out / "chat.pdf"), "--report", str(out / "r.json"),
                 "--pages-dir", str(out / "pages")]  # fmt: skip
    assert main(arguments) == 0
    first = _snapshot(out)
    for name in first:
        (out / name).write_bytes(b"old")
    assert main(arguments) == 0
    second = _snapshot(out)
    assert set(second) == set(first)  # 退避ファイルも残らない
    assert second["chat.pdf"] == first["chat.pdf"]
    assert b"old" not in second.values()


@pytest.mark.parametrize("dys", [SPEC.dys, FAILING_DYS])
def test_cli_warns_about_stale_seam_previews(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], dys: tuple[int, ...]
) -> None:
    source = generate_synthetic_session(tmp_path / "in", replace(SPEC, dys=dys))
    seams = tmp_path / "seams"
    arguments = [str(source), "-o", str(tmp_path / "chat.pdf"), "--seam-previews", str(seams)]
    message = "古い継ぎ目プレビューが残っています"
    for _ in range(2):  # 同じ名前で上書きしただけなら警告しない
        main(arguments)
        assert message not in capsys.readouterr().err
    seams.mkdir(exist_ok=True)
    (seams / "seam_00090_00091.png").write_bytes(b"old")
    main(arguments)
    assert message in capsys.readouterr().err
    assert (seams / "seam_00090_00091.png").read_bytes() == b"old"
