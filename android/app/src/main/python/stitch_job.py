"""アプリから stitcher を実行する入口（Issue #16）。StitchService.kt から呼ぶ。"""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

import android_webp
from PIL import features

from stitcher.cli import main


class _Cancelled(Exception):
    pass


def run_with_mode(
    session_dir: str, output_pdf: str, session_work_dir: str, mode: str, listener
) -> str:
    """継ぎ目の事前チェックと照合キャッシュを使って結合し、結果を JSON で返す（Issue #35）。

    mode が "check_then_pdf" なら、まず PDF を作らずに継ぎ目を調べ、結合できない箇所があれば
    {"result": "needs_adjustment"} を返す。"pdf_allow_unjoined" なら調べずに PDF を作る。
    中間ファイルと adjustments.json は session_work_dir に置き、session_dir には書かない。
    """
    if mode not in ("check_then_pdf", "pdf_allow_unjoined"):
        return json.dumps({"result": "error", "message": "invalid mode"})
    if not features.check("webp"):
        android_webp.register()
    output = Path(output_pdf)
    session_work = Path(session_work_dir)
    match_cache = session_work / "match_cache.json"
    check_report = session_work / "check_report.json"
    seams_dir = session_work / "seams"
    adjustments = session_work / "adjustments.json"
    pdf_report = output.with_name("report.json")

    def progress(phase: str, done: int, total: int) -> None:
        if not listener.onProgress(phase, done, total):
            raise _Cancelled

    def pdf_progress(phase: str, done: int, total: int) -> None:
        # 2 回目の match はキャッシュ再利用のため、進み具合を 80% から戻さない（中断・発熱監視は維持）
        if phase == "match":
            ok = listener.onProgress(phase, max(1, total), max(1, total))
        else:
            ok = listener.onProgress(phase, done, total)
        if not ok:
            raise _Cancelled

    # メッセージにはセッション ID やパスが入るため、端末ログへ流さずに受け取る
    messages = io.StringIO()

    def error() -> str:
        lines = messages.getvalue().strip().splitlines()
        return json.dumps({"result": "error", "message": lines[-1] if lines else ""})

    try:
        session_work.mkdir(parents=True, exist_ok=True)
    except OSError as exception:
        return json.dumps({"result": "error", "message": str(exception)})
    common = ["--match-cache", str(match_cache)]
    if adjustments.is_file():
        common += ["--adjustments", str(adjustments)]

    try:
        with contextlib.redirect_stderr(messages):
            if mode == "check_then_pdf":
                code = main(
                    [
                        str(session_dir),
                        "--check-only",
                        "--report",
                        str(check_report),
                        "--seam-previews",
                        str(seams_dir),
                        *common,
                    ],
                    progress=progress,
                )
                if code == 1:
                    try:
                        summary = json.loads(check_report.read_text(encoding="utf-8"))["summary"]
                        return json.dumps(
                            {"result": "needs_adjustment", "failed": int(summary["failedCount"])}
                        )
                    except (OSError, ValueError, KeyError, TypeError) as exception:
                        return json.dumps(
                            {"result": "error", "message": f"failed to read report: {type(exception).__name__}"}
                        )
                if code != 0:
                    return error()
            # 事前チェックの照合結果はキャッシュから再利用する
            code = main(
                [str(session_dir), "-o", str(output), "--report", str(pdf_report), *common],
                progress=pdf_progress if mode == "check_then_pdf" else progress,
            )
    except _Cancelled:
        return json.dumps({"result": "cancelled"})
    if code not in (0, 1):
        return error()
    try:
        summary = json.loads(pdf_report.read_text(encoding="utf-8"))["summary"]
        pages = int(summary["pageCount"])
        failed = int(summary["failedCount"])
    except (OSError, ValueError, KeyError, TypeError) as exception:
        return json.dumps(
            {"result": "error", "message": f"failed to read report: {type(exception).__name__}"}
        )
    pdf = output if code == 0 else output.with_name(f"{output.stem}.draft.pdf")
    return json.dumps(
        {
            "result": "ok",
            "pdf": str(pdf),
            "pages": pages,
            "failed": failed,
        }
    )
