"""進み具合の通知と、通知の中からの中断。入力はすべて合成ダミーデータ。"""

from __future__ import annotations

from pathlib import Path

import pytest

from stitcher.cli import main
from stitcher.synthetic import SyntheticSpec, generate_synthetic_session


class Cancelled(Exception):
    pass


@pytest.fixture
def session(tmp_path: Path) -> Path:
    return generate_synthetic_session(tmp_path / "in", SyntheticSpec())


def test_progress_reaches_the_end_and_keeps_output_identical(session: Path, tmp_path: Path) -> None:
    calls: list[tuple[str, int, int]] = []
    plain, observed = tmp_path / "plain.pdf", tmp_path / "observed.pdf"
    assert main([str(session), "-o", str(plain)]) == 0
    code = main([str(session), "-o", str(observed)], progress=lambda *args: calls.append(args))

    assert code == 0
    assert observed.read_bytes() == plain.read_bytes()
    assert [phase for phase, _, _ in calls] == sorted(phase for phase, _, _ in calls)
    for phase in ("match", "pdf"):
        done = [d for p, d, _ in calls if p == phase]
        totals = {t for p, _, t in calls if p == phase}
        assert done == sorted(done)
        assert totals == {done[-1]}


@pytest.mark.parametrize("stop_at", ["match", "pdf"])
def test_exception_in_progress_stops_without_leaving_output(
    session: Path, tmp_path: Path, stop_at: str
) -> None:
    out = tmp_path / "out"
    out.mkdir()

    def stop(phase: str, done: int, total: int) -> None:
        if phase == stop_at:
            raise Cancelled

    with pytest.raises(Cancelled):
        main([str(session), "-o", str(out / "a.pdf")], progress=stop)
    assert list(out.iterdir()) == []
