"""照合キャッシュの単体テスト。入力はすべて合成データ。"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import stitcher.match_cache as match_cache
from stitcher.config import StitchConfig
from stitcher.match_cache import (
    MatchCache,
    compute_match_fingerprint,
    load_match_cache,
    save_match_cache,
)
from stitcher.models import (
    CandidateDy,
    LoadedSession,
    Rect,
    SecurityViolationError,
    TransitionResult,
    ValidationError,
)
from stitcher.overlap import OverlapThresholds
from stitcher.session_loader import load_session
from stitcher.synthetic import SyntheticSpec, generate_synthetic_session

FINGERPRINT = "a" * 64

STEP_RESULT = TransitionResult(
    from_index=0,
    to_index=1,
    dy=182,
    confidence="HIGH",
    score=0.0,
    margin=0.9,
    candidates=(CandidateDy(182, 0.0), CandidateDy(40, 12.5)),
    warnings=("low_margin", "skipped_frame:1"),
)
RESUME_RESULT = TransitionResult(
    from_index=2, to_index=5, dy=None, confidence="FAILED", score=None, margin=None
)


@pytest.fixture(scope="module")
def session(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LoadedSession]:
    directory = generate_synthetic_session(tmp_path_factory.mktemp("cache"), SyntheticSpec())
    with load_session([directory]) as loaded:
        yield loaded


def sample_cache() -> MatchCache:
    cache = MatchCache(FINGERPRINT)
    cache.put("step", 0, 1, 1, STEP_RESULT)
    cache.put("resume", 2, 5, 0, RESUME_RESULT)
    return cache


def saved_document(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    path = tmp_path / "cache.json"
    save_match_cache(sample_cache(), path)
    return path, json.loads(path.read_text(encoding="utf-8"))


def assert_discarded(path: Path) -> None:
    cache, warning = load_match_cache(path, FINGERPRINT)
    assert warning
    assert cache.entries == {}
    assert cache.fingerprint == FINGERPRINT
    assert cache.dirty


# --- fingerprint ---


def test_fingerprint_is_deterministic(session: LoadedSession) -> None:
    first = compute_match_fingerprint(session, StitchConfig())
    assert len(first) == 64
    assert set(first) <= set("0123456789abcdef")
    assert compute_match_fingerprint(session, StitchConfig()) == first
    explicit = OverlapThresholds.from_config(StitchConfig())
    assert compute_match_fingerprint(session, StitchConfig(), explicit) == first
    reordered = replace(session, frames=session.frames[::-1])
    assert compute_match_fingerprint(reordered, StitchConfig()) == first


def test_fingerprint_ignores_output_settings(session: LoadedSession) -> None:
    config = replace(
        StitchConfig(),
        pdf_compression="jpeg",
        pdf_png_predictor=1,
        jpeg_quality=50,
        jpeg_subsampling=2,
        pages_format="png",
        page_target_height_px=1234,
        break_min_gap_px=20,
        date_block_max_height_px=100,
        unjoined_band_height_px=10,
        frames_per_part=2,
        max_zip_total_bytes=1,
    )
    assert compute_match_fingerprint(session, config) == compute_match_fingerprint(
        session, StitchConfig()
    )


def _change_crc(session: LoadedSession) -> LoadedSession:
    first = replace(session.frames[0], crc32="00000000")
    return replace(session, frames=(first, *session.frames[1:]))


def _change_missing(session: LoadedSession) -> LoadedSession:
    return replace(session, missing_indices=frozenset({1}))


def _change_base_roi(session: LoadedSession) -> LoadedSession:
    return replace(session, meta=replace(session.meta, base_roi=Rect(0, 61, 270, 540)))


def _change_planned_dy(session: LoadedSession) -> LoadedSession:
    scroll = replace(session.meta.scroll, planned_dy=183)
    return replace(session, meta=replace(session.meta, scroll=scroll))


def _change_byte_size(session: LoadedSession) -> LoadedSession:
    first = replace(session.frames[0], byte_size=session.frames[0].byte_size + 1)
    return replace(session, frames=(first, *session.frames[1:]))


def _change_crop_rect(session: LoadedSession) -> LoadedSession:
    first = replace(session.frames[0], crop_rect=Rect(0, 0, 270, 599))
    return replace(session, frames=(first, *session.frames[1:]))


def _change_session_id(session: LoadedSession) -> LoadedSession:
    return replace(session, meta=replace(session.meta, session_id="other-session"))


@pytest.mark.parametrize(
    "change",
    [
        _change_crc,
        _change_missing,
        _change_base_roi,
        _change_planned_dy,
        _change_byte_size,
        _change_crop_rect,
        _change_session_id,
    ],
)
def test_fingerprint_changes_with_session(
    session: LoadedSession, change: Callable[[LoadedSession], LoadedSession]
) -> None:
    config = StitchConfig()
    assert compute_match_fingerprint(change(session), config) != compute_match_fingerprint(
        session, config
    )


@pytest.mark.parametrize("name", match_cache._MATCH_CONFIG_FIELDS)
def test_fingerprint_changes_with_match_config(session: LoadedSession, name: str) -> None:
    config = StitchConfig()
    changed = replace(config, **{name: getattr(config, name) + 1})
    assert compute_match_fingerprint(session, changed) != compute_match_fingerprint(session, config)


def test_fingerprint_changes_with_thresholds(session: LoadedSession) -> None:
    config = StitchConfig()
    base = compute_match_fingerprint(session, config)
    thresholds = replace(OverlapThresholds.from_config(config), high_max_score=4.0)
    assert compute_match_fingerprint(session, config, thresholds) != base
    assert compute_match_fingerprint(session, replace(config, high_max_score=4.0)) != base


def test_fingerprint_changes_with_algo_version(
    session: LoadedSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = compute_match_fingerprint(session, StitchConfig())
    monkeypatch.setattr(match_cache, "MATCH_ALGO_VERSION", "2")
    assert compute_match_fingerprint(session, StitchConfig()) != base


# --- get / put ---


def test_get_and_put_count_and_normalize() -> None:
    cache = MatchCache(FINGERPRINT)
    assert cache.get("step", 0, 1, 1) is None
    assert (cache.hits, cache.misses, cache.dirty) == (0, 1, False)

    cache.put("step", 0, 1, 1, replace(STEP_RESULT, preview_file="preview/0.png"))
    assert cache.dirty
    assert cache.get("step", 0, 1, 1) == STEP_RESULT
    assert cache.get("step", 0, 1, 2) is None
    assert cache.get("resume", 0, 1) is None
    assert (cache.hits, cache.misses) == (1, 3)


# --- save / load ---


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "cache.json"
    cache = sample_cache()
    save_match_cache(cache, path)

    loaded, warning = load_match_cache(path, FINGERPRINT)

    assert warning is None
    assert loaded.entries == cache.entries
    assert (loaded.hits, loaded.misses, loaded.dirty) == (0, 0, False)
    assert loaded.get("resume", 2, 5) == RESUME_RESULT
    data = path.read_bytes()
    assert b"\r\n" in data
    assert data.count(b"\n") == data.count(b"\r\n")
    assert [entry["mode"] for entry in json.loads(data)["entries"]] == ["resume", "step"]
    assert list(path.parent.iterdir()) == [path]


def test_missing_file_gives_empty_cache(tmp_path: Path) -> None:
    cache, warning = load_match_cache(tmp_path / "none.json", FINGERPRINT)
    assert warning is None
    assert cache.entries == {}
    assert not cache.dirty


def test_failed_save_keeps_old_file_and_removes_temporary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "cache.json"
    path.write_bytes(b"old")

    def fail(source: Path, destination: Path) -> None:
        raise OSError("replace failed")

    monkeypatch.setattr(match_cache.os, "replace", fail)
    with pytest.raises(OSError, match="replace failed"):
        save_match_cache(sample_cache(), path)

    assert path.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{",
        b"\xff\xfe",
        b"[]",
        b"null",
        b"[" * 100_000,
    ],
    ids=["empty", "truncated", "not_utf8", "list", "null", "too_deep"],
)
def test_unreadable_content_is_discarded(tmp_path: Path, data: bytes) -> None:
    path = tmp_path / "cache.json"
    path.write_bytes(data)
    assert_discarded(path)


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_constant_is_discarded(tmp_path: Path, constant: str) -> None:
    path, _ = saved_document(tmp_path)
    text = path.read_text(encoding="utf-8").replace('"margin": 0.9', f'"margin": {constant}')
    assert constant in text
    path.write_text(text, encoding="utf-8")
    assert_discarded(path)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("cacheFormatVersion", "0"),
        ("matchAlgoVersion", "0"),
        ("fingerprint", "b" * 64),
        ("entries", {}),
        ("entries", [None]),
    ],
)
def test_broken_header_is_discarded(tmp_path: Path, key: str, value: object) -> None:
    path, document = saved_document(tmp_path)
    document[key] = value
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)


# entries[0] は resume、entries[1] は step
@pytest.mark.parametrize(
    ("position", "key", "value"),
    [
        (1, "mode", "other"),
        (1, "mode", []),
        (1, "fromIndex", True),
        (1, "fromIndex", -1),
        (1, "toIndex", 1.0),
        (1, "steps", -1),
        (1, "steps", 0),
        (0, "steps", 1),
        (1, "confidence", "MEDIUM"),
        (1, "dy", 1.5),
        (1, "dy", False),
        (1, "score", "0"),
        (1, "score", True),
        (1, "margin", 10**400),
        (1, "candidates", {}),
        (1, "candidates", [[1, 2.0]]),
        (1, "candidates", [{"dy": True, "score": 0.0}]),
        (1, "candidates", [{"dy": 1, "score": None}]),
        (1, "candidates", [{"dy": 1}]),
        (1, "warnings", "low_margin"),
        (1, "warnings", [1]),
    ],
)
def test_broken_entry_is_discarded(tmp_path: Path, position: int, key: str, value: object) -> None:
    path, document = saved_document(tmp_path)
    document["entries"][position][key] = value
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)


def test_entry_without_required_key_is_discarded(tmp_path: Path) -> None:
    path, document = saved_document(tmp_path)
    del document["entries"][0]["dy"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)


def test_duplicate_key_is_discarded(tmp_path: Path) -> None:
    path, document = saved_document(tmp_path)
    document["entries"].append(document["entries"][0])
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)


@pytest.mark.parametrize("target_exists", [True, False])
def test_symlink_is_rejected(tmp_path: Path, target_exists: bool) -> None:
    target = tmp_path / "target.json"
    if target_exists:
        target.write_bytes(b"keep")
    link = tmp_path / "cache.json"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("シンボリックリンクを作れない環境")

    with pytest.raises(SecurityViolationError):
        load_match_cache(link, FINGERPRINT)
    with pytest.raises(SecurityViolationError):
        save_match_cache(sample_cache(), link)
    assert target.exists() == target_exists
    if target_exists:
        assert target.read_bytes() == b"keep"


def test_directory_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        load_match_cache(tmp_path, FINGERPRINT)
    with pytest.raises(ValidationError):
        save_match_cache(sample_cache(), tmp_path)


def test_fingerprint_changes_with_runtime_version(
    session: LoadedSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = compute_match_fingerprint(session, StitchConfig())
    monkeypatch.setattr(match_cache.np, "__version__", "0.0.0-test")
    assert compute_match_fingerprint(session, StitchConfig()) != before
    monkeypatch.undo()
    monkeypatch.setattr(match_cache.Image, "__version__", "0.0.0-test")
    assert compute_match_fingerprint(session, StitchConfig()) != before


@pytest.mark.parametrize(
    ("position", "updates"),
    [
        (1, {"confidence": "HIGH", "dy": None}),
        (0, {"confidence": "FAILED", "dy": 10}),
        (1, {"dy": -5}),
        (1, {"dy": 480}),
        (1, {"candidates": [{"dy": -480, "score": 0.0}]}),
        (1, {"candidates": [{"dy": 480, "score": 0.0}]}),
        (1, {"warnings": ["\ud800"]}),
    ],
)
def test_semantically_invalid_entry_is_discarded(
    tmp_path: Path, position: int, updates: dict[str, Any]
) -> None:
    path, document = saved_document(tmp_path)
    document["entries"][position].update(updates)
    document["entriesSha256"] = match_cache._entries_sha256(document["entries"])
    path.write_text(json.dumps(document), encoding="utf-8")
    cache, warning = load_match_cache(path, FINGERPRINT, roi_height=480)
    assert warning
    assert cache.entries == {}
    assert cache.dirty


def test_tampered_entries_hash_is_discarded(tmp_path: Path) -> None:
    path, document = saved_document(tmp_path)
    document["entries"][1]["score"] = 123.45
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)
    del document["entriesSha256"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert_discarded(path)
