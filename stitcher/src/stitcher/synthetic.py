"""テスト用の合成ダミーセッション生成（S2-2 で実装）。実データは一切使わない。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from stitcher.config import StitchConfig
from stitcher.models import ImageFormat, Rect

ContentKind = Literal["bubbles", "photo", "animated_sticker", "solid", "date_separator"]


@dataclass(frozen=True, slots=True)
class SyntheticSpec:
    """合成セッションの条件。同じ spec からは常に同じ画素・メタデータを生成する。

    dys は隣接フレーム間の真の移動量（長さ frame_count - 1）で、テストの正解値になる。
    None なら全区間 planned_dy。0 を入れると重複フレームになる。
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


def generate_synthetic_session(output_dir: Path, spec: SyntheticSpec) -> Path:
    """output_dir/<session_id>/ にセッションを作り、そのパスを返す。

    session.json、capture.jsonl、frames/ を作る（export/ と adjustments.json は作らない）。
    full フレームにはヘッダ・フッタの模倣を描き、animated_sticker はフレームごとに絵柄を変える。
    date_separator の高さは 35〜90px とする。出力先が既に存在する場合は FileExistsError。
    """
    raise NotImplementedError("S2-2")


def export_session_to_zips(
    session_dir: Path,
    output_dir: Path,
    *,
    export_id: str = "20261221T204600-synthetic",
    config: StitchConfig | None = None,
) -> list[Path]:
    """セッションを STORE 形式の ZIP へ書き出し、パート順のパスを返す。

    フレーム数が config.frames_per_part 以下なら <session_id>.zip、超えるなら
    <session_id>.part001.zip からの連番にする。全パートに export/partNNN.json を入れ、
    session.json と capture.jsonl は先頭パートにだけ入れる。
    画像がないフレームは飛ばすが、frameIndexRange には含める。
    """
    raise NotImplementedError("S2-2")
