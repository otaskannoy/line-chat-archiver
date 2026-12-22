"""adjustments.json の読み込みと検証（S2-3b で実装）。"""

from __future__ import annotations

from pathlib import Path

from stitcher.models import AdjustmentOverride


def load_adjustments(
    path: Path, valid_indices: frozenset[int], base_roi_height: int
) -> tuple[list[AdjustmentOverride], list[str]]:
    """adjustments.json を読み、(overrides, warnings) を返す。

    valid_indices は capture.jsonl に frame 行がある index の集合（画像の欠損や
    重複破棄とは無関係）。overrides はファイル内の順序を保つ。

    次の違反は ValidationError とし、メッセージに overrides の配列インデックスと
    (fromIndex, toIndex) を含める。

    1. toIndex <= fromIndex
    2. fromIndex または toIndex が valid_indices にない
    3. 半開区間 [fromIndex, toIndex) 同士が重なる（12->13 と 13->14 の接続は許容）
    4. dy が整数でない（bool も不可）、または dy < 0

    JSON として不正、formatVersion が "0.2" でない、必須キーの不足・型違いも
    ValidationError とする。

    dy == 0 は有効。dy >= base_roi_height はエラーにせず、同じく配列インデックスと
    ペアを含む警告文を warnings に入れる。
    """
    raise NotImplementedError("S2-3b")
