"""撮影再開時の上方向への戻りを自動復旧する受入テスト（Issue #16 G3）。入力はすべて合成データ。

frame A は再開前の最終フレーム、R は再開 1 枚目、X は R 以降で初めて A より下へ出たフレーム。
期待値は合成条件（dys）だけから求める。
全面的な戻り量と空振りの組み合わせは実機相当の寸法で、それ以外は時間を抑えるため小さい寸法で試す。
"""

from __future__ import annotations

import json
import shutil
import zlib
from dataclasses import replace
from itertools import accumulate, pairwise
from pathlib import Path

import numpy as np
import pytest

import stitcher.synthetic as synthetic
from stitcher.assembler import (
    WARNING_MANUAL_OVERRIDE,
    AssemblyResult,
    SegmentRenderer,
    assemble_session,
    load_base_roi_rgb,
)
from stitcher.models import Rect
from stitcher.overlap import WARNING_RECOVERED, WARNING_RESUME_REWIND
from stitcher.session_loader import load_session
from stitcher.synthetic import SyntheticSpec, generate_synthetic_session

# 実機相当の寸法
ROI_H = 1502
DY = 571
WIDTH = 1080
# 画素比較のため、フレームごとに絵柄が変わる animated_sticker は入れない
CONTENT = ("bubbles", "photo", "solid", "date_separator")


def real_spec(dys: tuple[int, ...], resume_after: tuple[int, ...] = (2,)) -> SyntheticSpec:
    return SyntheticSpec(
        frame_count=len(dys) + 1,
        width_px=WIDTH,
        height_px=2400,
        base_roi=Rect(0, 200, WIDTH, 200 + ROI_H),
        capture_roi=Rect(0, 150, WIDTH, 250 + ROI_H),
        planned_dy=DY,
        dys=dys,
        content=CONTENT,
        full_frame_indices=frozenset({0, 1, 2} | {i + 1 for i in resume_after}),
        resume_after=frozenset(resume_after),
    )


# 小さい寸法（SyntheticSpec の既定値。baseRoi の高さ 480）
SMALL_DY = 182


def small_spec(dys: tuple[int, ...], resume_after: tuple[int, ...] = (2,)) -> SyntheticSpec:
    return SyntheticSpec(
        frame_count=len(dys) + 1,
        dys=dys,
        content=CONTENT,
        full_frame_indices=frozenset({0, 1, 2} | {i + 1 for i in resume_after}),
        resume_after=frozenset(resume_after),
    )


@pytest.fixture(scope="module", autouse=True)
def cached_encode():
    """セッション間で同じ画素のフレームが多いため、画像のエンコード結果を使い回す。"""
    original, cache = synthetic._encode, {}

    def encode(pixels, image_format):
        key = (pixels.shape, image_format, pixels.tobytes())
        if key not in cache:
            cache[key] = original(pixels, image_format)
        return cache[key]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(synthetic, "_encode", encode)
        yield


@pytest.fixture(scope="module")
def generate(tmp_path_factory):
    """同じ spec のセッションは 1 回だけ生成して使い回す。"""
    cache: dict[SyntheticSpec, Path] = {}

    def make(spec: SyntheticSpec) -> Path:
        if spec not in cache:
            cache[spec] = generate_synthetic_session(tmp_path_factory.mktemp("s"), spec)
        return cache[spec]

    return make


def offsets_of(dys: tuple[int, ...]) -> list[int]:
    return list(accumulate(dys, initial=0))


def expected_path(dys, resume_after):
    """(使うフレーム, 飛ばすフレームを A ごとにまとめた辞書) を合成条件から求める。"""
    offsets = offsets_of(dys)
    used, skipped, index = [0], {}, 0
    while index < len(dys):
        target = index + 1
        if index in resume_after and offsets[target] < offsets[index]:
            while offsets[target] - offsets[index] <= 2:
                target += 1
            skipped[index] = list(range(index + 1, target))
        used.append(target)
        index = target
    return used, skipped


def assert_identity(result: AssemblyResult) -> None:
    s = result.report.summary
    assert s.total_frames == s.used_frames + s.dedup_frames + s.missing_frames + s.skipped_frames


def used_indices(result: AssemblyResult) -> list[list[int]]:
    return [[p.frame_index for p in s.placements] for s in result.segments]


def assert_recovered(generate, spec: SyntheticSpec) -> None:
    """全区間が自動でつながり、描画が戻りのないセッションの内容と一致することを確かめる。"""
    offsets = offsets_of(spec.dys)
    used, skipped = expected_path(spec.dys, spec.resume_after)
    assert skipped, "テスト条件に上方向への戻りがありません"

    # 使うフレームの位置だけを順に撮った、戻りのないセッション。画素の正解にする
    positions = [offsets[i] for i in used]
    roi_h, width = spec.base_roi.height, spec.base_roi.width
    reference_spec = replace(
        spec,
        frame_count=len(positions),
        dys=tuple(b - a for a, b in pairwise(positions)),
        full_frame_indices=frozenset(range(3)),
        resume_after=frozenset(),
    )
    with load_session([generate(reference_spec)]) as reference:
        height = roi_h + positions[-1]
        expected = np.full((height, width, 3), 255, np.uint8)
        for index, y in enumerate(positions):
            expected[y : y + roi_h] = load_base_roi_rgb(reference, index)

    with load_session([generate(spec)]) as session:
        result = assemble_session(session)
        report = result.report

        assert not result.has_failed
        assert report.summary.failed_count == 0
        assert report.exit_code == 0
        assert [(t.from_index, t.to_index, t.dy) for t in report.transitions] == [
            (a, b, offsets[b] - offsets[a]) for a, b in pairwise(used)
        ]
        for transition in report.transitions:
            assert transition.confidence == "HIGH"
            if transition.from_index in skipped:
                between = skipped[transition.from_index]
                assert {
                    WARNING_RECOVERED,
                    WARNING_RESUME_REWIND,
                    *(f"skipped_frame:{i}" for i in between),
                } <= set(transition.warnings)
                assert [w for w in transition.warnings if w.startswith("skipped_frame:")] == [
                    f"skipped_frame:{i}" for i in between
                ]
            else:
                assert WARNING_RESUME_REWIND not in transition.warnings

        assert report.summary.skipped_frames == sum(map(len, skipped.values()))
        assert report.summary.used_frames == len(used)
        assert report.summary.dedup_frames == 0
        assert_identity(result)

        assert used_indices(result) == [used]
        (segment,) = result.segments
        assert segment.height_px == height
        # どの行もちょうど 1 回だけ描かれる
        covered = np.zeros(height, np.int32)
        for p in segment.placements:
            covered[p.y_start + p.crop_top_in_roi : p.y_bottom] += 1
        assert (covered == 1).all()
        actual = np.array(SegmentRenderer(session).render_crop(segment, 0, height))
        np.testing.assert_array_equal(actual, expected)


# --- 復旧する ---


@pytest.mark.parametrize("misses", [0, 1, 2])
@pytest.mark.parametrize("rewind", [-100, -534, -1000])
def test_rewind_is_recovered(generate, rewind: int, misses: int) -> None:
    dys = (DY, DY, rewind, *(0,) * misses, DY, DY, DY)
    assert_recovered(generate, real_spec(dys))


@pytest.mark.parametrize(
    "after", [(100, DY, DY), (200, DY, DY), (100, 200, DY, DY)], ids=["100", "200", "100-200"]
)
def test_short_scroll_after_resume_is_recovered(generate, after: tuple[int, ...]) -> None:
    assert_recovered(generate, real_spec((DY, DY, -1000, *after, DY)))


def test_two_resumes_are_both_recovered(generate) -> None:
    dys = (SMALL_DY, SMALL_DY, -170, 0, SMALL_DY, SMALL_DY, -170, SMALL_DY, SMALL_DY)
    spec = small_spec(dys, resume_after=(2, 6))
    assert expected_path(spec.dys, spec.resume_after)[1] == {2: [3, 4], 6: [7]}
    assert_recovered(generate, spec)


# --- 復旧しない・従来どおり ---


@pytest.mark.parametrize(
    "dys",
    [
        (SMALL_DY, SMALL_DY, -320, SMALL_DY, SMALL_DY, SMALL_DY),
        (SMALL_DY, SMALL_DY, -170, 0, 0, SMALL_DY),
    ],
    ids=["far", "misses"],
)
def test_rewind_without_resume_stays_failed(generate, dys: tuple[int, ...]) -> None:
    with load_session([generate(small_spec(dys, resume_after=()))]) as session:
        result = assemble_session(session)
    first = next(t for t in result.report.transitions if t.from_index == 2)
    assert (first.to_index, first.confidence, first.dy) == (3, "FAILED", None)
    assert result.has_failed
    assert all(WARNING_RESUME_REWIND not in t.warnings for t in result.report.transitions)
    assert_identity(result)


@pytest.mark.parametrize(
    "dys",
    [
        (SMALL_DY, SMALL_DY, -320),
        (SMALL_DY, SMALL_DY, -320, 100),
        (SMALL_DY, SMALL_DY, -170, 0, 0),
    ],
    ids=["R", "up", "miss"],
)
def test_session_ending_above_stays_failed(generate, dys: tuple[int, ...]) -> None:
    with load_session([generate(small_spec(dys))]) as session:
        result = assemble_session(session)
    first = next(t for t in result.report.transitions if t.from_index == 2)
    assert (first.to_index, first.confidence, first.dy) == (3, "FAILED", None)
    assert result.has_failed
    assert all(WARNING_RESUME_REWIND not in t.warnings for t in result.report.transitions)
    assert_identity(result)


def test_unmoved_screen_on_resume_is_a_duplicate(generate) -> None:
    spec = small_spec((SMALL_DY, SMALL_DY, 0, SMALL_DY, SMALL_DY))
    with load_session([generate(spec)]) as session:
        result = assemble_session(session)
    assert not result.has_failed
    assert used_indices(result) == [[0, 1, 2, 4, 5]]
    assert (result.report.summary.dedup_frames, result.report.summary.skipped_frames) == (1, 0)
    assert all(WARNING_RESUME_REWIND not in t.warnings for t in result.report.transitions)
    assert_identity(result)


@pytest.mark.parametrize("from_index", [3, 4], ids=["R", "miss"])
def test_override_from_a_frame_to_be_skipped_is_applied(generate, from_index: int) -> None:
    session_dir = generate(small_spec((SMALL_DY, SMALL_DY, -170, 0, SMALL_DY, SMALL_DY, SMALL_DY)))
    copied = session_dir.parent / f"override{from_index}" / session_dir.name
    shutil.copytree(session_dir, copied)
    document = {
        "formatVersion": "0.2",
        "updatedAt": "2026-12-21T21:10:00+09:00",
        "overrides": [
            {
                "fromIndex": from_index,
                "toIndex": 5,
                "dy": SMALL_DY,
                "reason": "test",
                "updatedAt": "2026-12-21T21:10:00+09:00",
            }
        ],
    }
    (copied / "adjustments.json").write_text(json.dumps(document), encoding="utf-8")

    with load_session([copied]) as session:
        result = assemble_session(session)
    transitions = result.report.transitions
    (manual,) = [t for t in transitions if WARNING_MANUAL_OVERRIDE in t.warnings]
    assert (manual.from_index, manual.to_index, manual.dy) == (from_index, 5, SMALL_DY)
    assert result.report.summary.manual_overrides == 1
    first = next(t for t in transitions if t.from_index == 2)
    assert (first.to_index, first.confidence) == (3, "FAILED")
    assert all(WARNING_RESUME_REWIND not in t.warnings for t in transitions)
    assert used_indices(result) == [[0, 1, 2], [3, 5, 6, 7]]
    assert_identity(result)


# --- 無関係な画面への移動（既定の小さい寸法） ---

UNRELATED_SEEDS = 20


def unrelated_spec(seed: int) -> SyntheticSpec:
    return SyntheticSpec(
        seed=seed,
        frame_count=6,
        full_frame_indices=frozenset({0, 1, 2, 3}),
        resume_after=frozenset({2}),
    )


def replace_frames(session_dir: Path, donor_dir: Path, indices: range) -> None:
    """indices の画像を donor のものに差し替え、byteSize と crc32 も合わせる。"""
    log = session_dir / "capture.jsonl"
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["type"] == "frame" and row["index"] in indices:
            data = (donor_dir / row["file"]).read_bytes()
            (session_dir / row["file"]).write_bytes(data)
            row["byteSize"], row["crc32"] = len(data), format(zlib.crc32(data), "08x")
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    log.write_text(text, encoding="utf-8", newline="\r\n")


@pytest.mark.parametrize("seed", range(UNRELATED_SEEDS))
def test_unrelated_screen_after_resume_is_never_joined(generate, tmp_path, seed: int) -> None:
    source = generate(unrelated_spec(seed))
    donor = generate(unrelated_spec(seed + 1))
    mixed = tmp_path / source.name
    shutil.copytree(source, mixed)
    replace_frames(mixed, donor, range(3, 6))

    with load_session([mixed]) as session:
        assert not session.missing_indices
        result = assemble_session(session)
    crossing = [t for t in result.report.transitions if t.from_index <= 2 < t.to_index]
    assert crossing
    assert {t.confidence for t in crossing} == {"FAILED"}
    assert result.segments[0].placements[-1].frame_index == 2
    assert result.has_failed
    assert_identity(result)
