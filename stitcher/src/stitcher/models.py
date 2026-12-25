"""モジュール間で共有するデータクラスと例外（docs/session-format.md v0.2 準拠）。

JSON の camelCase キーを snake_case の属性に対応させる。時刻は ISO-8601 文字列のまま保持する。
JSON の型・値の検証は読み込み側（session_loader / adjustments）が行い、
ここでは Rect の半開区間だけを検証する。
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType, TracebackType
from typing import Literal

ImageFormat = Literal["WEBP_LOSSLESS", "PNG"]
ImageType = Literal["full", "captureRoi"]
FrameStatus = Literal["ok", "retry_ok"]
EventType = Literal["start", "pause", "resume"]
EventReason = Literal[
    "manual_stop",
    "bottom_reached",
    "max_frames",
    "max_duration",
    "low_storage",
    "thermal_severe",
    "screenshot_retry_exhausted",
    "other",
    "user_resume",
    "crash_recovery",
]
Confidence = Literal["HIGH", "LOW", "FAILED"]

IMAGE_FORMAT_EXTENSIONS: Mapping[ImageFormat, str] = MappingProxyType(
    {"WEBP_LOSSLESS": ".webp", "PNG": ".png"}
)


# 進み具合の通知。(段階, 済んだ量, 全体量) を渡す。段階は "match"（枚数）か "pdf"（縦の px）。
# ここで例外を投げると処理を中断でき、書きかけの出力は残らない。
ProgressCallback = Callable[[str, int, int], None]


class StitcherError(Exception):
    """stitcher が利用者向けに報告するエラーの基底クラス。"""


class ValidationError(StitcherError):
    """入力・スキーマ・マニフェスト等の検証エラー（終了コード 2）。"""


class SecurityViolationError(StitcherError):
    """危険なパス・シンボリックリンク・サイズ超過等の拒否（終了コード 2）。"""


# --- session.json ---


@dataclass(frozen=True, slots=True)
class Rect:
    """元画面座標の半開区間 [left, right) x [top, bottom)。"""

    left: int
    top: int
    right: int
    bottom: int

    def __post_init__(self) -> None:
        for name in ("left", "top", "right", "bottom"):
            value = getattr(self, name)
            if type(value) is not int:  # bool も拒否する
                raise ValidationError(f"Rect.{name} は整数で指定してください: {value!r}")
        if self.left < 0 or self.top < 0:
            raise ValidationError(f"Rect の座標が負です: {self}")
        if self.left >= self.right or self.top >= self.bottom:
            raise ValidationError(f"Rect が空または反転しています: {self}")

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    width_px: int
    height_px: int
    density_dpi: int


@dataclass(frozen=True, slots=True)
class ScrollConfig:
    start_x: int
    start_y: int
    end_x: int
    end_y: int
    drag_duration_ms: int
    hold_duration_ms: int
    settle_wait_ms: int
    planned_dy: int


@dataclass(frozen=True, slots=True)
class SessionMeta:
    """session.json の内容。"""

    format_version: str
    session_id: str
    created_at: str
    direction: Literal["down"]
    device: DeviceInfo
    base_roi: Rect
    capture_roi: Rect
    scroll: ScrollConfig
    image_format: ImageFormat


# --- capture.jsonl ---


@dataclass(frozen=True, slots=True)
class FrameRecord:
    """capture.jsonl の frame 行。"""

    index: int
    file: str
    byte_size: int
    crc32: str
    captured_at: str
    status: FrameStatus
    image_type: ImageType
    crop_rect: Rect


@dataclass(frozen=True, slots=True)
class EventRecord:
    """capture.jsonl の event 行。"""

    event: EventType
    occurred_at: str
    last_frame_index: int | None
    reason: EventReason | None
    detail: str | None


# --- export/partNNN.json・adjustments.json ---


@dataclass(frozen=True, slots=True)
class ExportManifest:
    """export/partNNN.json の内容。"""

    format_version: str
    session_id: str
    export_id: str
    exported_at: str
    part_number: int
    part_count: int
    frame_index_range: range  # JSON の {"start", "end"} を range(start, end) で表す


@dataclass(frozen=True, slots=True)
class AdjustmentOverride:
    """adjustments.json の overrides の 1 項目。"""

    from_index: int
    to_index: int
    dy: int
    reason: str
    updated_at: str


# --- 推定結果・report.json ---


@dataclass(frozen=True, slots=True)
class CandidateDy:
    dy: int
    score: float


@dataclass(frozen=True, slots=True)
class TransitionResult:
    """2 フレーム間のつなぎの結果。推定できなかった値は None。"""

    from_index: int
    to_index: int
    dy: int | None
    confidence: Confidence
    score: float | None
    margin: float | None
    candidates: tuple[CandidateDy, ...] = ()
    preview_file: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PageSpan:
    """結合後の縦座標でのページ範囲 [top_px, bottom_px)。page_number は 1 始まり。"""

    page_number: int
    top_px: int
    bottom_px: int
    forced_break: bool = False

    @property
    def height_px(self) -> int:
        return self.bottom_px - self.top_px


@dataclass(frozen=True, slots=True)
class StitchSummary:
    total_frames: int
    used_frames: int
    dedup_frames: int
    missing_frames: int
    manual_overrides: int
    low_confidence_count: int
    failed_count: int
    page_count: int
    skipped_frames: int = 0  # 復旧や手動指定で飛ばした、結合に使わないフレーム


@dataclass(frozen=True, slots=True)
class StitchReport:
    """report.json の内容。"""

    format_version: str
    session_id: str
    generated_at: str
    adjustments_source: str | None
    exit_code: Literal[0, 1]
    summary: StitchSummary
    transitions: tuple[TransitionResult, ...]
    pages: tuple[PageSpan, ...]


# --- 読み込み済みセッション ---


@dataclass(frozen=True, eq=False)
class LoadedSession:
    """検証済みセッション。with 文で使い、抜けるときに入力（ZIP 等）を閉じる。

    frames は index 昇順。missing_indices は capture.jsonl に行があるが、
    画像が存在しないか CRC が一致しない index の集合。
    frame_reader と closer は session_loader がフォルダ／ZIP に応じて渡す。
    """

    meta: SessionMeta
    frames: tuple[FrameRecord, ...]
    events: tuple[EventRecord, ...]
    frame_reader: Callable[[FrameRecord], bytes] = field(repr=False)
    closer: Callable[[], None] | None = field(default=None, repr=False)
    missing_indices: frozenset[int] = frozenset()
    manifests: tuple[ExportManifest, ...] = ()
    adjustments: tuple[AdjustmentOverride, ...] = ()
    adjustments_source: str | None = None
    warnings: tuple[str, ...] = ()
    _frames_by_index: dict[int, FrameRecord] = field(init=False, repr=False)
    _closed: bool = field(init=False, default=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_frames_by_index", {f.index: f for f in self.frames})

    def read_frame_bytes(self, index: int) -> bytes:
        """エンコード済み画像のバイト列を返す。

        未記録または欠損扱いの index は ValidationError、close 後の呼び出しは ValueError。
        """
        if self._closed:
            raise ValueError("LoadedSession は既に閉じられています")
        record = self._frames_by_index.get(index)
        if record is None:
            raise ValidationError(f"フレーム {index} は capture.jsonl にありません")
        if index in self.missing_indices:
            raise ValidationError(f"フレーム {index} は欠損または CRC 不一致です")
        return self.frame_reader(record)

    def close(self) -> None:
        """入力を閉じる。複数回呼んでもよい。"""
        if self._closed:
            return
        object.__setattr__(self, "_closed", True)
        if self.closer is not None:
            self.closer()

    def __enter__(self) -> LoadedSession:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
