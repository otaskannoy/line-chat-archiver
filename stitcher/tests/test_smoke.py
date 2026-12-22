from __future__ import annotations

import dataclasses
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

from stitcher import models
from stitcher.cli import build_parser
from stitcher.config import StitchConfig
from stitcher.models import (
    DeviceInfo,
    FrameRecord,
    LoadedSession,
    Rect,
    ScrollConfig,
    SecurityViolationError,
    SessionMeta,
    StitcherError,
    ValidationError,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("module", "names"),
    [
        (
            "crc_and_path",
            ["compute_crc32_bytes", "compute_crc32_file", "validate_frame_path", "ensure_not_symlink"],
        ),
        ("adjustments", ["load_adjustments"]),
        ("session_loader", ["load_session"]),
        ("synthetic", ["SyntheticSpec", "generate_synthetic_session", "export_session_to_zips"]),
    ],
)
def test_public_api_is_importable(module: str, names: list[str]) -> None:
    imported = importlib.import_module(f"stitcher.{module}")
    for name in names:
        assert callable(getattr(imported, name))


@pytest.mark.parametrize(
    "name",
    [
        "Rect",
        "DeviceInfo",
        "ScrollConfig",
        "SessionMeta",
        "FrameRecord",
        "EventRecord",
        "ExportManifest",
        "AdjustmentOverride",
        "CandidateDy",
        "TransitionResult",
        "PageSpan",
        "StitchSummary",
        "StitchReport",
        "LoadedSession",
    ],
)
def test_models_are_frozen_dataclasses(name: str) -> None:
    cls = getattr(models, name)
    assert dataclasses.is_dataclass(cls)
    assert cls.__dataclass_params__.frozen


def test_config_defaults_and_immutability() -> None:
    config = StitchConfig()
    assert config.max_zip_entry_bytes == 67_108_864
    assert config.max_zip_total_bytes == 2_147_483_648
    assert config.frames_per_part == 500
    assert config.pdf_compression == "lossless"
    with pytest.raises(dataclasses.FrozenInstanceError):
        config.frames_per_part = 1  # type: ignore[misc]


def test_image_format_extensions_and_error_hierarchy() -> None:
    assert dict(models.IMAGE_FORMAT_EXTENSIONS) == {"WEBP_LOSSLESS": ".webp", "PNG": ".png"}
    assert issubclass(ValidationError, StitcherError)
    assert issubclass(SecurityViolationError, StitcherError)


def test_rect_accepts_half_open_interval() -> None:
    rect = Rect(0, 240, 1080, 2160)
    assert (rect.width, rect.height) == (1080, 1920)


@pytest.mark.parametrize(
    "values",
    [
        (10, 0, 10, 5),
        (0, 5, 10, 5),
        (11, 0, 10, 5),
        (0, 6, 10, 5),
        (-1, 0, 10, 5),
        (0, -1, 10, 5),
        (0, 0, 10.0, 5),
        (False, 0, 10, 5),
    ],
)
def test_rect_rejects_invalid_values(values: tuple) -> None:
    with pytest.raises(ValidationError):
        Rect(*values)


def _loaded_session(closed: list[bool]) -> LoadedSession:
    roi = Rect(0, 0, 10, 20)
    meta = SessionMeta(
        format_version="0.2",
        session_id="test",
        created_at="2026-12-21T20:30:00+09:00",
        direction="down",
        device=DeviceInfo(10, 20, 420),
        base_roi=roi,
        capture_roi=roi,
        scroll=ScrollConfig(5, 15, 5, 7, 400, 120, 900, 8),
        image_format="PNG",
    )
    frames = tuple(
        FrameRecord(
            index=i,
            file=f"frames/{i:05d}.png",
            byte_size=1,
            crc32="00000000",
            captured_at="2026-12-21T20:30:01+09:00",
            status="ok",
            image_type="full",
            crop_rect=roi,
        )
        for i in range(2)
    )
    return LoadedSession(
        meta=meta,
        frames=frames,
        events=(),
        frame_reader=lambda record: record.file.encode(),
        closer=lambda: closed.append(True),
        missing_indices=frozenset({1}),
    )


def test_loaded_session_reads_and_closes_once() -> None:
    closed: list[bool] = []
    with _loaded_session(closed) as session:
        assert session.read_frame_bytes(0) == b"frames/00000.png"
        with pytest.raises(ValidationError):
            session.read_frame_bytes(1)  # 欠損
        with pytest.raises(ValidationError):
            session.read_frame_bytes(2)  # 未記録
        assert closed == []
    session.close()
    assert closed == [True]
    with pytest.raises(ValueError):
        session.read_frame_bytes(0)


def test_cli_parses_all_options() -> None:
    args = build_parser().parse_args(
        [
            "s.part001.zip", "s.part002.zip", "-o", "out.pdf",
            "--adjustments", "a.json", "--report", "r.json", "--seam-previews", "seams",
            "--pages-dir", "pages", "--pages-format", "png", "--pdf-compression", "jpeg",
        ]
    )  # fmt: skip
    assert args.input_path == Path("s.part001.zip")
    assert args.extra_part_zips == [Path("s.part002.zip")]
    assert args.output == Path("out.pdf")
    assert args.adjustments == Path("a.json")
    assert args.report == Path("r.json")
    assert args.seam_previews == Path("seams")
    assert args.pages_dir == Path("pages")
    assert (args.pages_format, args.pdf_compression) == ("png", "jpeg")


def test_module_help_from_repo_root() -> None:
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "stitcher", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    for flag in (
        "-o",
        "--adjustments",
        "--report",
        "--seam-previews",
        "--pages-dir",
        "--pages-format",
        "--pdf-compression",
    ):
        assert flag in result.stdout
