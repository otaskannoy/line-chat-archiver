"""スマート改ページと、ページ単位で書き出す省メモリな PDF・ページ画像出力。"""

from __future__ import annotations

import io
import os
import shutil
import struct
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path
from types import TracebackType
from typing import BinaryIO

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from stitcher.assembler import AssemblyResult, SegmentPlan, SegmentRenderer
from stitcher.config import PagesFormat, StitchConfig
from stitcher.models import LoadedSession, PageSpan, ProgressCallback

# 改ページ位置の探索とページ描画で同じフレームを何度も復号しないための枚数（約 1 ページ分）
_CACHED_FRAMES = 6


# --- 出力の確定 ---


def _replace_files(moves: Sequence[tuple[Path, Path]]) -> None:
    """(一時ファイル, 出力先) を順に置き換える。途中で失敗したら、すべての出力先を元へ戻す。"""
    for _, target in moves:
        if target.is_dir():
            raise IsADirectoryError(f"{target}: 出力ファイルと同じ名前のフォルダがあります")
    replaced: list[tuple[Path, Path | None]] = []  # (出力先, 退避した元のファイル)
    try:
        for temporary, target in moves:
            backup: Path | None = None
            if os.path.lexists(target):
                backup = target.with_name(f".{target.name}.{os.getpid()}.bak")
                target.replace(backup)
            replaced.append((target, backup))
            temporary.replace(target)
    except BaseException:
        for target, backup in reversed(replaced):
            with suppress(OSError):  # 1 つ戻せなくても、残りは戻す
                if backup is None:
                    target.unlink(missing_ok=True)
                else:
                    backup.replace(target)
        raise
    for _, backup in replaced:
        if backup is not None:
            with suppress(OSError):  # 出力は確定済みなので、退避ファイルが残っても失敗にしない
                backup.unlink()


# --- PDF ---


class StreamingPdfWriter:
    """1 ページずつファイルへ書き出す最小の PDF ライター。

    一時ファイルに書き、close() で output_path へ置き換える。with 文の中で例外が起きた場合は
    一時ファイルを消し、既存の output_path には触れない。
    ページごとに保持するのは、PDF オブジェクトの byte offset だけ。
    """

    def __init__(
        self, output_path: Path, density_dpi: int, *, config: StitchConfig | None = None
    ) -> None:
        if density_dpi <= 0:
            raise ValueError("density_dpi は 1 以上にしてください")
        self._config = config if config is not None else StitchConfig()
        self._dpi = density_dpi
        self._path = output_path
        # オブジェクト 1 は Catalog、2 は Pages。以降は 1 ページにつき画像・描画命令・Page の 3 つ
        self._page_offsets: list[int] = []
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._temporary = output_path.with_name(f".{output_path.name}.{os.getpid()}.tmp")
        self._file: BinaryIO | None = self._temporary.open("xb")
        self._file.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")

    def add_page(self, image: Image.Image) -> None:
        """画像 1 枚を 1 ページとして書き出す。"""
        file = self._require_open()
        rgb = image if image.mode == "RGB" else image.convert("RGB")
        width, height = rgb.size
        if self._config.pdf_compression == "jpeg":
            image_filter, chunks = b"/Filter /DCTDecode", [self._encode_jpeg(rgb)]
        else:
            image_filter = (
                b"/Filter /FlateDecode /DecodeParms << /Predictor %d /Colors 3"
                b" /BitsPerComponent 8 /Columns %d >>" % (self._config.pdf_png_predictor, width)
            )
            chunks = _encode_png_idat(rgb)

        number = 3 + len(self._page_offsets)
        self._begin_object(file, number)
        file.write(
            b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB"
            b" /BitsPerComponent 8 %s /Length %d >>\nstream\n"
            % (width, height, image_filter, sum(map(len, chunks)))
        )
        for chunk in chunks:
            file.write(chunk)
        file.write(b"\nendstream\nendobj\n")

        page_width, page_height = (_format_points(px * 72.0 / self._dpi) for px in (width, height))
        content = b"q %s 0 0 %s 0 0 cm /Im0 Do Q" % (page_width, page_height)
        self._begin_object(file, number + 1)
        file.write(b"<< /Length %d >>\nstream\n%s\nendstream\nendobj\n" % (len(content), content))

        self._begin_object(file, number + 2)
        file.write(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %s %s]"
            b" /Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>\nendobj\n"
            % (page_width, page_height, number, number + 1)
        )

    def finish(self) -> None:
        """目次まで書いて一時ファイルを閉じる。output_path はまだ変更しない。"""
        file = self._require_open()
        if file.closed:
            return
        if not self._page_offsets:
            raise ValueError("ページのない PDF は作成できません")
        self._write_trailer(file)
        file.close()

    def close(
        self,
        *,
        before: Sequence[tuple[Path, Path]] = (),
        after: Sequence[tuple[Path, Path]] = (),
    ) -> None:
        """ファイルを完成させて output_path へ置き換える。2 回目以降は何もしない。

        before と after には、PDF の前後に一緒に確定する (一時ファイル, 出力先) を渡す。
        どれか 1 つでも置き換えに失敗した場合は、すべての出力先を元へ戻す。
        """
        if self._file is None:
            return
        try:
            self.finish()
            _replace_files([*before, (self._temporary, self._path), *after])
        except BaseException:
            self.abort()
            raise
        self._file = None

    def abort(self) -> None:
        """書きかけの一時ファイルを消して終了する。"""
        if self._file is None:
            return
        file, self._file = self._file, None
        try:
            file.close()
        except OSError:
            pass  # 残りの書き込みに失敗しても、捨てるファイルなので問題ない
        finally:
            self._temporary.unlink(missing_ok=True)

    def __enter__(self) -> StreamingPdfWriter:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.close()
        else:
            self.abort()

    def _require_open(self) -> BinaryIO:
        if self._file is None:
            raise ValueError("StreamingPdfWriter は既に閉じられています")
        return self._file

    def _begin_object(self, file: BinaryIO, number: int) -> None:
        self._page_offsets.append(file.tell())
        file.write(b"%d 0 obj\n" % number)

    def _write_trailer(self, file: BinaryIO) -> None:
        page_numbers = range(5, 3 + len(self._page_offsets), 3)
        catalog_offset = file.tell()
        file.write(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        pages_offset = file.tell()
        file.write(b"2 0 obj\n<< /Type /Pages /Count %d /Kids [" % len(page_numbers))
        for number in page_numbers:
            file.write(b"%d 0 R " % number)
        file.write(b"] >>\nendobj\n")

        xref_offset = file.tell()
        size = 3 + len(self._page_offsets)
        file.write(b"xref\n0 %d\n0000000000 65535 f \n" % size)
        for offset in (catalog_offset, pages_offset, *self._page_offsets):
            file.write(b"%010d 00000 n \n" % offset)
        file.write(
            b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, xref_offset)
        )

    def _encode_jpeg(self, image: Image.Image) -> bytes:
        buffer = io.BytesIO()
        image.save(
            buffer,
            "JPEG",
            quality=self._config.jpeg_quality,
            subsampling=self._config.jpeg_subsampling,
        )
        return buffer.getvalue()


def _format_points(value: float) -> bytes:
    return f"{value:.4f}".rstrip("0").rstrip(".").encode("ascii")


def _encode_png_idat(image: Image.Image) -> list[bytes]:
    """RGB 画像を PNG にエンコードし、IDAT の中身（連結すると 1 つの zlib 列）を返す。"""
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=False)
    data = buffer.getbuffer()
    chunks: list[bytes] = []
    position = 8  # シグネチャの直後
    while position < len(data):
        length, kind = struct.unpack_from(">I4s", data, position)
        body = data[position + 8 : position + 8 + length]
        if kind == b"IHDR":
            depth, color_type, _, _, interlace = struct.unpack_from(">5B", body, 8)
            if (depth, color_type, interlace) != (8, 2, 0):
                raise ValueError("PNG が 8bit RGB・インターレースなしになっていません")
        elif kind == b"IDAT":
            chunks.append(bytes(body))
        position += length + 12  # 長さ・種類・CRC の 12 バイトを含む
    return chunks


# --- 改ページ ---


@dataclass(frozen=True, slots=True)
class _Rows:
    """改ページ位置を探すために読んだ行。位置はすべてセグメント内の縦座標。"""

    top: int
    pixels: np.ndarray
    gaps: list[tuple[int, int]]  # 余白が続く範囲 [開始, 終了)

    @classmethod
    def read(
        cls,
        read_rows: Callable[[int, int], np.ndarray],
        top: int,
        bottom: int,
        config: StitchConfig,
    ) -> _Rows:
        pixels = read_rows(top, bottom)
        variance = pixels.var(axis=1, dtype=np.float32).mean(axis=1)
        blank = np.concatenate([[False], variance <= config.break_blank_max_variance, [False]])
        edges = np.flatnonzero(blank[1:] != blank[:-1]) + top
        starts, ends = edges[::2].tolist(), edges[1::2].tolist()
        gaps = [
            (start, end)
            for start, end in zip(starts, ends, strict=True)
            if end - start >= config.break_min_gap_px
        ]
        return cls(top, pixels, gaps)

    def find_break(self, low: int, high: int, target: int, config: StitchConfig) -> int | None:
        """[low, high] で target に最も近い余白の位置を返す。なければ None。"""
        padding = config.break_padding_px
        nearest = min(max(target, low), high)
        candidates = [
            (abs(position - target), number, position)
            for number, gap in enumerate(self.gaps)
            if low <= (position := _position_in_gap(gap, nearest, padding)) <= high
        ]
        if not candidates:
            return None
        _, number, position = min(candidates)
        # 直上が日付区切りなら、日付だけがページ末に残らないよう、その上の余白へ移す
        while number > 0 and self._is_date_block(number, config):
            number -= 1
            position = _position_in_gap(self.gaps[number], position, padding)
        return position

    def _is_date_block(self, number: int, config: StitchConfig) -> bool:
        """gaps[number] の直上にある部品が、中央寄せの日付区切りらしい形か。"""
        top, bottom = self.gaps[number - 1][1], self.gaps[number][0]
        if not config.date_block_min_height_px <= bottom - top <= config.date_block_max_height_px:
            return False
        background = self.pixels[top - 1 - self.top, 0].astype(np.int16)
        block = self.pixels[top - self.top : bottom - self.top].astype(np.int16)
        difference = np.abs(block - background).max(axis=2)
        columns = np.flatnonzero((difference > config.date_block_min_difference).any(axis=0))
        if len(columns) == 0:
            return False
        left, right, width = int(columns[0]), int(columns[-1]) + 1, block.shape[1]
        return (
            right - left <= width * config.date_block_max_width_ratio
            and abs(left + right - width) / 2 <= width * config.date_block_max_center_ratio
        )

    def weakest_edge(self, low: int, high: int, target: int) -> int:
        """[low, high] で上の行との差が最小の位置。同点なら target に近いほう。"""
        rows = self.pixels[low - 1 - self.top : high + 1 - self.top].astype(np.int16)
        edges = np.abs(np.diff(rows, axis=0)).mean(axis=(1, 2))
        positions = np.flatnonzero(edges == edges.min()) + low
        return int(min(positions, key=lambda position: abs(int(position) - target)))


def _position_in_gap(gap: tuple[int, int], target: int, padding_px: int) -> int:
    """余白の中で target に最も近い位置。できるだけ上下の部品から離す。"""
    start, end = gap
    padding = min((end - start) // 2, padding_px)
    return min(max(target, start + padding), end - padding)


def compute_page_breaks(
    height_px: int,
    read_rows: Callable[[int, int], np.ndarray],
    *,
    config: StitchConfig | None = None,
    start_page_number: int = 1,
) -> tuple[list[PageSpan], list[str]]:
    """高さ height_px の縦長画像の改ページ位置を決め、(ページ, 警告) を返す。

    read_rows(top, bottom) は [top, bottom) 行の RGB 配列（行 x 幅 x 3）を返す関数。
    改ページ位置の周辺だけを読む。

    1. 目標高さの前後（-before 〜 +after）で、目標に最も近い余白を選ぶ。
    2. なければ目標の page_max_height_ratio 倍まで広げて余白を探す。
    3. それでもなければ、上の行との差が最小の位置で強制分割し、警告を返す。

    1 の範囲内で画像が終わる場合と、2 の範囲内に余白がないまま終わる場合は、
    終端までを 1 ページとする。
    """
    config = config if config is not None else StitchConfig()
    if height_px <= 0:
        raise ValueError("height_px は 1 以上にしてください")
    spans: list[PageSpan] = []
    warnings: list[str] = []
    top = 0
    while top < height_px:
        number = start_page_number + len(spans)
        target = top + config.page_target_height_px
        forced = False
        if height_px <= target + config.page_search_after_px:
            bottom = height_px  # 範囲内で終わるなら、短い端数だけのページを作らない
        else:
            low = max(top + 1, target - config.page_search_before_px)
            near = target + config.page_search_after_px
            far = max(near, top + int(config.page_target_height_px * config.page_max_height_ratio))
            # 改ページ位置の直上にある日付区切りと、その上の余白も見えるように手前から読む
            margin = config.date_block_max_height_px + 2 * config.break_padding_px
            first = max(top, low - margin)
            found: int | None = None
            for limit in (near, far):
                # 範囲末尾付近で始まる本物の余白が切断されて break_min_gap_px 未満に見えないよう、
                # 読み取りだけ最小余白幅ぶん広げる（候補位置は find_break の high が制限する）。
                rows = _Rows.read(
                    read_rows, first, min(limit + config.break_min_gap_px, height_px), config
                )
                found = rows.find_break(low, min(limit, height_px - 1), target, config)
                if found is None and height_px <= limit:
                    found = height_px
                if found is not None:
                    break
            if found is None or found <= top:
                forced = True
                found = rows.weakest_edge(low, min(far, height_px - 1), target)
                warnings.append(
                    f"ページ {number}: 余白が見つからないため、"
                    f"高さ {found - top}px で強制分割しました"
                )
            bottom = found
        spans.append(PageSpan(number, top, bottom, forced))
        top = bottom
    return spans, warnings


# --- ページ出力 ---


def make_unjoined_band(
    width_px: int, from_index: int, to_index: int, *, height_px: int = 48
) -> Image.Image:
    """draft PDF で、結合できなかった継ぎ目を示す区切り帯を作る。"""
    band = Image.new("RGB", (width_px, height_px), (200, 0, 0))
    draw = ImageDraw.Draw(band)
    text = f"UNJOINED {from_index}->{to_index}"
    for size in range(max(8, height_px * 3 // 5), 7, -1):
        font = ImageFont.load_default(size)
        if draw.textlength(text, font=font) <= width_px * 0.95:
            break
    draw.text((width_px / 2, height_px / 2), text, fill=(255, 255, 255), font=font, anchor="mm")
    return band


def write_pages_and_pdf(
    session: LoadedSession,
    assembly: AssemblyResult,
    output_pdf: Path,
    *,
    config: StitchConfig | None = None,
    draft: bool = False,
    pages_dir: Path | None = None,
    pages_format: PagesFormat | None = None,
    before_commit: Callable[[tuple[PageSpan, ...]], Sequence[tuple[Path, Path]]] | None = None,
    progress: ProgressCallback | None = None,
) -> tuple[tuple[PageSpan, ...], list[str]]:
    """全セグメントをページに分けて PDF へ書き出し、(ページ, 警告) を返す。

    PageSpan の縦座標は、全セグメントを上から順に並べた通し座標（区切り帯は含まない）。
    draft=True なら結合できなかった継ぎ目の直後のページに区切り帯を付け、pages_dir は無視する。

    全ページの一時ファイルが完成してから before_commit を呼ぶ。before_commit は、PDF と一緒に
    確定したい出力（report.json など）を一時ファイルに書き、(一時ファイル, 出力先) の列を返す。
    最後にページ画像、PDF、before_commit の出力の順に置き換える。どこで失敗しても、
    これらの出力先は元の状態に戻す。before_commit が作った一時ファイルは呼び出し側が消す。
    """
    config = config if config is not None else StitchConfig()
    extension = pages_format if pages_format is not None else config.pages_format
    renderer = SegmentRenderer(session, max_cached_frames=_CACHED_FRAMES)
    spans: list[PageSpan] = []
    warnings: list[str] = []
    staging: Path | None = None
    offset = 0
    total_height = sum(segment.height_px for segment in assembly.segments)
    try:
        with StreamingPdfWriter(output_pdf, assembly.meta.device.density_dpi, config=config) as pdf:
            if pages_dir is not None and not draft:
                pages_dir.mkdir(parents=True, exist_ok=True)
                staging = pages_dir / f".pages.{os.getpid()}.tmp"
                staging.mkdir()
            for segment in assembly.segments:
                segment_spans, segment_warnings = compute_page_breaks(
                    segment.height_px,
                    _row_reader(renderer, segment),
                    config=config,
                    start_page_number=len(spans) + 1,
                )
                warnings.extend(segment_warnings)
                for span in segment_spans:
                    page = renderer.render_crop(segment, span.top_px, span.bottom_px)
                    if draft and span.top_px == 0 and segment.preceded_by_failed is not None:
                        page = _with_unjoined_band(page, segment, config)
                    pdf.add_page(page)
                    if staging is not None:
                        # WebP は lossless、PNG では無視される
                        page.save(staging / _page_name(span.page_number, extension), lossless=True)
                    spans.append(
                        replace(
                            span, top_px=span.top_px + offset, bottom_px=span.bottom_px + offset
                        )
                    )
                    if progress is not None:
                        progress("pdf", offset + span.bottom_px, total_height)
                offset += segment.height_px

            pdf.finish()
            page_moves: list[tuple[Path, Path]] = []
            if staging is not None and pages_dir is not None:
                names = [_page_name(span.page_number, extension) for span in spans]
                page_moves = [(staging / name, pages_dir / name) for name in names]
                if {path.name for path in pages_dir.glob(f"page_*.{extension}")} - set(names):
                    warnings.append(
                        f"{pages_dir}: 今回の出力に含まれない古いページ画像が残っています"
                    )
            extra_moves = before_commit(tuple(spans)) if before_commit is not None else ()
            pdf.close(before=page_moves, after=extra_moves)
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
    return tuple(spans), warnings


def _row_reader(
    renderer: SegmentRenderer, segment: SegmentPlan
) -> Callable[[int, int], np.ndarray]:
    return lambda top, bottom: np.asarray(renderer.render_crop(segment, top, bottom))


def _page_name(page_number: int, extension: PagesFormat) -> str:
    return f"page_{page_number:04d}.{extension}"


def _with_unjoined_band(
    page: Image.Image, segment: SegmentPlan, config: StitchConfig
) -> Image.Image:
    failed = segment.preceded_by_failed
    assert failed is not None
    height = config.unjoined_band_height_px
    band = make_unjoined_band(page.width, failed.from_index, failed.to_index, height_px=height)
    combined = Image.new("RGB", (page.width, page.height + height))
    combined.paste(band, (0, 0))
    combined.paste(page, (0, height))
    return combined
