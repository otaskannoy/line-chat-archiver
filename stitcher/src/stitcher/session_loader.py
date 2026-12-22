"""セッションフォルダ／単一 ZIP／分割 ZIP の読み込み（docs/session-format.md v0.2 準拠）。"""

from __future__ import annotations

import json
import os
import re
import stat
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from stitcher.adjustments import load_adjustments, parse_adjustments_bytes
from stitcher.config import StitchConfig
from stitcher.crc_and_path import (
    compute_crc32_bytes,
    compute_crc32_file,
    ensure_not_symlink,
    validate_frame_path,
)
from stitcher.models import (
    IMAGE_FORMAT_EXTENSIONS,
    AdjustmentOverride,
    DeviceInfo,
    EventRecord,
    ExportManifest,
    FrameRecord,
    LoadedSession,
    Rect,
    ScrollConfig,
    SecurityViolationError,
    SessionMeta,
    ValidationError,
)

_PART_ZIP = re.compile(r"(.+)\.part([0-9]{3})\.zip")
_ENTRY = re.compile(
    r"(session\.json|capture\.jsonl|adjustments\.json|export/part[0-9]{3}\.json"
    r"|frames/[0-9]{5,}\.(webp|png))"
)
_MANIFEST_NAME = re.compile(r"part[0-9]{3}\.json")
_CRC32 = re.compile(r"[0-9a-f]{8}")
_IGNORED_DIRECTORIES = ("frames/", "export/")
_EVENT_REASONS: dict[str, tuple[str | None, ...]] = {
    "start": (None,),
    "pause": (
        "manual_stop",
        "bottom_reached",
        "max_frames",
        "max_duration",
        "low_storage",
        "thermal_severe",
        "screenshot_retry_exhausted",
        "other",
    ),
    "resume": ("user_resume", "crash_recovery"),
}
_EXPAND_HINT = "展開してセッションフォルダとして指定してください"


def load_session(
    inputs: Sequence[Path],
    *,
    config: StitchConfig | None = None,
    adjustments_override_path: Path | None = None,
) -> LoadedSession:
    """入力を読み取り専用で検証し、LoadedSession を返す。規則の正本は docs/session-format.md。

    inputs:
        セッションフォルダ 1 つ、単一 ZIP 1 つ、または分割 ZIP。
        <session_id>.part001.zip だけを渡した場合は同じフォルダの連番パートを自動検出する。
        パート番号はファイル名ではなくマニフェストで判定する。
    config:
        None なら StitchConfig() を使う。ZIP のサイズ上限はここから取る。
    adjustments_override_path:
        指定時はこのファイルだけを使い、セッション内の adjustments.json は使わない。
        None ならセッション内のものを使い、それもなければ手動微調整なしとする。

    capture.jsonl:
        JSON として不完全な最終行は破棄して LoadedSession.warnings に記録する。
        それ以外の不正行は ValidationError。画像の不存在・CRC 不一致はエラーにせず
        missing_indices に入れる。

    ZIP と、export/ があるフォルダではマニフェストを検証する。パートの不足・重複・
    世代混入は ValidationError とし、欠損フレーム扱いにしない。

    例外:
        ValidationError: 入力・スキーマ・マニフェストの違反。
        SecurityViolationError: 危険なパス、シンボリックリンク、サイズ上限超過。
        失敗時は、開いたファイルをすべて閉じてから送出する。

    戻り値の LoadedSession は呼び出し側が close する（with 文を推奨）。
    adjustments の警告も LoadedSession.warnings に含める。
    """
    config = config if config is not None else StitchConfig()
    paths = [Path(p) for p in inputs]
    if not paths:
        raise ValidationError("入力がありません")

    if len(paths) == 1:
        ensure_not_symlink(paths[0])
        if paths[0].is_dir():
            return _load_folder(paths[0], config, adjustments_override_path)

    for path in paths:
        ensure_not_symlink(path)
        if not (path.is_file() and path.suffix.lower() == ".zip"):
            raise ValidationError(
                f"{path}: セッションフォルダ 1 つか、ZIP ファイルを指定してください"
            )
    if len(paths) == 1:
        paths = _detect_parts(paths[0])
        for path in paths:
            ensure_not_symlink(path)
    return _load_zips(paths, config, adjustments_override_path)


# --- フォルダ ---


def _load_folder(
    session_dir: Path, config: StitchConfig, override_path: Path | None
) -> LoadedSession:
    session_path = session_dir / "session.json"
    meta = _parse_session(
        _read_session_file(session_path, config), str(session_path), config
    )

    capture_path = session_dir / "capture.jsonl"
    warnings: list[str] = []
    frames, events = _parse_capture(
        _read_session_file(capture_path, config), str(capture_path), meta, warnings
    )

    manifests: list[ExportManifest] = []
    export_dir = session_dir / "export"
    ensure_not_symlink(export_dir)
    if export_dir.exists():
        manifests = _load_folder_manifests(export_dir, config, warnings)
        _check_manifests(manifests, meta, frames)

    frames_dir = session_dir / "frames"
    ensure_not_symlink(frames_dir)

    def frame_reader(record: FrameRecord) -> bytes:
        ensure_not_symlink(frames_dir)
        path = session_dir / record.file
        ensure_not_symlink(path)
        return _read_limited(path, config)

    missing: set[int] = set()
    for record in frames:
        path = session_dir / record.file
        ensure_not_symlink(path)
        # サイズが違うファイルは読まずに欠損扱いにする
        size = path.stat().st_size if path.is_file() else None
        if size is not None:
            _check_file_size(path, size, config)
        if size != record.byte_size:
            _mark_missing(record, "画像がないかサイズが一致しません", missing, warnings)
        elif compute_crc32_file(path) != record.crc32:
            _mark_missing(record, "CRC-32 が一致しません", missing, warnings)

    adjustments: list[AdjustmentOverride] = []
    source: str | None = None
    if override_path is not None:
        adjustments, source = _load_override(override_path, frames, meta, config, warnings)
    else:
        path = session_dir / "adjustments.json"
        ensure_not_symlink(path)
        if path.exists():
            if path.is_file():
                _check_file_size(path, path.stat().st_size, config)
            adjustments, source = _load_override(path, frames, meta, config, warnings)

    return LoadedSession(
        meta=meta,
        frames=frames,
        events=events,
        frame_reader=frame_reader,
        missing_indices=frozenset(missing),
        manifests=tuple(sorted(manifests, key=lambda m: m.part_number)),
        adjustments=tuple(adjustments),
        adjustments_source=source,
        warnings=tuple(warnings),
    )


def _check_file_size(path: Path, size: int, config: StitchConfig) -> None:
    if size > config.max_zip_entry_bytes:
        raise SecurityViolationError(f"{path}: ファイルがサイズ上限を超えています")


def _read_limited(path: Path, config: StitchConfig) -> bytes:
    """サイズ上限を超えるファイルは、全体を読み込まずに拒否する。"""
    with path.open("rb") as stream:
        _check_file_size(path, os.fstat(stream.fileno()).st_size, config)
        data = stream.read(config.max_zip_entry_bytes + 1)
    _check_file_size(path, len(data), config)
    return data


def _read_session_file(path: Path, config: StitchConfig) -> bytes:
    ensure_not_symlink(path)
    try:
        return _read_limited(path, config)
    except OSError as exc:
        raise ValidationError(f"{path}: 読み込めません: {exc}") from exc


def _load_folder_manifests(
    export_dir: Path, config: StitchConfig, warnings: list[str]
) -> list[ExportManifest]:
    if not export_dir.is_dir():
        raise ValidationError(f"{export_dir}: ディレクトリではありません")
    manifests = []
    for path in sorted(export_dir.iterdir()):
        if not _MANIFEST_NAME.fullmatch(path.name):
            warnings.append(f"{path}: マニフェストではないため無視しました")
            continue
        manifest = _parse_manifest(_read_session_file(path, config), str(path), config)
        _check_manifest_name(path.name, manifest, str(path))
        manifests.append(manifest)
    return manifests


# --- ZIP ---


def _detect_parts(path: Path) -> list[Path]:
    """分割 ZIP の名前なら同じフォルダの全パートを、それ以外は path だけを返す。"""
    match = _PART_ZIP.fullmatch(path.name)
    if match is None:
        return [path]
    pattern = re.compile(re.escape(match[1]) + r"\.part[0-9]{3}\.zip")
    return sorted(
        p
        for p in path.parent.iterdir()
        # 壊れたリンクのパートも除外せず、呼び出し側で拒否する
        if pattern.fullmatch(p.name) and (p.is_file() or p.is_symlink())
    )


def _load_zips(
    paths: list[Path], config: StitchConfig, override_path: Path | None
) -> LoadedSession:
    archives: list[zipfile.ZipFile] = []

    def close_all() -> None:
        for archive in archives:
            archive.close()

    try:
        return _read_zips(paths, archives, close_all, config, override_path)
    except BaseException:
        close_all()
        raise


def _read_zips(
    paths: list[Path],
    archives: list[zipfile.ZipFile],
    close_all: Callable[[], None],
    config: StitchConfig,
    override_path: Path | None,
) -> LoadedSession:
    # エントリ名 -> (アーカイブ, ZipInfo, ZIP のパス)。export/ はパートごとに扱う
    entries: dict[str, tuple[zipfile.ZipFile, zipfile.ZipInfo, Path]] = {}
    manifests: list[ExportManifest] = []

    for path in paths:
        try:
            archive = zipfile.ZipFile(path, "r")
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError) as exc:
            raise ValidationError(f"{path}: ZIP として読み込めません: {exc}") from exc
        archives.append(archive)
        infos = _check_entries(archive, path, config)

        names = [n for n in infos if n.startswith("export/")]
        if len(names) != 1:
            raise ValidationError(
                f"{path}: export/partNNN.json が 1 つ必要です（{len(names)} 個）"
            )
        where = f"{path}:{names[0]}"
        manifest = _parse_manifest(
            _read_entry(archive, infos[names[0]], where, config), where, config
        )
        _check_manifest_name(names[0].removeprefix("export/"), manifest, where)
        manifests.append(manifest)

        for name, info in infos.items():
            if name.startswith("export/"):
                continue
            if name in entries:
                raise ValidationError(f"{path}: {name} が複数のパートに含まれています")
            if name in ("session.json", "capture.jsonl") and manifest.part_number != 1:
                raise ValidationError(f"{path}: {name} は partNumber 1 のパートに必要です")
            if name.startswith("frames/"):
                try:
                    index = int(name.removeprefix("frames/").split(".")[0])
                except ValueError as exc:  # 桁数が int の上限を超える場合
                    raise ValidationError(f"{path}: フレーム番号が大きすぎます") from exc
                if index not in manifest.frame_index_range:
                    raise ValidationError(
                        f"{path}: {name} がパートの frameIndexRange の範囲外です"
                    )
            entries[name] = (archive, info, path)

    def read(name: str) -> bytes:
        archive, info, path = entries[name]
        return _read_entry(archive, info, f"{path}:{name}", config)

    for name in ("session.json", "capture.jsonl"):
        if name not in entries:
            raise ValidationError(f"{paths[0]}: ZIP に {name} がありません")
    meta = _parse_session(read("session.json"), "session.json", config)
    warnings: list[str] = []
    frames, events = _parse_capture(read("capture.jsonl"), "capture.jsonl", meta, warnings)
    _check_manifests(manifests, meta, frames)

    def frame_reader(record: FrameRecord) -> bytes:
        return read(record.file)

    missing: set[int] = set()
    for record in frames:
        entry = entries.get(record.file)
        if entry is None or entry[1].file_size != record.byte_size:
            _mark_missing(record, "画像がないかサイズが一致しません", missing, warnings)
        elif compute_crc32_bytes(read(record.file)) != record.crc32:
            _mark_missing(record, "CRC-32 が一致しません", missing, warnings)

    adjustments: list[AdjustmentOverride] = []
    source: str | None = None
    if override_path is not None:
        adjustments, source = _load_override(override_path, frames, meta, config, warnings)
    elif "adjustments.json" in entries:
        source = f"{entries['adjustments.json'][2].name}:adjustments.json"
        adjustments, adjustment_warnings = parse_adjustments_bytes(
            read("adjustments.json"),
            frozenset(f.index for f in frames),
            meta.base_roi.height,
            source=source,
            format_version=config.format_version,
        )
        warnings.extend(adjustment_warnings)

    return LoadedSession(
        meta=meta,
        frames=frames,
        events=events,
        frame_reader=frame_reader,
        closer=close_all,
        missing_indices=frozenset(missing),
        manifests=tuple(sorted(manifests, key=lambda m: m.part_number)),
        adjustments=tuple(adjustments),
        adjustments_source=source,
        warnings=tuple(warnings),
    )


def _check_entries(
    archive: zipfile.ZipFile, path: Path, config: StitchConfig
) -> dict[str, zipfile.ZipInfo]:
    """全エントリを展開前に検査し、ファイルエントリを名前ごとに返す。"""
    infos = archive.infolist()

    # 再圧縮 ZIP には圧縮方式より先に名前で案内を出すため、名前を先に全件調べる
    files: dict[str, zipfile.ZipInfo] = {}
    seen: set[str] = set()
    for info in infos:
        # filename は OS により \ の置換や NUL での切り詰めがされるため、元の名前を調べる
        name = info.orig_filename
        if (
            "\\" in name
            or "\0" in name
            or name.startswith("/")
            or re.match(r"[A-Za-z]:", name)
            or ".." in name.split("/")
            or name.endswith(("\n", "\r"))
        ):
            raise SecurityViolationError(f"{path}: 危険なエントリ名です: {name!r}")
        if info.create_system == 3 and stat.S_ISLNK(info.external_attr >> 16):
            raise SecurityViolationError(f"{path}: シンボリックリンクのエントリです: {name!r}")
        if name in seen:
            raise ValidationError(f"{path}: 同名のエントリが重複しています: {name!r}")
        seen.add(name)
        if name in _IGNORED_DIRECTORIES:
            continue
        if not _ENTRY.fullmatch(name):
            raise ValidationError(
                f"{path}: 許可されていないエントリです: {name!r}。{_EXPAND_HINT}"
            )
        files[name] = info

    total = 0
    for info in infos:
        name = info.orig_filename
        total += info.file_size
        if max(info.file_size, info.compress_size) > config.max_zip_entry_bytes:
            raise SecurityViolationError(f"{path}: エントリがサイズ上限を超えています: {name!r}")
        if name in _IGNORED_DIRECTORIES:
            continue  # 読まないため、圧縮方式は問わない
        if info.compress_type != zipfile.ZIP_STORED:
            raise SecurityViolationError(f"{path}: 無圧縮（STORE）ではありません: {name!r}")
        if info.flag_bits & 0x1:
            raise ValidationError(f"{path}: 暗号化されたエントリです: {name!r}")
        if info.file_size != info.compress_size:
            raise SecurityViolationError(f"{path}: ヘッダのサイズが矛盾しています: {name!r}")
    if total > config.max_zip_total_bytes:
        raise SecurityViolationError(f"{path}: 展開後の合計がサイズ上限を超えています")
    return files


def _read_entry(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, where: str, config: StitchConfig
) -> bytes:
    limit = min(info.file_size, config.max_zip_entry_bytes)
    try:
        with archive.open(info) as stream:
            data = stream.read(limit + 1)
    except (
        zipfile.BadZipFile,
        EOFError,
        OSError,
        NotImplementedError,
        RuntimeError,
        ValueError,
    ) as exc:
        raise ValidationError(f"{where}: ZIP エントリが壊れています: {exc}") from exc
    if len(data) > limit:
        raise SecurityViolationError(f"{where}: 実サイズがヘッダの値か上限を超えています")
    if len(data) != info.file_size:
        raise ValidationError(f"{where}: 実サイズがヘッダの値より小さいです")
    return data


# --- 共通 ---


def _mark_missing(
    record: FrameRecord, reason: str, missing: set[int], warnings: list[str]
) -> None:
    missing.add(record.index)
    warnings.append(f"フレーム {record.index}（{record.file}）を欠損扱いにします: {reason}")


def _load_override(
    path: Path,
    frames: tuple[FrameRecord, ...],
    meta: SessionMeta,
    config: StitchConfig,
    warnings: list[str],
) -> tuple[list[AdjustmentOverride], str]:
    try:
        overrides, adjustment_warnings = load_adjustments(
            path,
            frozenset(f.index for f in frames),
            meta.base_roi.height,
            format_version=config.format_version,
        )
    except OSError as exc:
        raise ValidationError(f"{path}: 読み込めません: {exc}") from exc
    warnings.extend(adjustment_warnings)
    return overrides, str(path)


def _check_manifest_name(name: str, manifest: ExportManifest, where: str) -> None:
    expected = f"part{manifest.part_number:03d}.json"
    if name != expected:
        raise ValidationError(f"{where}: ファイル名が partNumber と一致しません（{expected}）")


def _check_manifests(
    manifests: list[ExportManifest], meta: SessionMeta, frames: tuple[FrameRecord, ...]
) -> None:
    if not manifests:
        raise ValidationError("エクスポートマニフェストがありません")
    if any(m.session_id != meta.session_id for m in manifests):
        raise ValidationError("マニフェストの sessionId が session.json と一致しません")
    if len({m.export_id for m in manifests}) != 1:
        raise ValidationError("exportId が一致しません（別のエクスポートのパートが混在）")
    if len({m.part_count for m in manifests}) != 1:
        raise ValidationError("partCount が一致しません")

    part_count = manifests[0].part_count
    numbers = sorted(m.part_number for m in manifests)
    # part_count は入力値のため、件数を先に比べて巨大な range の展開を避ける
    if len(numbers) != part_count or numbers != list(range(1, len(numbers) + 1)):
        raise ValidationError(
            f"パートに不足・重複・余剰があります: partCount={part_count}, partNumber={numbers}"
        )

    end = max((f.index + 1 for f in frames), default=0)
    covered = 0
    for r in sorted((m.frame_index_range for m in manifests), key=lambda r: (r.start, r.stop)):
        if r.start != covered:
            raise ValidationError(f"frameIndexRange に隙間か重複があります: {r.start}")
        covered = r.stop
    if covered != end:
        raise ValidationError(f"frameIndexRange が [0, {end}) と一致しません: [0, {covered})")


# --- JSON の検証 ---


def _load_object(data: bytes, where: str) -> dict[str, Any]:
    try:
        value = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise ValidationError(f"{where}: UTF-8 の JSON として読み込めません: {exc}") from exc
    if not isinstance(value, dict):
        raise ValidationError(f"{where}: オブジェクトではありません")
    return value


def _get(obj: dict[str, Any], key: str, where: str) -> Any:
    if key not in obj:
        raise ValidationError(f"{where}: {key} がありません")
    return obj[key]


def _int(obj: dict[str, Any], key: str, where: str, minimum: int | None = None) -> int:
    value = _get(obj, key, where)
    if type(value) is not int or (minimum is not None and value < minimum):  # bool も拒否する
        condition = "整数" if minimum is None else f"{minimum} 以上の整数"
        raise ValidationError(f"{where}: {key} は{condition}にしてください: {value!r}")
    return value


def _str(obj: dict[str, Any], key: str, where: str) -> str:
    value = _get(obj, key, where)
    if not isinstance(value, str):
        raise ValidationError(f"{where}: {key} は文字列にしてください: {value!r}")
    return value


def _choice(obj: dict[str, Any], key: str, where: str, choices: tuple[Any, ...]) -> Any:
    value = _get(obj, key, where)
    if not (value is None or isinstance(value, str)) or value not in choices:
        raise ValidationError(f"{where}: {key} の値が不正です: {value!r}")
    return value


def _object(obj: dict[str, Any], key: str, where: str) -> dict[str, Any]:
    value = _get(obj, key, where)
    if not isinstance(value, dict):
        raise ValidationError(f"{where}: {key} はオブジェクトにしてください")
    return value


def _rect(obj: dict[str, Any], key: str, where: str, device: DeviceInfo) -> Rect:
    value = _object(obj, key, where)
    where = f"{where}: {key}"
    sides = {side: _int(value, side, where) for side in ("left", "top", "right", "bottom")}
    try:
        rect = Rect(**sides)
    except ValidationError as exc:
        raise ValidationError(f"{where}: {exc}") from exc
    if rect.right > device.width_px or rect.bottom > device.height_px:
        raise ValidationError(f"{where} が画面外にはみ出しています: {rect}")
    return rect


def _check_contains(outer: Rect, inner: Rect, where: str) -> None:
    if not (
        outer.left <= inner.left
        and outer.top <= inner.top
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    ):
        raise ValidationError(f"{where} が baseRoi を含んでいません: {outer}")


def _parse_manifest(data: bytes, where: str, config: StitchConfig) -> ExportManifest:
    obj = _load_object(data, where)
    format_version = _choice(obj, "formatVersion", where, (config.format_version,))
    index_range = _object(obj, "frameIndexRange", where)
    start = _int(index_range, "start", where, 0)
    end = _int(index_range, "end", where, start)
    return ExportManifest(
        format_version=format_version,
        session_id=_str(obj, "sessionId", where),
        export_id=_str(obj, "exportId", where),
        exported_at=_str(obj, "exportedAt", where),
        part_number=_int(obj, "partNumber", where, 1),
        part_count=_int(obj, "partCount", where, 1),
        frame_index_range=range(start, end),
    )


def _parse_session(data: bytes, where: str, config: StitchConfig) -> SessionMeta:
    obj = _load_object(data, where)
    format_version = _choice(obj, "formatVersion", where, (config.format_version,))
    device_obj = _object(obj, "device", where)
    device = DeviceInfo(
        width_px=_int(device_obj, "widthPx", where, 1),
        height_px=_int(device_obj, "heightPx", where, 1),
        density_dpi=_int(device_obj, "densityDpi", where, 1),
    )
    scroll_obj = _object(obj, "scroll", where)
    base_roi = _rect(obj, "baseRoi", where, device)
    capture_roi = _rect(obj, "captureRoi", where, device)
    _check_contains(capture_roi, base_roi, f"{where}: captureRoi")
    scroll = ScrollConfig(
        start_x=_int(scroll_obj, "startX", where, 0),
        start_y=_int(scroll_obj, "startY", where, 0),
        end_x=_int(scroll_obj, "endX", where, 0),
        end_y=_int(scroll_obj, "endY", where, 0),
        drag_duration_ms=_int(scroll_obj, "dragDurationMs", where, 0),
        hold_duration_ms=_int(scroll_obj, "holdDurationMs", where, 0),
        settle_wait_ms=_int(scroll_obj, "settleWaitMs", where, 0),
        planned_dy=_int(scroll_obj, "plannedDy", where, 1),
    )
    if max(scroll.start_x, scroll.end_x) > device.width_px:
        raise ValidationError(f"{where}: scroll の X 座標が画面外です")
    if max(scroll.start_y, scroll.end_y) > device.height_px:
        raise ValidationError(f"{where}: scroll の Y 座標が画面外です")
    if scroll.planned_dy > base_roi.height:
        raise ValidationError(f"{where}: plannedDy は baseRoi の高さ以下にしてください")
    return SessionMeta(
        format_version=format_version,
        session_id=_str(obj, "sessionId", where),
        created_at=_str(obj, "createdAt", where),
        direction=_choice(obj, "direction", where, ("down",)),
        device=device,
        base_roi=base_roi,
        capture_roi=capture_roi,
        scroll=scroll,
        image_format=_choice(obj, "imageFormat", where, tuple(IMAGE_FORMAT_EXTENSIONS)),
    )


def _parse_capture(
    data: bytes, source: str, meta: SessionMeta, warnings: list[str]
) -> tuple[tuple[FrameRecord, ...], tuple[EventRecord, ...]]:
    lines = [(n, line) for n, line in enumerate(data.split(b"\n"), start=1) if line.strip()]
    frames: dict[int, FrameRecord] = {}
    events: list[EventRecord] = []
    for position, (number, line) in enumerate(lines, start=1):
        where = f"{source}:{number}"
        try:
            row = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError) as exc:
            # 書き込み中の停止は最終行にだけ起きる（多バイト文字の途中で切れる場合を含む）
            incomplete = isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError))
            if incomplete and position == len(lines):
                warnings.append(f"{where}: 不完全な最終行を破棄しました")
                break
            raise ValidationError(f"{where}: JSON として読み込めません: {exc}") from exc
        if not isinstance(row, dict):
            raise ValidationError(f"{where}: オブジェクトではありません")

        if _choice(row, "type", where, ("frame", "event")) == "event":
            events.append(_parse_event(row, where))
            continue
        record = _parse_frame(row, where, meta)
        if record.index in frames:
            raise ValidationError(f"{where}: index {record.index} が重複しています")
        frames[record.index] = record
    return tuple(frames[i] for i in sorted(frames)), tuple(events)


def _parse_frame(row: dict[str, Any], where: str, meta: SessionMeta) -> FrameRecord:
    index = _int(row, "index", where, 0)
    file = _str(row, "file", where)
    validate_frame_path(file, index, meta.image_format)
    crc32 = _str(row, "crc32", where)
    if not _CRC32.fullmatch(crc32):
        raise ValidationError(f"{where}: crc32 は 8 桁の小文字 16 進にしてください: {crc32!r}")
    crop_rect = _rect(row, "cropRect", where, meta.device)
    _check_contains(crop_rect, meta.base_roi, f"{where}: cropRect")
    return FrameRecord(
        index=index,
        file=file,
        byte_size=_int(row, "byteSize", where, 0),
        crc32=crc32,
        captured_at=_str(row, "capturedAt", where),
        status=_choice(row, "status", where, ("ok", "retry_ok")),
        image_type=_choice(row, "imageType", where, ("full", "captureRoi")),
        crop_rect=crop_rect,
    )


def _parse_event(row: dict[str, Any], where: str) -> EventRecord:
    event = _choice(row, "event", where, tuple(_EVENT_REASONS))
    last = _get(row, "lastFrameIndex", where)
    if last is not None:
        last = _int(row, "lastFrameIndex", where, 0)
    detail = _get(row, "detail", where)
    if detail is not None:
        detail = _str(row, "detail", where)
    return EventRecord(
        event=event,
        occurred_at=_str(row, "occurredAt", where),
        last_frame_index=last,
        reason=_choice(row, "reason", where, _EVENT_REASONS[event]),
        detail=detail,
    )
