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


def run(sessions_dir: str, output_dir: str) -> str:
    if not features.check("webp"):
        import android_webp  # 端末のみ

        android_webp.register()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for session in sorted(path for path in Path(sessions_dir).iterdir() if path.is_dir()):
        name = session.name
        started = time.perf_counter()
        code = main(
            [str(session), "-o", str(output / f"{name}.pdf"),
             "--report", str(output / f"{name}.report.json")]
        )  # fmt: skip
        results[name] = {"exitCode": code, "seconds": round(time.perf_counter() - started, 2)}
    summary = {
        "python": sys.version,
        "machine": platform.machine(),
        "numpy": np.__version__,
        "pillow": PIL.__version__,
        "webp": features.check("webp"),
        "sessions": results,
    }
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    (output / "summary.json").write_text(text, encoding="utf-8")
    return text


if __name__ == "__main__":
    print(run(*sys.argv[1:]))
