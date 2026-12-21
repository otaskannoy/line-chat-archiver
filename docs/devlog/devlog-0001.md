# 開発ログ 第1巻

- 担当：ユーザー（AI を利用した場合は名前と役割を各セッションに併記）
- 前巻：なし
- 開始理由：新規開始
- [ログ運用ガイド](README.md)

## user-20261221-a7k3m9

- 日時：2026-12-21 20:10 +09:00
- 担当：ユーザー（初期構成作成：Antigravity）
- テーマ：開発ログ運用の導入と現在地の記録
- 作業識別子：setup-devlog, phase0
- 確認した統合先のコミット：`aa35586`（`main`）
- 前提・参照：[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)、[AGENTS.md](../../AGENTS.md)
- 引継ぎ：`docs/devlog/` と `AGENTS.md` を整備。Windows 側 Git で差分確認・コミット後、Phase 0 実機検証（9 項目）へ進む。

### [DECISION] 開発ログ運用の採用と Git 環境の方針

- 承認内容と根拠：ユーザーの指示により、開発ログ運用を `docs/devlog/` で採用（個人＋複数 LLM 向けに単一現行巻＋`handover.md` の構成）。Git 操作は Windows 側を使用する。
- 適用範囲と反映先：リポジトリ全体。[docs/devlog/README.md](README.md)、[docs/devlog/handover.md](handover.md)、[AGENTS.md](../../AGENTS.md)、[README.md](../../README.md)

### [FACT] 現在地の確認

- コミット `aa35586` にて設計 v0.1（[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)）を凍結済み。
- リポジトリは Windows 側 Git でチェックアウトされており、既存ファイルは UTF-8 / CRLF で統一されている。WSL 側 Linux `git` で実行すると全ファイルに改行差分が出るため、変更操作は Windows 側 Git のみで行う。

### [OPEN] Phase 0 実機検証（9 項目）

- 確認済みの範囲：検証項目は [docs/architecture.md](../architecture.md) に定義済み。実機での計測は未着手。
- 次の作業：Android 実機で 9 項目（`takeScreenshot()` 最短間隔、オーバーレイ写り込み、輝度最小化、`adb pull` 可否、制限付き設定解除手順、終端ホールド方式、誤タップ・長押し誤爆、日付バッジ消滅・追加読込、WebP/PNG 比較）を計測し、結果を `[FACT]` として本ログに記録する。

## user-20261221-m4p8x2

- 日時：2026-12-21 20:13 +09:00
- 担当：ユーザー（ルール改定・記録：Antigravity / Gemini）
- テーマ：開発ログの必須記録ルール厳格化と `CLAUDE.md` の追加
- 作業識別子：setup-devlog
- 確認した統合先のコミット：`aa35586`（`main`）
- 前提・参照：[user-20261221-a7k3m9](#user-20261221-a7k3m9)、[AGENTS.md](../../AGENTS.md)、[docs/devlog/README.md](README.md)
- 引継ぎ：開発ログの記録義務と担当 AI（ツール名・モデル名・役割）の必須記載を明文化し、`CLAUDE.md` を追加。Windows 側 Git で差分確認・コミット後、Phase 0 実機検証へ進む。

### [DECISION] 開発ログの必須記録と担当 AI の明記ルール

- 承認内容と根拠：ユーザーの承認により、ファイル変更・調査・検証を伴う作業では原則毎回必ず開発ログと `handover.md` を更新し、`担当` 欄に AI ツール名・モデル名・役割を必須記載する方針に厳格化。あわせて Claude Code が `AGENTS.md` を参照するよう `CLAUDE.md` を配置。
- 適用範囲と反映先：リポジトリ全体。[AGENTS.md](../../AGENTS.md)、[CLAUDE.md](../../CLAUDE.md)、[docs/devlog/README.md](README.md)、[docs/devlog/handover.md](handover.md)
