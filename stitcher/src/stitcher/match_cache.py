"""照合結果（TransitionResult）のキャッシュ。

同じセッションと照合設定なら、PDF 出力設定や adjustments.json を変えて再実行しても
照合をやり直さずに済むようにする。キャッシュは作り直せる中間ファイルなので、
読めない・合わない内容は警告を返して捨てる。
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Literal, NoReturn, get_args

import numpy as np
from PIL import Image

from stitcher.config import StitchConfig
from stitcher.crc_and_path import ensure_not_symlink
from stitcher.models import (
    CandidateDy,
    Confidence,
    LoadedSession,
    Rect,
    TransitionResult,
    ValidationError,
)
from stitcher.overlap import OverlapThresholds

# 照合処理（overlap / assembler の照合部分）の結果が変わる変更をしたら上げる
MATCH_ALGO_VERSION = "1"
# キャッシュファイルの形式を変えたら上げる
CACHE_FORMAT_VERSION = "1"

MatchMode = Literal["step", "resume"]
MatchKey = tuple[MatchMode, int, int, int]  # (mode, from_index, to_index, steps)。resume は steps=0。

# StitchConfig のうち照合結果に影響する定数。信頼度の閾値は OverlapThresholds として別に含める
_MATCH_CONFIG_FIELDS = (
    "primary_min_ratio",
    "primary_max_ratio",
    "bottom_check_max_dy_px",
    "fallback_max_ratio",
    "duplicate_dy_tolerance_px",
    "max_dy_roi_ratio",
    "min_skip_overlap_px",
    "coarse_downscale",
    "coarse_top_candidates",
    "refine_radius_px",
    "second_best_exclusion_px",
    "luma_weight",
    "vertical_edge_weight",
    "patch_columns",
    "patch_height_px",
    "coarse_patch_height_px",
    "trim_ratio",
)


def _rect_values(rect: Rect) -> dict[str, int]:
    return {"left": rect.left, "top": rect.top, "right": rect.right, "bottom": rect.bottom}


def compute_match_fingerprint(
    session: LoadedSession,
    config: StitchConfig,
    thresholds: OverlapThresholds | None = None,
) -> str:
    """照合結果を左右する入力と設定の SHA-256（小文字 16 進 64 桁）を返す。

    画像は読まず、capture.jsonl の byte_size・crc32 と欠損の有無で内容を代表させる。
    """
    thresholds = thresholds if thresholds is not None else OverlapThresholds.from_config(config)
    meta = session.meta
    source = {
        "cacheFormatVersion": CACHE_FORMAT_VERSION,
        "matchAlgoVersion": MATCH_ALGO_VERSION,
        "meta": {
            "session_id": meta.session_id,
            "format_version": meta.format_version,
            "direction": meta.direction,
            "base_roi": _rect_values(meta.base_roi),
            "planned_dy": meta.scroll.planned_dy,
            "image_format": meta.image_format,
        },
        "frames": [
            {
                "index": frame.index,
                "file": frame.file,
                "byte_size": frame.byte_size,
                "crc32": frame.crc32,
                "crop_rect": _rect_values(frame.crop_rect),
                "missing": frame.index in session.missing_indices,
            }
            for frame in sorted(session.frames, key=lambda frame: frame.index)
        ],
        "matchConfig": {name: getattr(config, name) for name in _MATCH_CONFIG_FIELDS},
        "thresholds": asdict(thresholds),
        "runtime": {"numpy": np.__version__, "pillow": Image.__version__},
    }
    text = json.dumps(
        source, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )
    return hashlib.sha256(text.encode("ascii")).hexdigest()


@dataclass(slots=True)
class MatchCache:
    """fingerprint が同じ条件で得た照合結果の集まり。"""

    fingerprint: str
    entries: dict[MatchKey, TransitionResult] = field(default_factory=dict)
    hits: int = 0
    misses: int = 0
    dirty: bool = False  # 保存し直す必要がある

    def get(
        self, mode: MatchMode, from_index: int, to_index: int, steps: int = 0
    ) -> TransitionResult | None:
        result = self.entries.get((mode, from_index, to_index, steps))
        if result is None:
            self.misses += 1
        else:
            self.hits += 1
        return result

    def put(
        self,
        mode: MatchMode,
        from_index: int,
        to_index: int,
        steps: int,
        result: TransitionResult,
    ) -> None:
        # preview_file は出力先ごとのファイル名なので持ち越さない
        self.entries[(mode, from_index, to_index, steps)] = replace(result, preview_file=None)
        self.dirty = True


def _check_path(path: Path) -> None:
    ensure_not_symlink(path)
    if path.is_dir():
        raise ValidationError(f"照合キャッシュのパスがディレクトリです: {path}")


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"JSON に使えない値です: {value}")


def _non_negative_int(value: Any, name: str) -> int:
    if type(value) is not int or value < 0:  # bool も拒否する
        raise ValueError(f"{name} は 0 以上の整数にしてください")
    return value


def _finite_float(value: Any, name: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{name} は有限の数値にしてください")
    return float(value)


def _parse_candidate(value: Any, *, roi_height: int | None) -> CandidateDy:
    if not isinstance(value, dict) or type(value.get("dy")) is not int:
        raise ValueError("candidates の要素が不正です")
    dy = value["dy"]
    # step モードでも最下部付近の探索で負の候補 dy が入る場合があるため、高さの範囲だけ確かめる
    if roi_height is not None and abs(dy) >= roi_height:
        raise ValueError("candidates.dy が baseRoi の高さを超えています")
    return CandidateDy(dy, _finite_float(value.get("score"), "candidates.score"))


def _valid_utf8_str(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _parse_entry(value: Any, *, roi_height: int | None) -> tuple[MatchKey, TransitionResult]:
    """1 エントリを検証して復元する。不正なら KeyError か ValueError。"""
    if not isinstance(value, dict):
        raise ValueError("エントリがオブジェクトではありません")
    mode = value["mode"]
    if mode not in get_args(MatchMode):
        raise ValueError("mode が不正です")
    from_index = _non_negative_int(value["fromIndex"], "fromIndex")
    to_index = _non_negative_int(value["toIndex"], "toIndex")
    steps = _non_negative_int(value["steps"], "steps")
    if (steps == 0) != (mode == "resume"):
        raise ValueError("steps は resume なら 0、step なら 1 以上にしてください")

    confidence = value["confidence"]
    if confidence not in get_args(Confidence):
        raise ValueError("confidence が不正です")
    dy, score, margin = value["dy"], value["score"], value["margin"]
    if dy is not None and type(dy) is not int:
        raise ValueError("dy は整数か null にしてください")
    if (confidence == "FAILED") != (dy is None):
        raise ValueError("confidence と dy の有無が矛盾しています")
    if dy is not None:
        if mode == "step" and dy < 0:
            raise ValueError("step の dy は 0 以上にしてください")
        if roi_height is not None and abs(dy) >= roi_height:
            raise ValueError("dy が baseRoi の高さを超えています")
    candidates, warnings = value["candidates"], value["warnings"]
    if not isinstance(candidates, list):
        raise ValueError("candidates が配列ではありません")
    if not isinstance(warnings, list) or not all(_valid_utf8_str(item) for item in warnings):
        raise ValueError("warnings は有効な UTF-8 文字列の配列にしてください")

    result = TransitionResult(
        from_index=from_index,
        to_index=to_index,
        dy=dy,
        confidence=confidence,
        score=None if score is None else _finite_float(score, "score"),
        margin=None if margin is None else _finite_float(margin, "margin"),
        candidates=tuple(_parse_candidate(item, roi_height=roi_height) for item in candidates),
        warnings=tuple(warnings),
    )
    return (mode, from_index, to_index, steps), result


def _entries_sha256(entries: list[dict[str, Any]]) -> str:
    canonical = json.dumps(
        entries, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def _parse_cache(
    data: bytes, expected_fingerprint: str, *, roi_height: int | None
) -> dict[MatchKey, TransitionResult]:
    document = json.loads(data.decode("utf-8"), parse_constant=_reject_constant)
    if not isinstance(document, dict):
        raise ValueError("最上位がオブジェクトではありません")
    if (
        document.get("cacheFormatVersion") != CACHE_FORMAT_VERSION
        or document.get("matchAlgoVersion") != MATCH_ALGO_VERSION
    ):
        raise ValueError("形式または照合処理の版が異なります")
    if document.get("fingerprint") != expected_fingerprint:
        raise ValueError("セッションか照合設定が変わっています")
    items = document.get("entries")
    if not isinstance(items, list):
        raise ValueError("entries が配列ではありません")

    entries: dict[MatchKey, TransitionResult] = {}
    for item in items:
        key, result = _parse_entry(item, roi_height=roi_height)
        if key in entries:
            raise ValueError(f"エントリが重複しています: {key}")
        entries[key] = result
    expected_hash = document.get("entriesSha256")
    serialized = [_entry_json(key, entries[key]) for key in sorted(entries)]
    if not isinstance(expected_hash, str) or expected_hash != _entries_sha256(serialized):
        raise ValueError("キャッシュ内容の整合性検証に失敗しました")
    return entries


def load_match_cache(
    path: Path, expected_fingerprint: str, *, roi_height: int | None = None
) -> tuple[MatchCache, str | None]:
    """キャッシュを読み込み、(キャッシュ, 警告) を返す。

    ファイルがなければ空で警告なし。読めない・壊れている・条件が合わない場合は、
    dirty=True の空キャッシュ（次の保存で置き換える）と警告の理由を返す。
    path がシンボリックリンクなら SecurityViolationError、ディレクトリなら ValidationError。
    """
    _check_path(path)
    try:
        entries = _parse_cache(path.read_bytes(), expected_fingerprint, roi_height=roi_height)
    except FileNotFoundError:
        return MatchCache(expected_fingerprint), None
    # ValueError は UTF-8・JSON の復号エラーを含む。
    # OverflowError は巨大な整数、RecursionError は深すぎる入れ子
    except (OSError, ValueError, KeyError, OverflowError, RecursionError) as error:
        reason = f"必須の項目がありません: {error}" if isinstance(error, KeyError) else str(error)
        return (
            MatchCache(expected_fingerprint, dirty=True),
            f"照合キャッシュを使わずに照合し直します（{path.name}）: {reason}",
        )
    return MatchCache(expected_fingerprint, entries=entries), None


def _entry_json(key: MatchKey, result: TransitionResult) -> dict[str, Any]:
    mode, from_index, to_index, steps = key
    return {
        "mode": mode,
        "fromIndex": from_index,
        "toIndex": to_index,
        "steps": steps,
        "dy": result.dy,
        "confidence": result.confidence,
        "score": result.score,
        "margin": result.margin,
        "candidates": [{"dy": c.dy, "score": c.score} for c in result.candidates],
        "warnings": list(result.warnings),
    }


def save_match_cache(cache: MatchCache, path: Path) -> None:
    """キャッシュを UTF-8・CRLF の JSON で書き出す。同じディレクトリの仮ファイルから置き換える。

    path がシンボリックリンクなら SecurityViolationError、ディレクトリなら ValidationError。
    """
    _check_path(path)
    entries = [_entry_json(key, cache.entries[key]) for key in sorted(cache.entries)]
    document = {
        "cacheFormatVersion": CACHE_FORMAT_VERSION,
        "matchAlgoVersion": MATCH_ALGO_VERSION,
        "fingerprint": cache.fingerprint,
        "entriesSha256": _entries_sha256(entries),
        "entries": entries,
    }
    text = json.dumps(document, ensure_ascii=False, allow_nan=False, indent=2) + "\n"

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        # 残っていた仮ファイルやリンクの先へは書かず、作り直す
        temporary.unlink(missing_ok=True)
        with temporary.open("x", encoding="utf-8", newline="\r\n") as f:
            f.write(text)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
