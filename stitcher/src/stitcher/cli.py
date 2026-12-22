"""コマンドライン引数の定義とエントリポイント。"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from itertools import combinations
from pathlib import Path

from stitcher.assembler import assemble_session, write_report_json, write_seam_previews
from stitcher.config import StitchConfig
from stitcher.models import PageSpan, StitcherError, StitchReport, ValidationError
from stitcher.pdf_writer import write_pages_and_pdf
from stitcher.session_loader import _detect_parts, load_session

EXIT_OK = 0
EXIT_UNRESOLVED = 1  # 未解決の FAILED 区間がある
EXIT_INVALID = 2  # 入力・検証・入出力のエラー（argparse の引数エラーと同じ値）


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
        "-o", dest="output", type=Path, required=True, metavar="output.pdf", help="出力する PDF"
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


def main(argv: Sequence[str] | None = None) -> int:
    """CLI を実行し、終了コードを返す。引数エラー時は argparse が終了コード 2 で終了する。"""
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (StitcherError, OSError) as error:
        print(f"エラー: {error}", file=sys.stderr)
        return EXIT_INVALID


def _run(args: argparse.Namespace) -> int:
    output: Path = args.output
    draft_pdf = output.with_name(f"{output.stem}.draft.pdf")
    failed_report = args.report or output.with_name(f"{output.stem}.report.json")
    failed_previews = args.seam_previews or output.with_name(f"{output.stem}_seams")
    _check_outputs(
        args,
        files=[output, draft_pdf, failed_report],
        directories=[failed_previews, *([args.pages_dir] if args.pages_dir else [])],
    )

    config = StitchConfig(pdf_compression=args.pdf_compression, pages_format=args.pages_format)
    inputs = [args.input_path, *args.extra_part_zips]
    with load_session(
        inputs, config=config, adjustments_override_path=args.adjustments
    ) as session:
        _log(f"手動微調整: {session.adjustments_source or 'なし'}")
        for warning in session.warnings:
            _log(f"警告: {warning}")
        assembly = assemble_session(session, config=config)
        report = assembly.report
        report_path = failed_report if assembly.has_failed else args.report
        previews = failed_previews if assembly.has_failed else args.seam_previews

        def write_diagnostics(pages: tuple[PageSpan, ...]) -> None:
            nonlocal report
            report = replace(
                report, pages=pages, summary=replace(report.summary, page_count=len(pages))
            )
            if previews is not None:
                transitions = write_seam_previews(session, report.transitions, previews)
                report = replace(report, transitions=transitions)
            if report_path is not None:
                _write_report_atomically(report, report_path)

        # 診断出力に失敗したときに PDF だけが残らないよう、PDF の確定前に書く
        pages, page_warnings = write_pages_and_pdf(
            session,
            assembly,
            draft_pdf if assembly.has_failed else output,
            config=config,
            draft=assembly.has_failed,
            pages_dir=args.pages_dir,
            pages_format=args.pages_format,
            before_commit=write_diagnostics,
        )

    for warning in page_warnings:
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


def _write_report_atomically(report: StitchReport, path: Path) -> None:
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        write_report_json(report, temporary)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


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


def _check_outputs(
    args: argparse.Namespace, *, files: Sequence[Path], directories: Sequence[Path]
) -> None:
    """出力先が入力データや別の出力を上書きしないことを、処理を始める前に確かめる。"""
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

    outputs = [path.resolve() for path in (*files, *directories)]
    for path in outputs:
        if any(_is_same_path(path, item) for item in protected) or any(
            _is_same_path(ancestor, directory)
            for ancestor in (path, *path.parents)
            for directory in protected_directories
        ):
            raise ValidationError(f"{path}: 入力データを上書きする出力先は指定できません")
    if any(_is_same_path(a, b) for a, b in combinations(outputs, 2)):
        raise ValidationError("複数の出力に同じパスが指定されています")
    for path in outputs:
        existing = next(parent for parent in path.parents if parent.exists())
        if not existing.is_dir():
            raise ValidationError(f"{path}: 出力先の途中にファイルがあります: {existing}")
    for path in files:
        if path.is_dir():
            raise ValidationError(f"{path}: 出力ファイルと同じ名前のフォルダがあります")
    for path in directories:
        if path.exists() and not path.is_dir():
            raise ValidationError(f"{path}: 出力フォルダと同じ名前のファイルがあります")


def _is_same_path(a: Path, b: Path) -> bool:
    """同じ場所を指すか。大文字小文字の違いやハードリンクは、両方が存在すれば検出できる。"""
    return a == b or (a.exists() and b.exists() and os.path.samefile(a, b))
