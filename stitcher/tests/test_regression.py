"""CLI（stitcher.cli.main）を通した E2E 回帰テスト。入力はすべて合成ダミーデータ。"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import zipfile
import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from stitcher.cli import main
from stitcher.config import StitchConfig
from stitcher.synthetic import SyntheticSpec, export_session_to_zips, generate_synthetic_session

SAMPLE = Path(__file__).resolve().parents[2] / "samples" / "minimal_v02"
STAMP = "2026-12-21T21:10:00+09:00"
ROI_W = 270
ROI_H = 480
DY = 182

# 3 frames/part なら 3 パート、2 frames/part なら 4 パートになる長さ
ZIP_DYS = (182, 170, 195, 160, 200, 182)


def make_session(base: Path, dys: tuple[int, ...], **options) -> Path:
    spec = SyntheticSpec(frame_count=len(dys) + 1, dys=dys, **options)
    return generate_synthetic_session(base, spec)


def run(inputs, output: Path, *options) -> int:
    return main([*map(str, inputs), "-o", str(output), *map(str, options)])


def read_report(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def moves(report: dict) -> list[tuple[int, int, int | None]]:
    return [(t["fromIndex"], t["toIndex"], t["dy"]) for t in report["transitions"]]


def true_moves(dys: tuple[int, ...]) -> list[tuple[int, int, int]]:
    return [(i, i + 1, dy) for i, dy in enumerate(dys)]


def pdf_image_sizes(path: Path) -> list[tuple[int, int]]:
    """PDF に埋め込まれた画像の (幅, 高さ) をページ順に返す。ページ数との一致も確認する。"""
    data = path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert data.endswith(b"%%EOF\n")
    sizes = [
        (int(width), int(height))
        for width, height in re.findall(rb"/Subtype /Image /Width (\d+) /Height (\d+)", data)
    ]
    assert len(re.findall(rb"/Type /Page /Parent", data)) == len(sizes)
    return sizes


def assert_frame_accounting(report: dict) -> None:
    """全フレームが、使用・重複・欠損・飛ばしのどれか 1 つに数えられていることを確認する。"""
    summary = report["summary"]
    keys = ("usedFrames", "dedupFrames", "missingFrames", "skippedFrames")
    assert sum(summary[key] for key in keys) == summary["totalFrames"], summary


def replace_frame(session: Path, index: int, pixels: np.ndarray) -> None:
    """合成セッションのフレーム画像を差し替え、capture.jsonl のサイズと CRC も合わせる。"""
    capture = session / "capture.jsonl"
    rows = [json.loads(line) for line in capture.read_bytes().splitlines()]
    (row,) = [r for r in rows if r["type"] == "frame" and r["index"] == index]
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, "WEBP", lossless=True)
    data = buffer.getvalue()
    (session / row["file"]).write_bytes(data)
    row["byteSize"], row["crc32"] = len(data), format(zlib.crc32(data), "08x")
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    capture.write_text(text, encoding="utf-8", newline="\r\n")


def load_frame(session: Path, index: int) -> np.ndarray:
    with Image.open(session / "frames" / f"{index:05d}.webp") as image:
        return np.array(image.convert("RGB"))


def assert_success(report: dict, pdf: Path, total_height: int) -> None:
    """正常終了の report と PDF が、互いに矛盾なく全行を出力していることを確認する。"""
    assert report["formatVersion"] == "0.2"
    assert report["exitCode"] == 0
    assert report["summary"]["failedCount"] == 0
    assert_frame_accounting(report)
    pages = report["pages"]
    assert report["summary"]["pageCount"] == len(pages)
    assert pages[0]["topPx"] == 0
    assert pages[-1]["bottomPx"] == total_height
    assert [p["topPx"] for p in pages[1:]] == [p["bottomPx"] for p in pages[:-1]]
    assert pdf_image_sizes(pdf) == [(ROI_W, p["heightPx"]) for p in pages]


def write_adjustments(path: Path, *overrides: tuple[int, int, int]) -> Path:
    value = {
        "formatVersion": "0.2",
        "updatedAt": STAMP,
        "overrides": [
            {"fromIndex": a, "toIndex": b, "dy": dy, "reason": "test", "updatedAt": STAMP}
            for a, b, dy in overrides
        ],
    }
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\r\n")
    return path


def snapshot(root: Path) -> dict[str, str | None]:
    """root 配下の全ファイル・フォルダと内容のハッシュ。"""
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        )
        for path in root.rglob("*")
    }


# --- 1. 通常の通し結合 ---


def test_mixed_content_session_is_stitched_without_seam_offset(tmp_path):
    # 既定の content は吹き出し・写真風・動くスタンプ模倣・単色背景・日付区切りのすべて
    dys = (182, 170, 195, 182, 160, 200, 182, 175, 190) * 2
    session = make_session(tmp_path / "in", dys)
    rows = [json.loads(line) for line in (session / "capture.jsonl").read_bytes().splitlines()]
    assert {r["imageType"] for r in rows if r["type"] == "frame"} == {"full", "captureRoi"}
    output, report_path = tmp_path / "out" / "talk.pdf", tmp_path / "out" / "report.json"

    assert run([session], output, "--report", report_path) == 0

    report = read_report(report_path)
    assert moves(report) == true_moves(dys)
    assert report["summary"]["usedFrames"] == len(dys) + 1
    assert report["adjustmentsSource"] is None
    assert_success(report, output, ROI_H + sum(dys))
    assert len(report["pages"]) > 1  # ページをまたぐ出力も通す


# --- 2. 分割 ZIP ---


@pytest.mark.parametrize("frames_per_part", [2, 3])
def test_split_zip_matches_folder_input(tmp_path, frames_per_part):
    session = make_session(tmp_path / "in", ZIP_DYS)
    parts = export_session_to_zips(
        session, tmp_path / "zips", config=StitchConfig(frames_per_part=frames_per_part)
    )
    assert len(parts) > 1
    assert parts[0].name.endswith(".part001.zip")

    cases = {"folder": [session], "auto": parts[:1], "explicit": parts[::-1]}
    reports, pdfs = {}, {}
    for name, inputs in cases.items():
        output, report_path = tmp_path / name / "talk.pdf", tmp_path / name / "report.json"
        assert run(inputs, output, "--report", report_path) == 0, name
        reports[name], pdfs[name] = read_report(report_path), output.read_bytes()
        assert_success(reports[name], output, ROI_H + sum(ZIP_DYS))

    assert moves(reports["folder"]) == true_moves(ZIP_DYS)
    for name in ("auto", "explicit"):
        assert moves(reports[name]) == moves(reports["folder"])
        assert reports[name]["pages"] == reports["folder"]["pages"]
        assert pdfs[name] == pdfs["folder"]


# --- 3. 欠損フレームと重複フレーム ---


@pytest.mark.parametrize("damage", ["corrupt_indices", "missing_indices"])
def test_missing_and_duplicate_frames_are_recovered(tmp_path, damage):
    dys = (182, 182, 0, 182, 170, 170, 182, 182)  # 2->3 が重複、フレーム 5 が欠損
    session = make_session(tmp_path / "in", dys, **{damage: frozenset({5})})
    output, report_path = tmp_path / "talk.pdf", tmp_path / "report.json"

    assert run([session], output, "--report", report_path) == 0

    report = read_report(report_path)
    assert report["summary"]["missingFrames"] == 1
    assert report["summary"]["dedupFrames"] == 1
    assert report["summary"]["totalFrames"] == 9
    assert report["summary"]["usedFrames"] == 7
    assert report["summary"]["skippedFrames"] == 0
    assert moves(report) == [
        (0, 1, 182),
        (1, 2, 182),
        (2, 3, 0),
        (2, 4, 182),  # 重複の 3 は捨て、基準フレーム 2 のまま照合する
        (4, 6, 340),
        (6, 7, 182),
        (7, 8, 182),
    ]
    assert_success(report, output, ROI_H + sum(dys))


def test_unrelated_frame_is_skipped_and_counted(tmp_path):
    # フレーム 3 だけ無関係な画面（通知の全面表示などの模倣）にして、2->4 で復旧させる。
    # 欠損（6）と重複（7->8）も混ぜて、内訳の 4 項目すべてが 0 でない状態にする
    dys = (170, 170, 170, 170, 170, 170, 170, 0, 170)
    session = make_session(tmp_path / "in", dys, missing_indices=frozenset({6}))
    noise = np.random.default_rng(0).integers(0, 256, load_frame(session, 3).shape, np.uint8)
    replace_frame(session, 3, noise)
    output, report_path = tmp_path / "talk.pdf", tmp_path / "report.json"

    assert run([session], output, "--report", report_path) == 0

    report = read_report(report_path)
    assert moves(report) == [
        (0, 1, 170),
        (1, 2, 170),
        (2, 4, 340),
        (4, 5, 170),
        (5, 7, 340),
        (7, 8, 0),
        (7, 9, 170),
    ]
    assert "skipped_frame:3" in report["transitions"][2]["warnings"]
    summary = report["summary"]
    assert [
        summary[key] for key in ("usedFrames", "dedupFrames", "missingFrames", "skippedFrames")
    ] == [7, 1, 1, 1]
    assert_success(report, output, ROI_H + sum(dys))


# --- LOW のみ残る場合 ---


def make_low_confidence_session(base: Path) -> Path:
    """両フレームの同じ内容の位置に、絵柄だけが変わる大きなスタンプを重ねる（LOW になる）。"""
    session = make_session(base, (DY,), content=("bubbles",))
    for index, top in enumerate((120 + DY, 120)):
        image = load_frame(session, index)
        colors = np.random.default_rng(index).integers(0, 256, (8, 8, 3), np.uint8)
        sticker = colors.repeat(30, axis=0).repeat(20, axis=1)
        height = min(240, 540 - top)
        image[top : top + height, 20:180] = sticker[:height]
        replace_frame(session, index, image)
    return session


@pytest.mark.parametrize("with_previews", [True, False], ids=["previews", "no-previews"])
def test_low_confidence_only_is_success(tmp_path, capsys, with_previews):
    session = make_low_confidence_session(tmp_path / "in")
    out = tmp_path / "out"
    output, report_path, previews = out / "talk.pdf", out / "report.json", out / "previews"
    options = ["--report", report_path]
    if with_previews:
        options += ["--seam-previews", previews]

    assert run([session], output, *options) == 0

    report = read_report(report_path)
    assert report["summary"]["lowConfidenceCount"] >= 1
    assert moves(report) == [(0, 1, DY)]
    assert_success(report, output, ROI_H + DY)
    assert "警告: フレーム 0->1 は LOW" in capsys.readouterr().err
    (transition,) = report["transitions"]
    assert transition["confidence"] == "LOW"
    # FAILED 時と違い、draft やプレビューは自動では作らない
    expected = {"talk.pdf", "report.json"} | ({"previews"} if with_previews else set())
    assert {path.name for path in out.iterdir()} == expected
    if with_previews:
        assert transition["previewFile"] == "seam_00000_00001.png"
        assert [path.name for path in previews.iterdir()] == [transition["previewFile"]]
        with Image.open(previews / transition["previewFile"]) as image:
            assert image.format == "PNG"
            image.verify()
    else:
        assert transition["previewFile"] is None


# --- ZIP 内の adjustments.json ---


@pytest.mark.parametrize("frames_per_part", [500, 2], ids=["single", "split"])
def test_adjustments_in_zip_are_used_unless_overridden(tmp_path, frames_per_part):
    session = make_session(tmp_path / "in", (DY, DY, DY))
    # どちらが使われたかを区別できるよう、真値とは違う dy を別々の区間に指定する
    write_adjustments(session / "adjustments.json", (1, 2, 170))
    external = write_adjustments(tmp_path / "external.json", (2, 3, 190))
    parts = export_session_to_zips(
        session,
        tmp_path / "zips",
        config=StitchConfig(frames_per_part=frames_per_part),
        include_adjustments=True,
    )
    assert len(parts) == (1 if frames_per_part == 500 else 2)
    shutil.rmtree(session)  # フォルダ側のファイルを参照していないことを保証する

    cases = [
        ("inner", [], f"{parts[0].name}:adjustments.json", [(0, 1, DY), (1, 2, 170), (2, 3, DY)]),
        (
            "external",
            ["--adjustments", external],
            str(external),
            [(0, 1, DY), (1, 2, DY), (2, 3, 190)],
        ),
    ]
    for name, options, source, expected in cases:
        output, report_path = tmp_path / name / "talk.pdf", tmp_path / name / "report.json"

        assert run(parts[:1], output, "--report", report_path, *options) == 0, name

        report = read_report(report_path)
        assert report["adjustmentsSource"] == source
        assert report["summary"]["manualOverrides"] == 1
        assert moves(report) == expected
        assert_success(report, output, ROI_H + sum(dy for _, _, dy in expected))


# --- 4. FAILED と手動微調整 ---


@pytest.mark.parametrize(
    ("dys", "override", "fixed_height", "skipped"),
    [
        # 2->3 の移動量が探索範囲を超える。正しい dy を指定して解決する
        pytest.param((DY, DY, 420, DY, DY), (2, 3, 420), ROI_H + 4 * DY + 420, 0, id="overshoot"),
        # 2->3 で上方向へ戻る。戻っていた 2 枚を飛ばし、2->5 の正味の移動量を指定して解決する
        pytest.param(
            (DY, DY, -300, DY, DY, DY), (2, 5, 64), ROI_H + 2 * DY + 64 + DY, 2, id="backward"
        ),
    ],
)
def test_failed_session_writes_diagnostics_and_is_fixed_by_adjustments(
    tmp_path, dys, override, fixed_height, skipped
):
    session = make_session(tmp_path / "in", dys)
    before = snapshot(session)
    out, pages_dir = tmp_path / "out", tmp_path / "pages"
    output = out / "talk.pdf"

    assert run([session], output, "--pages-dir", pages_dir) == 1

    assert not output.exists()
    assert not pages_dir.exists() or not any(pages_dir.iterdir())
    assert pdf_image_sizes(out / "talk.draft.pdf")
    report = read_report(out / "talk.report.json")
    assert report["exitCode"] == 1
    assert report["summary"]["failedCount"] >= 1
    assert_frame_accounting(report)
    failed = [t for t in report["transitions"] if t["confidence"] == "FAILED"]
    assert (2, 3) in [(t["fromIndex"], t["toIndex"]) for t in failed]
    previews = sorted((out / "talk_seams").glob("*.png"))
    assert previews
    assert {t["previewFile"] for t in failed} <= {p.name for p in previews}
    for preview in previews:
        with Image.open(preview) as image:
            image.verify()

    adjustments = write_adjustments(tmp_path / "adjustments.json", override)
    report_path = out / "fixed.report.json"
    assert run([session], output, "--adjustments", adjustments, "--report", report_path) == 0

    fixed = read_report(report_path)
    assert fixed["adjustmentsSource"] == str(adjustments)
    assert fixed["summary"]["manualOverrides"] == 1
    assert fixed["summary"]["skippedFrames"] == skipped
    assert override in moves(fixed)
    assert_success(fixed, output, fixed_height)
    assert snapshot(session) == before


def test_failed_run_keeps_existing_output_pdf(tmp_path):
    session = make_session(tmp_path / "in", (DY, DY, 420, DY))
    output = tmp_path / "talk.pdf"
    output.write_bytes(b"previous output")

    assert run([session], output) == 1

    assert output.read_bytes() == b"previous output"


# --- 5. 不正入力の拒否 ---


def assert_rejected(tmp_path: Path, capsys, inputs, message: str, *options) -> None:
    """終了コード 2 で、PDF・draft・report・プレビュー・ページ画像を何も作らないことを確認する。"""
    out = tmp_path / "out"
    out.mkdir()
    code = run(
        inputs,
        out / "talk.pdf",
        "--report",
        out / "report.json",
        "--seam-previews",
        out / "previews",
        "--pages-dir",
        out / "pages",
        *options,
    )
    assert code == 2
    assert message in capsys.readouterr().err  # 意図した理由で拒否されたこと
    assert list(out.iterdir()) == []


def zip_parts(tmp_path: Path, name: str = "zips", export_id: str = "export-a") -> list[Path]:
    session = tmp_path / "in" / SyntheticSpec().session_id
    if not session.exists():
        make_session(tmp_path / "in", ZIP_DYS)
    return export_session_to_zips(
        session, tmp_path / name, export_id=export_id, config=StitchConfig(frames_per_part=3)
    )


def test_rejects_nonexistent_input(tmp_path, capsys):
    assert_rejected(tmp_path, capsys, [tmp_path / "no-such-session"], "no-such-session")


def test_rejects_zip_slip_entry(tmp_path, capsys):
    session = make_session(tmp_path / "in", (DY, DY))
    (archive,) = export_session_to_zips(session, tmp_path / "zips")
    with zipfile.ZipFile(archive, "a", zipfile.ZIP_STORED) as target:
        target.writestr("../evil.txt", b"evil")

    assert_rejected(tmp_path, capsys, [archive], "危険なエントリ名")

    assert list(tmp_path.rglob("evil.txt")) == []


def test_rejects_recompressed_zip(tmp_path, capsys):
    session = make_session(tmp_path / "in", (DY, DY))
    (archive,) = export_session_to_zips(session, tmp_path / "zips")
    recompressed = tmp_path / "recompressed.zip"
    with zipfile.ZipFile(archive) as source:
        with zipfile.ZipFile(recompressed, "w", zipfile.ZIP_DEFLATED) as target:
            for name in source.namelist():
                target.writestr(name, source.read(name))

    assert_rejected(tmp_path, capsys, [recompressed], "無圧縮")


@pytest.mark.parametrize("missing", [1, 2], ids=["middle", "last"])
def test_rejects_missing_part(tmp_path, capsys, missing):
    parts = zip_parts(tmp_path)
    assert len(parts) == 3
    parts[missing].unlink()

    assert_rejected(tmp_path, capsys, parts[:1], "パートに不足")


def test_rejects_mixed_export_ids(tmp_path, capsys):
    parts = zip_parts(tmp_path)
    other = zip_parts(tmp_path, "other", "export-b")
    shutil.copyfile(other[1], parts[1])

    assert_rejected(tmp_path, capsys, parts[:1], "exportId")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ([(0, 2, 2 * DY), (1, 2, DY)], "区間が重なって"),
        ([(1, 2, DY), (1, 2, DY)], "区間が重なって"),
        ([(1, 2, -1)], "dy は 0 以上"),
        ([(1, 9, DY)], "capture.jsonl にないフレーム"),
    ],
    ids=["overlap", "same-pair", "negative-dy", "unknown-index"],
)
def test_rejects_invalid_adjustments(tmp_path, capsys, overrides, message):
    session = make_session(tmp_path / "in", (DY, DY, DY))
    adjustments = write_adjustments(tmp_path / "adjustments.json", *overrides)

    assert_rejected(tmp_path, capsys, [session], message, "--adjustments", adjustments)


# --- 6. 出力形式 ---


@pytest.mark.parametrize("compression", ["lossless", "jpeg"])
@pytest.mark.parametrize("pages_format", ["png", "webp"])
def test_page_images_and_pdf_compression(tmp_path, pages_format, compression):
    dys = (DY,) * 17  # 2 ページ以上になる長さ
    session = make_session(tmp_path / "in", dys)
    output, pages_dir = tmp_path / "talk.pdf", tmp_path / "pages"
    report_path = tmp_path / "report.json"

    code = run(
        [session],
        output,
        "--report",
        report_path,
        "--pages-dir",
        pages_dir,
        "--pages-format",
        pages_format,
        "--pdf-compression",
        compression,
    )

    assert code == 0
    report = read_report(report_path)
    assert_success(report, output, ROI_H + sum(dys))
    assert len(report["pages"]) > 1
    names = [f"page_{p['pageNumber']:04d}.{pages_format}" for p in report["pages"]]
    assert sorted(path.name for path in pages_dir.iterdir()) == names
    for name, page in zip(names, report["pages"], strict=True):
        with Image.open(pages_dir / name) as image:
            assert image.format == pages_format.upper()
            assert image.size == (ROI_W, page["heightPx"])
    data = output.read_bytes()
    used, unused = (b"/DCTDecode", b"/FlateDecode")
    if compression == "lossless":
        used, unused = unused, used
    assert data.count(b"/Filter " + used) == len(names)
    assert b"/Filter " + unused not in data


def test_png_and_webp_pages_have_identical_pixels(tmp_path):
    session = make_session(tmp_path / "in", ZIP_DYS)
    pixels = {}
    for pages_format in ("png", "webp"):
        pages_dir = tmp_path / pages_format
        output = tmp_path / f"{pages_format}.pdf"
        assert run([session], output, "--pages-dir", pages_dir, "--pages-format", pages_format) == 0
        with Image.open(pages_dir / f"page_0001.{pages_format}") as image:
            pixels[pages_format] = np.array(image.convert("RGB"))

    assert np.array_equal(pixels["png"], pixels["webp"])


# --- 7. 同梱サンプル ---


def test_bundled_sample_is_stitched_and_left_untouched(tmp_path):
    before = snapshot(SAMPLE)
    output, report_path = tmp_path / "sample.pdf", tmp_path / "report.json"

    code = run(
        [SAMPLE],
        output,
        "--report",
        report_path,
        "--seam-previews",
        tmp_path / "seams",
        "--pages-dir",
        tmp_path / "pages",
    )

    assert code == 0
    report = read_report(report_path)
    assert moves(report) == true_moves((DY, DY, DY))
    assert report["adjustmentsSource"] == str(SAMPLE / "adjustments.json")
    assert report["summary"]["manualOverrides"] == 1
    assert_success(report, output, ROI_H + 3 * DY)
    assert snapshot(SAMPLE) == before
