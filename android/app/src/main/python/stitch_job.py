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


def run(session_dir: str, output_pdf: str, listener) -> str:
    """結合して PDF を書き、結果を JSON で返す。

    listener.onProgress(段階, 済んだ量, 全体量) が False を返すと中断する。
    結合できない継ぎ目があれば、区切り帯入りの PDF（<名前>.draft.pdf）ができる。
    """
    if not features.check("webp"):
        android_webp.register()
    output = Path(output_pdf)
    report = output.with_name("report.json")

    def progress(phase: str, done: int, total: int) -> None:
        if not listener.onProgress(phase, done, total):
            raise _Cancelled

    # メッセージにはセッション ID やパスが入るため、端末ログへ流さずに受け取る
    messages = io.StringIO()
    try:
        with contextlib.redirect_stderr(messages):
            code = main(
                [str(session_dir), "-o", str(output), "--report", str(report)], progress=progress
            )
    except _Cancelled:
        return json.dumps({"result": "cancelled"})
    if code not in (0, 1):
        lines = messages.getvalue().strip().splitlines()
        return json.dumps({"result": "error", "message": lines[-1] if lines else ""})
    summary = json.loads(report.read_text(encoding="utf-8"))["summary"]
    pdf = output if code == 0 else output.with_name(f"{output.stem}.draft.pdf")
    return json.dumps(
        {
            "result": "ok",
            "pdf": str(pdf),
            "pages": summary["pageCount"],
            "failed": summary["failedCount"],
        }
    )
