"""セッションフォルダ／単一 ZIP／分割 ZIP の読み込み（S2-3c で実装）。"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from stitcher.config import StitchConfig
from stitcher.models import LoadedSession


def load_session(
    inputs: Sequence[Path],
    *,
    config: StitchConfig | None = None,
    adjustments_override_path: Path | None = None,
) -> LoadedSession:
    """入力を読み取り専用で検証し、LoadedSession を返す。規則の正本は docs/session-format.md。

    inputs:
        セッションフォルダ 1 つ、単一 ZIP 1 つ、または分割 ZIP。
        <session_id>.part001.zip だけを渡した場合は同じフォルダの連番パートを自動検出する。
        パート番号はファイル名ではなくマニフェストで判定する。
    config:
        None なら StitchConfig() を使う。ZIP のサイズ上限と分割単位はここから取る。
    adjustments_override_path:
        指定時はこのファイルだけを使い、セッション内の adjustments.json は使わない。
        None ならセッション内のものを使い、それもなければ手動微調整なしとする。

    capture.jsonl:
        JSON として不完全な最終行は破棄して LoadedSession.warnings に記録する。
        それ以外の不正行は ValidationError。画像の不存在・CRC 不一致はエラーにせず
        missing_indices に入れる。

    ZIP と、export/ があるフォルダではマニフェストを検証する。パートの不足・重複・
    世代混入は ValidationError とし、欠損フレーム扱いにしない。

    例外:
        ValidationError: 入力・スキーマ・マニフェストの違反。
        SecurityViolationError: 危険なパス、シンボリックリンク、サイズ上限超過。
        失敗時は、開いたファイルをすべて閉じてから送出する。

    戻り値の LoadedSession は呼び出し側が close する（with 文を推奨）。
    adjustments の警告も LoadedSession.warnings に含める。
    """
    raise NotImplementedError("S2-3c")
