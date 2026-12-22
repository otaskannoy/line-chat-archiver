"""フレーム間の重なり推定（docs/architecture.md「PC側 重なり推定」）。

dy は「フレーム b の y 行目 = フレーム a の y + dy 行目」で定義する（下向きが正）。
比較には元画面座標の baseRoi 範囲だけを使い、full / captureRoi の余白は使わない。
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace

import numpy as np

from stitcher.config import StitchConfig
from stitcher.models import (
    CandidateDy,
    Confidence,
    FrameRecord,
    Rect,
    SessionMeta,
    TransitionResult,
    ValidationError,
)

# TransitionResult.warnings に入れる値
WARNING_DUPLICATE = "duplicate_frame"  # to_index は from_index と同じ画面なので破棄する
WARNING_RECOVERED = "recovered_by_skip"  # 途中のフレームを飛ばして直接つないだ
WARNING_SKIPPED_PREFIX = "skipped_frame:"  # 飛ばしたフレームの index が続く
WARNING_LOW_MARGIN = "low_margin"
WARNING_HIGH_SCORE = "high_score"
WARNING_FEW_PATCHES = "few_patches"
WARNING_NO_TEXTURE = "no_texture"
WARNING_NO_MATCH = "no_match"
WARNING_OUT_OF_RANGE = "out_of_range"  # 探索範囲のすぐ外のほうがよく一致した


@dataclass(frozen=True, slots=True)
class OverlapThresholds:
    """正本に数値がない閾値。輝度は 0〜255、スコアは同じ尺度の平均絶対差。"""

    min_patch_variance: float = 4.0  # 輝度分散がこの値未満のパッチを単色とみなす
    high_max_score: float = 5.0  # HIGH と重複判定（高一致）に許すスコアの上限
    failed_min_score: float = 7.0  # スコアがこの値を超えたら FAILED
    high_min_margin: float = 0.7  # HIGH に必要な相対マージン (2 位 - 1 位) / 2 位
    high_min_gap: float = 2.0  # HIGH に必要な絶対マージン 2 位 - 1 位
    high_min_patches: int = 3  # HIGH に必要な、比較に使えたパッチ数


@dataclass(frozen=True, slots=True)
class _Level:
    """ある縮小率での特徴量。

    features は重み付きの輝度と縦エッジを、パッチ列ごとに隣り合わせて並べた配列。
    """

    features: np.ndarray
    column_starts: np.ndarray  # features 上での各パッチ列の開始位置
    column_widths: np.ndarray  # 各パッチ列の画像上の幅
    luma_sums: np.ndarray  # パッチ列ごとの輝度の縦方向累積和（先頭に 0 の行）
    square_sums: np.ndarray
    patch_height: int

    @property
    def height(self) -> int:
        return self.features.shape[0]


@dataclass(frozen=True, slots=True)
class FrameFeatures:
    """1 フレームの baseRoi から作った特徴量。複数の照合で使い回せる。"""

    fine: _Level
    # 縮小を始める行を 0, 1, ... px ずらした組。縮小率の倍数でない dy も画素をそろえて比較できる
    coarse: tuple[_Level, ...]


@dataclass(frozen=True, slots=True)
class _Score:
    value: float  # 比較できるパッチがなければ inf
    patches: int


def extract_features(
    image: np.ndarray, crop_rect: Rect, base_roi: Rect, config: StitchConfig | None = None
) -> FrameFeatures:
    """RGB 画像（高さ x 幅 x 3）から baseRoi 部分の特徴量を作る。"""
    config = config if config is not None else StitchConfig()
    if image.ndim != 3 or image.shape != (crop_rect.height, crop_rect.width, 3):
        raise ValidationError(f"画像の形 {image.shape} が cropRect と一致しません: {crop_rect}")
    if not (
        crop_rect.left <= base_roi.left
        and crop_rect.top <= base_roi.top
        and base_roi.right <= crop_rect.right
        and base_roi.bottom <= crop_rect.bottom
    ):
        raise ValidationError(f"cropRect が baseRoi を含んでいません: {crop_rect}")
    roi = image[
        base_roi.top - crop_rect.top : base_roi.bottom - crop_rect.top,
        base_roi.left - crop_rect.left : base_roi.right - crop_rect.left,
    ]
    luma = roi.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    scale = config.coarse_downscale
    if min(luma.shape) < scale * max(2, config.patch_columns):
        raise ValidationError(f"baseRoi が小さすぎます: {base_roi}")

    def shrink(phase: int) -> np.ndarray:
        height, width = (luma.shape[0] - phase) // scale, luma.shape[1] // scale
        source = luma[phase : phase + height * scale, : width * scale]
        return source.reshape(height, scale, width, scale).mean(axis=(1, 3))

    return FrameFeatures(
        fine=_build_level(luma, config.patch_height_px, config),
        coarse=tuple(
            _build_level(shrink(phase), config.coarse_patch_height_px, config)
            for phase in range(scale)
        ),
    )


def _build_level(luma: np.ndarray, patch_height: int, config: StitchConfig) -> _Level:
    height, width = luma.shape
    edge = np.zeros_like(luma)
    np.abs(np.diff(luma, axis=0), out=edge[1:])
    bounds = np.linspace(0, width, config.patch_columns + 1).astype(int)
    columns = list(zip(bounds[:-1], bounds[1:], strict=True))
    weighted = [
        part
        for left, right in columns
        for part in (
            luma[:, left:right] * config.luma_weight,
            edge[:, left:right] * config.vertical_edge_weight,
        )
    ]

    def cumulative(values: np.ndarray) -> np.ndarray:
        sums = np.add.reduceat(values, bounds[:-1], axis=1)
        return np.vstack([np.zeros((1, len(columns))), np.cumsum(sums, axis=0)])

    luma64 = luma.astype(np.float64)
    return _Level(
        features=np.ascontiguousarray(np.hstack(weighted), dtype=np.float32),
        column_starts=bounds[:-1] * 2,
        column_widths=np.diff(bounds),
        luma_sums=cumulative(luma64),
        square_sums=cumulative(luma64**2),
        patch_height=patch_height,
    )


def _variances(level: _Level, tops: np.ndarray, bottoms: np.ndarray) -> np.ndarray:
    areas = (bottoms - tops)[:, None] * level.column_widths
    means = (level.luma_sums[bottoms] - level.luma_sums[tops]) / areas
    return (level.square_sums[bottoms] - level.square_sums[tops]) / areas - means**2


def _informative(var_a: np.ndarray, var_b: np.ndarray, minimum: float) -> np.ndarray:
    """比較に使うパッチを選ぶ。両側とも単色のパッチだけを除外する。

    片側だけが単色のパッチは「一致していない」証拠なので残す。これも除外すると、
    吹き出しがまばらな画面で、ずれた dy のスコアが不当に低くなる。
    """
    return (var_a >= minimum) | (var_b >= minimum)


def _score(
    a: _Level, b: _Level, dy: int, config: StitchConfig, thresholds: OverlapThresholds
) -> _Score:
    """a の [dy, H) と b の [0, H - dy) を比べた Trimmed Mean SAD。"""
    # b の先頭行は上隣の行がなく縦エッジを計算できないため、重なりの 1 行目は使わない
    overlap = min(a.height - dy, b.height)
    tops = np.arange(1, overlap, a.patch_height)
    if len(tops) > 1 and overlap - tops[-1] < a.patch_height / 2:
        tops = tops[:-1]  # 端数の短い段は直前の段にまとめる
    if len(tops) == 0:
        return _Score(math.inf, 0)
    bottoms = np.append(tops[1:], overlap)

    usable = _informative(
        _variances(a, tops + dy, bottoms + dy),
        _variances(b, tops, bottoms),
        thresholds.min_patch_variance,
    )
    count = int(usable.sum())
    if count == 0:
        return _Score(math.inf, 0)
    difference = a.features[dy + 1 : dy + overlap] - b.features[1:overlap]
    np.abs(difference, out=difference)
    sums = np.add.reduceat(difference, a.column_starts, axis=1)
    sums = np.add.reduceat(sums, tops - 1, axis=0, dtype=np.float64)
    errors = np.sort((sums / ((bottoms - tops)[:, None] * a.column_widths))[usable])
    return _Score(float(errors[: count - int(count * config.trim_ratio)].mean()), count)


class _PairSearch:
    """1 ペアの探索。1 次窓と 2 次窓で同じ dy を二度計算しないよう結果を保持する。"""

    def __init__(
        self,
        a: FrameFeatures,
        b: FrameFeatures,
        config: StitchConfig,
        thresholds: OverlapThresholds,
    ) -> None:
        self._a, self._b = a, b
        self._config, self._thresholds = config, thresholds
        self._fine: dict[int, _Score] = {}
        self._coarse: dict[int, _Score] = {}

    def _ordered(self, dy: int) -> tuple[FrameFeatures, FrameFeatures, int]:
        """負の dy（上方向への戻り）は、a と b を入れ替えた正の dy として扱う。"""
        return (self._a, self._b, dy) if dy >= 0 else (self._b, self._a, -dy)

    def _fine_score(self, dy: int) -> _Score:
        if dy not in self._fine:
            a, b, shift = self._ordered(dy)
            self._fine[dy] = _score(a.fine, b.fine, shift, self._config, self._thresholds)
        return self._fine[dy]

    def _coarse_score(self, dy: int) -> float:
        """縮小画像でのスコア。dy は等倍の px で指定する。"""
        if dy not in self._coarse:
            a, b, shift = self._ordered(dy)
            shift, phase = divmod(shift, self._config.coarse_downscale)
            self._coarse[dy] = _score(
                a.coarse[phase], b.coarse[0], shift, self._config, self._thresholds
            )
        return self._coarse[dy].value

    def _refine(self, center: int, allowed: frozenset[int]) -> int | None:
        """center の周辺を等倍で評価し、最良の dy を返す。"""
        radius = self._config.refine_radius_px
        nearby = [dy for dy in range(center - radius, center + radius + 1) if dy in allowed]
        best = min(nearby, key=lambda dy: self._fine_score(dy).value, default=None)
        return best if best is not None and math.isfinite(self._fine[best].value) else None

    def run(self, allowed: frozenset[int]) -> tuple[list[int], float | None]:
        """(スコア順の候補 dy, 1 位から離れた候補の最良スコア) を返す。"""
        exclusion = self._config.second_best_exclusion_px
        coarse = {
            dy: score
            for dy in sorted(allowed)
            if math.isfinite(score := self._coarse_score(dy))
        }
        minima = sorted(
            (
                dy
                for dy, score in coarse.items()
                if score <= coarse.get(dy - 1, math.inf) and score <= coarse.get(dy + 1, math.inf)
            ),
            key=coarse.__getitem__,
        )
        refined = {
            dy
            for center in minima[: self._config.coarse_top_candidates]
            if (dy := self._refine(center, allowed)) is not None
        }
        if not refined:
            return [], None
        best = min(refined, key=self._rank)
        if all(abs(dy - best) <= exclusion for dy in refined):
            # 上位候補が 1 位の近傍に固まった場合も、離れた位置の 2 位を必ず評価する
            distant = [dy for dy in coarse if abs(dy - best) > exclusion]
            if distant:
                center = min(distant, key=coarse.__getitem__)
                far = frozenset(dy for dy in allowed if abs(dy - best) > exclusion)
                if (second := self._refine(center, far)) is not None:
                    refined.add(second)
                    best = min(refined, key=self._rank)
        others = [self._fine[dy].value for dy in refined if abs(dy - best) > exclusion]
        return sorted(refined, key=self._rank), min(others, default=None)

    def _is_clamped(self, best: int, allowed: frozenset[int]) -> bool:
        """best の周辺で、探索範囲の外（負値を含む）に best より一致する dy があるか。"""
        radius = self._config.refine_radius_px
        return any(
            self._fine_score(dy).value < self._fine[best].value
            for dy in range(best - radius, best + radius + 1)
            if dy not in allowed and abs(dy) < self._a.fine.height
        )

    def _rank(self, dy: int) -> tuple[float, int]:
        return self._fine[dy].value, dy

    def evaluate(
        self, from_index: int, to_index: int, allowed: frozenset[int]
    ) -> TransitionResult:
        ranked, second = self.run(allowed)
        limits = self._thresholds
        if not ranked:
            return TransitionResult(
                from_index, to_index, None, "FAILED", None, None, warnings=(WARNING_NO_TEXTURE,)
            )
        best = ranked[0]
        score = self._fine[best]
        candidates = tuple(CandidateDy(dy, self._fine[dy].value) for dy in ranked)
        gap = None if second is None else second - score.value
        margin = None if gap is None else (gap / second if second > 0 else 0.0)

        warnings = []
        if score.value > limits.high_max_score:
            warnings.append(WARNING_HIGH_SCORE)
        if (
            gap is None
            or margin is None
            or margin < limits.high_min_margin
            or gap < limits.high_min_gap
        ):
            warnings.append(WARNING_LOW_MARGIN)
        if score.patches < limits.high_min_patches:
            warnings.append(WARNING_FEW_PATCHES)

        confidence: Confidence = "LOW" if warnings else "HIGH"
        dy: int | None = best
        if score.value > limits.failed_min_score:
            confidence, dy, warnings = "FAILED", None, [WARNING_NO_MATCH]
        elif self._is_clamped(best, allowed):
            confidence, dy, warnings = "FAILED", None, [WARNING_OUT_OF_RANGE]
        elif confidence == "HIGH" and best <= self._config.duplicate_dy_tolerance_px:
            dy, warnings = 0, [WARNING_DUPLICATE]
        elif best < 0:
            confidence, dy, warnings = "FAILED", None, [WARNING_OUT_OF_RANGE]
        return TransitionResult(
            from_index, to_index, dy, confidence, score.value, margin, candidates,
            warnings=tuple(warnings),
        )  # fmt: skip


def _allowed_dys(
    ranges: Iterable[tuple[int, int]], height: int, config: StitchConfig
) -> frozenset[int]:
    limit = min(height - 1, math.floor(height * config.max_dy_roi_ratio))
    # 重複とみなす範囲は 0 の両側なので、許容値の分だけ負の dy も調べる
    lowest = -config.duplicate_dy_tolerance_px
    return frozenset(
        dy for low, high in ranges for dy in range(max(lowest, low), min(high, limit) + 1)
    )


def estimate_features_overlap(
    a: FrameFeatures,
    b: FrameFeatures,
    planned_dy: int,
    *,
    from_index: int = 0,
    to_index: int = 1,
    steps: int = 1,
    config: StitchConfig | None = None,
    thresholds: OverlapThresholds | None = None,
) -> TransitionResult:
    """抽出済みの特徴量どうしの dy を推定する。引数の意味は estimate_pair_overlap と同じ。"""
    config = config if config is not None else StitchConfig()
    thresholds = thresholds if thresholds is not None else OverlapThresholds()
    if planned_dy <= 0 or steps < 1:
        raise ValueError("planned_dy と steps は 1 以上にしてください")
    expected, height = planned_dy * steps, a.fine.height
    primary = _allowed_dys(
        [
            (
                math.floor(expected * config.primary_min_ratio),
                math.ceil(expected * config.primary_max_ratio),
            ),
            (-config.duplicate_dy_tolerance_px, config.bottom_check_max_dy_px),
        ],
        height,
        config,
    )
    search = _PairSearch(a, b, config, thresholds)
    result = search.evaluate(from_index, to_index, primary)
    if result.confidence == "HIGH":
        return result
    fallback = _allowed_dys(
        [(-config.duplicate_dy_tolerance_px, math.floor(expected * config.fallback_max_ratio))],
        height,
        config,
    )
    return search.evaluate(from_index, to_index, fallback)


def estimate_pair_overlap(
    img_a: np.ndarray,
    rect_a: Rect,
    img_b: np.ndarray,
    rect_b: Rect,
    base_roi: Rect,
    planned_dy: int,
    *,
    from_index: int = 0,
    to_index: int = 1,
    steps: int = 1,
    config: StitchConfig | None = None,
    thresholds: OverlapThresholds | None = None,
) -> TransitionResult:
    """RGB 画像 2 枚の dy を推定する。

    steps は a から b までのスクロール回数で、探索窓を planned_dy * steps に合わせる。
    FAILED のとき dy は None（候補は candidates に残り、-2〜-1 を含むことがある）。重複フレームは dy=0、HIGH、
    warnings=(WARNING_DUPLICATE,) で返す。
    """
    return estimate_features_overlap(
        extract_features(img_a, rect_a, base_roi, config),
        extract_features(img_b, rect_b, base_roi, config),
        planned_dy,
        from_index=from_index,
        to_index=to_index,
        steps=steps,
        config=config,
        thresholds=thresholds,
    )


def estimate_session_transitions(
    meta: SessionMeta,
    frames: Sequence[FrameRecord],
    load_rgb: Callable[[int], np.ndarray],
    *,
    config: StitchConfig | None = None,
    thresholds: OverlapThresholds | None = None,
) -> list[TransitionResult]:
    """全フレームのつなぎを古い順に推定する。

    frames には画像が使えるフレームだけを index 昇順で渡す（欠損フレームは除く）。
    load_rgb は index を受け取り、cropRect と同じ大きさの RGB 画像を返す。

    - 重複フレーム: anchor -> 重複 の結果を残し、次は同じ anchor から照合する。
    - LOW / FAILED: 1 つ飛ばした照合が HIGH なら、その結果だけを残す。
      飛ばした index は warnings に WARNING_SKIPPED_PREFIX 付きで記録する。
    - 復旧できない FAILED: 結果を残し、次のフレームを新しい anchor にする。
    """
    config = config if config is not None else StitchConfig()
    cache: dict[int, FrameFeatures] = {}

    def features(frame: FrameRecord) -> FrameFeatures:
        if frame.index not in cache:
            cache[frame.index] = extract_features(
                load_rgb(frame.index), frame.crop_rect, meta.base_roi, config
            )
        return cache[frame.index]

    def match(a: FrameRecord, b: FrameRecord, duplicates: int) -> TransitionResult:
        return estimate_features_overlap(
            features(a),
            features(b),
            meta.scroll.planned_dy,
            from_index=a.index,
            to_index=b.index,
            # 欠損フレームの分は進んでいるが、重複フレームの分は進んでいない
            steps=max(1, b.index - a.index - duplicates),
            config=config,
            thresholds=thresholds,
        )

    results: list[TransitionResult] = []
    anchor, position, duplicates = 0, 1, 0  # duplicates は anchor 以降に破棄した重複の数
    while position < len(frames):
        for index in cache.keys() - {frames[anchor].index, frames[position].index}:
            del cache[index]
        target = position
        result = match(frames[anchor], frames[target], duplicates)
        if result.confidence != "HIGH" and position + 1 < len(frames):
            skipping = match(frames[anchor], frames[position + 1], duplicates)
            # LOW のフレームを飛ばした先が anchor と同じ画面なら、進んだ分が失われるため採用しない
            loses_progress = (
                result.confidence == "LOW" and WARNING_DUPLICATE in skipping.warnings
            )
            if skipping.confidence == "HIGH" and not loses_progress:
                skipped = f"{WARNING_SKIPPED_PREFIX}{frames[position].index}"
                target = position + 1
                result = replace(
                    skipping, warnings=(*skipping.warnings, WARNING_RECOVERED, skipped)
                )
        results.append(result)
        if WARNING_DUPLICATE in result.warnings:
            duplicates += 1
        else:
            anchor, duplicates = target, 0
        position = target + 1
    return results
