"""assembler のテスト。入力はすべて合成ダミーデータ。"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import stitcher.assembler as assembler
from stitcher.assembler import (
    WARNING_MANUAL_OVERRIDE,
    SegmentRenderer,
    assemble_session,
    load_base_roi_rgb,
    serialize_report,
    write_report_json,
)
from stitcher.models import (
    AdjustmentOverride,
    CandidateDy,
    PageSpan,
    TransitionResult,
    ValidationError,
)
from stitcher.overlap import WARNING_DUPLICATE, WARNING_RECOVERED
from stitcher.session_loader import load_session
from stitcher.synthetic import SyntheticSpec, generate_synthetic_session

SAMPLE = Path(__file__).resolve().parents[2] / "samples" / "minimal_v02"
STAMP = "2026-12-21T21:10:00+09:00"
ROI_H = 480
DY = 182


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    spec = SyntheticSpec(frame_count=5, content=("bubbles", "photo", "date_separator"))
    path = generate_synthetic_session(tmp_path_factory.mktemp("s"), spec)
    with load_session([path]) as loaded:
        yield loaded


def override(from_index, to_index, dy):
    return AdjustmentOverride(from_index, to_index, dy, "test", STAMP)


def adjusted(session, *overrides, missing=()):
    return replace(session, adjustments=overrides, missing_indices=frozenset(missing))


def used(result):
    return [[p.frame_index for p in s.placements] for s in result.segments]


def whole(session, segment):
    return np.array(SegmentRenderer(session).render_crop(segment, 0, segment.height_px))


def expected_image(session, placed, height):
    """(index, y) の並びから、新しい行だけを足した結合画像を作る。"""
    canvas = np.full((height, session.meta.base_roi.width, 3), 255, np.uint8)
    bottom = 0
    for index, y in placed:
        top = max(bottom, y)
        canvas[top : y + ROI_H] = load_base_roi_rgb(session, index)[top - y :]
        bottom = y + ROI_H
    return canvas


def fake_estimate(monkeypatch, table, steps_log=None):
    """(from, to) ごとに (confidence, dy[, warnings]) を返す推定に差し替える。"""
    calls = []

    def fake(a, b, planned_dy, *, from_index, to_index, **kwargs):
        calls.append((from_index, to_index))
        if steps_log is not None:
            steps_log[(from_index, to_index)] = kwargs["steps"]
        confidence, dy, *warnings = table.get((from_index, to_index), ("HIGH", DY))
        return TransitionResult(
            from_index,
            to_index,
            dy,
            confidence,
            1.0,
            0.5,
            (CandidateDy(DY, 1.0),),
            warnings=tuple(warnings),
        )

    monkeypatch.setattr(assembler, "estimate_features_overlap", fake)
    return calls


# --- 正常系 ---


def test_stitch_full_and_capture_roi(session):
    assert {f.image_type for f in session.frames} == {"full", "captureRoi"}
    result = assemble_session(session)

    (segment,) = result.segments
    assert not result.has_failed
    assert segment.width_px == 270
    assert segment.height_px == ROI_H + 4 * DY
    assert [p.y_start for p in segment.placements] == [0, DY, 2 * DY, 3 * DY, 4 * DY]
    overlap_mid = (ROI_H - DY) // 2
    assert [p.crop_top_in_roi for p in segment.placements] == [0] + [overlap_mid] * 4
    for prev, curr in zip(segment.placements, segment.placements[1:], strict=False):
        assert prev.y_bottom == curr.y_start + curr.crop_top_in_roi
    placed = [(i, i * DY) for i in range(5)]
    np.testing.assert_array_equal(
        whole(session, segment), expected_image(session, placed, segment.height_px)
    )
    summary = result.report.summary
    assert (summary.total_frames, summary.used_frames, summary.dedup_frames) == (5, 5, 0)
    assert result.report.exit_code == 0
    assert result.report.pages == ()


def test_midpoint_seam_drops_bottom_and_top_edge_artifacts(session, monkeypatch):
    """baseRoi 上下端の 1px 境界線が、重なり区間の中央で切り替えることで途中に残らないこと。"""
    orig_load = assembler.load_base_roi_rgb
    marker = np.array([255, 0, 255], dtype=np.uint8)

    def load_with_edge_border(loaded, index):
        img = orig_load(loaded, index).copy()
        img[0] = marker
        img[-1] = marker
        return img

    monkeypatch.setattr(assembler, "load_base_roi_rgb", load_with_edge_border)
    fake_estimate(monkeypatch, {})
    result = assemble_session(session)
    (segment,) = result.segments
    canvas = whole(session, segment)

    is_marker_row = np.all(canvas == marker, axis=(1, 2))
    assert np.flatnonzero(is_marker_row).tolist() == [0, segment.height_px - 1]


@pytest.mark.parametrize("dy", [1, ROI_H - 1, ROI_H])
def test_midpoint_seam_boundary_dys(session, monkeypatch, dy):
    fake_estimate(monkeypatch, {pair: ("HIGH", dy) for pair in [(0, 1), (1, 2), (2, 3), (3, 4)]})
    result = assemble_session(session)
    (segment,) = result.segments
    assert segment.height_px == ROI_H + 4 * dy
    covered = np.zeros(segment.height_px, dtype=np.int32)
    for pl in segment.placements:
        start = pl.y_start + pl.crop_top_in_roi
        assert pl.y_bottom >= start
        covered[start : pl.y_bottom] += 1
    assert (covered == 1).all()
    for prev, curr in zip(segment.placements, segment.placements[1:], strict=False):
        assert prev.y_bottom == curr.y_start + curr.crop_top_in_roi
    canvas = whole(session, segment)
    for pl in segment.placements:
        start = pl.y_start + pl.crop_top_in_roi
        if start < pl.y_bottom:
            frame_rgb = load_base_roi_rgb(session, pl.frame_index)
            np.testing.assert_array_equal(
                canvas[start : pl.y_bottom],
                frame_rgb[start - pl.y_start : pl.y_bottom - pl.y_start],
            )


def test_sample_session():
    with load_session([SAMPLE]) as loaded:
        result = assemble_session(loaded)
        assert not result.has_failed
        assert result.segments[0].width_px == loaded.meta.base_roi.width
        assert result.report.summary.manual_overrides == len(loaded.adjustments) == 1
        assert result.report.adjustments_source == loaded.adjustments_source


def test_load_base_roi_rgb(session):
    for frame in session.frames:
        assert load_base_roi_rgb(session, frame.index).shape == (ROI_H, 270, 3)
    with pytest.raises(ValidationError):
        load_base_roi_rgb(session, 99)


def test_load_base_roi_rgb_size_mismatch(session):
    wrong = replace(session.frames[0], crop_rect=session.frames[3].crop_rect)
    broken = replace(session, frames=(wrong,))
    with pytest.raises(ValidationError):
        load_base_roi_rgb(broken, 0)


def test_no_usable_frames(session):
    with pytest.raises(ValidationError):
        assemble_session(adjusted(session, missing=range(5)))


# --- 欠損・重複 ---


def test_missing_frame_is_bridged(session):
    result = assemble_session(adjusted(session, missing={2}))
    assert used(result) == [[0, 1, 3, 4]]
    assert result.segments[0].height_px == ROI_H + 4 * DY
    assert result.report.summary.missing_frames == 1


def test_duplicate_frame_is_dropped(tmp_path):
    spec = SyntheticSpec(
        frame_count=4, dys=(DY, 0, DY), content=("bubbles", "photo", "date_separator")
    )
    with load_session([generate_synthetic_session(tmp_path, spec)]) as loaded:
        result = assemble_session(loaded)
        assert used(result) == [[0, 1, 3]]
        assert result.segments[0].height_px == ROI_H + 2 * DY
        assert result.report.summary.dedup_frames == 1


# --- 手動指定 ---


def test_override_skip(session):
    result = assemble_session(adjusted(session, override(1, 3, 2 * DY)))
    assert used(result) == [[0, 1, 3, 4]]
    assert result.segments[0].height_px == ROI_H + 4 * DY
    manual = result.report.transitions[1]
    assert (manual.from_index, manual.to_index, manual.dy) == (1, 3, 2 * DY)
    assert manual.confidence == "HIGH"
    assert manual.warnings == (WARNING_MANUAL_OVERRIDE,)
    assert result.report.summary.manual_overrides == 1


def test_override_zero_switches_anchor_to_to_index(session, monkeypatch):
    steps = {}
    calls = fake_estimate(monkeypatch, {}, steps)
    result = assemble_session(adjusted(session, override(1, 2, 0)))
    assert used(result) == [[0, 1, 3, 4]]
    assert (2, 3) in calls and (1, 3) not in calls
    assert steps[(2, 3)] == 1
    assert [p.y_start for p in result.segments[0].placements] == [0, DY, 2 * DY, 3 * DY]
    assert result.report.summary.dedup_frames == 1


def test_override_after_zero_override(session):
    result = assemble_session(adjusted(session, override(1, 2, 0), override(2, 3, 100)))
    assert used(result) == [[0, 1, 3, 4]]
    assert result.segments[0].placements[2].y_start == DY + 100
    assert result.report.summary.manual_overrides == 2


def test_override_from_duplicate_frame(session, monkeypatch):
    fake_estimate(monkeypatch, {(1, 2): ("HIGH", 0, WARNING_DUPLICATE)})
    result = assemble_session(adjusted(session, override(2, 3, 100)))
    assert result.segments[0].placements[2].y_start == DY + 100
    assert result.report.summary.manual_overrides == 1


def test_override_gap_is_white(session):
    dy = ROI_H + 50
    result = assemble_session(adjusted(session, override(0, 1, dy)))
    (segment,) = result.segments
    assert segment.placements[1].crop_top_in_roi == 0
    image = whole(session, segment)
    assert (image[ROI_H:dy] == 255).all()
    np.testing.assert_array_equal(image[dy : dy + ROI_H], load_base_roi_rgb(session, 1))


@pytest.mark.parametrize(
    "item, missing",
    [
        (override(1, 2, 100), {2}),  # toIndex が欠損
        (override(3, 4, 100), {4}),  # 末尾が欠損
        (override(2, 3, 100), {2}),  # fromIndex が欠損
    ],
)
def test_override_cannot_be_applied(session, item, missing):
    with pytest.raises(ValidationError):
        assemble_session(adjusted(session, item, missing=missing))


@pytest.mark.parametrize("to_index, expected", [(2, [0, 1, 3, 4]), (4, [0, 1, 2, 3])])
def test_zero_override_to_missing_frame(tmp_path, to_index, expected):
    # 指定どおり toIndex で画面が動いていないデータを使う（steps は toIndex から数えるため）
    dys = [DY] * 4
    dys[to_index - 1] = 0
    spec = SyntheticSpec(
        frame_count=5, dys=tuple(dys), content=("bubbles", "photo", "date_separator")
    )
    item = override(to_index - 1, to_index, 0)
    with load_session([generate_synthetic_session(tmp_path, spec)]) as loaded:
        result = assemble_session(adjusted(loaded, item, missing={to_index}))
    assert used(result) == [expected]
    assert result.report.summary.dedup_frames == 0
    assert result.report.summary.manual_overrides == 1


# --- 復旧と FAILED ---


def test_skip_recovery(session, monkeypatch):
    fake_estimate(monkeypatch, {(0, 1): ("LOW", DY), (0, 2): ("HIGH", 2 * DY)})
    result = assemble_session(session)
    assert used(result) == [[0, 2, 3, 4]]
    assert WARNING_RECOVERED in result.report.transitions[0].warnings
    assert "skipped_frame:1" in result.report.transitions[0].warnings
    assert result.report.summary.low_confidence_count == 0


def test_skip_does_not_jump_over_override_origin(session, monkeypatch):
    calls = fake_estimate(monkeypatch, {(0, 1): ("LOW", DY)})
    result = assemble_session(adjusted(session, override(1, 2, 100)))
    assert (0, 2) not in calls
    assert used(result) == [[0, 1, 2, 3, 4]]
    assert result.report.summary.manual_overrides == 1
    assert result.report.summary.low_confidence_count == 1


def test_failed_splits_segments(session, monkeypatch, tmp_path):
    fake_estimate(
        monkeypatch,
        {
            (0, 1): ("LOW", DY),
            (0, 2): ("LOW", DY),
            (2, 3): ("FAILED", None),
            (2, 4): ("FAILED", None),
        },
    )
    preview = tmp_path / "seams"
    result = assemble_session(session, seam_preview_dir=preview)

    assert result.has_failed and result.report.exit_code == 1
    assert used(result) == [[0, 1, 2], [3, 4]]
    first, second = result.segments
    assert [first.segment_index, second.segment_index] == [0, 1]
    assert first.preceded_by_failed is None
    assert second.preceded_by_failed == result.report.transitions[2]
    assert second.preceded_by_failed.preview_file == "seam_00002_00003.png"
    assert second.height_px == ROI_H + DY
    assert sorted(p.name for p in preview.iterdir()) == [
        "seam_00000_00001.png",
        "seam_00002_00003.png",
    ]
    with Image.open(preview / "seam_00002_00003.png") as image:
        assert image.format == "PNG"
        assert image.width == 270
    assert result.report.summary.failed_count == 1
    assert result.report.summary.low_confidence_count == 1


def test_real_failed(tmp_path):
    spec = SyntheticSpec(
        frame_count=3, dys=(DY, 400), content=("bubbles", "photo", "date_separator")
    )
    with load_session([generate_synthetic_session(tmp_path, spec)]) as loaded:
        result = assemble_session(loaded, seam_preview_dir=tmp_path / "seams")
        assert result.has_failed
        assert used(result) == [[0, 1], [2]]
        assert (tmp_path / "seams" / "seam_00001_00002.png").is_file()


def test_no_preview_folder_without_targets(session, tmp_path):
    result = assemble_session(session, seam_preview_dir=tmp_path / "seams")
    assert not (tmp_path / "seams").exists()
    assert all(t.preview_file is None for t in result.report.transitions)


# --- 描画 ---


@pytest.mark.parametrize("cached", [1, 2])
def test_render_crop_matches_whole(session, cached):
    (segment,) = assemble_session(session).segments
    full = whole(session, segment)
    renderer = SegmentRenderer(session, max_cached_frames=cached)
    ranges = [(0, 1), (ROI_H - 1, ROI_H + 1), (100, 900), (segment.height_px - 7, segment.height_px)]
    for top, bottom in ranges + [(0, 50)]:
        crop = renderer.render_crop(segment, top, bottom)
        assert crop.mode == "RGB" and crop.size == (270, bottom - top)
        np.testing.assert_array_equal(np.array(crop), full[top:bottom])


def test_render_crop_invalid_range(session):
    (segment,) = assemble_session(session).segments
    renderer = SegmentRenderer(session)
    for top, bottom in [(-1, 5), (0, segment.height_px + 1), (5, 5), (6, 5)]:
        with pytest.raises(ValueError):
            renderer.render_crop(segment, top, bottom)


# --- report.json ---


def test_report_json(session, monkeypatch, tmp_path):
    fake_estimate(monkeypatch, {(0, 1): ("LOW", DY), (0, 2): ("LOW", DY)})
    report = assemble_session(session, generated_at=STAMP).report
    report = replace(report, pages=(PageSpan(1, 0, 100, True),))

    data = serialize_report(report)
    assert data["formatVersion"] == "0.2"
    assert data["sessionId"] == session.meta.session_id
    assert data["generatedAt"] == STAMP
    assert data["adjustmentsSource"] is None
    assert data["exitCode"] == 0
    assert set(data["summary"]) == {
        "totalFrames", "usedFrames", "dedupFrames", "missingFrames",
        "manualOverrides", "lowConfidenceCount", "failedCount", "pageCount", "skippedFrames",
    }  # fmt: skip
    assert set(data["transitions"][0]) == {
        "fromIndex", "toIndex", "dy", "confidence", "score",
        "margin", "candidates", "previewFile", "warnings",
    }  # fmt: skip
    assert data["transitions"][0]["candidates"] == [{"dy": DY, "score": 1.0}]
    assert data["pages"] == [
        {"pageNumber": 1, "topPx": 0, "bottomPx": 100, "heightPx": 100, "forcedBreak": True}
    ]

    path = tmp_path / "sub" / "report.json"
    write_report_json(report, path)
    raw = path.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n") > 0
    assert json.loads(raw) == data


# --- steps と skippedFrames ---


def assert_frame_counts(result, skipped):
    summary = result.report.summary
    assert summary.skipped_frames == skipped
    assert (
        summary.used_frames
        + summary.dedup_frames
        + summary.missing_frames
        + summary.skipped_frames
        == summary.total_frames
    )
    assert serialize_report(result.report)["summary"]["skippedFrames"] == skipped


def test_zero_override_to_missing_frame_keeps_anchor(session, monkeypatch):
    steps = {}
    fake_estimate(monkeypatch, {}, steps)
    result = assemble_session(adjusted(session, override(1, 2, 0), missing={2}))
    assert steps[(1, 3)] == 1  # 欠損した toIndex までは進んでいない
    assert_frame_counts(result, 0)


@pytest.mark.parametrize(
    "table, missing, overrides, expected",
    [
        # 飛ばし復旧 (0->2) の後に重複 3
        (
            {(0, 1): ("LOW", DY), (2, 3): ("HIGH", 0, WARNING_DUPLICATE)},
            (),
            (),
            {(2, 3): 1, (2, 4): 1},
        ),
        # 欠損 1 をまたいだ後に重複 3
        ({(2, 3): ("HIGH", 0, WARNING_DUPLICATE)}, {1}, (), {(0, 2): 2, (2, 4): 1}),
        # 手動の飛ばしの後に重複 3
        (
            {(2, 3): ("HIGH", 0, WARNING_DUPLICATE)},
            (),
            (override(0, 2, 2 * DY),),
            {(2, 3): 1, (2, 4): 1},
        ),
        # dy==0 で欠損した toIndex の後に重複 3
        (
            {(1, 3): ("HIGH", 0, WARNING_DUPLICATE)},
            {2},
            (override(1, 2, 0),),
            {(1, 3): 1, (1, 4): 1},
        ),
    ],
)
def test_steps_count_from_last_same_screen(
    session, monkeypatch, table, missing, overrides, expected
):
    steps = {}
    fake_estimate(monkeypatch, table, steps)
    assemble_session(adjusted(session, *overrides, missing=missing))
    assert {pair: steps[pair] for pair in expected} == expected


@pytest.mark.parametrize(
    "table, missing, overrides, skipped",
    [
        ({}, (), (), 0),
        ({(0, 1): ("LOW", DY)}, (), (), 1),  # 復旧で 1 を飛ばす
        ({}, (), (override(1, 3, 2 * DY),), 1),
        ({}, (), (override(0, 4, 2 * DY),), 3),
        ({}, (), (override(0, 3, 0),), 2),
        ({}, {2}, (override(1, 3, 2 * DY),), 0),  # 間が欠損だけなら飛ばしに数えない
        ({}, {3}, (override(1, 3, 0),), 1),
    ],
)
def test_frame_counts_add_up(session, monkeypatch, table, missing, overrides, skipped):
    fake_estimate(monkeypatch, table)
    result = assemble_session(adjusted(session, *overrides, missing=missing))
    assert_frame_counts(result, skipped)


def test_override_from_duplicate_skips_only_unprocessed(session, monkeypatch):
    fake_estimate(monkeypatch, {(1, 2): ("HIGH", 0, WARNING_DUPLICATE)})
    result = assemble_session(adjusted(session, override(2, 4, DY)))
    assert used(result) == [[0, 1, 4]]
    assert result.report.summary.dedup_frames == 1
    assert_frame_counts(result, 1)
