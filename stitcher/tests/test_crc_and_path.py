"""CRC-32 計算と frame の file パス検証のテスト。"""

from __future__ import annotations

import pytest

from stitcher.crc_and_path import (
    compute_crc32_bytes,
    compute_crc32_file,
    ensure_not_symlink,
    validate_frame_path,
)
from stitcher.models import SecurityViolationError, ValidationError

# --- compute_crc32_bytes ---


@pytest.mark.parametrize(
    "data, expected",
    [
        (b"123456789", "cbf43926"),
        (b"", "00000000"),
        (b"\x00", "d202ef8d"),
    ],
)
def test_crc32_bytes(data, expected):
    assert compute_crc32_bytes(data) == expected


def test_crc32_bytes_is_zero_padded():
    result = compute_crc32_bytes(b"33")  # 最上位桁が 0 になる入力
    assert result == "0a6216d9"
    assert len(result) == 8


# --- compute_crc32_file ---


@pytest.mark.parametrize("size", [0, 9, 65536, 200 * 1024])
def test_crc32_file_matches_bytes(tmp_path, size):
    data = (bytes(range(256)) * (size // 256 + 1))[:size]
    path = tmp_path / "data.bin"
    path.write_bytes(data)
    assert compute_crc32_file(path) == compute_crc32_bytes(data)


def test_crc32_file_not_found(tmp_path):
    with pytest.raises(OSError):
        compute_crc32_file(tmp_path / "none.bin")


# --- validate_frame_path ---


@pytest.mark.parametrize("image_format, ext", [("WEBP_LOSSLESS", "webp"), ("PNG", "png")])
@pytest.mark.parametrize("index, digits", [(0, "00000"), (12345, "12345"), (100000, "100000")])
def test_valid_frame_path(index, digits, image_format, ext):
    assert validate_frame_path(f"frames/{digits}.{ext}", index, image_format) is None


@pytest.mark.parametrize(
    "file",
    [
        "",
        "/frames/00000.webp",
        "../frames/00000.webp",
        "frames/../00000.webp",
        "frames\\00000.webp",
        "C:/frames/00000.webp",
        "C:\\frames\\00000.webp",
        "frames/00000.webp\n",
        "frames/0000.webp",
        "frames/０００００.webp",
        "frames/00000.jpg",
        "frames/00000.WEBP",
        "frames/sub/00000.webp",
        "other/00000.webp",
        "00000.webp",
    ],
)
def test_invalid_frame_path_format(file):
    with pytest.raises(SecurityViolationError):
        validate_frame_path(file, 0, "WEBP_LOSSLESS")


@pytest.mark.parametrize(
    "file, index",
    [
        ("frames/00001.webp", 0),
        ("frames/000000.webp", 0),
        ("frames/000001.webp", 1),
        ("frames/00001.webp", -1),
        ("frames/00001.webp", True),
        ("frames/00000.webp", False),
        ("frames/00001.webp", 1.0),
    ],
)
def test_frame_index_mismatch(file, index):
    with pytest.raises(ValidationError):
        validate_frame_path(file, index, "WEBP_LOSSLESS")


@pytest.mark.parametrize(
    "file, image_format", [("frames/00000.png", "WEBP_LOSSLESS"), ("frames/00000.webp", "PNG")]
)
def test_frame_extension_mismatch(file, image_format):
    with pytest.raises(ValidationError):
        validate_frame_path(file, 0, image_format)


# --- ensure_not_symlink ---


def test_regular_and_missing_paths_pass(tmp_path):
    path = tmp_path / "file"
    path.write_bytes(b"x")
    ensure_not_symlink(path)
    ensure_not_symlink(tmp_path)
    ensure_not_symlink(tmp_path / "none")


@pytest.mark.parametrize("exists", [True, False])
def test_symlink_is_rejected(tmp_path, exists):
    target = tmp_path / "target"
    if exists:
        target.write_bytes(b"x")
    link = tmp_path / "link"
    link.symlink_to(target)
    with pytest.raises(SecurityViolationError):
        ensure_not_symlink(link)
