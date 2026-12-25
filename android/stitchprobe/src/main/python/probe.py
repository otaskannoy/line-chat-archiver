"""stitcher を実行し、結果と所要時間を JSON に残す（Issue #16 G1・G2）。

端末と PC の両方で同じものを実行し、出力を比べる。合成データ専用。
"""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import PIL
from PIL import features

from stitcher.cli import main


def run(sessions_dir: str, output_dir: str, minutes: float = 0, monitor=None) -> str:
    """sessions_dir のセッションを結合し、summary.json の内容を返す。

    minutes が正なら、その分数が過ぎるまで繰り返す（実行中の 1 回は終えてから止まる）。
    monitor は端末側の計測（stopReason() と metrics() と onRun()）。PC では使わない。
    """
    if not features.check("webp"):
        import android_webp  # 端末のみ

        android_webp.register()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    limit = float(minutes) * 60
    sessions = sorted(path for path in Path(sessions_dir).iterdir() if path.is_dir())
    results = {}
    runs = []
    stopped = "running"  # このまま残っていれば、途中で異常終了している
    started = time.perf_counter()

    def write_summary() -> str:
        frames = sum(r["frames"] for r in runs)
        summary = {
            "python": sys.version,
            "machine": platform.machine(),
            "numpy": np.__version__,
            "pillow": PIL.__version__,
            "webp": features.check("webp"),
            "minutes": float(minutes),
            "stoppedReason": stopped,
            "elapsedSeconds": round(time.perf_counter() - started, 2),
            "averageSecondsPerFrame": (
                round(sum(r["seconds"] for r in runs) / frames, 3) if frames else None
            ),
            "metrics": json.loads(str(monitor.metrics())) if monitor else None,
            "sessions": results,
            "runs": runs,
        }
        text = json.dumps(summary, ensure_ascii=False, indent=2)
        temporary = output / "summary.json.tmp"
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(output / "summary.json")
        return text

    write_summary()
    try:
        while stopped == "running":
            for session in sessions:
                reason = monitor.stopReason() if monitor else None
                if reason is not None:
                    stopped = str(reason)
                    break
                if limit > 0 and time.perf_counter() - started >= limit:
                    stopped = "time_limit"
                    break
                name = session.name
                frames = _count_frames(session)
                run_started = time.perf_counter()
                code = main(
                    [str(session), "-o", str(output / f"{name}.pdf"),
                     "--report", str(output / f"{name}.report.json")]
                )  # fmt: skip
                finished = time.perf_counter()
                seconds = round(finished - run_started, 2)
                per_frame = round(seconds / frames, 3) if frames else None
                results[name] = {"exitCode": code, "seconds": seconds}
                runs.append(
                    {
                        "session": name,
                        "frames": frames,
                        "seconds": seconds,
                        "secondsPerFrame": per_frame,
                        "elapsedSeconds": round(finished - started, 2),
                        "exitCode": code,
                    }
                )
                write_summary()
                if monitor:
                    monitor.onRun(len(runs), name, -1.0 if per_frame is None else per_frame)
            else:
                if limit <= 0 or not sessions:
                    stopped = "completed"
    except BaseException:
        stopped = "error"
        raise
    finally:
        text = write_summary()
    return text


def _count_frames(session: Path) -> int:
    """capture.jsonl の frame 行の数。読めない行は数えない（検証は stitcher が行う）。"""
    count = 0
    try:
        with (session / "capture.jsonl").open("rb") as file:
            for line in file:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                count += isinstance(row, dict) and row.get("type") == "frame"
    except OSError:
        pass
    return count


if __name__ == "__main__":
    print(run(*sys.argv[1:]))
