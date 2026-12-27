"""コマンドライン引数の定義とエントリポイント。"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import combinations, permutations
from pathlib import Path

from stitcher.assembler import (
    AssemblyResult,
    assemble_session,
    expected_preview_filenames,
    write_report_json,
    write_seam_previews,
)
from stitcher.config import StitchConfig
from stitcher.match_cache import compute_match_fingerprint, load_match_cache, save_match_cache
from stitcher.models import (
    LoadedSession,
    PageSpan,
    ProgressCallback,
    StitcherError,
    StitchReport,
    ValidationError,
)
from stitcher.pdf_writer import write_pages_and_pdf
from stitcher.session_loader import _detect_parts, load_session

EXIT_OK = 0
EXIT_UNRESOLVED = 1  # 未解決の FAILED 区間がある
EXIT_INVALID = 2  # 入力・検証・入出力のエラー（argparse の引数エラーと同じ値）


@dataclass(frozen=True, slots=True)
class _OutputDirectory:
    """画像の出力先フォルダと、そこに書くファイル名の正規表現。"""

    path: Path
    name_pattern: str


def build_parser() -> argparse.ArgumentParser:
    defaults = StitchConfig()
    parser = argparse.ArgumentParser(
        prog="python -m stitcher",
        description="撮影セッションを結合し、複数ページの PDF に出力します。",
        epilog="終了コード: 0=正常完了 / 1=未解決の FAILED 区間あり / 2=入力・検証エラー",
    )
    parser.add_argument(
        "input_path",
        type=Path,
        help="セッションフォルダ、<session_id>.zip、または <session_id>.part001.zip",
    )
    parser.add_argument(
        "extra_part_zips",
        type=Path,
        nargs="*",
        help="分割 ZIP の残りのパート（省略時は同じフォルダから自動検出）",
    )
    parser.add_argument(
        "-o",
        dest="output",
        type=Path,
        metavar="output.pdf",
        help="出力する PDF（--check-only 以外では必須）",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="PDF とページ画像を作らず、継ぎ目の照合と診断出力だけを行う",
    )
    parser.add_argument(
        "--match-cache",
        type=Path,
        metavar="cache.json",
        help="照合結果キャッシュの読込・保存先（再実行時の照合を省く）",
    )
    parser.add_argument(
        "--adjustments",
        type=Path,
        metavar="adjustments.json",
        help="手動微調整ファイル（指定時はセッション内のものを使わない）",
    )
    parser.add_argument(
        "--report", type=Path, metavar="report.json", help="診断レポートの出力先"
    )
    parser.add_argument(
        "--seam-previews",
        type=Path,
        metavar="preview_dir",
        help="継ぎ目比較プレビュー画像の出力先フォルダ",
    )
    parser.add_argument(
        "--pages-dir", type=Path, metavar="pages_dir", help="ページ画像の出力先フォルダ"
    )
    parser.add_argument(
        "--pages-format",
        choices=("webp", "png"),
        default=defaults.pages_format,
        help="ページ画像の形式（既定: %(default)s）",
    )
    parser.add_argument(
        "--pdf-compression",
        choices=("lossless", "jpeg"),
        default=defaults.pdf_compression,
        help="PDF の画像圧縮方式（既定: %(default)s）",
    )
    return parser


def main(
    argv: Sequence[str] | None = None, *, progress: ProgressCallback | None = None
) -> int:
    """CLI を実行し、終了コードを返す。引数エラー時は argparse が終了コード 2 で終了する。

    progress は、Android アプリなど Python から呼ぶ側が進み具合の表示と中断に使う。
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.check_only and args.output is None:
        parser.error("-o / output.pdf を指定してください（チェックのみの場合は --check-only を指定）")
    try:
        return _run(args, progress)
    except (StitcherError, OSError) as error:
        print(f"エラー: {error}", file=sys.stderr)
        return EXIT_INVALID


def _run(args: argparse.Namespace, progress: ProgressCallback | None) -> int:
    if args.check_only and args.pages_dir is not None:
        raise ValidationError("--check-only では --pages-dir は指定できません")
    output: Path | None = args.output
    draft_pdf: Path | None = None
    failed_report: Path | None = args.report
    failed_previews: Path | None = args.seam_previews
    if output is not None:
        draft_pdf = output.with_name(f"{output.stem}.draft.pdf")
        failed_report = args.report or output.with_name(f"{output.stem}.report.json")
        failed_previews = args.seam_previews or output.with_name(f"{output.stem}_seams")
    cache_files = [] if args.match_cache is None else [args.match_cache]
    outputs = (output, draft_pdf, failed_report, failed_previews, args.pages_dir, args.match_cache)
    _check_not_input(args, [path for path in outputs if path is not None])
    if args.check_only:
        # 使う出力先は結合の成否によらないので、照合の前にすべて確かめる。
        # PDF は書かないが、別の出力で上書きしてもいけないので衝突だけを見る
        files, directories = _diagnostic_outputs(failed_report, failed_previews)
        files += cache_files
        pdfs = [path for path in (output, draft_pdf) if path is not None]
        _check_conflicts([*pdfs, *files], directories)
        _check_writable(files, directories)
    else:
        # 結合の成否で使う出力先が変わるため、ここでは必ず使うものだけを確かめる。
        # output は失敗時には書かないが、別の出力で上書きしてもいけないので衝突だけを見る
        files, directories = _diagnostic_outputs(args.report, args.seam_previews)
        files += cache_files
        _check_conflicts([output, *files], directories)
        _check_writable(files, directories)
        _check_parent(output)
        if args.match_cache is not None:
            # キャッシュは照合後に保存するため、失敗時に派生する出力とも衝突しないことを先に確かめる
            derived_files, derived_dirs = _diagnostic_outputs(failed_report, failed_previews)
            _check_conflicts([draft_pdf, *derived_files, args.match_cache], derived_dirs)

    config = StitchConfig(pdf_compression=args.pdf_compression, pages_format=args.pages_format)
    inputs = [args.input_path, *args.extra_part_zips]
    with load_session(
        inputs, config=config, adjustments_override_path=args.adjustments
    ) as session:
        _log(f"手動微調整: {session.adjustments_source or 'なし'}")
        for warning in session.warnings:
            _log(f"警告: {warning}")
        match_cache = None
        if args.match_cache is not None:
            fingerprint = compute_match_fingerprint(session, config)
            match_cache, cache_warning = load_match_cache(
                args.match_cache, fingerprint, roi_height=session.meta.base_roi.height
            )
            if cache_warning:
                _log(f"警告: {cache_warning}")
        assembly = None
        try:
            assembly = assemble_session(
                session, config=config, progress=progress, match_cache=match_cache
            )
        finally:
            # 途中で中断・例外になっても、そこまでに得られた照合結果は残す（元の例外は隠さない）
            if (
                assembly is None
                and match_cache is not None
                and args.match_cache is not None
                and match_cache.dirty
                and match_cache.entries
            ):
                _try_save_match_cache(match_cache, args.match_cache, suppress_all=True)
        if match_cache is not None:
            _log(f"照合キャッシュ: ヒット {match_cache.hits} 件 / 新規照合 {match_cache.misses} 件")
        save_cache = match_cache is not None and (
            match_cache.dirty or not args.match_cache.exists()
        )
        if args.check_only:
            if save_cache:
                _try_save_match_cache(match_cache, args.match_cache)
            return _finish_check(session, assembly, failed_report, failed_previews)

        report = assembly.report
        pdf_path = draft_pdf if assembly.has_failed else output
        report_path = failed_report if assembly.has_failed else args.report
        previews = failed_previews if assembly.has_failed else args.seam_previews
        files, directories = _diagnostic_outputs(report_path, previews)
        if args.pages_dir is not None and not assembly.has_failed:
            pattern = rf"page_\d{{4,}}\.{args.pages_format}"
            directories.append(_OutputDirectory(args.pages_dir, pattern))
        files += cache_files
        # 照合後に衝突・書込検査で失敗しても、新規の照合結果は失わないように保存を試みる
        try:
            _check_conflicts([pdf_path, *files], directories)
            _check_writable([pdf_path, *files], directories)
        except Exception:
            if save_cache and match_cache is not None and match_cache.entries:
                _try_save_match_cache(match_cache, args.match_cache, suppress_all=True)
            raise
        # PDF の書き出しが失敗・中断しても照合結果が残るように、先に保存する
        if save_cache:
            _try_save_match_cache(match_cache, args.match_cache)

        temporary_report: Path | None = None
        preview_warnings: list[str] = []

        def write_diagnostics(pages: tuple[PageSpan, ...]) -> list[tuple[Path, Path]]:
            nonlocal report, temporary_report
            report = replace(
                report, pages=pages, summary=replace(report.summary, page_count=len(pages))
            )
            if previews is not None:
                transitions = write_seam_previews(session, report.transitions, previews)
                report = replace(report, transitions=transitions)
                # 直前の --check-only が出した同じ FAILED 継ぎ目の候補画像は「古い」と誤報しない
                expected = expected_preview_filenames(
                    transitions, session.meta.base_roi.height, include_candidate_stitched=True
                )
                if {path.name for path in previews.glob("seam_*.png")} - expected:
                    preview_warnings.append(
                        f"{previews}: 今回の出力に含まれない古い継ぎ目プレビューが残っています"
                    )
            if report_path is None:
                return []
            temporary_report = report_path.with_name(f".{report_path.name}.{os.getpid()}.tmp")
            write_report_json(report, temporary_report)
            return [(temporary_report, report_path)]

        # PDF と report.json の片方だけが残らないよう、report.json は PDF と一緒に確定する
        try:
            pages, page_warnings = write_pages_and_pdf(
                session,
                assembly,
                pdf_path,
                config=config,
                draft=assembly.has_failed,
                pages_dir=args.pages_dir,
                pages_format=args.pages_format,
                before_commit=write_diagnostics,
                progress=progress,
            )
        finally:
            if temporary_report is not None:
                temporary_report.unlink(missing_ok=True)

    for warning in (*page_warnings, *preview_warnings):
        _log(f"警告: {warning}")
    _log_unsure_transitions(report)
    if assembly.has_failed:
        _log(f"結合できない区間が {report.summary.failed_count} 件あるため、{output} は作成していません")
        _log(f"確認用 PDF: {draft_pdf}")
        _log(f"診断レポート: {report_path}")
        _log(f"継ぎ目プレビュー: {failed_previews}")
        _log("adjustments.json で dy を指定して再実行してください")
        return EXIT_UNRESOLVED
    _log(f"{output} に {len(pages)} ページを出力しました")
    return EXIT_OK


def _try_save_match_cache(
    cache: MatchCache, path: Path, *, suppress_all: bool = False
) -> None:
    """キャッシュの保存を試みる。I/O 失敗は警告に留め、安全性エラーは通常どおり送出する。"""
    try:
        save_match_cache(cache, path)
    except OSError as error:
        _log(f"警告: 照合キャッシュを保存できませんでした（{path}）: {error}")
    except StitcherError as error:
        if not suppress_all:
            raise
        _log(f"警告: 照合キャッシュを保存できませんでした（{path}）: {error}")


def _finish_check(
    session: LoadedSession,
    assembly: AssemblyResult,
    report_path: Path | None,
    previews: Path | None,
) -> int:
    """--check-only の診断出力を書いて、終了コードを返す。"""
    report = assembly.report
    candidate_files: list[str] = []
    stale_previews = False
    if previews is not None:
        transitions = write_seam_previews(
            session, report.transitions, previews, include_candidate_stitched=True
        )
        report = replace(report, transitions=transitions)
        expected = expected_preview_filenames(
            transitions, session.meta.base_roi.height, include_candidate_stitched=True
        )
        candidate_files = sorted(expected - {t.preview_file for t in transitions})
        stale_previews = bool({path.name for path in previews.glob("seam_*.png")} - expected)
    if report_path is not None:
        temporary = report_path.with_name(f".{report_path.name}.{os.getpid()}.tmp")
        try:
            write_report_json(report, temporary)
            os.replace(temporary, report_path)
        finally:
            temporary.unlink(missing_ok=True)

    if stale_previews:
        _log(f"警告: {previews}: 今回の出力に含まれない古い継ぎ目プレビューが残っています")
    _log_unsure_transitions(report)
    if assembly.has_failed:
        _log(f"結合できない区間が {report.summary.failed_count} 件あります")
    else:
        _log("結合できない区間はありません")
    _log("チェックのみのため、PDF は作成していません")
    if report_path is not None:
        _log(f"診断レポート: {report_path}")
    if previews is not None and any(t.preview_file for t in report.transitions):
        _log(f"継ぎ目プレビュー: {previews}")
    if candidate_files:
        _log("候補 dy でつないだ確認用画像:")
        for name in candidate_files:
            _log(f"  {name}")
    if assembly.has_failed:
        _log("adjustments.json で dy を指定して再実行してください")
        return EXIT_UNRESOLVED
    return EXIT_OK


def _diagnostic_outputs(
    report: Path | None, previews: Path | None
) -> tuple[list[Path], list[_OutputDirectory]]:
    """診断出力のうち、指定があるものを (ファイル, フォルダ) に分けて返す。"""
    files = [] if report is None else [report]
    directories = (
        []
        if previews is None
        else [_OutputDirectory(previews, r"seam_\d{5,}_\d{5,}(?:_cand\d{2}_dy-?\d+)?\.png")]
    )
    return files, directories


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def _log_unsure_transitions(report: StitchReport) -> None:
    for transition in report.transitions:
        if transition.confidence != "HIGH":
            _log(
                f"警告: フレーム {transition.from_index}->{transition.to_index} は"
                f" {transition.confidence} (dy={transition.dy},"
                f" {', '.join(transition.warnings)})"
            )


def _check_not_input(args: argparse.Namespace, outputs: Sequence[Path]) -> None:
    """出力先が入力データを上書きしないことを確かめる。"""
    source = args.input_path.resolve()
    protected: set[Path] = set()
    for path in (args.input_path, *args.extra_part_zips):
        protected.add(path.resolve())
        if path.is_file():
            # 分割 ZIP は、引数にないパートも自動検出されて入力になる
            protected |= {part.resolve() for part in _detect_parts(path)}
    if args.adjustments is not None:
        protected.add(args.adjustments.resolve())
    protected_directories: set[Path] = set()
    if source.is_dir():
        protected |= {
            source / name for name in ("session.json", "capture.jsonl", "adjustments.json")
        }
        protected_directories = {source / "frames", source / "export"}

    for path in (output.resolve() for output in outputs):
        if any(_is_same_path(path, item) for item in protected) or any(
            _is_same_path(ancestor, directory)
            for ancestor in (path, *path.parents)
            for directory in protected_directories
        ):
            raise ValidationError(f"{path}: 入力データを上書きする出力先は指定できません")


def _check_conflicts(files: Sequence[Path], directories: Sequence[_OutputDirectory]) -> None:
    """出力先どうしが衝突しないことを確かめる。

    出力フォルダの中に別の出力ファイルを置くことは、フォルダに書く画像と名前が重ならなければ許す。
    """
    outputs: list[tuple[Path, _OutputDirectory | None]] = [
        *((path.resolve(), None) for path in files),
        *((directory.path.resolve(), directory) for directory in directories),
    ]
    if any(_is_same_path(a, b) for (a, _), (b, _) in combinations(outputs, 2)):
        raise ValidationError("複数の出力に同じパスが指定されています")
    for (inner, inner_directory), (outer, outer_directory) in permutations(outputs, 2):
        name = _name_inside(inner, outer)
        if name is None:
            continue
        if outer_directory is None:
            raise ValidationError(f"{inner}: 別の出力ファイル {outer} の下には出力できません")
        if inner_directory is not None:
            raise ValidationError(f"{inner}: 別の出力フォルダ {outer} の中には指定できません")
        if re.fullmatch(outer_directory.name_pattern, name, re.IGNORECASE):
            raise ValidationError(f"{inner}: {outer} に出力する画像と名前が重なります")


def _name_inside(path: Path, directory: Path) -> str | None:
    """path が directory の中にあれば、directory 直下での名前を返す。"""
    for ancestor in path.parents:
        if _is_same_path(ancestor, directory):
            return path.parts[len(ancestor.parts)]
    return None


def _check_writable(files: Sequence[Path], directories: Sequence[_OutputDirectory]) -> None:
    """出力先に、書き込みの妨げになるファイルやフォルダがないことを確かめる。"""
    for path in files:
        _check_parent(path)
        if path.is_dir():
            raise ValidationError(f"{path}: 出力ファイルと同じ名前のフォルダがあります")
    for path in (directory.path for directory in directories):
        _check_parent(path)
        if path.exists() and not path.is_dir():
            raise ValidationError(f"{path}: 出力フォルダと同じ名前のファイルがあります")


def _check_parent(path: Path) -> None:
    existing = next(parent for parent in path.resolve().parents if parent.exists())
    if not existing.is_dir():
        raise ValidationError(f"{path}: 出力先の途中にファイルがあります: {existing}")


def _is_same_path(a: Path, b: Path) -> bool:
    """同じ場所を指すか。大文字小文字の違いやハードリンクは、両方が存在すれば検出できる。"""
    return a == b or (a.exists() and b.exists() and os.path.samefile(a, b))
