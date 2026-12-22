"""adjustments.json の読み込みと検証（docs/session-format.md v0.2 準拠）。"""

from __future__ import annotations

import json
from pathlib import Path

from stitcher.config import StitchConfig
from stitcher.models import AdjustmentOverride, ValidationError

_INT_KEYS = ("fromIndex", "toIndex", "dy")
_STR_KEYS = ("reason", "updatedAt")


def load_adjustments(
    path: Path,
    valid_indices: frozenset[int],
    base_roi_height: int,
    *,
    format_version: str | None = None,
) -> tuple[list[AdjustmentOverride], list[str]]:
    """adjustments.json を読み、(overrides, warnings) を返す。

    検証内容は parse_adjustments_bytes と同じ。
    """
    return parse_adjustments_bytes(
        path.read_bytes(),
        valid_indices,
        base_roi_height,
        source=str(path),
        format_version=format_version,
    )


def parse_adjustments_bytes(
    data: bytes,
    valid_indices: frozenset[int],
    base_roi_height: int,
    *,
    source: str = "<bytes>",
    format_version: str | None = None,
) -> tuple[list[AdjustmentOverride], list[str]]:
    """adjustments.json のバイト列を検証し、(overrides, warnings) を返す。

    valid_indices は capture.jsonl に frame 行がある index の集合（画像の欠損や
    重複破棄とは無関係）。overrides はファイル内の順序を保つ。

    次の違反は ValidationError とし、メッセージに overrides の配列インデックスと
    (fromIndex, toIndex) を含める。

    1. toIndex <= fromIndex
    2. fromIndex または toIndex が valid_indices にない
    3. 半開区間 [fromIndex, toIndex) 同士が重なる（12->13 と 13->14 の接続は許容）
    4. dy が整数でない（bool も不可）、または dy < 0

    JSON として不正、formatVersion が format_version（None なら
    StitchConfig().format_version）でない、必須キーの不足・型違いも ValidationError とする。

    dy == 0 は有効。dy >= base_roi_height はエラーにせず、同じく配列インデックスと
    ペアを含む警告文を warnings に入れる。
    """
    if type(base_roi_height) is not int or base_roi_height <= 0:
        raise ValidationError(
            f"{source}: base_roi_height は正の整数で指定してください: {base_roi_height!r}"
        )

    if format_version is None:
        format_version = StitchConfig().format_version

    overrides: list[AdjustmentOverride] = []
    warnings: list[str] = []
    accepted: list[tuple[int, AdjustmentOverride]] = []

    for i, item in enumerate(_parse_overrides_array(data, source, format_version)):
        override = _parse_override(item, i, source)
        where = _where(source, i, override.from_index, override.to_index)

        if override.to_index <= override.from_index:
            raise ValidationError(f"{where}: toIndex は fromIndex より大きくしてください")
        unknown = [
            index
            for index in (override.from_index, override.to_index)
            if index not in valid_indices
        ]
        if unknown:
            raise ValidationError(f"{where}: capture.jsonl にないフレームです: {unknown}")
        for j, other in accepted:
            if override.from_index < other.to_index and other.from_index < override.to_index:
                raise ValidationError(
                    f"{where}: overrides[{j}] "
                    f"({other.from_index}, {other.to_index}) と区間が重なっています"
                )
        if override.dy < 0:
            raise ValidationError(f"{where}: dy は 0 以上にしてください: {override.dy}")
        if override.dy >= base_roi_height:
            warnings.append(
                f"{where}: dy={override.dy} が base_roi_height={base_roi_height} "
                "以上のため、フレーム間に隙間が生じます"
            )

        accepted.append((i, override))
        overrides.append(override)

    return overrides, warnings


def _parse_overrides_array(data: bytes, source: str, format_version: str) -> list[object]:
    """トップレベルを検証し、overrides 配列を返す。"""
    try:
        document = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        # ValueError は UnicodeDecodeError と JSONDecodeError を含む
        raise ValidationError(f"{source}: UTF-8 の JSON として読み込めません: {exc}") from exc

    if not isinstance(document, dict):
        raise ValidationError(f"{source}: トップレベルはオブジェクトにしてください")
    if document.get("formatVersion") != format_version:
        raise ValidationError(
            f'{source}: formatVersion は "{format_version}" にしてください: '
            f"{document.get('formatVersion')!r}"
        )
    if not isinstance(document.get("updatedAt"), str):
        raise ValidationError(f"{source}: updatedAt（文字列）が必要です")
    overrides = document.get("overrides")
    if not isinstance(overrides, list):
        raise ValidationError(f"{source}: overrides（配列）が必要です")
    return overrides


def _parse_override(item: object, i: int, source: str) -> AdjustmentOverride:
    """overrides の 1 要素のキーと型を検証する。"""
    if not isinstance(item, dict):
        raise ValidationError(f"{source}: overrides[{i}] はオブジェクトにしてください")

    where = _where(source, i, item.get("fromIndex", "?"), item.get("toIndex", "?"))
    missing = [key for key in _INT_KEYS + _STR_KEYS if key not in item]
    if missing:
        raise ValidationError(f"{where}: 必須キーがありません: {', '.join(missing)}")
    for key in _INT_KEYS:
        if type(item[key]) is not int:  # bool も拒否する
            raise ValidationError(f"{where}: {key} は整数にしてください: {item[key]!r}")
    for key in _STR_KEYS:
        if not isinstance(item[key], str):
            raise ValidationError(f"{where}: {key} は文字列にしてください: {item[key]!r}")

    return AdjustmentOverride(
        from_index=item["fromIndex"],
        to_index=item["toIndex"],
        dy=item["dy"],
        reason=item["reason"],
        updated_at=item["updatedAt"],
    )


def _where(source: str, i: int, from_index: object, to_index: object) -> str:
    return f"{source}: overrides[{i}] ({from_index}, {to_index})"
