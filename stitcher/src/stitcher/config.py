"""stitcher の定数・設定を一括管理する。

値の正本は docs/architecture.md と docs/session-format.md。
正本に値がない定数（信頼度マージンの閾値など）は、ここで推測せず追加時に確定する。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

PdfCompression = Literal["lossless", "jpeg"]
PagesFormat = Literal["webp", "png"]


@dataclass(frozen=True, slots=True)
class StitchConfig:
    """アルゴリズム定数と出力設定。長さの単位は、特記がなければ等倍の px。"""

    # --- セッション形式・ZIP ---
    format_version: str = "0.2"
    frames_per_part: int = 500
    max_zip_entry_bytes: int = 64 * 1024**2
    max_zip_total_bytes: int = 2 * 1024**3  # 1 アーカイブの展開後合計

    # --- 重なり推定: 探索窓（ratio は plannedDy に対する比率） ---
    primary_min_ratio: float = 0.75
    primary_max_ratio: float = 1.25
    bottom_check_max_dy_px: int = 30  # 最下部確認用の窓 [0, 30]
    fallback_max_ratio: float = 1.35  # 2 次窓 [0, plannedDy * 1.35]
    duplicate_dy_tolerance_px: int = 2  # |dy| がこの値以下かつ高一致なら重複
    max_dy_roi_ratio: float = 0.85  # baseRoi 高さに対する dy の異常値上限
    min_skip_overlap_px: int = 128  # 2 スクロール以上離れた照合で残すべき最小の重なり

    # --- 重なり推定: 粗探索と再評価 ---
    coarse_downscale: int = 2  # 1/2 縮小
    coarse_top_candidates: int = 5
    refine_radius_px: int = 4
    second_best_exclusion_px: int = 15  # 2 位の極小値を探すとき最適解の近傍を除く幅

    # --- 重なり推定: 特徴量と Trimmed Mean SAD ---
    luma_weight: float = 0.5
    vertical_edge_weight: float = 0.5
    patch_columns: int = 5
    patch_height_px: int = 64
    coarse_patch_height_px: int = 32  # 1/2 縮小画像上の px
    trim_ratio: float = 0.25  # 誤差上位を棄却する割合

    # --- 重なり推定: 信頼度の閾値（正本に数値がなく、合成データで決めた値） ---
    # 輝度は 0〜255、スコアは同じ尺度の平均絶対差。
    # マージンは 1 位と 2 位のスコア差で、gap が差そのもの、margin が 2 位に対する比率
    min_patch_variance: float = 4.0  # 輝度分散がこの値未満のパッチを単色とみなす
    coarse_min_patch_variance: float = 1.0  # 同、縮小画像用（平均化で分散が下がるため小さくする）
    high_max_score: float = 5.0  # HIGH と重複判定（高一致）に許すスコアの上限
    high_min_margin: float = 0.75
    high_min_gap: float = 2.0
    high_min_patches: int = 5  # HIGH と救済に必要な、比較に使えたパッチ数
    clear_max_score: float = 0.1  # ほぼ完全一致。マージンやパッチが不足しても LOW に留める
    failed_min_margin: float = 0.6  # 完全一致でなく、マージンがこの値未満なら FAILED
    failed_min_gap: float = 1.0
    failed_min_score: float = 7.0  # この値を超えたら、下の救済条件を満たさない限り FAILED
    rescue_max_score: float = 14.0  # 救済（LOW）するスコアの上限
    rescue_min_margin: float = 0.4
    rescue_min_gap: float = 6.0

    # --- スマート改ページ ---
    page_target_height_px: int = 3000
    page_search_before_px: int = 400
    page_search_after_px: int = 100
    page_max_height_ratio: float = 1.3  # 目標高さに対する延長上限
    date_block_min_height_px: int = 35
    date_block_max_height_px: int = 90
    # 以下は正本に数値がなく、実装時に決めた値
    break_blank_max_variance: float = 4.0  # 横 1 行の画素分散がこの値以下なら余白とみなす
    break_min_gap_px: int = 8  # 細い横線・枠線を余白と誤認しないための最小連続行数
    break_padding_px: int = 10  # 余白帯が広いとき、部品との間に残す行数
    date_block_max_center_ratio: float = 0.05  # 日付区切りの中心ずれの上限（ページ幅に対する比率）
    date_block_max_width_ratio: float = 0.7  # 日付区切りの幅の上限（ページ幅に対する比率）
    date_block_min_difference: int = 8  # 背景色との差がこの値を超える画素を日付区切りの一部とみなす

    # --- PDF・画像出力（PDF の解像度は session.json の densityDpi を使う） ---
    pdf_compression: PdfCompression = "lossless"
    pdf_png_predictor: int = 15
    jpeg_quality: int = 95
    jpeg_subsampling: int = 0
    pages_format: PagesFormat = "webp"
    unjoined_band_height_px: int = 48  # draft.pdf の UNJOINED 区切り帯
