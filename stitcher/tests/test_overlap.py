from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from stitcher import overlap
from stitcher.models import (
    DeviceInfo,
    FrameRecord,
    Rect,
    ScrollConfig,
    SessionMeta,
    TransitionResult,
    ValidationError,
)
from stitcher.overlap import (
    WARNING_DUPLICATE,
    WARNING_NO_TEXTURE,
    WARNING_RECOVERED,
    estimate_pair_overlap,
    estimate_session_transitions,
)
from stitcher.synthetic import SyntheticSpec, generate_synthetic_session

SPEC = SyntheticSpec()


class _Session:
    """generate_synthetic_session の出力を直接読む（session_loader には依存しない）。"""

    def __init__(self, root: Path, spec: SyntheticSpec) -> None:
        self.directory = generate_synthetic_session(root, spec)
        self.meta = SessionMeta(
            format_version="0.2",
            session_id=spec.session_id,
            created_at="2026-12-21T20:30:00+09:00",
            direction="down",
            device=DeviceInfo(spec.width_px, spec.height_px, spec.density_dpi),
            base_roi=spec.base_roi,
            capture_roi=spec.capture_roi,
            scroll=ScrollConfig(0, 0, 0, 0, 400, 120, 900, spec.planned_dy),
            image_format=spec.image_format,
        )
        self.frames = []
        for line in (self.directory / "capture.jsonl").read_text("utf-8").splitlines():
            row = json.loads(line)
            if row["type"] == "frame" and (self.directory / row["file"]).exists():
                self.frames.append(
                    FrameRecord(
                        row["index"], row["file"], row["byteSize"], row["crc32"],
                        row["capturedAt"], row["status"], row["imageType"],
                        Rect(**row["cropRect"]),
                    )
                )  # fmt: skip

    def load(self, index: int) -> np.ndarray:
        frame = next(frame for frame in self.frames if frame.index == index)
        with Image.open(self.directory / frame.file) as image:
            return np.asarray(image.convert("RGB"))

    def estimate(self) -> list[TransitionResult]:
        return estimate_session_transitions(self.meta, self.frames, self.load)


def _links(results: list[TransitionResult]) -> list[tuple]:
    return [(r.from_index, r.to_index, r.dy, r.confidence) for r in results]


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_mixed_content_and_image_types(tmp_path: Path, seed: int) -> None:
    # 0〜2 は full、3 以降は captureRoi
    dys = (182, 170, 195, 181, 183)
    session = _Session(tmp_path, replace(SPEC, seed=seed, frame_count=6, dys=dys))
    assert {frame.image_type for frame in session.frames} == {"full", "captureRoi"}
    results = session.estimate()
    assert _links(results) == [(i, i + 1, dy, "HIGH") for i, dy in enumerate(dys)]
    for result in results:
        assert result.warnings == ()
        assert result.candidates[0].dy == result.dy
        assert result.candidates[0].score == result.score


@pytest.mark.parametrize(
    "dy",
    [
        218,  # planned_dy * 1.2: 1 次窓
        240,  # planned_dy * 1.32: 2 次窓
        245,  # 2 次窓の上限
        230,  # 1 次窓のすぐ外（境界の 228 で確定してはいけない）
        32,  # 最下部確認用の窓のすぐ外
        60,  # 1 次窓の 2 区間の間（最下部手前の短い移動）
        20,  # 最下部確認用の窓
    ],
)
def test_search_windows(tmp_path: Path, dy: int) -> None:
    session = _Session(tmp_path, replace(SPEC, frame_count=2, dys=(dy,)))
    assert _links(session.estimate()) == [(0, 1, dy, "HIGH")]


def test_animated_sticker_does_not_shift_result(tmp_path: Path) -> None:
    spec = replace(SPEC, frame_count=5, content=("animated_sticker", "bubbles", "bubbles"))
    results = _Session(tmp_path, spec).estimate()
    assert _links(results) == [(i, i + 1, 182, "HIGH") for i in range(4)]
    assert any(result.score > 0 for result in results)  # スタンプの差は実際に含まれている


def test_duplicate_keeps_reference_frame(tmp_path: Path) -> None:
    session = _Session(tmp_path, replace(SPEC, dys=(182, 0, 182)))
    results = session.estimate()
    assert _links(results) == [(0, 1, 182, "HIGH"), (1, 2, 0, "HIGH"), (1, 3, 182, "HIGH")]
    assert [WARNING_DUPLICATE in result.warnings for result in results] == [False, True, False]


def test_small_moves_do_not_accumulate_drift(tmp_path: Path) -> None:
    # 1px ずつの移動は 2 回まで重複扱いになるが、基準を維持するため合計の 183px は失われない
    session = _Session(tmp_path, replace(SPEC, dys=(1, 1, 181)))
    assert _links(session.estimate()) == [(0, 1, 0, "HIGH"), (0, 2, 0, "HIGH"), (0, 3, 183, "HIGH")]


def test_missing_frame_is_bridged(tmp_path: Path) -> None:
    spec = replace(SPEC, dys=(180, 185, 182), missing_indices=frozenset({1}))
    session = _Session(tmp_path, spec)
    assert _links(session.estimate()) == [(0, 2, 365, "HIGH"), (2, 3, 182, "HIGH")]


def test_unmatchable_frame_is_skipped(tmp_path: Path) -> None:
    session = _Session(tmp_path, SPEC)

    def load(index: int) -> np.ndarray:
        image = session.load(index)
        if index != 1:
            return image
        return np.random.default_rng(0).integers(0, 256, image.shape, np.uint8)

    results = estimate_session_transitions(session.meta, session.frames, load)
    assert _links(results) == [(0, 2, 364, "HIGH"), (2, 3, 182, "HIGH")]
    assert results[0].warnings == (WARNING_RECOVERED, "skipped_frame:1")


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("dy", [-40, -150, 260, 330])
def test_backward_and_too_far_moves_fail(tmp_path: Path, seed: int, dy: int) -> None:
    session = _Session(tmp_path, replace(SPEC, seed=seed, frame_count=2, dys=(dy,)))
    (result,) = session.estimate()
    assert (result.dy, result.confidence) == (None, "FAILED")
    assert result.candidates


@pytest.mark.parametrize("dy", [-3, 247])
def test_move_just_outside_range_is_not_clamped(tmp_path: Path, dy: int) -> None:
    spec = replace(SPEC, frame_count=2, dys=(dy,), content=("date_separator", "solid", "photo"))
    (result,) = _Session(tmp_path, spec).estimate()
    assert (result.dy, result.confidence) == (None, "FAILED")


@pytest.mark.parametrize("dy", [135, 245])
@pytest.mark.parametrize("seed", [203, 205, 209, 212])
def test_odd_dy_with_sparse_content(tmp_path: Path, seed: int, dy: int) -> None:
    content = ("bubbles", "solid", "solid")
    spec = replace(SPEC, seed=seed, frame_count=2, dys=(dy,), content=content)
    (result,) = _Session(tmp_path, spec).estimate()
    assert result.dy == dy
    assert result.confidence != "FAILED"  # 模様が少なすぎる画面は LOW でもよい


@pytest.mark.parametrize("dy", [-2, -1, 1, 2])
def test_two_pixel_tolerance_is_duplicate(tmp_path: Path, dy: int) -> None:
    spec = replace(SPEC, frame_count=2, dys=(dy,), content=("bubbles",))
    (result,) = _Session(tmp_path, spec).estimate()
    assert (result.dy, result.confidence) == (0, "HIGH")
    assert WARNING_DUPLICATE in result.warnings


@pytest.mark.parametrize("colors", [(140, 140), (140, 90)])
def test_flat_frames_are_never_high(colors: tuple[int, int]) -> None:
    rect = Rect(0, 0, 270, 600)
    images = [np.full((600, 270, 3), color, np.uint8) for color in colors]
    result = estimate_pair_overlap(images[0], rect, images[1], rect, SPEC.base_roi, 182)
    assert (result.dy, result.confidence) == (None, "FAILED")
    assert result.warnings == (WARNING_NO_TEXTURE,)


def test_repeating_pattern_is_not_high() -> None:
    # 40px 周期の模様は、複数の dy が同じように一致する
    rect = Rect(0, 0, 270, 600)
    stripes = (np.arange(600 + 160) // 20 % 2 * 200).astype(np.uint8)
    image = np.broadcast_to(stripes[:, None, None], (760, 270, 3))
    result = estimate_pair_overlap(image[:600], rect, image[160:], rect, SPEC.base_roi, 182)
    assert result.confidence == "LOW"
    assert "low_margin" in result.warnings


def test_margins_outside_base_roi_are_ignored(tmp_path: Path) -> None:
    session = _Session(tmp_path, replace(SPEC, frame_count=2))
    images = [session.load(0).copy(), session.load(1).copy()]
    rng = np.random.default_rng(0)
    for image in images:
        image[:60] = rng.integers(0, 256, (60, 270, 3))
        image[540:] = rng.integers(0, 256, (60, 270, 3))
    rect = Rect(0, 0, 270, 600)
    result = estimate_pair_overlap(images[0], rect, images[1], rect, SPEC.base_roi, 182)
    assert (result.dy, result.confidence, result.score) == (182, "HIGH", session.estimate()[0].score)


def test_invalid_image_geometry_is_rejected() -> None:
    image = np.zeros((600, 270, 3), np.uint8)
    rect = Rect(0, 0, 270, 600)
    with pytest.raises(ValidationError):
        estimate_pair_overlap(image[1:], rect, image, rect, SPEC.base_roi, 182)
    with pytest.raises(ValidationError):  # cropRect が baseRoi を含まない
        estimate_pair_overlap(
            image[100:], Rect(0, 100, 270, 600), image, rect, SPEC.base_roi, 182
        )


def _run_with_fake_matches(
    monkeypatch: pytest.MonkeyPatch, count: int, table: dict[tuple[int, int], tuple]
) -> tuple[list[TransitionResult], list[tuple[int, int, int]]]:
    """照合結果を table で差し替え、つなぎ方の制御だけを確かめる。"""
    calls = []

    def fake(a, b, planned_dy, *, from_index, to_index, steps, config, thresholds):
        calls.append((from_index, to_index, steps))
        dy, confidence, *warnings = table[from_index, to_index]
        return TransitionResult(
            from_index, to_index, dy, confidence, 0.0, 1.0, warnings=tuple(warnings)
        )

    monkeypatch.setattr(overlap, "estimate_features_overlap", fake)
    monkeypatch.setattr(overlap, "extract_features", lambda *args: None)
    rect = Rect(0, 0, 10, 10)
    meta = SessionMeta(
        "0.2", "test", "", "down", DeviceInfo(10, 10, 420), rect, rect,
        ScrollConfig(0, 0, 0, 0, 0, 0, 0, 4), "PNG",
    )  # fmt: skip
    frames = [FrameRecord(i, "", 0, "", "", "ok", "full", rect) for i in range(count)]
    return estimate_session_transitions(meta, frames, lambda index: None), calls


def test_unrecoverable_failure_restarts_from_next_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    results, _ = _run_with_fake_matches(
        monkeypatch,
        3,
        {(0, 1): (None, "FAILED"), (0, 2): (None, "FAILED"), (1, 2): (4, "HIGH")},
    )
    assert _links(results) == [(0, 1, None, "FAILED"), (1, 2, 4, "HIGH")]


def test_low_is_kept_when_skip_is_not_high(monkeypatch: pytest.MonkeyPatch) -> None:
    results, _ = _run_with_fake_matches(
        monkeypatch, 3, {(0, 1): (4, "LOW"), (0, 2): (8, "LOW"), (1, 2): (4, "HIGH")}
    )
    assert _links(results) == [(0, 1, 4, "LOW"), (1, 2, 4, "HIGH")]


def test_low_progress_is_not_discarded_for_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    results, _ = _run_with_fake_matches(
        monkeypatch,
        3,
        {(0, 1): (4, "LOW"), (0, 2): (0, "HIGH", WARNING_DUPLICATE), (1, 2): (None, "FAILED")},
    )
    assert _links(results) == [(0, 1, 4, "LOW"), (1, 2, None, "FAILED")]


def test_duplicates_do_not_count_as_scroll_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    duplicate = (0, "HIGH", WARNING_DUPLICATE)
    results, calls = _run_with_fake_matches(
        monkeypatch, 4, {(0, 1): duplicate, (0, 2): duplicate, (0, 3): (4, "HIGH")}
    )
    assert [(r.from_index, r.to_index) for r in results] == [(0, 1), (0, 2), (0, 3)]
    assert calls == [(0, 1, 1), (0, 2, 1), (0, 3, 1)]


def test_empty_and_single_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _run_with_fake_matches(monkeypatch, 0, {})[0] == []
    assert _run_with_fake_matches(monkeypatch, 1, {})[0] == []
