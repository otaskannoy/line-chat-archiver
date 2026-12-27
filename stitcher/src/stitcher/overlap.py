"""フレーム間の重なり推定（docs/architecture.md「PC側 重なり推定」）。

dy は「フレーム b の y 行目 = フレーム a の y + dy 行目」で定義する（下向きが正）。
比較には元画面座標の baseRoi 範囲だけを使い、full / captureRoi の余白は使わない。
照合結果が変わる変更をしたら stitcher.match_cache.MATCH_ALGO_VERSION を上げる。
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, fields, replace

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
WARNING_RESUME_REWIND = "resume_rewind"  # 再開時に上へ戻った分のフレームを飛ばしてつないだ
WARNING_SKIPPED_PREFIX = "skipped_frame:"  # 飛ばしたフレームの index が続く
WARNING_LOW_MARGIN = "low_margin"
WARNING_HIGH_SCORE = "high_score"
WARNING_FEW_PATCHES = "few_patches"
WARNING_NO_TEXTURE = "no_texture"
WARNING_NO_MATCH = "no_match"
WARNING_OUT_OF_RANGE = "out_of_range"  # 探索範囲のすぐ外のほうがよく一致した


_DEFAULTS = StitchConfig()


@dataclass(frozen=True, slots=True)
class OverlapThresholds:
    """信頼度の閾値。既定値と各値の意味は StitchConfig を参照。"""

    min_patch_variance: float = _DEFAULTS.min_patch_variance
    coarse_min_patch_variance: float = _DEFAULTS.coarse_min_patch_variance
    high_max_score: float = _DEFAULTS.high_max_score
    high_min_margin: float = _DEFAULTS.high_min_margin
    high_min_gap: float = _DEFAULTS.high_min_gap
    high_min_patches: int = _DEFAULTS.high_min_patches
    clear_max_score: float = _DEFAULTS.clear_max_score
    failed_min_margin: float = _DEFAULTS.failed_min_margin
    failed_min_gap: float = _DEFAULTS.failed_min_gap
    failed_min_score: float = _DEFAULTS.failed_min_score
    rescue_max_score: float = _DEFAULTS.rescue_max_score
    rescue_min_margin: float = _DEFAULTS.rescue_min_margin
    rescue_min_gap: float = _DEFAULTS.rescue_min_gap

    @classmethod
    def from_config(cls, config: StitchConfig) -> OverlapThresholds:
        return cls(**{field.name: getattr(config, field.name) for field in fields(cls)})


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
    a: _Level, b: _Level, dy: int, config: StitchConfig, min_patch_variance: float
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
        min_patch_variance,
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
            self._fine[dy] = _score(
                a.fine, b.fine, shift, self._config, self._thresholds.min_patch_variance
            )
        return self._fine[dy]

    def _coarse_score(self, dy: int) -> float:
        """縮小画像でのスコア。dy は等倍の px で指定する。"""
        if dy not in self._coarse:
            a, b, shift = self._ordered(dy)
            shift, phase = divmod(shift, self._config.coarse_downscale)
            self._coarse[dy] = _score(
                a.coarse[phase],
                b.coarse[0],
                shift,
                self._config,
                self._thresholds.coarse_min_patch_variance,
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
        limit = self._config.coarse_top_candidates
        rough = {dy: self._coarse_score(dy) for dy in sorted(allowed)}
        if not any(map(math.isfinite, rough.values())):
            # 細かい模様は縮小すると消えることがあるため、等倍で全候補を調べる
            rough = {dy: self._fine_score(dy).value for dy in rough}
        rough = {dy: score for dy, score in rough.items() if math.isfinite(score)}
        minima = sorted(
            (
                dy
                for dy, score in rough.items()
                if score <= rough.get(dy - 1, math.inf) and score <= rough.get(dy + 1, math.inf)
            ),
            key=rough.__getitem__,
        )
        refined = {
            dy
            for center in minima[:limit]
            if (dy := self._refine(center, allowed)) is not None
        }
        if not refined:
            return [], None

        # 2 位を過小に見積もらないよう、1 位から離れた候補も limit 個まで等倍で評価する。
        # その中に 1 位より良いものがあれば、それを 1 位としてやり直す
        while True:
            best = min(refined, key=self._rank)
            far = frozenset(dy for dy in allowed if abs(dy - best) > exclusion)
            centers = [dy for dy in minima if dy in far][:limit]
            if not centers and (distant := far & rough.keys()):
                centers = [min(distant, key=rough.__getitem__)]
            refined |= {dy for c in centers if (dy := self._refine(c, far)) is not None}
            if min(refined, key=self._rank) == best:
                break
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
        self,
        from_index: int,
        to_index: int,
        allowed: frozenset[int],
        *,
        allow_rewind: bool = False,
    ) -> TransitionResult:
        """allowed の範囲で最良の dy を判定する。負の dy は allow_rewind のときだけ結果にする。"""
        ranked, second = self.run(allowed)
        if not ranked:
            return TransitionResult(
                from_index, to_index, None, "FAILED", None, None, warnings=(WARNING_NO_TEXTURE,)
            )
        best = ranked[0]
        score = self._fine[best]
        candidates = tuple(CandidateDy(dy, self._fine[dy].value) for dy in ranked)
        gap = 0.0 if second is None else second - score.value
        margin = gap / second if second else 0.0

        confidence, warnings = _classify(score, margin, gap, self._thresholds)
        dy: int | None = best
        if confidence == "FAILED":
            dy = None
        elif self._is_clamped(best, allowed):
            confidence, dy, warnings = "FAILED", None, (WARNING_OUT_OF_RANGE,)
        elif confidence == "HIGH" and abs(best) <= self._config.duplicate_dy_tolerance_px:
            dy, warnings = 0, (WARNING_DUPLICATE,)
        elif best < 0 and not allow_rewind:
            confidence, dy, warnings = "FAILED", None, (WARNING_OUT_OF_RANGE,)
        return TransitionResult(
            from_index, to_index, dy, confidence, score.value,
            None if second is None else margin, candidates, warnings=warnings,
        )  # fmt: skip


def _classify(
    score: _Score, margin: float, gap: float, limits: OverlapThresholds
) -> tuple[Confidence, tuple[str, ...]]:
    """スコアとマージンから、信頼度と警告を決める（dy の範囲は考慮しない）。"""
    enough_patches = score.patches >= limits.high_min_patches
    if score.value > limits.failed_min_score:
        # 大きな動くスタンプ等で棄却しきれない差が残っても、位置がはっきり決まるなら LOW で救済する
        rescued = (
            score.value <= limits.rescue_max_score
            and margin >= limits.rescue_min_margin
            and gap >= limits.rescue_min_gap
            and enough_patches
        )
        return ("LOW", (WARNING_HIGH_SCORE,)) if rescued else ("FAILED", (WARNING_NO_MATCH,))
    if score.value > limits.clear_max_score and (
        margin < limits.failed_min_margin or gap < limits.failed_min_gap or not enough_patches
    ):
        # 一致が不完全なうえ、他の位置と差がないか根拠のパッチが少ない場合、
        # 真の dy は探索範囲の外か、模様のない重なりにある可能性が高い
        return "FAILED", (WARNING_NO_MATCH, WARNING_LOW_MARGIN)

    warnings = []
    if score.value > limits.high_max_score:
        warnings.append(WARNING_HIGH_SCORE)
    if margin < limits.high_min_margin or gap < limits.high_min_gap:
        warnings.append(WARNING_LOW_MARGIN)
    if not enough_patches:
        warnings.append(WARNING_FEW_PATCHES)
    return ("LOW" if warnings else "HIGH"), tuple(warnings)


def _allowed_dys(
    ranges: Iterable[tuple[int, int]], height: int, steps: int, config: StitchConfig
) -> frozenset[int]:
    limit = min(height - 1, math.floor(height * config.max_dy_roi_ratio))
    if steps >= 2:
        # 欠損や飛ばしをまたぐ移動は正常でも大きいため、最小の重なりが残る範囲まで広げる
        limit = max(limit, height - config.min_skip_overlap_px)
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
    thresholds = thresholds if thresholds is not None else OverlapThresholds.from_config(config)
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
        steps,
        config,
    )
    search = _PairSearch(a, b, config, thresholds)
    result = search.evaluate(from_index, to_index, primary)
    if result.confidence == "HIGH":
        return result
    fallback = _allowed_dys(
        [(-config.duplicate_dy_tolerance_px, math.floor(expected * config.fallback_max_ratio))],
        height,
        steps,
        config,
    )
    return search.evaluate(from_index, to_index, fallback)


def estimate_resume_overlap(
    a: FrameFeatures,
    b: FrameFeatures,
    *,
    from_index: int = 0,
    to_index: int = 1,
    config: StitchConfig | None = None,
    thresholds: OverlapThresholds | None = None,
) -> TransitionResult:
    """撮影の再開をまたぐ 2 フレームの dy を、上方向への戻り（負の dy）も含めて推定する。

    一時停止中に画面が動くと移動量を予測できないため、最小の重なり（min_skip_overlap_px）が
    残る範囲をすべて調べる。範囲が広く誤一致しやすいので、呼び出し側は HIGH だけを採用すること。
    """
    config = config if config is not None else StitchConfig()
    thresholds = thresholds if thresholds is not None else OverlapThresholds.from_config(config)
    limit = max(config.duplicate_dy_tolerance_px, a.fine.height - config.min_skip_overlap_px)
    return _PairSearch(a, b, config, thresholds).evaluate(
        from_index, to_index, frozenset(range(-limit, limit + 1)), allow_rewind=True
    )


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
    2 以上なら、dy の上限も最小の重なり（min_skip_overlap_px）が残る範囲まで広げる。
    FAILED のとき dy は None（候補は candidates に残り、-2〜-1 を含むことがある）。
    重複フレームは dy=0、HIGH、warnings=(WARNING_DUPLICATE,) で返す。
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

    撮影の再開（resume イベント）と手動指定は扱わない。それらを含む統合は assembler が行う。
    """
    config = config if config is not None else StitchConfig()
    cache: dict[int, FrameFeatures] = {}

    def features(frame: FrameRecord) -> FrameFeatures:
        if frame.index not in cache:
            cache[frame.index] = extract_features(
                load_rgb(frame.index), frame.crop_rect, meta.base_roi, config
            )
        return cache[frame.index]

    def match(a: FrameRecord, b: FrameRecord, same_screen: int) -> TransitionResult:
        return estimate_features_overlap(
            features(a),
            features(b),
            meta.scroll.planned_dy,
            from_index=a.index,
            to_index=b.index,
            steps=b.index - same_screen,
            config=config,
            thresholds=thresholds,
        )

    results: list[TransitionResult] = []
    anchor, position = 0, 1
    # anchor と同じ画面だった最後のフレームの index。スクロール回数はここから数える。
    # 途中の欠損・飛ばしたフレームの分は進んでいるが、重複までの分は進んでいないため
    same_screen = frames[0].index if frames else 0
    while position < len(frames):
        for index in cache.keys() - {frames[anchor].index, frames[position].index}:
            del cache[index]
        target = position
        result = match(frames[anchor], frames[target], same_screen)
        if result.confidence != "HIGH" and position + 1 < len(frames):
            skipping = match(frames[anchor], frames[position + 1], same_screen)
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
        if WARNING_DUPLICATE not in result.warnings:
            anchor = target
        same_screen = frames[target].index
        position = target + 1
    return results
