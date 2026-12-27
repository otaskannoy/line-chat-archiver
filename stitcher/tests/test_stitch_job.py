"""Android アプリ入口 stitch_job.run_with_mode の自動テスト（合成データのみ）。"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from stitcher.synthetic import SyntheticSpec, generate_synthetic_session

STITCH_JOB_PATH = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python" / "stitch_job.py"
SPEC = SyntheticSpec(frame_count=4, dys=(182, 182, 182), content=("bubbles", "photo", "date_separator"))
FAILING = replace(SPEC, dys=(182, 400, 182))


class _Listener:
    def __init__(self, *, cancel_on_call: int | None = None) -> None:
        self.events: list[tuple[str, int, int]] = []
        self._cancel_on_call = cancel_on_call

    def onProgress(self, phase: str, done: int, total: int) -> bool:
        self.events.append((phase, done, total))
        if self._cancel_on_call is not None and len(self.events) >= self._cancel_on_call:
            return False
        return True


def _load_stitch_job(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    stub = types.ModuleType("android_webp")
    stub.register = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "android_webp", stub)
    spec = importlib.util.spec_from_file_location("stitch_job_under_test", STITCH_JOB_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def _count_matching(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    import stitcher.assembler as assembler

    counts: Counter[str] = Counter()
    for name in ("extract_features", "estimate_features_overlap", "estimate_resume_overlap"):
        original = getattr(assembler, name)

        def wrapped(*args: object, _name: str = name, _orig=original, **kwargs: object):
            counts[_name] += 1
            return _orig(*args, **kwargs)

        monkeypatch.setattr(assembler, name, wrapped)
    return counts


def test_check_then_pdf_ok_keeps_progress_monotonic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stitch_job = _load_stitch_job(monkeypatch)
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    before = _snapshot(source)
    work = tmp_path / "session_work"
    pdf = tmp_path / "stitch_work" / "output.pdf"
    listener = _Listener()

    result = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "check_then_pdf", listener)
    )
    assert result["result"] == "ok"
    assert result["failed"] == 0
    assert Path(result["pdf"]).is_file()
    assert _snapshot(source) == before
    # 2 回目の match で progress が 80% 未満へ戻らないこと
    saw_pdf = False
    for phase, done, total in listener.events:
        if phase == "pdf":
            saw_pdf = True
        if saw_pdf:
            continue
        if total > 0 and listener.events.count(("match", total, total)) and phase == "match":
            assert done > 0
    # 2 回目 match フェーズに入った最初のイベント（done==total）以降は逆戻りしない
    match_ratios = [done / total for phase, done, total in listener.events if phase == "match" and total > 0]
    assert match_ratios == sorted(match_ratios)


def test_check_then_pdf_needs_adjustment_then_reuses_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stitch_job = _load_stitch_job(monkeypatch)
    source = generate_synthetic_session(tmp_path / "in", FAILING)
    before = _snapshot(source)
    work = tmp_path / "session_work"
    pdf = tmp_path / "stitch_work" / "output.pdf"

    first = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "check_then_pdf", _Listener())
    )
    assert first == {"result": "needs_adjustment", "failed": 1}
    assert not pdf.exists()
    assert not pdf.with_name("output.draft.pdf").exists()
    assert (work / "check_report.json").is_file()
    assert (work / "match_cache.json").is_file()
    assert list((work / "seams").glob("seam_*_cand*_dy*.png"))
    assert _snapshot(source) == before

    # 手動調整を置いて再実行すると、特徴量抽出 0 回（全キャッシュヒット）で PDF 完成
    now = "2026-12-26T23:00:00+09:00"
    (work / "adjustments.json").write_text(
        json.dumps(
            {
                "formatVersion": "0.2",
                "updatedAt": now,
                "overrides": [{"fromIndex": 1, "toIndex": 2, "dy": 400, "reason": "手動", "updatedAt": now}],
            }
        ),
        encoding="utf-8",
    )
    counts = _count_matching(monkeypatch)
    second = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "check_then_pdf", _Listener())
    )
    assert second["result"] == "ok" and second["failed"] == 0
    assert Path(second["pdf"]).is_file()
    assert counts == Counter()
    assert _snapshot(source) == before


def test_pdf_allow_unjoined_writes_draft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stitch_job = _load_stitch_job(monkeypatch)
    source = generate_synthetic_session(tmp_path / "in", FAILING)
    work = tmp_path / "session_work"
    pdf = tmp_path / "stitch_work" / "output.pdf"
    result = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "pdf_allow_unjoined", _Listener())
    )
    assert result["result"] == "ok"
    assert result["failed"] == 1
    assert Path(result["pdf"]).name == "output.draft.pdf"
    assert Path(result["pdf"]).is_file()


def test_cancel_invalid_mode_and_corrupt_adjustments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stitch_job = _load_stitch_job(monkeypatch)
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    work = tmp_path / "session_work"
    pdf = tmp_path / "stitch_work" / "output.pdf"

    bad_mode = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "unknown", _Listener())
    )
    assert bad_mode["result"] == "error"

    cancelled = json.loads(
        stitch_job.run_with_mode(
            str(source), str(pdf), str(work), "check_then_pdf", _Listener(cancel_on_call=2)
        )
    )
    assert cancelled == {"result": "cancelled"}
    assert (work / "match_cache.json").is_file()

    (work / "adjustments.json").write_text("{broken", encoding="utf-8")
    corrupt = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "check_then_pdf", _Listener())
    )
    assert corrupt["result"] == "error"


def test_corrupt_report_returns_error_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stitch_job = _load_stitch_job(monkeypatch)
    source = generate_synthetic_session(tmp_path / "in", FAILING)
    work = tmp_path / "session_work"
    pdf = tmp_path / "stitch_work" / "output.pdf"

    def fake_main(argv: list[str], *, progress=None) -> int:
        report_idx = argv.index("--report") + 1
        Path(argv[report_idx]).write_text("{broken", encoding="utf-8")
        return 1

    monkeypatch.setattr(stitch_job, "main", fake_main)
    result = json.loads(
        stitch_job.run_with_mode(str(source), str(pdf), str(work), "check_then_pdf", _Listener())
    )
    assert result["result"] == "error"
    assert "JSONDecodeError" in result["message"]

