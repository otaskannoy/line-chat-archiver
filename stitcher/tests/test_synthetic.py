from __future__ import annotations

import io
import json
import re
import zipfile
import zlib
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from stitcher.config import StitchConfig
from stitcher.models import AdjustmentOverride, Rect
from stitcher.session_loader import load_session
from stitcher.synthetic import (
    SyntheticSpec,
    _layout,
    _scroll_offsets,
    export_session_to_zips,
    generate_synthetic_session,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "samples" / "minimal_v02"
SPEC = SyntheticSpec()
STATIC_CONTENT = ("bubbles", "photo", "solid", "date_separator")


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _rows(session_dir: Path) -> list[dict]:
    lines = (session_dir / "capture.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def _frames(session_dir: Path) -> list[dict]:
    return [row for row in _rows(session_dir) if row["type"] == "frame"]


def _pixels(session_dir: Path, frame: dict) -> np.ndarray:
    with Image.open(session_dir / frame["file"]) as image:
        return np.asarray(image.convert("RGB"))


def _roi_pixels(session_dir: Path, frame: dict, roi: Rect) -> np.ndarray:
    """cropRect の原点を考慮して、元画面座標の roi を切り出す。"""
    crop = frame["cropRect"]
    pixels = _pixels(session_dir, frame)
    assert pixels.shape[:2] == (crop["bottom"] - crop["top"], crop["right"] - crop["left"])
    return pixels[
        roi.top - crop["top"] : roi.bottom - crop["top"],
        roi.left - crop["left"] : roi.right - crop["left"],
    ]


def _crc(data: bytes) -> str:
    return format(zlib.crc32(data), "08x")


def test_same_spec_is_deterministic_and_seed_changes_pixels(tmp_path: Path) -> None:
    first = _files(generate_synthetic_session(tmp_path / "a", SPEC))
    second = _files(generate_synthetic_session(tmp_path / "b", SPEC))
    other = _files(generate_synthetic_session(tmp_path / "c", replace(SPEC, seed=1)))
    assert first == second
    assert first["frames/00000.webp"] != other["frames/00000.webp"]


@pytest.mark.parametrize(
    ("image_format", "extension"), [("WEBP_LOSSLESS", "webp"), ("PNG", "png")]
)
def test_metadata(tmp_path: Path, image_format: str, extension: str) -> None:
    session_dir = generate_synthetic_session(tmp_path, replace(SPEC, image_format=image_format))
    assert session_dir == tmp_path / SPEC.session_id
    assert {path.name for path in session_dir.iterdir()} == {
        "session.json", "capture.jsonl", "frames",
    }  # fmt: skip

    meta = json.loads((session_dir / "session.json").read_text(encoding="utf-8"))
    assert meta["formatVersion"] == "0.2"
    assert meta["sessionId"] == SPEC.session_id
    assert meta["direction"] == "down"
    assert meta["imageFormat"] == image_format
    assert meta["scroll"]["startY"] - meta["scroll"]["endY"] == meta["scroll"]["plannedDy"] == 182

    rows = _rows(session_dir)
    assert (rows[0]["type"], rows[0]["event"], rows[0]["reason"]) == ("event", "start", None)
    frames = rows[1:]
    assert [frame["index"] for frame in frames] == [0, 1, 2, 3]
    assert [frame["imageType"] for frame in frames] == ["full", "full", "full", "captureRoi"]
    for frame in frames:
        data = (session_dir / frame["file"]).read_bytes()
        assert frame["file"] == f"frames/{frame['index']:05d}.{extension}"
        assert frame["status"] == "ok"
        assert (frame["byteSize"], frame["crc32"]) == (len(data), _crc(data))

    for name in ("session.json", "capture.jsonl"):
        data = (session_dir / name).read_bytes()
        assert data.count(b"\n") == data.count(b"\r\n") > 0


# 負値は上方向への戻り、最後の区間は captureRoi 同士
@pytest.mark.parametrize("dys", [(182, 182, 182, 182), (170, 0, 201, 1), (100, -40, 182, 30)])
def test_dy_geometry_matches_exactly(tmp_path: Path, dys: tuple[int, ...]) -> None:
    spec = replace(SPEC, frame_count=5, dys=dys, content=STATIC_CONTENT)
    session_dir = generate_synthetic_session(tmp_path, spec)
    images = [_roi_pixels(session_dir, frame, spec.base_roi) for frame in _frames(session_dir)]
    for current, following, dy in zip(images, images[1:], dys, strict=False):
        if dy < 0:
            current, following, dy = following, current, -dy
        height = spec.base_roi.height - dy
        np.testing.assert_array_equal(following[:height], current[dy:])
        if dy:
            assert not np.array_equal(following, current)


def test_only_animated_sticker_changes_between_frames(tmp_path: Path) -> None:
    dys = (182, 0, 182)
    spec = replace(SPEC, dys=dys)
    session_dir = generate_synthetic_session(tmp_path, spec)
    roi = spec.base_roi
    offsets = _scroll_offsets(spec)
    stickers = [
        item
        for item in _layout(spec, max(offsets) + roi.bottom)
        if item.kind == "animated_sticker"
    ]
    images = [_roi_pixels(session_dir, frame, roi) for frame in _frames(session_dir)]
    for index, dy in enumerate(dys):
        height = roi.height - dy
        changed = (images[index + 1][:height] != images[index][dy:]).any(axis=2)
        allowed = np.zeros_like(changed)
        for item in stickers:
            top = item.top - offsets[index + 1] - roi.top
            left = item.left - roi.left
            allowed[max(top, 0) : max(top + item.height, 0), left : left + item.width] = True
        assert changed.any()
        assert not (changed & ~allowed).any()


def test_capture_roi_is_crop_of_full_screen(tmp_path: Path) -> None:
    full_dir = generate_synthetic_session(
        tmp_path / "full", replace(SPEC, full_frame_indices=frozenset(range(4)))
    )
    crop_dir = generate_synthetic_session(
        tmp_path / "crop", replace(SPEC, full_frame_indices=frozenset())
    )
    roi, base = SPEC.capture_roi, SPEC.base_roi
    screens = [_pixels(full_dir, frame) for frame in _frames(full_dir)]
    for screen, frame in zip(screens, _frames(crop_dir), strict=True):
        assert screen.shape == (600, 270, 3)
        assert frame["cropRect"] == {"left": 0, "top": 30, "right": 270, "bottom": 555}
        np.testing.assert_array_equal(
            _pixels(crop_dir, frame), screen[roi.top : roi.bottom, roi.left : roi.right]
        )
        # ヘッダとフッタはスクロールしない
        np.testing.assert_array_equal(screen[: base.top], screens[0][: base.top])
        np.testing.assert_array_equal(screen[base.bottom :], screens[0][base.bottom :])
    assert len(np.unique(screens[0][: base.top].reshape(-1, 3), axis=0)) > 1


@pytest.mark.parametrize("scale", [1, 4])
def test_date_separator_height_and_centering(scale: int) -> None:
    roi = Rect(0, 60 * scale, 270 * scale, 540 * scale)
    spec = replace(SPEC, width_px=270 * scale, height_px=600 * scale, base_roi=roi, capture_roi=roi)
    items = _layout(spec, 3000 * scale)
    assert {item.kind for item in items} == set(spec.content)
    for item in items:
        assert roi.left <= item.left and item.left + item.width <= roi.right
        if item.kind == "date_separator":
            assert 35 <= item.height <= 90
            assert abs(2 * item.left + item.width - roi.left - roi.right) <= 1


def test_missing_and_corrupt_frames(tmp_path: Path) -> None:
    spec = replace(SPEC, missing_indices=frozenset({1}), corrupt_indices=frozenset({2}))
    session_dir = generate_synthetic_session(tmp_path, spec)
    frames = _frames(session_dir)
    assert [frame["index"] for frame in frames] == [0, 1, 2, 3]
    assert not (session_dir / frames[1]["file"]).exists()
    for index, matches in ((0, True), (2, False), (3, True)):
        data = (session_dir / frames[index]["file"]).read_bytes()
        assert len(data) == frames[index]["byteSize"]
        assert (_crc(data) == frames[index]["crc32"]) is matches


def test_existing_session_is_not_overwritten(tmp_path: Path) -> None:
    before = _files(generate_synthetic_session(tmp_path, SPEC))
    with pytest.raises(FileExistsError):
        generate_synthetic_session(tmp_path, replace(SPEC, seed=1))
    assert _files(tmp_path / SPEC.session_id) == before


@pytest.mark.parametrize(
    "changes",
    [
        {"session_id": "../escape"},
        {"frame_count": 0},
        {"dys": (182,)},
        {"planned_dy": 0},
        {"content": ()},
        {"base_roi": Rect(0, 20, 270, 540)},
        {"capture_roi": Rect(0, 30, 270, 601)},
        {"missing_indices": frozenset({4})},
        {"missing_indices": frozenset({1}), "corrupt_indices": frozenset({1})},
    ],
)
def test_invalid_spec_writes_nothing(tmp_path: Path, changes: dict) -> None:
    with pytest.raises(ValueError):
        generate_synthetic_session(tmp_path / "out", replace(SPEC, **changes))
    assert not (tmp_path / "out").exists()


def _read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        assert all(info.compress_type == zipfile.ZIP_STORED for info in infos)
        names = [info.filename for info in infos]
        assert len(names) == len(set(names))
        return {name: archive.read(name) for name in names}


@pytest.mark.parametrize("per_part", [4, 500])
def test_single_zip(tmp_path: Path, per_part: int) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    config = StitchConfig(frames_per_part=per_part)
    paths = export_session_to_zips(session_dir, tmp_path / "zips", export_id="e1", config=config)
    assert [path.name for path in paths] == [f"{SPEC.session_id}.zip"]
    entries = _read_zip(paths[0])
    manifest = json.loads(entries.pop("export/part001.json"))
    exported_at = manifest.pop("exportedAt")
    assert exported_at == _frames(session_dir)[-1]["capturedAt"]
    assert manifest == {
        "formatVersion": "0.2",
        "sessionId": SPEC.session_id,
        "exportId": "e1",
        "partNumber": 1,
        "partCount": 1,
        "frameIndexRange": {"start": 0, "end": 4},
    }
    assert entries == _files(session_dir)


def test_split_zip_with_missing_frames(tmp_path: Path) -> None:
    # 最終フレームの欠損でも、範囲は capture.jsonl の最大 index + 1 まで
    spec = replace(SPEC, frame_count=5, missing_indices=frozenset({1, 4}))
    session_dir = generate_synthetic_session(tmp_path, spec)
    config = StitchConfig(frames_per_part=2)
    paths = export_session_to_zips(session_dir, tmp_path / "zips", config=config)
    assert [path.name for path in paths] == [
        f"{spec.session_id}.part{number:03d}.zip" for number in (1, 2, 3)
    ]
    parts = [_read_zip(path) for path in paths]
    assert [set(part) for part in parts] == [
        {"session.json", "capture.jsonl", "export/part001.json", "frames/00000.webp"},
        {"export/part002.json", "frames/00002.webp", "frames/00003.webp"},
        {"export/part003.json"},
    ]
    manifests = [json.loads(part.pop(f"export/part{n:03d}.json")) for n, part in enumerate(parts, 1)]
    assert [manifest["partNumber"] for manifest in manifests] == [1, 2, 3]
    assert {manifest["partCount"] for manifest in manifests} == {3}
    assert {manifest["exportId"] for manifest in manifests} == {"20261221T204600-synthetic"}
    assert {manifest["sessionId"] for manifest in manifests} == {spec.session_id}
    assert [manifest["frameIndexRange"] for manifest in manifests] == [
        {"start": 0, "end": 2},
        {"start": 2, "end": 4},
        {"start": 4, "end": 5},
    ]
    assert {name: data for part in parts for name, data in part.items()} == _files(session_dir)


def test_export_does_not_overwrite_and_is_deterministic(tmp_path: Path) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    first = export_session_to_zips(session_dir, tmp_path / "a")
    second = export_session_to_zips(session_dir, tmp_path / "b")
    assert first[0].read_bytes() == second[0].read_bytes()
    with pytest.raises(FileExistsError):
        export_session_to_zips(session_dir, tmp_path / "a")


@pytest.mark.parametrize("per_part", [500, 2])
def test_export_entries_are_marked_as_unix(tmp_path: Path, per_part: int) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    config = StitchConfig(frames_per_part=per_part)
    for path in export_session_to_zips(session_dir, tmp_path / "zips", config=config):
        with zipfile.ZipFile(path) as archive:
            assert archive.infolist()
            assert all(info.create_system == 3 for info in archive.infolist())


@pytest.mark.parametrize("per_part", [500, 2])
def test_export_includes_adjustments_only_when_requested(tmp_path: Path, per_part: int) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    document = {
        "formatVersion": "0.2",
        "updatedAt": "2026-12-21T21:10:00+09:00",
        "overrides": [
            {
                "fromIndex": 2,
                "toIndex": 3,
                "dy": 182,
                "reason": "test",
                "updatedAt": "2026-12-21T21:10:00+09:00",
            }
        ],
    }
    data = json.dumps(document).encode("utf-8")
    (session_dir / "adjustments.json").write_bytes(data)
    config = StitchConfig(frames_per_part=per_part)

    default = export_session_to_zips(session_dir, tmp_path / "default", config=config)
    assert all("adjustments.json" not in _read_zip(path) for path in default)
    with load_session([default[0]], config=config) as session:
        assert session.adjustments == ()
        assert session.adjustments_source is None

    paths = export_session_to_zips(
        session_dir, tmp_path / "included", config=config, include_adjustments=True
    )
    parts = [_read_zip(path) for path in paths]
    assert parts[0]["adjustments.json"] == data
    assert all("adjustments.json" not in part for part in parts[1:])
    with load_session([paths[0]], config=config) as session:
        assert session.adjustments == (
            AdjustmentOverride(2, 3, 182, "test", "2026-12-21T21:10:00+09:00"),
        )
        assert session.adjustments_source == f"{paths[0].name}:adjustments.json"


def test_export_without_adjustments_file_ignores_include_flag(tmp_path: Path) -> None:
    session_dir = generate_synthetic_session(tmp_path, SPEC)
    paths = export_session_to_zips(session_dir, tmp_path / "zips", include_adjustments=True)
    assert "adjustments.json" not in _read_zip(paths[0])


def test_minimal_sample_fixture() -> None:
    files = _files(SAMPLE_DIR)
    assert set(files) == {
        "session.json", "capture.jsonl", "adjustments.json",
        "frames/00000.webp", "frames/00001.webp", "frames/00002.webp", "frames/00003.webp",
    }  # fmt: skip
    assert sum(map(len, files.values())) < 100_000

    assert json.loads(files["session.json"])["formatVersion"] == "0.2"
    frames = _frames(SAMPLE_DIR)
    assert [frame["imageType"] for frame in frames] == ["full", "full", "full", "captureRoi"]
    for frame in frames:
        data = files[frame["file"]]
        assert (frame["byteSize"], frame["crc32"]) == (len(data), _crc(data))
        with Image.open(io.BytesIO(data)) as image:
            crop = frame["cropRect"]
            assert image.size == (crop["right"] - crop["left"], crop["bottom"] - crop["top"])

    adjustments = json.loads(files["adjustments.json"])
    assert adjustments["formatVersion"] == "0.2"
    (override,) = adjustments["overrides"]
    assert (override["fromIndex"], override["toIndex"], override["dy"]) == (2, 3, 182)


def test_resume_after_writes_pause_and_resume_rows(tmp_path: Path) -> None:
    spec = replace(SPEC, resume_after=frozenset({0, 2}))
    session_dir = generate_synthetic_session(tmp_path, spec)
    rows = _rows(session_dir)
    assert [row.get("index", row.get("event")) for row in rows] == [
        "start", 0, "pause", "resume", 1, 2, "pause", "resume", 3,
    ]  # fmt: skip
    events = [row for row in rows if row["type"] == "event"][1:]
    assert [
        (row["event"], row["reason"], row["lastFrameIndex"], row["detail"]) for row in events
    ] == [
        ("pause", "manual_stop", 0, None),
        ("resume", "user_resume", 0, None),
        ("pause", "manual_stop", 2, None),
        ("resume", "user_resume", 2, None),
    ]
    times = [datetime.fromisoformat(row.get("occurredAt", row.get("capturedAt"))) for row in rows]
    assert all(earlier < later for earlier, later in zip(times, times[1:], strict=False))

    with load_session([session_dir]) as session:
        assert [frame.index for frame in session.frames] == [0, 1, 2, 3]
        assert [(e.event, e.last_frame_index) for e in session.events] == [
            ("start", None),
            ("pause", 0),
            ("resume", 0),
            ("pause", 2),
            ("resume", 2),
        ]


def test_resume_after_changes_only_event_rows(tmp_path: Path) -> None:
    plain = _files(generate_synthetic_session(tmp_path / "plain", SPEC))
    spec = replace(SPEC, resume_after=frozenset({1}))
    resumed = _files(generate_synthetic_session(tmp_path / "resumed", spec))
    log = resumed.pop("capture.jsonl")
    original = plain.pop("capture.jsonl")
    assert resumed == plain
    lines = log.splitlines(keepends=True)
    kept = [line for line in lines if not re.search(rb'"(pause|resume)"', line)]
    assert b"".join(kept) == original
    assert len(lines) == len(kept) + 2


@pytest.mark.parametrize("index", [-1, 3, 4])
def test_resume_after_out_of_range_writes_nothing(tmp_path: Path, index: int) -> None:
    spec = replace(SPEC, resume_after=frozenset({index}))
    with pytest.raises(ValueError, match="resume_after"):
        generate_synthetic_session(tmp_path / "out", spec)
    assert not (tmp_path / "out").exists()
