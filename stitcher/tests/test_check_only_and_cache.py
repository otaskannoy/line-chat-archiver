"""--check-only と照合キャッシュ、候補 dy の確認画像のテスト。入力はすべて合成ダミーデータ。"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import stitcher.assembler as assembler
from stitcher.assembler import (
    SegmentRenderer,
    assemble_session,
    candidate_preview_filename,
    expected_preview_filenames,
    load_base_roi_rgb,
    write_seam_previews,
)
from stitcher.cli import main
from stitcher.config import StitchConfig
from stitcher.models import AdjustmentOverride, CandidateDy, TransitionResult
from stitcher.session_loader import load_session
from stitcher.synthetic import SyntheticSpec, export_session_to_zips, generate_synthetic_session

SPEC = SyntheticSpec()
FAILING = replace(SPEC, dys=(182, 400, 182))  # 1->2 が FAILED
ROI_H = SPEC.base_roi.height
HEADER = 24
TICK = 16
STAMP = "2026-12-21T21:10:00+09:00"
RED = (220, 0, 0)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _adjustments(path: Path, from_index: int, to_index: int, dy: int) -> Path:
    override = {
        "fromIndex": from_index,
        "toIndex": to_index,
        "dy": dy,
        "reason": "手動",
        "updatedAt": STAMP,
    }
    document = {"formatVersion": "0.2", "updatedAt": STAMP, "overrides": [override]}
    path.write_text(json.dumps(document), "utf-8")
    return path


def _count_matching(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """照合で使う関数の呼び出し回数を数える。"""
    calls: Counter[str] = Counter()
    for name in ("extract_features", "estimate_features_overlap", "estimate_resume_overlap"):

        def counting(*args, _name=name, _original=getattr(assembler, name), **kwargs):
            calls[_name] += 1
            return _original(*args, **kwargs)

        monkeypatch.setattr(assembler, name, counting)
    return calls


def _assert_stitched(path: Path, expected: np.ndarray, dy: int) -> None:
    """候補画像の本文が、左右端の目盛りを除いて expected と一致することを確かめる。"""
    with Image.open(path) as image:
        pixels = np.array(image.convert("RGB"))
    assert pixels.shape == (HEADER + len(expected), expected.shape[1], 3)
    header = pixels[:HEADER]
    assert (header == 255).all(axis=2).any() and (header != 255).any()
    body = pixels[HEADER:]
    marked = expected.copy()
    if dy:
        seam = dy + (ROI_H - dy) // 2
        marked[seam - 1 : seam + 1, :TICK] = RED
        marked[seam - 1 : seam + 1, -TICK:] = RED
    np.testing.assert_array_equal(body, marked)


# --- --check-only ---


@pytest.mark.parametrize("with_output", [False, True])
@pytest.mark.parametrize("failing", [False, True])
def test_check_only_writes_only_diagnostics(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], with_output: bool, failing: bool
) -> None:
    source = generate_synthetic_session(tmp_path / "in", FAILING if failing else SPEC)
    before = _snapshot(tmp_path / "in")
    out = tmp_path / "out"
    out.mkdir()
    (out / "chat.pdf").write_bytes(b"old")
    (out / "chat.draft.pdf").write_bytes(b"old draft")
    if with_output:
        arguments = ["-o", str(out / "chat.pdf")]
        report_name, previews_name = "chat.report.json", "chat_seams"
    else:
        arguments = ["--report", str(out / "r.json"), "--seam-previews", str(out / "seams")]
        report_name, previews_name = "r.json", "seams"

    assert main([str(source), "--check-only", *arguments]) == (1 if failing else 0)

    assert _snapshot(tmp_path / "in") == before
    files = _snapshot(out)
    assert files.pop("chat.pdf") == b"old"
    assert files.pop("chat.draft.pdf") == b"old draft"
    report = json.loads(files.pop(report_name))
    assert (report["summary"]["pageCount"], report["pages"]) == (0, [])
    assert report["exitCode"] == (1 if failing else 0)
    err = capsys.readouterr().err
    assert "PDF は作成していません" in err
    if not failing:
        assert files == {}
        assert not (out / previews_name).exists()
        return

    (failed,) = [t for t in report["transitions"] if t["confidence"] == "FAILED"]
    assert failed["previewFile"] == "seam_00001_00002.png"
    dys = list(dict.fromkeys(c["dy"] for c in failed["candidates"] if 0 <= c["dy"] < ROI_H))
    assert dys
    candidates = [candidate_preview_filename(1, 2, rank, dy) for rank, dy in enumerate(dys, 1)]
    assert set(files) == {
        f"{previews_name}/{name}" for name in [failed["previewFile"], *candidates]
    }
    for name in candidates:
        assert name in err
    with load_session([source]) as session:
        upper, lower = (load_base_roi_rgb(session, i) for i in (1, 2))
    for name, dy in zip(candidates, dys, strict=True):
        seam = dy + (ROI_H - dy) // 2
        expected = upper if dy == 0 else np.concatenate([upper[:seam], lower[seam - dy :]])
        _assert_stitched(out / previews_name / name, expected, dy)


def test_check_only_without_outputs_writes_nothing(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path, FAILING)
    before = _snapshot(tmp_path)
    assert main([str(source), "--check-only"]) == 1
    assert _snapshot(tmp_path) == before


def test_check_only_argument_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = generate_synthetic_session(tmp_path, SPEC)
    before = _snapshot(tmp_path)
    pages = str(tmp_path / "pages")
    assert main([str(source), "--check-only", "--pages-dir", pages]) == 2
    assert "--pages-dir は指定できません" in capsys.readouterr().err
    with pytest.raises(SystemExit) as error:
        main([str(source)])
    assert error.value.code == 2
    assert "--check-only" in capsys.readouterr().err
    assert _snapshot(tmp_path) == before


def test_check_only_does_not_overwrite_pdf_with_report(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    out.mkdir()
    (out / "chat.pdf").write_bytes(b"old")
    (out / "chat.draft.pdf").write_bytes(b"old draft")
    base = [str(source), "--check-only", "-o", str(out / "chat.pdf")]
    for option in ("--report", "--match-cache"):
        for name in ("chat.pdf", "chat.draft.pdf"):
            assert main([*base, option, str(out / name)]) == 2
    assert _snapshot(out) == {"chat.pdf": b"old", "chat.draft.pdf": b"old draft"}


# --- 候補画像 ---


def test_candidate_images_match_real_stitching(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    with load_session([source]) as session:
        dys = (0, 101, ROI_H - 1)
        candidates = tuple(
            CandidateDy(dy, 1.0) for dy in (0, 101, 101, ROI_H, -5, ROI_H - 1)
        )  # 重複と範囲外は作らない
        transition = TransitionResult(0, 1, None, "FAILED", None, None, candidates)
        low = TransitionResult(1, 2, 182, "LOW", 1.0, 0.5, (CandidateDy(182, 1.0),))
        preview_dir = tmp_path / "seams"
        updated = write_seam_previews(
            session, (transition, low), preview_dir, include_candidate_stitched=True
        )
        assert [t.preview_file for t in updated] == [
            "seam_00000_00001.png",
            "seam_00001_00002.png",
        ]
        names = [candidate_preview_filename(0, 1, rank, dy) for rank, dy in enumerate(dys, 1)]
        written = {path.name for path in preview_dir.iterdir()}
        assert written == {"seam_00000_00001.png", "seam_00001_00002.png", *names}
        assert written == expected_preview_filenames(
            (transition, low), ROI_H, include_candidate_stitched=True
        )
        assert expected_preview_filenames((transition, low), ROI_H) == {
            "seam_00000_00001.png",
            "seam_00001_00002.png",
        }

        # 同じ dy を手動指定したときの実際の結合画像と一致する
        pair = replace(session, frames=session.frames[:2])
        for name, dy in zip(names, dys, strict=True):
            override = AdjustmentOverride(0, 1, dy, "test", STAMP)
            (segment,) = assemble_session(replace(pair, adjustments=(override,))).segments
            joined = SegmentRenderer(session).render_crop(segment, 0, segment.height_px)
            _assert_stitched(preview_dir / name, np.asarray(joined), dy)


def test_default_previews_have_no_candidate_images(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path, FAILING)
    out = tmp_path / "out"
    assert main([str(source), "-o", str(out / "chat.pdf")]) == 1
    assert [path.name for path in (out / "chat_seams").iterdir()] == ["seam_00001_00002.png"]


def test_candidate_images_are_not_reported_as_stale(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = generate_synthetic_session(tmp_path, FAILING)
    seams = tmp_path / "seams"
    arguments = [str(source), "--check-only", "--seam-previews", str(seams)]
    assert main(arguments) == 1
    assert main(arguments) == 1
    assert "古い継ぎ目プレビュー" not in capsys.readouterr().err
    (seams / "seam_00001_00002_cand99_dy1.png").write_bytes(b"old")
    assert main(arguments) == 1
    assert "古い継ぎ目プレビュー" in capsys.readouterr().err


# --- 照合キャッシュ ---


@pytest.mark.parametrize("as_zip", [False, True])
def test_two_stage_run_does_not_match_again(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    as_zip: bool,
) -> None:
    source = generate_synthetic_session(tmp_path / "in", FAILING)
    if as_zip:
        source = export_session_to_zips(source, tmp_path / "in")[0]
    before = _snapshot(tmp_path / "in")
    out = tmp_path / "out"
    cache = out / "cache.json"
    base = [str(source), "-o", str(out / "chat.pdf"), "--match-cache", str(cache)]
    calls = _count_matching(monkeypatch)

    assert main([*base, "--check-only"]) == 1
    assert calls["estimate_features_overlap"] > 0 and calls["extract_features"] > 0
    assert cache.is_file()
    assert not (out / "chat.pdf").exists() and not (out / "chat.draft.pdf").exists()
    calls.clear()
    capsys.readouterr()

    adjustments = _adjustments(tmp_path / "adjustments.json", 1, 2, 400)
    assert main([*base, "--adjustments", str(adjustments)]) == 0
    assert calls == Counter()
    assert "新規照合 0 件" in capsys.readouterr().err
    assert (out / "chat.pdf").is_file()
    assert _snapshot(tmp_path / "in") == before


def test_resume_matches_are_cached(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    spec = SyntheticSpec(
        frame_count=6,
        dys=(182, 182, -170, 182, 182),
        content=("bubbles", "photo", "solid", "date_separator"),
        full_frame_indices=frozenset({0, 1, 2, 3}),
        resume_after=frozenset({2}),
    )
    source = generate_synthetic_session(tmp_path, spec)
    cache = tmp_path / "cache.json"
    arguments = [str(source), "--check-only", "--match-cache", str(cache)]
    calls = _count_matching(monkeypatch)
    first = main([*arguments, "--report", str(tmp_path / "first.json")])
    assert calls["estimate_resume_overlap"] > 0
    saved = cache.read_bytes()
    calls.clear()
    assert main([*arguments, "--report", str(tmp_path / "second.json")]) == first
    assert calls == Counter()
    assert cache.read_bytes() == saved
    first_report, second_report = (
        json.loads((tmp_path / name).read_text("utf-8")) for name in ("first.json", "second.json")
    )
    assert first_report["transitions"] == second_report["transitions"]


@pytest.mark.parametrize("adjusted", [False, True])
@pytest.mark.parametrize("spec", [SPEC, FAILING], ids=["ok", "failing"])
def test_cache_does_not_change_pdf(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], spec: SyntheticSpec, adjusted: bool
) -> None:
    source = generate_synthetic_session(tmp_path / "in", spec)
    options = []
    if adjusted:
        dy = 400 if spec is FAILING else 182
        options = ["--adjustments", str(_adjustments(tmp_path / "a.json", 1, 2, dy))]
    cache = tmp_path / "cache.json"
    codes, outputs = [], []
    for name, extra in (
        ("plain", []),
        ("first", ["--match-cache", str(cache)]),
        ("second", ["--match-cache", str(cache)]),
    ):
        out = tmp_path / name
        codes.append(main([str(source), "-o", str(out / "chat.pdf"), *options, *extra]))
        outputs.append({k: v for k, v in _snapshot(out).items() if k.endswith((".pdf", ".png"))})
    assert len(set(codes)) == 1
    assert outputs[0] and outputs[0] == outputs[1] == outputs[2]
    assert "新規照合 0 件" in capsys.readouterr().err


@pytest.mark.parametrize("change", ["image", "config", "algorithm", "broken"])
def test_cache_is_invalidated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    change: str,
) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    cache = tmp_path / "cache.json"
    arguments = ["--check-only", "--match-cache", str(cache)]
    assert main([str(source), *arguments]) == 0
    capsys.readouterr()

    if change == "image":
        source = generate_synthetic_session(tmp_path / "other", replace(SPEC, seed=1))
    elif change == "config":
        monkeypatch.setattr("stitcher.cli.StitchConfig", partial(StitchConfig, trim_ratio=0.3))
    elif change == "algorithm":
        monkeypatch.setattr("stitcher.match_cache.MATCH_ALGO_VERSION", "test")
    else:
        cache.write_text("{broken", "utf-8")
    calls = _count_matching(monkeypatch)
    assert main([str(source), *arguments]) == 0
    assert calls["estimate_features_overlap"] > 0
    err = capsys.readouterr().err
    assert "警告: 照合キャッシュを使わずに照合し直します" in err
    assert "ヒット 0 件" in err

    # 置き換えたキャッシュは次の実行で使える
    calls.clear()
    assert main([str(source), *arguments]) == 0
    assert calls == Counter()
    assert "警告: 照合キャッシュ" not in capsys.readouterr().err


def test_cache_is_saved_before_pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = generate_synthetic_session(tmp_path, SPEC)
    cache = tmp_path / "cache.json"

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("stitcher.cli.write_pages_and_pdf", fail)
    out = str(tmp_path / "out.pdf")
    assert main([str(source), "-o", out, "--match-cache", str(cache)]) == 2
    assert json.loads(cache.read_text("utf-8"))["entries"]


@pytest.mark.parametrize("check_only", [False, True])
def test_cache_rejects_unsafe_paths(tmp_path: Path, check_only: bool) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    archive = export_session_to_zips(source, tmp_path / "in")[0]
    out = tmp_path / "out"
    (out / "directory").mkdir(parents=True)
    (out / "target.json").write_text("keep", "utf-8")
    (out / "link.json").symlink_to(out / "target.json")
    adjustments = _adjustments(tmp_path / "a.json", 1, 2, 182)
    before = _snapshot(tmp_path)

    pdf = str(out / "chat.pdf")
    base = ["-o", pdf, "--report", str(out / "r.json"), "--seam-previews", str(out / "seams")]
    base += ["--adjustments", str(adjustments)] + (["--check-only"] if check_only else [])
    rejected = [
        (source, source / "session.json"),
        (source, source / "capture.jsonl"),
        (source, source / "frames" / "00000.webp"),
        (source, source / "frames" / "cache.json"),
        (archive, archive),
        (source, adjustments),
        (source, out / "directory"),
        (source, out / "chat.pdf"),
        (source, out / "r.json"),
        (source, out / "seams"),
        (source, out / "seams" / "seam_00001_00002_cand01_dy100.png"),
        (source, out / "link.json"),
    ]
    for input_path, cache in rejected:
        assert main([str(input_path), *base, "--match-cache", str(cache)]) == 2, cache
    assert _snapshot(tmp_path) == before
    assert (out / "link.json").is_symlink()


def test_cache_saved_on_progress_abort_and_invalid_adjustment(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    cache = tmp_path / "abort_cache.json"

    def abort(phase: str, done: int, total: int) -> None:
        if phase == "match" and done >= 2:
            raise RuntimeError("stop")

    with pytest.raises(RuntimeError, match="stop"):
        main([str(source), "--check-only", "--match-cache", str(cache)], progress=abort)
    assert cache.is_file()
    assert json.loads(cache.read_text("utf-8"))["entries"]

    # 欠損フレームを fromIndex にして照合後 ValidationError になる場合も保存される
    broken = generate_synthetic_session(tmp_path / "broken", SPEC)
    (broken / "frames" / "00001.webp").unlink()
    bad_adj = _adjustments(tmp_path / "bad.json", 1, 2, 182)
    cache2 = tmp_path / "bad_cache.json"
    assert main([str(broken), "--check-only", "--adjustments", str(bad_adj), "--match-cache", str(cache2)]) == 2
    assert cache2.is_file()
    assert json.loads(cache2.read_text("utf-8"))["entries"]


def test_normal_mode_does_not_warn_about_valid_candidate_previews(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = generate_synthetic_session(tmp_path / "in", FAILING)
    out = tmp_path / "out"
    pdf = out / "chat.pdf"
    cache = out / "cache.json"
    assert main([str(source), "-o", str(pdf), "--check-only", "--match-cache", str(cache)]) == 1
    capsys.readouterr()
    assert main([str(source), "-o", str(pdf), "--match-cache", str(cache)]) == 1
    err = capsys.readouterr().err
    assert "古い継ぎ目プレビュー" not in err


def test_normal_mode_rejects_cache_colliding_with_derived_outputs(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    out.mkdir()
    pdf = out / "chat.pdf"
    draft = out / "chat.draft.pdf"
    draft.write_bytes(b"keep-draft")
    assert main([str(source), "-o", str(pdf), "--match-cache", str(draft)]) == 2
    assert draft.read_bytes() == b"keep-draft"
    report = out / "chat.report.json"
    report.write_bytes(b"keep-report")
    assert main([str(source), "-o", str(pdf), "--match-cache", str(report)]) == 2
    assert report.read_bytes() == b"keep-report"


def test_cache_save_oserror_warns_and_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    pdf = out / "chat.pdf"
    cache = out / "cache.json"

    def fail_save(*args: object, **kwargs: object) -> None:
        raise OSError("read-only fs")

    monkeypatch.setattr("stitcher.cli.save_match_cache", fail_save)
    assert main([str(source), "-o", str(pdf), "--match-cache", str(cache)]) == 0
    assert pdf.is_file()
    assert "照合キャッシュを保存できませんでした" in capsys.readouterr().err


def test_assemble_session_rejects_mismatched_cache_fingerprint(tmp_path: Path) -> None:
    from stitcher.assembler import assemble_session
    from stitcher.match_cache import MatchCache
    from stitcher.models import ValidationError
    from stitcher.session_loader import load_session

    source = generate_synthetic_session(tmp_path / "in", SPEC)
    with load_session([source]) as loaded:
        bad = MatchCache("0" * 64)
        with pytest.raises(ValidationError):
            assemble_session(loaded, match_cache=bad)


def test_partial_cache_hit_matches_uncached_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from stitcher.match_cache import _entries_sha256

    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out_plain = tmp_path / "plain"
    out_partial = tmp_path / "partial"
    cache = tmp_path / "cache.json"
    assert main([str(source), "-o", str(out_plain / "chat.pdf")]) == 0
    assert main([str(source), "--check-only", "--match-cache", str(cache)]) == 0
    doc = json.loads(cache.read_text("utf-8"))
    assert len(doc["entries"]) >= 2
    doc["entries"] = doc["entries"][:1]
    doc["entriesSha256"] = _entries_sha256(doc["entries"])
    cache.write_text(json.dumps(doc), "utf-8")
    capsys.readouterr()
    assert main([str(source), "-o", str(out_partial / "chat.pdf"), "--match-cache", str(cache)]) == 0
    err = capsys.readouterr().err
    assert "ヒット 1 件" in err
    assert "新規照合" in err and "新規照合 0 件" not in err
    assert (out_plain / "chat.pdf").read_bytes() == (out_partial / "chat.pdf").read_bytes()


def test_android_stitch_job_args_create_no_cache(tmp_path: Path) -> None:
    source = generate_synthetic_session(tmp_path / "in", SPEC)
    out = tmp_path / "out"
    assert main([str(source), "-o", str(out / "output.pdf"), "--report", str(out / "report.json")]) == 0
    assert set(_snapshot(out)) == {"output.pdf", "report.json"}
