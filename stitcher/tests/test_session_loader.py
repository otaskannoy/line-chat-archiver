"""session_loader のテスト。入力はすべて合成ダミーデータ。"""

from __future__ import annotations

import io
import json
import shutil
import struct
import warnings
import zipfile
from pathlib import Path

import pytest

from stitcher.config import StitchConfig
from stitcher.models import SecurityViolationError, ValidationError
from stitcher.session_loader import load_session
from stitcher.synthetic import (
    SyntheticSpec,
    export_session_to_zips,
    generate_synthetic_session,
)

SPEC = SyntheticSpec(frame_count=5)
SPLIT = StitchConfig(frames_per_part=2)
STAMP = "2026-12-21T21:10:00+09:00"


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return generate_synthetic_session(tmp_path_factory.mktemp("template"), SPEC)


@pytest.fixture
def session(template, tmp_path):
    return Path(shutil.copytree(template, tmp_path / template.name))


@pytest.fixture
def single_zip(session, tmp_path):
    return export_session_to_zips(session, tmp_path / "single")[0]


@pytest.fixture
def parts(session, tmp_path):
    return export_session_to_zips(session, tmp_path / "split", config=SPLIT)


def capture_lines(session):
    return (session / "capture.jsonl").read_bytes().splitlines()


def write_lines(session, lines):
    (session / "capture.jsonl").write_bytes(b"".join(line + b"\r\n" for line in lines))


def edit_json(path, mutate):
    value = json.loads(path.read_bytes())
    mutate(value)
    path.write_text(json.dumps(value), encoding="utf-8")


def read_zip(path):
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, archive.read(info)) for info in archive.infolist()]


def write_zip(path, entries, compression=zipfile.ZIP_STORED):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # 重複名のテスト用
        with zipfile.ZipFile(path, "w", compression) as archive:
            for name, data in entries:
                archive.writestr(name, data)


def edit_manifest(path, **changes):
    entries = []
    for name, data in read_zip(path):
        if name.startswith("export/"):
            data = json.dumps({**json.loads(data), **changes}).encode()
        entries.append((name, data))
    write_zip(path, entries)


def adjustments(dy, from_index=0, to_index=1):
    return json.dumps(
        {
            "formatVersion": "0.2",
            "updatedAt": STAMP,
            "overrides": [
                {
                    "fromIndex": from_index,
                    "toIndex": to_index,
                    "dy": dy,
                    "reason": "test",
                    "updatedAt": STAMP,
                }
            ],
        }
    ).encode()


def assert_complete(loaded, session):
    assert loaded.meta.session_id == SPEC.session_id
    assert [f.index for f in loaded.frames] == [0, 1, 2, 3, 4]
    assert loaded.missing_indices == frozenset()
    for frame in loaded.frames:
        assert loaded.read_frame_bytes(frame.index) == (session / frame.file).read_bytes()


# --- フォルダ ---


def test_folder(session):
    with load_session([session]) as loaded:
        assert_complete(loaded, session)
        assert [f.image_type for f in loaded.frames] == ["full"] * 3 + ["captureRoi"] * 2
        assert loaded.meta.base_roi == SPEC.base_roi
        assert loaded.events[0].event == "start"
        assert loaded.manifests == ()
        assert loaded.adjustments == ()
        assert loaded.adjustments_source is None
        assert loaded.warnings == ()
    with pytest.raises(ValueError):
        loaded.read_frame_bytes(0)


@pytest.mark.parametrize("tail", [b'{"type": "fra', b'{"detail": "\xe3\x81'])
def test_incomplete_last_line(session, tail):
    path = session / "capture.jsonl"
    path.write_bytes(path.read_bytes() + tail)
    with load_session([session]) as loaded:
        assert len(loaded.frames) == 5
        assert len(loaded.warnings) == 1


def test_broken_middle_line(session):
    lines = capture_lines(session)
    write_lines(session, [*lines[:2], b"{", *lines[2:]])
    with pytest.raises(ValidationError):
        load_session([session])


def test_frames_are_sorted_and_blank_lines_ignored(session):
    lines = capture_lines(session)
    write_lines(session, [b"", *reversed(lines), b""])
    with load_session([session]) as loaded:
        assert [f.index for f in loaded.frames] == [0, 1, 2, 3, 4]


def test_duplicate_index(session):
    lines = capture_lines(session)
    write_lines(session, [*lines, lines[-1]])
    with pytest.raises(ValidationError):
        load_session([session])


@pytest.mark.parametrize(
    "key, value",
    [
        ("index", True),
        ("byteSize", -1),
        ("crc32", "ABCDEF12"),
        ("status", "error"),
        ("imageType", "other"),
        ("capturedAt", None),
        ("cropRect", {"left": 0, "top": 0, "right": 271, "bottom": 600}),
    ],
)
def test_invalid_frame_row(session, key, value):
    lines = capture_lines(session)
    row = {**json.loads(lines[1]), key: value}
    write_lines(session, [lines[0], json.dumps(row).encode(), *lines[2:]])
    with pytest.raises(ValidationError):
        load_session([session])


def test_dangerous_file_path(session):
    lines = capture_lines(session)
    row = {**json.loads(lines[1]), "file": "../00000.webp"}
    write_lines(session, [lines[0], json.dumps(row).encode(), *lines[2:]])
    with pytest.raises(SecurityViolationError):
        load_session([session])


@pytest.mark.parametrize(
    "changes",
    [{"reason": "manual_stop"}, {"event": "stop"}, {"detail": 1}, {"lastFrameIndex": -1}],
)
def test_invalid_event_row(session, changes):
    lines = capture_lines(session)
    row = {**json.loads(lines[0]), **changes}
    write_lines(session, [json.dumps(row).encode(), *lines[1:]])
    with pytest.raises(ValidationError):
        load_session([session])


@pytest.mark.parametrize(
    "mutate",
    [
        lambda v: v.update(formatVersion="0.1"),
        lambda v: v.update(direction="up"),
        lambda v: v.update(imageFormat="JPEG"),
        lambda v: v.pop("sessionId"),
        lambda v: v["device"].update(widthPx=True),
        lambda v: v["baseRoi"].update(bottom=601),
        lambda v: v["scroll"].update(plannedDy=0),
    ],
)
def test_invalid_session_json(session, mutate):
    edit_json(session / "session.json", mutate)
    with pytest.raises(ValidationError):
        load_session([session])


def test_missing_and_corrupt_frames(session):
    (session / "frames/00001.webp").unlink()
    corrupt = session / "frames/00002.webp"
    data = corrupt.read_bytes()
    corrupt.write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))
    short = session / "frames/00003.webp"
    short.write_bytes(short.read_bytes()[:-1])
    with load_session([session]) as loaded:
        assert loaded.missing_indices == {1, 2, 3}
        assert len(loaded.warnings) == 3
        for index in (1, 2, 3):
            with pytest.raises(ValidationError):
                loaded.read_frame_bytes(index)


@pytest.mark.parametrize(
    "target",
    ["", "frames", "frames/00001.webp", "session.json", "capture.jsonl",
     "adjustments.json", "export"],
)
def test_folder_symlink(session, tmp_path, target):
    path = session / target if target else session
    if target in ("adjustments.json", "export"):
        path.symlink_to(tmp_path / "nowhere")
    else:
        moved = tmp_path / "moved"
        path.rename(moved)
        path.symlink_to(moved)
    with pytest.raises(SecurityViolationError):
        load_session([session])


@pytest.mark.parametrize("name", ["none", "note.txt"])
def test_invalid_input(tmp_path, name):
    path = tmp_path / name
    if name == "note.txt":
        path.write_text("x")
    with pytest.raises(ValidationError):
        load_session([path])


def test_empty_and_mixed_inputs(session, single_zip):
    for inputs in ([], [session, single_zip]):
        with pytest.raises(ValidationError):
            load_session(inputs)


# --- ZIP 正常系 ---


def test_single_zip(session, single_zip):
    with load_session([single_zip]) as loaded:
        assert_complete(loaded, session)
        assert [m.part_number for m in loaded.manifests] == [1]
        assert loaded.manifests[0].frame_index_range == range(0, 5)


@pytest.mark.parametrize("select", [slice(0, 1), slice(1, 2), slice(None, None, -1)])
def test_split_zip(session, parts, select):
    assert len(parts) == 3
    with load_session(parts[select]) as loaded:
        assert_complete(loaded, session)
        assert [m.part_number for m in loaded.manifests] == [1, 2, 3]


def test_zip_missing_frame_and_directory_entries(session, single_zip):
    entries = [e for e in read_zip(single_zip) if e[0] != "frames/00001.webp"]
    write_zip(single_zip, [("frames/", b""), ("export/", b""), *entries])
    with load_session([single_zip]) as loaded:
        assert loaded.missing_indices == {1}


def test_extracted_folder_with_manifests(parts, tmp_path):
    out = tmp_path / "out"
    for part in parts:
        with zipfile.ZipFile(part) as archive:
            archive.extractall(out)
    with load_session([out]) as loaded:
        assert len(loaded.manifests) == 3
        assert loaded.missing_indices == frozenset()
    (out / "export/part002.json").unlink()
    with pytest.raises(ValidationError):
        load_session([out])


# --- マニフェスト ---


def test_part_lack(parts):
    parts[1].unlink()
    with pytest.raises(ValidationError):
        load_session([parts[0]])


def test_part_given_twice(parts):
    with pytest.raises(ValidationError):
        load_session([*parts, parts[1]])


@pytest.mark.parametrize(
    "changes",
    [
        {"partNumber": 1},
        {"partNumber": 4},
        {"partNumber": True},
        {"partCount": 4},
        {"exportId": "old-export"},
        {"sessionId": "other"},
        {"formatVersion": "0.1"},
        {"frameIndexRange": {"start": 3, "end": 4}},
        {"frameIndexRange": {"start": 2, "end": 5}},
        {"frameIndexRange": {"start": 4, "end": 2}},
    ],
)
def test_invalid_manifest(parts, changes):
    edit_manifest(parts[1], **changes)
    with pytest.raises(ValidationError):
        load_session([parts[0]])


@pytest.mark.parametrize("count", [2, 4, 10**12])
def test_extra_or_lacking_part_count(parts, count):
    for part in parts:
        edit_manifest(part, partCount=count)
    with pytest.raises(ValidationError):
        load_session([parts[0]])


def test_range_gap(parts):
    # パート 2 の画像を除くことで、範囲の隙間だけを検出させる
    write_zip(parts[1], [e for e in read_zip(parts[1]) if not e[0].startswith("frames/")])
    edit_manifest(parts[1], frameIndexRange={"start": 2, "end": 3})
    with pytest.raises(ValidationError, match="隙間"):
        load_session([parts[0]])


def test_zip_without_manifest(single_zip):
    write_zip(single_zip, [e for e in read_zip(single_zip) if not e[0].startswith("export/")])
    with pytest.raises(ValidationError):
        load_session([single_zip])


@pytest.mark.parametrize("name", ["session.json", "frames/00000.webp"])
def test_entry_duplicated_across_parts(parts, name):
    extra = dict(read_zip(parts[0]))[name]
    write_zip(parts[1], [*read_zip(parts[1]), (name, extra)])
    with pytest.raises(ValidationError):
        load_session([parts[0]])


# --- ZIP 安全対策 ---


@pytest.mark.parametrize(
    "name", ["../evil", "frames/../../evil", "/session.json", "frames\\00009.webp",
             "C:/evil", "session.json\n"]
)
def test_dangerous_entry_name(single_zip, name):
    write_zip(single_zip, [*read_zip(single_zip), (name, b"x")])
    with pytest.raises(SecurityViolationError):
        load_session([single_zip])


@pytest.mark.parametrize("name", ["evil.txt", "other/", "frames/1.webp"])
def test_not_whitelisted_entry(single_zip, name):
    write_zip(single_zip, [*read_zip(single_zip), (name, b"")])
    with pytest.raises(ValidationError, match="展開してセッションフォルダとして指定してください"):
        load_session([single_zip])


def test_recompressed_zip(single_zip):
    entries = [(f"{SPEC.session_id}/{n}", d) for n, d in read_zip(single_zip)]
    write_zip(single_zip, entries, zipfile.ZIP_DEFLATED)
    with pytest.raises(ValidationError, match="展開してセッションフォルダとして指定してください"):
        load_session([single_zip])


def test_deflated_zip(single_zip):
    write_zip(single_zip, read_zip(single_zip), zipfile.ZIP_DEFLATED)
    with pytest.raises(SecurityViolationError):
        load_session([single_zip])


def test_symlink_entry(single_zip):
    link = zipfile.ZipInfo("frames/00009.webp")
    link.create_system = 3
    link.external_attr = 0o120777 << 16
    with zipfile.ZipFile(single_zip, "a") as archive:
        archive.writestr(link, "target")
    with pytest.raises(SecurityViolationError):
        load_session([single_zip])


def test_duplicate_entry(single_zip):
    entries = read_zip(single_zip)
    write_zip(single_zip, [*entries, entries[0]])
    with pytest.raises(ValidationError):
        load_session([single_zip])


def test_size_limits(single_zip):
    sizes = [len(data) for _, data in read_zip(single_zip)]
    exact = StitchConfig(max_zip_entry_bytes=max(sizes), max_zip_total_bytes=sum(sizes))
    load_session([single_zip], config=exact).close()
    for config in (
        StitchConfig(max_zip_entry_bytes=max(sizes) - 1),
        StitchConfig(max_zip_total_bytes=sum(sizes) - 1),
    ):
        with pytest.raises(SecurityViolationError):
            load_session([single_zip], config=config)


def patch_sizes(path, name, compressed, uncompressed):
    """中央ディレクトリのサイズだけを書き換える。"""
    data = bytearray(path.read_bytes())
    header = data.rfind(name.encode()) - 46
    assert data[header : header + 4] == b"PK\x01\x02"
    struct.pack_into("<II", data, header + 20, compressed, uncompressed)
    path.write_bytes(data)


@pytest.mark.parametrize(
    "compressed, uncompressed, error",
    [
        (100, 10, SecurityViolationError),  # 圧縮後と展開後の矛盾
        (10, 10, ValidationError),  # 実データより小さい値への詐称
    ],
)
def test_spoofed_size(single_zip, compressed, uncompressed, error):
    patch_sizes(single_zip, "session.json", compressed, uncompressed)
    with pytest.raises(error):
        load_session([single_zip])


def test_spoofed_frame_size_is_not_read(single_zip):
    patch_sizes(single_zip, "frames/00000.webp", 10, 10)
    with load_session([single_zip]) as loaded:
        assert loaded.missing_indices == {0}


def test_actual_size_over_header(single_zip, monkeypatch):
    # zipfile はヘッダ値で打ち切るため、超過はストリームを差し替えて再現する
    def oversized(self, info, *args, **kwargs):
        return io.BytesIO(b"x" * (info.file_size + 1))

    monkeypatch.setattr(zipfile.ZipFile, "open", oversized)
    with pytest.raises(SecurityViolationError):
        load_session([single_zip])


def test_not_a_zip(tmp_path):
    path = tmp_path / "broken.zip"
    path.write_bytes(b"not a zip")
    with pytest.raises(ValidationError):
        load_session([path])


def test_archives_are_closed_on_error(parts, monkeypatch):
    opened = []

    class Recording(zipfile.ZipFile):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            opened.append(self)

    edit_manifest(parts[2], exportId="old-export")
    monkeypatch.setattr(zipfile, "ZipFile", Recording)
    with pytest.raises(ValidationError):
        load_session([parts[0]])
    assert len(opened) == 3
    assert all(archive.fp is None for archive in opened)


# --- adjustments の優先順位 ---


def test_folder_adjustments_and_override(session, tmp_path):
    (session / "adjustments.json").write_bytes(adjustments(100))
    override = tmp_path / "override.json"
    override.write_bytes(adjustments(200))

    with load_session([session]) as loaded:
        assert loaded.adjustments[0].dy == 100
        assert loaded.adjustments_source == str(session / "adjustments.json")

    (session / "adjustments.json").write_bytes(b"{")  # 使わないので壊れていてもよい
    with load_session([session], adjustments_override_path=override) as loaded:
        assert loaded.adjustments[0].dy == 200
        assert loaded.adjustments_source == str(override)


def test_zip_adjustments_and_override(single_zip, tmp_path):
    write_zip(single_zip, [*read_zip(single_zip), ("adjustments.json", adjustments(9999))])
    override = tmp_path / "override.json"
    override.write_bytes(adjustments(200))

    with load_session([single_zip]) as loaded:
        assert loaded.adjustments[0].dy == 9999
        assert loaded.adjustments_source == f"{single_zip.name}:adjustments.json"
        assert len(loaded.warnings) == 1
    with load_session([single_zip], adjustments_override_path=override) as loaded:
        assert loaded.adjustments[0].dy == 200
        assert loaded.adjustments_source == str(override)
        assert loaded.warnings == ()


def test_override_not_found(session, tmp_path):
    with pytest.raises(ValidationError):
        load_session([session], adjustments_override_path=tmp_path / "none.json")


# --- PR #7 レビュー指摘の回帰 ---


@pytest.mark.parametrize(
    "mutate",
    [
        lambda v: v["captureRoi"].update(top=61),  # baseRoi を含まない
        lambda v: v["captureRoi"].update(bottom=539),
        lambda v: v["captureRoi"].update(left=1),
        lambda v: v["captureRoi"].update(right=269),
        lambda v: v["scroll"].update(plannedDy=481),
        lambda v: v["scroll"].update(dragDurationMs=-1),
        lambda v: v["scroll"].update(holdDurationMs=-1),
        lambda v: v["scroll"].update(settleWaitMs=-1),
        lambda v: v["scroll"].update(startX=-1),
        lambda v: v["scroll"].update(endX=271),
        lambda v: v["scroll"].update(startY=601),
        lambda v: v["scroll"].update(endY=-1),
    ],
)
def test_session_value_ranges(session, mutate):
    edit_json(session / "session.json", mutate)
    with pytest.raises(ValidationError):
        load_session([session])


def test_session_range_boundaries(session):
    edit_json(
        session / "session.json",
        lambda v: v["scroll"].update(
            plannedDy=480, startX=0, endX=270, startY=0, endY=600, settleWaitMs=0
        ),
    )
    load_session([session]).close()


@pytest.mark.parametrize("changes", [{"top": 61}, {"bottom": 539}, {"left": 1}, {"right": 269}])
def test_crop_rect_must_contain_base_roi(session, changes):
    lines = capture_lines(session)
    row = json.loads(lines[1])
    row["cropRect"].update(changes)
    write_lines(session, [lines[0], json.dumps(row).encode(), *lines[2:]])
    with pytest.raises(ValidationError, match="baseRoi"):
        load_session([session])


@pytest.mark.parametrize(
    "name", ["session.json", "capture.jsonl", "frames/00000.webp", "adjustments.json"]
)
def test_folder_size_limit(session, name):
    (session / "adjustments.json").write_bytes(adjustments(100))
    limit = max(p.stat().st_size for p in session.rglob("*") if p.is_file())
    path = session / name
    data = path.read_bytes()
    path.write_bytes(data + b" " * (limit + 1 - len(data)))
    with pytest.raises(SecurityViolationError):
        load_session([session], config=StitchConfig(max_zip_entry_bytes=limit))


def test_folder_manifest_size_limit(single_zip, tmp_path):
    out = tmp_path / "out"
    with zipfile.ZipFile(single_zip) as archive:
        archive.extractall(out)
    manifest = out / "export/part001.json"
    manifest.write_bytes(manifest.read_bytes() + b" " * 100_000)
    with pytest.raises(SecurityViolationError):
        load_session([out], config=StitchConfig(max_zip_entry_bytes=50_000))


def test_frame_reader_checks_size(session):
    config = StitchConfig(max_zip_entry_bytes=100_000)
    with load_session([session], config=config) as loaded:
        (session / "frames/00000.webp").write_bytes(bytes(100_001))
        with pytest.raises(SecurityViolationError):
            loaded.read_frame_bytes(0)


@pytest.mark.parametrize("linked", [0, 1])
@pytest.mark.parametrize("how", ["first", "all"])
def test_symlinked_zip_part(parts, tmp_path, linked, how):
    moved = tmp_path / "moved.zip"
    parts[linked].rename(moved)
    parts[linked].symlink_to(moved)
    with pytest.raises(SecurityViolationError):
        load_session([parts[0]] if how == "first" else parts)


@pytest.mark.parametrize("how", ["first", "all"])
def test_broken_symlinked_zip_part(parts, tmp_path, how):
    parts[2].unlink()
    parts[2].symlink_to(tmp_path / "nowhere")
    with pytest.raises(SecurityViolationError):
        load_session([parts[0]] if how == "first" else parts)


def rename_entries(path, mapping):
    write_zip(path, [(mapping.get(name, name), data) for name, data in read_zip(path)])


def test_manifest_name_mismatch_in_zip(parts):
    rename_entries(parts[1], {"export/part002.json": "export/part003.json"})
    with pytest.raises(ValidationError, match="partNumber"):
        load_session([parts[0]])


def test_manifest_name_mismatch_in_folder(single_zip, tmp_path):
    out = tmp_path / "out"
    with zipfile.ZipFile(single_zip) as archive:
        archive.extractall(out)
    (out / "export/part001.json").rename(out / "export/part002.json")
    with pytest.raises(ValidationError, match="partNumber"):
        load_session([out])


@pytest.mark.parametrize("name", ["session.json", "capture.jsonl"])
def test_metadata_must_be_in_first_part(parts, name):
    data = dict(read_zip(parts[0]))[name]
    write_zip(parts[0], [e for e in read_zip(parts[0]) if e[0] != name])
    write_zip(parts[1], [*read_zip(parts[1]), (name, data)])
    with pytest.raises(ValidationError, match="partNumber 1"):
        load_session([parts[0]])


def test_deflated_directory_entries_are_ignored(single_zip):
    with zipfile.ZipFile(single_zip, "a") as archive:
        for name in ("frames/", "export/"):
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, b"", compress_type=zipfile.ZIP_DEFLATED)
    patched = bytearray(single_zip.read_bytes())
    # writestr はディレクトリを STORE にするため、中央ディレクトリを DEFLATED に書き換える
    for name in (b"frames/", b"export/"):
        header = patched.rfind(name) - 46
        assert patched[header : header + 4] == b"PK\x01\x02"
        struct.pack_into("<H", patched, header + 10, zipfile.ZIP_DEFLATED)
        struct.pack_into("<I", patched, header + 20, 2)
    single_zip.write_bytes(patched)
    with zipfile.ZipFile(single_zip) as archive:
        assert archive.getinfo("frames/").compress_type == zipfile.ZIP_DEFLATED
    load_session([single_zip]).close()


def test_huge_frame_number_in_zip(single_zip):
    write_zip(single_zip, [*read_zip(single_zip), (f"frames/{'1' * 5000}.webp", b"x")])
    with pytest.raises(ValidationError):
        load_session([single_zip])


@pytest.mark.parametrize("error", [NotImplementedError, RuntimeError, ValueError])
def test_zip_read_errors_are_converted(single_zip, monkeypatch, error):
    def fail(self, info, *args, **kwargs):
        raise error("unsupported")

    monkeypatch.setattr(zipfile.ZipFile, "open", fail)
    with pytest.raises(ValidationError):
        load_session([single_zip])


def test_config_format_version_reaches_adjustments(session, single_zip, tmp_path):
    config = StitchConfig(format_version="9.9")
    edit_json(session / "session.json", lambda v: v.update(formatVersion="9.9"))
    override = tmp_path / "override.json"
    override.write_bytes(adjustments(100).replace(b'"0.2"', b'"9.9"'))
    (session / "adjustments.json").write_bytes(override.read_bytes())
    for path in (None, override):
        with load_session([session], config=config, adjustments_override_path=path) as loaded:
            assert loaded.adjustments[0].dy == 100

    newer = export_session_to_zips(session, tmp_path / "newer", config=config)[0]
    write_zip(newer, [*read_zip(newer), ("adjustments.json", override.read_bytes())])
    with load_session([newer], config=config) as loaded:
        assert loaded.adjustments[0].dy == 100
