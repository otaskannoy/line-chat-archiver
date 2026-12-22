"""adjustments.json の読み込みと検証のテスト。"""

from __future__ import annotations

import json
import re

import pytest

from stitcher.adjustments import load_adjustments, parse_adjustments_bytes
from stitcher.config import StitchConfig
from stitcher.models import AdjustmentOverride, ValidationError

VALID = frozenset(range(30))
HEIGHT = 1920
STAMP = "2026-12-21T21:10:00+09:00"


def entry(from_index, to_index, dy=700, **extra):
    return {
        "fromIndex": from_index,
        "toIndex": to_index,
        "dy": dy,
        "reason": "manual",
        "updatedAt": STAMP,
        **extra,
    }


def document(*overrides, **top):
    return {
        "formatVersion": "0.2",
        "updatedAt": STAMP,
        "overrides": list(overrides),
        **top,
    }


def encode(value) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def parse(*overrides, valid=VALID, height=HEIGHT):
    return parse_adjustments_bytes(encode(document(*overrides)), valid, height)


def pairs(overrides):
    return [(o.from_index, o.to_index) for o in overrides]


def assert_error(overrides, index, pair, valid=VALID):
    with pytest.raises(ValidationError) as info:
        parse(*overrides, valid=valid)
    message = str(info.value)
    assert "<bytes>" in message
    assert f"overrides[{index}] ({pair[0]}, {pair[1]})" in message


# --- 正常系 ---


def test_adjacent_and_connected_pairs():
    overrides, warnings = parse(entry(12, 13, 742), entry(13, 14, 700))
    assert overrides == [
        AdjustmentOverride(12, 13, 742, "manual", STAMP),
        AdjustmentOverride(13, 14, 700, "manual", STAMP),
    ]
    assert warnings == []


def test_skip_connection():
    overrides, warnings = parse(entry(20, 22, 1460))
    assert pairs(overrides) == [(20, 22)]
    assert warnings == []


def test_zero_dy_is_valid():
    overrides, warnings = parse(entry(12, 13, 0), entry(13, 14))
    assert overrides[0].dy == 0
    assert warnings == []


def test_empty_overrides():
    assert parse() == ([], [])


def test_file_order_is_preserved():
    overrides, _ = parse(entry(20, 22), entry(3, 4), entry(12, 13))
    assert pairs(overrides) == [(20, 22), (3, 4), (12, 13)]


# --- 警告 ---


@pytest.mark.parametrize("dy", [HEIGHT, HEIGHT + 1])
def test_large_dy_warns(dy):
    overrides, warnings = parse(entry(1, 2), entry(12, 13, dy))
    assert overrides[1].dy == dy
    assert len(warnings) == 1
    assert "overrides[1] (12, 13)" in warnings[0]
    assert f"dy={dy}" in warnings[0]
    assert f"base_roi_height={HEIGHT}" in warnings[0]


def test_dy_just_below_height_does_not_warn():
    assert parse(entry(12, 13, HEIGHT - 1))[1] == []


# --- 異常系: 区間・参照 ---


@pytest.mark.parametrize("pair", [(12, 12), (13, 12)])
def test_to_index_not_greater(pair):
    assert_error([entry(1, 2), entry(*pair)], 1, pair)


@pytest.mark.parametrize("pair", [(99, 100), (99, 101), (5, 99)])
def test_index_not_in_capture(pair):
    assert_error([entry(1, 2), entry(*pair)], 1, pair)


@pytest.mark.parametrize("missing", [12, 13])
def test_one_side_not_in_capture(missing):
    assert_error([entry(12, 13)], 0, (12, 13), valid=VALID - {missing})


@pytest.mark.parametrize(
    "first, second",
    [
        ((12, 13), (12, 13)),
        ((20, 22), (21, 22)),
        ((20, 22), (20, 21)),
        ((21, 22), (20, 22)),
        ((10, 15), (12, 13)),
        ((12, 13), (10, 15)),
    ],
)
def test_overlapping_intervals(first, second):
    assert_error([entry(*first), entry(*second)], 1, second)


# --- 異常系: dy・キー・型 ---


@pytest.mark.parametrize("dy", [-1, 1.5, 700.0, "700", True, False, None])
def test_invalid_dy(dy):
    assert_error([entry(1, 2), entry(12, 13, dy)], 1, (12, 13))


@pytest.mark.parametrize("key", ["fromIndex", "toIndex", "dy", "reason", "updatedAt"])
def test_missing_item_key(key):
    item = entry(12, 13)
    del item[key]
    pair = ("?" if key == "fromIndex" else 12, "?" if key == "toIndex" else 13)
    assert_error([item], 0, pair)


@pytest.mark.parametrize(
    "key, value",
    [
        ("fromIndex", True),
        ("fromIndex", "12"),
        ("toIndex", 13.0),
        ("reason", None),
        ("updatedAt", 0),
    ],
)
def test_wrong_item_type(key, value):
    item = entry(12, 13)
    item[key] = value
    assert_error([item], 0, (item["fromIndex"], item["toIndex"]))


@pytest.mark.parametrize("item", [None, 1, "x", []])
def test_item_is_not_object(item):
    with pytest.raises(ValidationError, match=re.escape("overrides[0]")):
        parse(item)


# --- 異常系: トップレベル ---


def without(key):
    value = document()
    del value[key]
    return encode(value)


@pytest.mark.parametrize(
    "data",
    [
        b"\xff\xfe",
        b"{",
        b"",
        b"[" * 100_000,
        b"[]",
        b"null",
        encode(document(formatVersion="0.1")),
        encode(document(formatVersion=0.2)),
        encode(document(updatedAt=None)),
        encode(document(overrides={})),
        without("formatVersion"),
        without("updatedAt"),
        without("overrides"),
    ],
)
def test_invalid_document(data):
    with pytest.raises(ValidationError, match="archive.zip"):
        parse_adjustments_bytes(data, VALID, HEIGHT, source="archive.zip")


@pytest.mark.parametrize("height", [0, -1, True, 1920.0, None])
def test_invalid_base_roi_height(height):
    with pytest.raises(ValidationError, match="<bytes>"):
        parse(height=height)


# --- ファイル読み込み ---


def test_load_matches_parse(tmp_path):
    data = encode(document(entry(20, 22, HEIGHT), entry(3, 4)))
    path = tmp_path / "adjustments.json"
    path.write_bytes(data)

    loaded = load_adjustments(path, VALID, HEIGHT)
    parsed = parse_adjustments_bytes(data, VALID, HEIGHT, source=str(path))

    assert loaded == parsed
    assert str(path) in loaded[1][0]


def test_load_error_includes_path(tmp_path):
    path = tmp_path / "adjustments.json"
    path.write_bytes(b"{")
    with pytest.raises(ValidationError, match=re.escape(str(path))):
        load_adjustments(path, VALID, HEIGHT)


# --- formatVersion の指定 ---


def test_format_version_argument(tmp_path):
    data = encode(document(entry(1, 2), formatVersion="9.9"))
    path = tmp_path / "adjustments.json"
    path.write_bytes(data)

    for result in (
        parse_adjustments_bytes(data, VALID, HEIGHT, format_version="9.9"),
        load_adjustments(path, VALID, HEIGHT, format_version="9.9"),
    ):
        assert pairs(result[0]) == [(1, 2)]
    with pytest.raises(ValidationError, match="formatVersion"):
        parse_adjustments_bytes(data, VALID, HEIGHT)
    with pytest.raises(ValidationError, match="9.9"):
        load_adjustments(path, VALID, HEIGHT)


def test_default_format_version_comes_from_config(monkeypatch):
    monkeypatch.setattr(
        "stitcher.adjustments.StitchConfig", lambda: StitchConfig(format_version="9.9")
    )
    data = encode(document(formatVersion="9.9"))
    assert parse_adjustments_bytes(data, VALID, HEIGHT) == ([], [])
