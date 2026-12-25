"""テスト用の合成ダミーセッション生成。実データは一切使わない。

縦に長い仮想トークへ部品（吹き出し・写真など）を並べ、スクロール位置ごとに切り出して
フレームを作る。全体画像は作らず、画面に入る部品だけを描く。
"""

from __future__ import annotations

import io
import json
import re
import zipfile
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from typing import Any, Literal

import numpy as np
from PIL import Image

from stitcher.config import StitchConfig
from stitcher.models import IMAGE_FORMAT_EXTENSIONS, ImageFormat, Rect

ContentKind = Literal["bubbles", "photo", "animated_sticker", "solid", "date_separator"]


@dataclass(frozen=True, slots=True)
class SyntheticSpec:
    """合成セッションの条件。同じ spec からは常に同じ画素・メタデータを生成する。

    dys は隣接フレーム間の真の移動量（長さ frame_count - 1）で、テストの正解値になる。
    None なら全区間 planned_dy。0 を入れると重複フレーム、負値を入れると上方向への戻りになる。

    resume_after の各 index i は、frame i の直後で撮影を一時停止して再開したことを表し、
    frame i の行の後に pause（manual_stop）と resume（user_resume）のイベント行を書く。
    画面の移動量は dys のままで、再開 1 枚目を full にするかも full_frame_indices で指定する。
    """

    seed: int = 0
    session_id: str = "20261221-synthetic-001"
    frame_count: int = 4
    width_px: int = 270
    height_px: int = 600
    density_dpi: int = 420
    base_roi: Rect = Rect(0, 60, 270, 540)
    capture_roi: Rect = Rect(0, 30, 270, 555)
    planned_dy: int = 182  # base_roi 高さの約 38%
    dys: tuple[int, ...] | None = None
    image_format: ImageFormat = "WEBP_LOSSLESS"
    content: tuple[ContentKind, ...] = (
        "bubbles",
        "photo",
        "animated_sticker",
        "solid",
        "date_separator",
    )
    full_frame_indices: frozenset[int] = frozenset({0, 1, 2})  # 残りは captureRoi
    missing_indices: frozenset[int] = frozenset()  # 行はあるが画像ファイルがない
    corrupt_indices: frozenset[int] = frozenset()  # 画像の内容と crc32 が一致しない
    resume_after: frozenset[int] = frozenset()  # この index の直後に一時停止と再開がある


_CREATED_AT = datetime.fromisoformat("2026-12-21T20:30:00+09:00")

_BACKGROUND = (140, 171, 216)
_CHROME = (45, 55, 75)
_WHITE = (255, 255, 255)
_GREEN = (141, 225, 122)
_INK = (30, 30, 30)
_DATE_PILL = (105, 130, 168)

_REFERENCE_WIDTH = 270  # 部品の寸法はこの画面幅を基準に拡大縮小する


@dataclass(frozen=True, slots=True)
class _Item:
    """仮想トーク上の部品。number は配置順で、絵柄の乱数 seed にも使う。"""

    number: int
    kind: ContentKind
    left: int
    top: int
    width: int
    height: int


def _validate(spec: SyntheticSpec) -> None:
    screen, base, capture = (spec.width_px, spec.height_px), spec.base_roi, spec.capture_roi
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", spec.session_id):
        raise ValueError(f"session_id に使えない文字があります: {spec.session_id!r}")
    if spec.frame_count < 1:
        raise ValueError("frame_count は 1 以上にしてください")
    if spec.dys is not None and len(spec.dys) != spec.frame_count - 1:
        raise ValueError("dys の長さは frame_count - 1 にしてください")
    if not 0 < spec.planned_dy <= base.height:
        raise ValueError("planned_dy は 1 以上、base_roi の高さ以下にしてください")
    if capture.right > screen[0] or capture.bottom > screen[1]:
        raise ValueError("capture_roi が画面外にはみ出しています")
    if not (
        capture.left <= base.left
        and capture.top <= base.top
        and base.right <= capture.right
        and base.bottom <= capture.bottom
    ):
        raise ValueError("base_roi は capture_roi の内側にしてください")
    if not spec.content:
        raise ValueError("content を 1 種類以上指定してください")
    if not spec.missing_indices | spec.corrupt_indices <= frozenset(range(spec.frame_count)):
        raise ValueError("missing_indices / corrupt_indices に範囲外の index があります")
    if spec.missing_indices & spec.corrupt_indices:
        raise ValueError("missing_indices と corrupt_indices に同じ index があります")
    if not spec.resume_after <= frozenset(range(spec.frame_count - 1)):
        raise ValueError("resume_after は 0 以上 frame_count - 1 未満の index にしてください")


def _scroll_offsets(spec: SyntheticSpec) -> list[int]:
    """各フレームのスクロール位置。最も上の位置を 0 とする。"""
    dys = spec.dys if spec.dys is not None else (spec.planned_dy,) * (spec.frame_count - 1)
    offsets = list(accumulate(dys, initial=0))
    top = min(offsets)
    return [offset - top for offset in offsets]


def _layout(spec: SyntheticSpec, end: int) -> list[_Item]:
    """base_roi.top から end まで、content を順に繰り返して部品を並べる。"""
    roi = spec.base_roi
    rng = np.random.default_rng([spec.seed, 0])

    def px(value: int) -> int:
        return max(1, round(value * roi.width / _REFERENCE_WIDTH))

    items: list[_Item] = []
    y = roi.top + px(10)
    while y < end:
        number = len(items)
        kind = spec.content[number % len(spec.content)]
        if kind == "bubbles":
            width, height = px(int(rng.integers(110, 190))), px(int(rng.integers(36, 80)))
        elif kind == "photo":
            width, height = px(140), px(int(rng.integers(80, 120)))
        elif kind == "animated_sticker":
            width, height = px(80), px(80)
        elif kind == "date_separator":
            width, height = px(100), min(90, max(35, px(20)))
        else:
            width, height = roi.width, px(int(rng.integers(50, 90)))

        if kind in ("solid", "date_separator"):
            left = roi.left + (roi.width - width) // 2
        elif rng.integers(2):
            left = roi.right - width - px(10)
        else:
            left = roi.left + px(10)
        items.append(_Item(number, kind, left, y, width, height))
        y += height + px(int(rng.integers(8, 16)))
    return items


def _draw_text(tile: np.ndarray, rng: np.random.Generator, color: tuple[int, int, int]) -> None:
    """文字の代わりに、フォントに依存しない小さな矩形の並びを描く。"""
    height, width = tile.shape[:2]
    unit = max(1, min(height, width) // 18)
    for y in range(3 * unit, height - 5 * unit, 6 * unit):
        for x in range(3 * unit, width - 5 * unit, 5 * unit):
            glyph = np.kron(rng.integers(0, 2, (4, 4)), np.ones((unit, unit), np.int64))
            tile[y : y + 4 * unit, x : x + 4 * unit][glyph == 1] = color


@lru_cache(maxsize=64)
def _render_item(seed: int, item: _Item, frame_index: int | None) -> np.ndarray:
    """部品の画像を返す。frame_index は絵柄が動く animated_sticker だけに渡す。"""
    key = [seed, 1, item.number] + ([] if frame_index is None else [frame_index])
    rng = np.random.default_rng(key)
    tile = np.empty((item.height, item.width, 3), np.uint8)
    tile[:] = _BACKGROUND
    if item.kind == "bubbles":
        tile[:] = _WHITE if rng.integers(2) else _GREEN
        _draw_text(tile, rng, _INK)
    elif item.kind == "date_separator":
        tile[:] = _DATE_PILL
        _draw_text(tile, rng, _WHITE)
    elif item.kind == "photo":
        colors = rng.integers(0, 256, (6, 8, 3), np.uint8)
        size = (item.width, item.height)
        tile[:] = np.asarray(Image.fromarray(colors).resize(size, Image.Resampling.BILINEAR))
    elif item.kind == "animated_sticker":
        rows = np.arange(item.height) * 8 // item.height
        columns = np.arange(item.width) * 8 // item.width
        tile[:] = rng.integers(0, 256, (8, 8, 3), np.uint8)[rows][:, columns]
    tile.flags.writeable = False
    return tile


def _render_chrome(spec: SyntheticSpec) -> np.ndarray:
    """スクロールしないヘッダ・フッタの模倣を描いた画面。"""
    screen = np.empty((spec.height_px, spec.width_px, 3), np.uint8)
    screen[:] = _CHROME
    rng = np.random.default_rng([spec.seed, 2])
    _draw_text(screen[: spec.base_roi.top], rng, _WHITE)
    _draw_text(screen[spec.base_roi.bottom :], rng, _WHITE)
    return screen


def _render_screen(
    spec: SyntheticSpec, chrome: np.ndarray, items: Iterable[_Item], offset: int, frame_index: int
) -> np.ndarray:
    """画面の y 行目に、仮想トークの offset + y 行目を写す。"""
    roi = spec.base_roi
    screen = chrome.copy()
    screen[roi.top : roi.bottom, roi.left : roi.right] = _BACKGROUND
    for item in items:
        top = item.top - offset
        start, stop = max(top, roi.top), min(top + item.height, roi.bottom)
        if start >= stop or item.kind == "solid":
            continue
        animated = item.kind == "animated_sticker"
        tile = _render_item(spec.seed, item, frame_index if animated else None)
        screen[start:stop, item.left : item.left + item.width] = tile[start - top : stop - top]
    return screen


def _encode(pixels: np.ndarray, image_format: ImageFormat) -> bytes:
    buffer = io.BytesIO()
    if image_format == "PNG":
        Image.fromarray(pixels).save(buffer, "PNG")
    else:
        # lossless では method / quality は圧縮の手間だけを決める。大量生成のため速さを優先する
        Image.fromarray(pixels).save(buffer, "WEBP", lossless=True, method=1, quality=20)
    return buffer.getvalue()


def _rect_json(rect: Rect) -> dict[str, int]:
    return {"left": rect.left, "top": rect.top, "right": rect.right, "bottom": rect.bottom}


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\r\n")


def _json_text(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def _session_json(spec: SyntheticSpec) -> dict[str, Any]:
    roi = spec.base_roi
    x = (roi.left + roi.right) // 2
    start_y = roi.bottom - (roi.height - spec.planned_dy) // 2
    return {
        "formatVersion": StitchConfig().format_version,
        "sessionId": spec.session_id,
        "createdAt": _CREATED_AT.isoformat(),
        "direction": "down",
        "device": {
            "widthPx": spec.width_px,
            "heightPx": spec.height_px,
            "densityDpi": spec.density_dpi,
        },
        "baseRoi": _rect_json(roi),
        "captureRoi": _rect_json(spec.capture_roi),
        "scroll": {
            "startX": x,
            "startY": start_y,
            "endX": x,
            "endY": start_y - spec.planned_dy,
            "dragDurationMs": 400,
            "holdDurationMs": 120,
            "settleWaitMs": 900,
            "plannedDy": spec.planned_dy,
        },
        "imageFormat": spec.image_format,
    }


def _pause_resume_rows(index: int, captured_at: datetime) -> list[dict[str, Any]]:
    """frame index の撮影後、次のフレーム（2 秒後）までに一時停止して再開したイベント行。"""
    return [
        {
            "type": "event",
            "event": event,
            "occurredAt": (captured_at + timedelta(milliseconds=delay_ms)).isoformat(),
            "lastFrameIndex": index,
            "reason": reason,
            "detail": None,
        }
        for event, reason, delay_ms in (
            ("pause", "manual_stop", 500),
            ("resume", "user_resume", 1500),
        )
    ]


def generate_synthetic_session(output_dir: Path, spec: SyntheticSpec) -> Path:
    """output_dir/<session_id>/ にセッションを作り、そのパスを返す。

    session.json、capture.jsonl、frames/ を作る（export/ と adjustments.json は作らない）。
    full フレームにはヘッダ・フッタの模倣を描き、animated_sticker はフレームごとに絵柄を変える。
    date_separator の高さは 35〜90px とする。出力先が既に存在する場合は FileExistsError、
    spec が矛盾している場合は ValueError（どちらも何も書き込まない）。
    """
    _validate(spec)
    session_dir = output_dir / spec.session_id
    session_dir.mkdir(parents=True)
    frames_dir = session_dir / "frames"
    frames_dir.mkdir()
    _write_text(session_dir / "session.json", _json_text(_session_json(spec)))

    offsets = _scroll_offsets(spec)
    items = _layout(spec, max(offsets) + spec.base_roi.bottom)
    chrome = _render_chrome(spec)
    extension = IMAGE_FORMAT_EXTENSIONS[spec.image_format]
    full_rect = Rect(0, 0, spec.width_px, spec.height_px)
    rows: list[dict[str, Any]] = [
        {
            "type": "event",
            "event": "start",
            "occurredAt": (_CREATED_AT + timedelta(seconds=1)).isoformat(),
            "lastFrameIndex": None,
            "reason": None,
            "detail": None,
        }
    ]
    for index, offset in enumerate(offsets):
        is_full = index in spec.full_frame_indices
        rect = full_rect if is_full else spec.capture_roi
        screen = _render_screen(spec, chrome, items, offset, index)
        data = _encode(screen[rect.top : rect.bottom, rect.left : rect.right], spec.image_format)
        file = f"frames/{index:05d}{extension}"
        captured_at = _CREATED_AT + timedelta(seconds=2 + 2 * index)
        rows.append(
            {
                "type": "frame",
                "index": index,
                "file": file,
                "byteSize": len(data),
                "crc32": format(zlib.crc32(data), "08x"),
                "capturedAt": captured_at.isoformat(),
                "status": "ok",
                "imageType": "full" if is_full else "captureRoi",
                "cropRect": _rect_json(rect),
            }
        )
        if index in spec.resume_after:
            rows.extend(_pause_resume_rows(index, captured_at))
        if index in spec.missing_indices:
            continue
        if index in spec.corrupt_indices:
            # サイズは変えず中央の 1 バイトだけ反転し、CRC でしか検出できない破損にする
            middle = len(data) // 2
            data = data[:middle] + bytes([data[middle] ^ 0xFF]) + data[middle + 1 :]
        (session_dir / file).write_bytes(data)

    lines = (json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    _write_text(session_dir / "capture.jsonl", "".join(lines))
    return session_dir


def _write_stored(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name)  # 日時は固定値（1980-01-01）になり、出力が決定的になる
    info.create_system = 3  # Unix。external_attr を権限ビットとして解釈させ、OS による差をなくす
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data, zipfile.ZIP_STORED)


def export_session_to_zips(
    session_dir: Path,
    output_dir: Path,
    *,
    export_id: str = "20261221T204600-synthetic",
    config: StitchConfig | None = None,
    include_adjustments: bool = False,
) -> list[Path]:
    """セッションを STORE 形式の ZIP へ書き出し、パート順のパスを返す。

    最大 index + 1 が config.frames_per_part 以下なら <session_id>.zip、超えるなら
    <session_id>.part001.zip からの連番にする。全パートに export/partNNN.json を入れ、
    session.json と capture.jsonl は先頭パートにだけ入れる。include_adjustments が True で
    session_dir に adjustments.json があれば、それも先頭パートに入れる。
    画像がないフレームは飛ばすが、frameIndexRange には含める。
    exportedAt は最後のフレームの capturedAt とする。同名の ZIP があれば FileExistsError、
    フレームが 1 つもなければ ValueError。
    """
    config = config if config is not None else StitchConfig()
    session_bytes = (session_dir / "session.json").read_bytes()
    capture_bytes = (session_dir / "capture.jsonl").read_bytes()
    session_id = json.loads(session_bytes)["sessionId"]
    rows = [json.loads(line) for line in capture_bytes.splitlines()]
    frames = sorted((row for row in rows if row["type"] == "frame"), key=lambda row: row["index"])
    if not frames:
        raise ValueError("フレームのないセッションは書き出せません")

    total = frames[-1]["index"] + 1
    per_part = config.frames_per_part
    part_count = (total + per_part - 1) // per_part
    names = (
        [f"{session_id}.zip"]
        if part_count == 1
        else [f"{session_id}.part{number:03d}.zip" for number in range(1, part_count + 1)]
    )
    paths = [output_dir / name for name in names]
    for path in paths:
        if path.exists():
            raise FileExistsError(path)

    output_dir.mkdir(parents=True, exist_ok=True)
    for number, path in enumerate(paths, start=1):
        start, end = per_part * (number - 1), min(per_part * number, total)
        manifest = {
            "formatVersion": config.format_version,
            "sessionId": session_id,
            "exportId": export_id,
            "exportedAt": frames[-1]["capturedAt"],
            "partNumber": number,
            "partCount": part_count,
            "frameIndexRange": {"start": start, "end": end},
        }
        with zipfile.ZipFile(path, "x", zipfile.ZIP_STORED) as archive:
            if number == 1:
                _write_stored(archive, "session.json", session_bytes)
                _write_stored(archive, "capture.jsonl", capture_bytes)
                adjustments = session_dir / "adjustments.json"
                if include_adjustments and adjustments.exists():
                    _write_stored(archive, "adjustments.json", adjustments.read_bytes())
            manifest_bytes = _json_text(manifest).encode("utf-8")
            _write_stored(archive, f"export/part{number:03d}.json", manifest_bytes)
            for frame in frames:
                image = session_dir / frame["file"]
                if start <= frame["index"] < end and image.exists():
                    _write_stored(archive, frame["file"], image.read_bytes())
    return paths
