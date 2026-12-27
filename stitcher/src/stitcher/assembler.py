"""baseRoi の統合計算、診断 report.json、継ぎ目比較プレビュー。"""

from __future__ import annotations

import io
import json
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from stitcher.config import StitchConfig
from stitcher.match_cache import MatchCache, compute_match_fingerprint
from stitcher.models import (
    AdjustmentOverride,
    CandidateDy,
    FrameRecord,
    LoadedSession,
    ProgressCallback,
    SessionMeta,
    StitchReport,
    StitchSummary,
    TransitionResult,
    ValidationError,
)
from stitcher.overlap import (
    WARNING_DUPLICATE,
    WARNING_RECOVERED,
    WARNING_RESUME_REWIND,
    WARNING_SKIPPED_PREFIX,
    FrameFeatures,
    OverlapThresholds,
    estimate_features_overlap,
    estimate_resume_overlap,
    extract_features,
)

# TransitionResult.warnings に入れる値
WARNING_MANUAL_OVERRIDE = "manual_override"

_WHITE = (255, 255, 255)
_RED = (220, 0, 0)
_PREVIEW_STRIP_PX = 200
_PREVIEW_LABEL_PX = 16
_PREVIEW_LINE_PX = 4
_PREVIEW_MIN_WIDTH = 260  # ラベルが切れない幅
_CANDIDATE_HEADER_PX = 24
_CANDIDATE_TICK_PX = 16  # 切り替え位置の目盛りの長さ（左右端）


@dataclass(frozen=True, slots=True)
class FramePlacement:
    """1 フレームの baseRoi をセグメントのどこに置くか。"""

    frame_index: int
    y_start: int  # baseRoi の行 0 を置くセグメント内の Y 座標
    crop_top_in_roi: int  # 出力に新しく足す baseRoi 内の先頭行（重なりの中央で切り替える）
    y_bottom: int  # 出力に描く下端（排他）。重なる次フレームがあれば中央の継ぎ目まで縮める


@dataclass(frozen=True, slots=True)
class SegmentPlan:
    """途切れずにつながる 1 区間。"""

    segment_index: int
    width_px: int
    height_px: int
    placements: tuple[FramePlacement, ...]
    preceded_by_failed: TransitionResult | None = None


@dataclass(frozen=True, slots=True)
class AssemblyResult:
    meta: SessionMeta
    segments: tuple[SegmentPlan, ...]
    report: StitchReport  # pages は改ページ前のため空
    has_failed: bool


# --- 画像の取得と描画 ---


def load_base_roi_rgb(session: LoadedSession, index: int) -> np.ndarray:
    """フレーム index の baseRoi 部分を RGB (高さ x 幅 x 3, uint8) で返す。"""
    data = session.read_frame_bytes(index)  # 未記録・欠損はここで ValidationError
    record = session._frames_by_index[index]
    crop, roi = record.crop_rect, session.meta.base_roi
    if not (
        crop.left <= roi.left
        and crop.top <= roi.top
        and roi.right <= crop.right
        and roi.bottom <= crop.bottom
    ):
        raise ValidationError(f"フレーム {index}: cropRect が baseRoi を含んでいません: {crop}")
    try:
        with Image.open(io.BytesIO(data)) as image:
            # 画素を展開する前に大きさを確認する
            if image.size != (crop.width, crop.height):
                raise ValidationError(
                    f"フレーム {index}: 画像の大きさ {image.size} が cropRect と一致しません"
                )
            part = image.convert("RGB").crop(
                (
                    roi.left - crop.left,
                    roi.top - crop.top,
                    roi.right - crop.left,
                    roi.bottom - crop.top,
                )
            )
            return np.array(part, dtype=np.uint8)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValidationError(f"フレーム {index}: 画像を読み込めません: {exc}") from exc


class SegmentRenderer:
    """セグメントの任意の縦範囲を、必要なフレームだけ読んで描画する。"""

    def __init__(self, session: LoadedSession, *, max_cached_frames: int = 2) -> None:
        if max_cached_frames < 1:
            raise ValueError("max_cached_frames は 1 以上にしてください")
        self._session = session
        self._max_cached = max_cached_frames
        self._cache: OrderedDict[int, np.ndarray] = OrderedDict()

    def _load(self, index: int) -> np.ndarray:
        if index in self._cache:
            self._cache.move_to_end(index)
            return self._cache[index]
        while len(self._cache) >= self._max_cached:
            self._cache.popitem(last=False)
        image = self._cache[index] = load_base_roi_rgb(self._session, index)
        return image

    def render_crop(self, segment: SegmentPlan, top_px: int, bottom_px: int) -> Image.Image:
        """[top_px, bottom_px) を RGB 画像で返す。どのフレームもない行は白。"""
        if top_px < 0 or bottom_px > segment.height_px or top_px >= bottom_px:
            raise ValueError(
                f"範囲が不正です: [{top_px}, {bottom_px}) / 高さ {segment.height_px}"
            )
        canvas = np.full((bottom_px - top_px, segment.width_px, 3), 255, dtype=np.uint8)
        for placement in segment.placements:
            first = max(top_px, placement.y_start + placement.crop_top_in_roi)
            last = min(bottom_px, placement.y_bottom)
            if first >= last:
                continue
            image = self._load(placement.frame_index)
            canvas[first - top_px : last - top_px] = image[
                first - placement.y_start : last - placement.y_start
            ]
        return Image.fromarray(canvas)


# --- 統合計算 ---


@dataclass(slots=True)
class _Stitching:
    """統合計算の結果（SegmentPlan にする前の状態）。"""

    # (配置の列, 直前の FAILED の transitions 内の位置)
    segments: list[tuple[list[FramePlacement], int | None]]
    transitions: list[TransitionResult]
    dedup_frames: int = 0
    skipped_frames: int = 0
    manual_overrides: int = 0


def assemble_session(
    session: LoadedSession,
    *,
    config: StitchConfig | None = None,
    thresholds: OverlapThresholds | None = None,
    seam_preview_dir: Path | None = None,
    generated_at: str | None = None,
    progress: ProgressCallback | None = None,
    match_cache: MatchCache | None = None,
) -> AssemblyResult:
    """フレームのつなぎを決め、セグメント構成と診断レポートを返す。

    手動指定は自動推定より優先する。dy == 0 の手動指定は toIndex の行を足さず、
    toIndex（画像が欠損なら元のまま）を次の推定の基準フレーム（anchor）にする。
    自動で重複と判定したフレームは anchor を変えない。どちらも anchor と同じ位置なので、
    その index を fromIndex とする後続の手動指定も適用する。
    適用できない手動指定は ValidationError とする。
    match_cache を渡すと、照合済みのペアは画像を読まずに使い回し、新しい照合結果を追加する。
    """
    config = config if config is not None else StitchConfig()
    if match_cache is not None:
        expected = compute_match_fingerprint(session, config, thresholds)
        if match_cache.fingerprint != expected:
            raise ValidationError("照合キャッシュの条件がセッションまたは設定と一致しません")
    usable = [f for f in session.frames if f.index not in session.missing_indices]
    if not usable:
        raise ValidationError("有効なフレームが 0 枚です")

    state = _stitch(session, usable, config, thresholds, progress, match_cache)
    transitions = tuple(state.transitions)
    if seam_preview_dir is not None:
        transitions = write_seam_previews(session, transitions, seam_preview_dir)

    height = session.meta.base_roi.height
    segments = tuple(
        SegmentPlan(
            segment_index=number,
            width_px=session.meta.base_roi.width,
            height_px=placements[-1].y_start + height,
            placements=tuple(placements),
            preceded_by_failed=None if failed is None else transitions[failed],
        )
        for number, (placements, failed) in enumerate(state.segments)
    )
    failed_count = sum(t.confidence == "FAILED" for t in transitions)
    report = StitchReport(
        format_version=config.format_version,
        session_id=session.meta.session_id,
        generated_at=generated_at
        if generated_at is not None
        else datetime.now(timezone.utc).isoformat(timespec="seconds"),
        adjustments_source=session.adjustments_source,
        exit_code=1 if failed_count else 0,
        summary=StitchSummary(
            total_frames=len(session.frames),
            used_frames=sum(len(s.placements) for s in segments),
            dedup_frames=state.dedup_frames,
            missing_frames=len(session.missing_indices),
            manual_overrides=state.manual_overrides,
            low_confidence_count=sum(t.confidence == "LOW" for t in transitions),
            failed_count=failed_count,
            page_count=0,
            skipped_frames=state.skipped_frames,
        ),
        transitions=transitions,
        pages=(),
    )
    return AssemblyResult(session.meta, segments, report, report.exit_code == 1)


def _stitch(
    session: LoadedSession,
    usable: list[FrameRecord],
    config: StitchConfig,
    thresholds: OverlapThresholds | None,
    progress: ProgressCallback | None = None,
    match_cache: MatchCache | None = None,
) -> _Stitching:
    meta = session.meta
    height = meta.base_roi.height
    indices = [f.index for f in usable]
    positions = {index: position for position, index in enumerate(indices)}
    overrides_by_from = {o.from_index: o for o in session.adjustments}
    # 再開直前の最終フレーム。画像が欠損していても、その前後のペアを再開の境界とみなす
    resumed_after = sorted(
        e.last_frame_index
        for e in session.events
        if e.event == "resume" and e.last_frame_index is not None
    )
    cache: dict[int, FrameFeatures] = {}

    def features(frame: FrameRecord) -> FrameFeatures:
        if frame.index not in cache:
            cache[frame.index] = extract_features(
                load_base_roi_rgb(session, frame.index), meta.base_roi, meta.base_roi, config
            )
        return cache[frame.index]

    # 照合結果が変わる変更をしたら stitcher.match_cache.MATCH_ALGO_VERSION を上げる
    def match(a: FrameRecord, b: FrameRecord, same_screen: int) -> TransitionResult:
        # 欠損・飛ばしたフレームの分は進んでいるが、同じ画面だったフレームまでは進んでいない
        steps = max(1, b.index - same_screen)
        if match_cache is not None:
            cached = match_cache.get("step", a.index, b.index, steps)
            if cached is not None:
                return cached
        result = estimate_features_overlap(
            features(a),
            features(b),
            meta.scroll.planned_dy,
            from_index=a.index,
            to_index=b.index,
            steps=steps,
            config=config,
            thresholds=thresholds,
        )
        if match_cache is not None:
            match_cache.put("step", a.index, b.index, steps, result)
        return result

    def crosses_resume(previous_index: int, index: int) -> bool:
        """previous_index から index までの間に、撮影の再開があるか。"""
        return bisect_left(resumed_after, previous_index) < bisect_left(resumed_after, index)

    def match_resumed(a: FrameRecord, b: FrameRecord) -> TransitionResult:
        if match_cache is not None:
            cached = match_cache.get("resume", a.index, b.index, 0)
            if cached is not None:
                return cached
        result = estimate_resume_overlap(
            features(a),
            features(b),
            from_index=a.index,
            to_index=b.index,
            config=config,
            thresholds=thresholds,
        )
        if match_cache is not None:
            match_cache.put("resume", a.index, b.index, 0, result)
        return result

    def recover_resume(base: FrameRecord, first: int) -> tuple[int, TransitionResult] | None:
        """再開時に画面が base より上へ戻っていた場合に、戻った分を飛ばしてつなぐ。

        base より下へ初めて出たフレームまで位置を追い、そこへ base から直接つなぐ。
        (つないだフレームの位置, 結果) を返す。戻っていないか、確実につながらなければ None。
        途中のフレームは base までに撮影済みの範囲なので出力に使わない。
        """
        tolerance = config.duplicate_dy_tolerance_px
        opening = match_resumed(base, usable[first])
        # 下への大きな移動は、別経路の照合で確かめられず誤結合を防げないため、ここでは採用しない
        if opening.confidence != "HIGH" or opening.dy is None or opening.dy >= 0:
            return None

        offset = opening.dy  # base から見た usable[current] の位置
        current, last_same = first, usable[first].index
        for position in range(first + 1, len(usable)):
            if indices[position - 1] in overrides_by_from:
                return None  # 手動指定の起点になるフレームは飛ばさない
            for index in cache.keys() - {base.index, indices[current], indices[position]}:
                del cache[index]
            frame = usable[position]
            step = match(usable[current], frame, last_same)
            if step.confidence != "HIGH" and crosses_resume(last_same, frame.index):
                step = match_resumed(usable[current], frame)
                if step.confidence != "HIGH":
                    return None
            if step.dy is None:
                return None
            last_same = frame.index
            if WARNING_DUPLICATE in step.warnings:
                continue
            offset += step.dy
            current = position
            if offset <= tolerance:
                continue
            # 途中の推定がどこかで誤っていれば、直接照合した位置と合わなくなる
            direct = match_resumed(base, frame)
            if (
                direct.confidence != "HIGH"
                or direct.dy is None
                or direct.dy <= 0
                or abs(direct.dy - offset) > tolerance
            ):
                return None
            skipped = (f"{WARNING_SKIPPED_PREFIX}{index}" for index in indices[first:position])
            return position, replace(
                direct,
                warnings=(*direct.warnings, WARNING_RECOVERED, WARNING_RESUME_REWIND, *skipped),
            )
        return None  # base より下へ出ないまま終わり、位置を確かめられない

    state = _Stitching(
        segments=[([FramePlacement(indices[0], 0, 0, height)], None)], transitions=[]
    )
    anchor, position = usable[0], 1
    last_same_index = anchor.index  # anchor と同じ画面だった最後のフレーム
    aliases = [anchor.index]  # anchor と同じ位置にあるフレーム

    def place(frame: FrameRecord, dy: int) -> None:
        placements = state.segments[-1][0]
        previous = placements[-1]
        y_start = previous.y_start + dy
        overlap = previous.y_bottom - y_start
        if overlap > 0:
            # baseRoi 上下端の数 px にヘッダや入力欄の境界線が掛かっても途中に焼き込まないよう、
            # 重なり区間の中央で前フレームから次フレームへ切り替える。
            seam = max(previous.y_start + previous.crop_top_in_roi, y_start + overlap // 2)
            placements[-1] = replace(previous, y_bottom=seam)
            crop_top = seam - y_start
        else:
            crop_top = 0
        placements.append(FramePlacement(frame.index, y_start, crop_top, y_start + height))

    while True:
        if progress is not None:
            progress("match", position, len(usable))
        override = None
        for index in aliases:
            if index in overrides_by_from:
                override = overrides_by_from.pop(index)
                break
        if override is not None:
            target = positions.get(override.to_index)
            if target is None and override.dy > 0:
                raise ValidationError(
                    f"{_describe(override)}: toIndex の画像が欠損しているため適用できません"
                )
            state.manual_overrides += 1
            state.transitions.append(
                TransitionResult(
                    override.from_index,
                    override.to_index,
                    override.dy,
                    "HIGH",
                    None,
                    None,
                    warnings=(WARNING_MANUAL_OVERRIDE,),
                )
            )
            # まだ処理していない toIndex より前のフレームは飛ばされる
            state.skipped_frames += max(0, bisect_left(indices, override.to_index) - position)
            position = max(position, bisect_right(indices, override.to_index))
            last_same_index = override.to_index
            if override.dy == 0:
                aliases.append(override.to_index)
                if target is not None:  # 欠損分は missing_frames で数える
                    state.dedup_frames += 1
                    anchor = usable[target]
            else:
                anchor = usable[target]
                aliases = [anchor.index]
                place(anchor, override.dy)
            continue

        if position >= len(usable):
            break
        for index in cache.keys() - {anchor.index, indices[position]}:
            del cache[index]
        target = position
        result = match(anchor, usable[target], last_same_index)
        recovered = None
        if result.confidence != "HIGH" and crosses_resume(last_same_index, indices[position]):
            recovered = recover_resume(anchor, position)
        if recovered is not None:
            target, result = recovered
            state.skipped_frames += target - position
        elif (
            result.confidence != "HIGH"
            and position + 1 < len(usable)
            # 手動指定の起点になるフレームは飛ばさない
            and indices[position] not in overrides_by_from
        ):
            skipping = match(anchor, usable[position + 1], last_same_index)
            # LOW のフレームを飛ばした先が anchor と同じ画面なら、進んだ分が失われるため採用しない
            loses_progress = (
                result.confidence == "LOW" and WARNING_DUPLICATE in skipping.warnings
            )
            if skipping.confidence == "HIGH" and not loses_progress:
                skipped = f"{WARNING_SKIPPED_PREFIX}{indices[position]}"
                target = position + 1
                state.skipped_frames += 1
                result = replace(
                    skipping, warnings=(*skipping.warnings, WARNING_RECOVERED, skipped)
                )
        state.transitions.append(result)
        position = target + 1
        last_same_index = indices[target]
        if WARNING_DUPLICATE in result.warnings:
            state.dedup_frames += 1
            aliases.append(indices[target])
            continue
        anchor = usable[target]
        aliases = [anchor.index]
        if result.confidence == "FAILED" or result.dy is None:
            state.segments.append(
                ([FramePlacement(anchor.index, 0, 0, height)], len(state.transitions) - 1)
            )
        else:
            place(anchor, result.dy)

    if overrides_by_from:
        unused = ", ".join(_describe(o) for o in overrides_by_from.values())
        raise ValidationError(
            f"適用できない手動指定があります（fromIndex が欠損しているか、結合に使われません）: {unused}"
        )
    return state


def _describe(override: AdjustmentOverride) -> str:
    return f"override ({override.from_index}, {override.to_index})"


# --- 継ぎ目プレビュー ---


def candidate_preview_filename(from_index: int, to_index: int, rank: int, dy: int) -> str:
    """候補 dy でつないだ確認用画像のファイル名（rank は画像を作れる候補内の 1 始まり順位）。"""
    return f"seam_{from_index:05d}_{to_index:05d}_cand{rank:02d}_dy{dy}.png"


def expected_preview_filenames(
    transitions: Sequence[TransitionResult],
    roi_height: int,
    *,
    include_candidate_stitched: bool = False,
) -> set[str]:
    """write_seam_previews が同じ指定で書くファイル名の集合。"""
    names = set()
    for transition in transitions:
        if transition.confidence in ("LOW", "FAILED"):
            names.add(_seam_filename(transition))
        if include_candidate_stitched:
            names.update(
                candidate_preview_filename(
                    transition.from_index, transition.to_index, rank, candidate.dy
                )
                for rank, candidate in enumerate(
                    _stitchable_candidates(transition, roi_height), start=1
                )
            )
    return names


def write_seam_previews(
    session: LoadedSession,
    transitions: Sequence[TransitionResult],
    preview_dir: Path,
    *,
    include_candidate_stitched: bool = False,
) -> tuple[TransitionResult, ...]:
    """LOW / FAILED の継ぎ目の比較 PNG を書き、preview_file を設定して返す。

    include_candidate_stitched なら、FAILED の継ぎ目を候補 dy ごとに実際につないだ PNG も書く。
    対象がなければフォルダを作らない。
    """
    updated = []
    for transition in transitions:
        if transition.confidence in ("LOW", "FAILED"):
            name = _seam_filename(transition)
            preview_dir.mkdir(parents=True, exist_ok=True)
            _render_seam(session, transition).save(preview_dir / name, "PNG")
            if include_candidate_stitched:
                _write_candidate_previews(session, transition, preview_dir)
            transition = replace(transition, preview_file=name)
        updated.append(transition)
    return tuple(updated)


def _seam_filename(transition: TransitionResult) -> str:
    return f"seam_{transition.from_index:05d}_{transition.to_index:05d}.png"


def _stitchable_candidates(transition: TransitionResult, roi_height: int) -> list[CandidateDy]:
    """FAILED の継ぎ目で、つないだ画像を作る候補（dy の重複は先のものだけ）。"""
    if transition.confidence != "FAILED":
        return []
    unique: dict[int, CandidateDy] = {}
    for candidate in transition.candidates:
        if 0 <= candidate.dy < roi_height:
            unique.setdefault(candidate.dy, candidate)
    return list(unique.values())


def _write_candidate_previews(
    session: LoadedSession, transition: TransitionResult, preview_dir: Path
) -> None:
    candidates = _stitchable_candidates(transition, session.meta.base_roi.height)
    if not candidates:
        return
    upper = load_base_roi_rgb(session, transition.from_index)
    lower = load_base_roi_rgb(session, transition.to_index)
    for rank, candidate in enumerate(candidates, start=1):
        name = candidate_preview_filename(
            transition.from_index, transition.to_index, rank, candidate.dy
        )
        image = _render_candidate(upper, lower, transition, rank, candidate)
        image.save(preview_dir / name, "PNG")


def _render_candidate(
    upper: np.ndarray,
    lower: np.ndarray,
    transition: TransitionResult,
    rank: int,
    candidate: CandidateDy,
) -> Image.Image:
    """実際の結合と同じく、重なりの中央で切り替えてつないだ画像にする。

    本文は、切り替え位置を示す左右端の目盛りを除いて加工しない。
    """
    height, width = upper.shape[:2]
    dy = candidate.dy
    if dy == 0:
        seam, body, note = None, upper, "duplicate"
    else:
        seam = dy + (height - dy) // 2
        body, note = np.concatenate([upper[:seam], lower[seam - dy :]]), f"seam y={seam}"

    canvas = Image.new("RGB", (width, _CANDIDATE_HEADER_PX + len(body)), _WHITE)
    draw = ImageDraw.Draw(canvas)
    pair = f"from {transition.from_index} -> to {transition.to_index}"
    detail = f"cand #{rank}: dy={dy} score={candidate.score:.2f} | {note}"
    header = f"{pair} | {detail}"
    if draw.textlength(header) <= width - 8:
        draw.text((4, 6), header, fill=_RED)
    else:  # 幅が狭いときは 2 行に分ける
        draw.text((4, 0), pair, fill=_RED)
        draw.text((4, 11), detail, fill=_RED)
    # 本文は後から貼り、ヘッダの文字がはみ出しても残らないようにする
    canvas.paste(Image.fromarray(body), (0, _CANDIDATE_HEADER_PX))
    if seam is not None:
        y = _CANDIDATE_HEADER_PX + seam
        tick = min(_CANDIDATE_TICK_PX, width)
        for left in (0, width - tick):
            draw.rectangle((left, y - 1, left + tick - 1, y), fill=_RED)
    return canvas


def _render_seam(session: LoadedSession, transition: TransitionResult) -> Image.Image:
    """上段に from の下端、下段に to を並べる（`dy` の確認用）。

    候補 dy があれば下段は to の新しく増える行から始めるので、dy が正しければ
    赤線の上下が連続して見える。なければ to の上端を並べる。
    ※ 実際の出力画像での切り替え位置は重なり区間の中央であり、赤線の位置ではない。
    """
    upper = load_base_roi_rgb(session, transition.from_index)
    lower = load_base_roi_rgb(session, transition.to_index)
    height, width = upper.shape[:2]
    dy = transition.dy
    if dy is None and transition.candidates:
        dy = transition.candidates[0].dy
    if dy is not None and 0 < dy < height:
        start, note = height - dy, f"row {height - dy}, candidate dy={dy}"
    else:
        start, note = 0, "top, no candidate dy"
    upper = upper[-_PREVIEW_STRIP_PX:]
    lower = lower[start : start + _PREVIEW_STRIP_PX]

    lower_label = _PREVIEW_LABEL_PX + len(upper) + _PREVIEW_LINE_PX
    lower_top = lower_label + _PREVIEW_LABEL_PX
    canvas = Image.new("RGB", (max(width, _PREVIEW_MIN_WIDTH), lower_top + len(lower)), _WHITE)
    canvas.paste(Image.fromarray(upper), (0, _PREVIEW_LABEL_PX))
    canvas.paste(Image.fromarray(lower), (0, lower_top))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        (0, lower_label - _PREVIEW_LINE_PX, canvas.width - 1, lower_label - 1), fill=_RED
    )
    draw.text(
        (4, 2),
        f"from {transition.from_index} (bottom) {transition.confidence}",
        fill=_RED,
    )
    draw.text((4, lower_label + 2), f"to {transition.to_index} ({note})", fill=_RED)
    return canvas


# --- report.json ---


def serialize_report(report: StitchReport) -> dict[str, Any]:
    """report.json の形（camelCase）の辞書にする。"""
    summary = report.summary
    return {
        "formatVersion": report.format_version,
        "sessionId": report.session_id,
        "generatedAt": report.generated_at,
        "adjustmentsSource": report.adjustments_source,
        "exitCode": report.exit_code,
        "summary": {
            "totalFrames": summary.total_frames,
            "usedFrames": summary.used_frames,
            "dedupFrames": summary.dedup_frames,
            "missingFrames": summary.missing_frames,
            "manualOverrides": summary.manual_overrides,
            "lowConfidenceCount": summary.low_confidence_count,
            "failedCount": summary.failed_count,
            "pageCount": summary.page_count,
            "skippedFrames": summary.skipped_frames,
        },
        "transitions": [
            {
                "fromIndex": t.from_index,
                "toIndex": t.to_index,
                "dy": t.dy,
                "confidence": t.confidence,
                "score": t.score,
                "margin": t.margin,
                "candidates": [{"dy": c.dy, "score": c.score} for c in t.candidates],
                "previewFile": t.preview_file,
                "warnings": list(t.warnings),
            }
            for t in report.transitions
        ],
        "pages": [
            {
                "pageNumber": p.page_number,
                "topPx": p.top_px,
                "bottomPx": p.bottom_px,
                "heightPx": p.height_px,
                "forcedBreak": p.forced_break,
            }
            for p in report.pages
        ],
    }


def write_report_json(report: StitchReport, path: Path) -> None:
    """report.json を UTF-8 / CRLF で書く。"""
    text = json.dumps(serialize_report(report), ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\r\n")
