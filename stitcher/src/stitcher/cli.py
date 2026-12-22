"""コマンドライン引数の定義とエントリポイント。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from stitcher.config import StitchConfig

# 仕様上の終了コード 0 / 1 / 2 と区別する暫定値。S2-6 で処理本体を実装したら削除する。
_EXIT_NOT_IMPLEMENTED = 70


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
    build_parser().parse_args(argv)
    print("エラー: 結合処理はまだ実装されていません（S2-6 で実装予定）", file=sys.stderr)
    return _EXIT_NOT_IMPLEMENTED
