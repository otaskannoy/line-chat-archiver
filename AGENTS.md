# AGENTS.md

本リポジトリで作業する LLM / エージェント向けの作業規則です。

## プロジェクト概要と構成

LINE のトーク履歴を画面で見たままローカル保存するための個人用ツール（1 リポジトリ 2 段構成）。

```text
line-chat-archiver/
├─ android/       # Kotlin 製の自動撮影ロガー（予定・外部 CV ライブラリなし）
├─ stitcher/      # Python 製の結合・PDF 出力ツール（予定）
├─ docs/          # 設計書
│  └─ devlog/     # 開発ログ・引継ぎサマリ
└─ samples/       # 合成ダミーデータのみ
```

## 主要ドキュメント

- 設計仕様: [docs/architecture.md](docs/architecture.md)
- セッション形式: [docs/session-format.md](docs/session-format.md)
- 実装計画・タスク: [docs/plan.md](docs/plan.md)
- 開発ログ運用ガイド: [docs/devlog/README.md](docs/devlog/README.md)
- 引継ぎサマリ（作業再開の入口）: [docs/devlog/handover.md](docs/devlog/handover.md)

## 開発ログ運用

- **開始時**: [docs/devlog/handover.md](docs/devlog/handover.md) と、その反映済み位置より後に追記された未反映セッションを必ず確認する。必要に応じ作業識別子（`phase0` 等）で `docs/devlog/devlog-*.md` を検索する。
- **終了時**: **ファイル変更・実機確認・技術検証を伴う作業**では、原則毎回必ず現行巻（最大連番の `docs/devlog/devlog-*.md`）末尾にセッションを追記し、同じタイミングで `docs/devlog/handover.md` の最終更新日・反映済み位置・進行中の作業を更新する（質問への単発回答や、ファイル変更を伴わない読み取り専用レビュー等は任意）。
- **LLM の交代を前提に記録する**: 作業する LLM は常に交代しうる。会話でしか伝わっていない前提・ユーザーの意向・未確認事項・次の手順・環境固有の注意を残し、開発ログと `handover.md` だけで再開できるようにする。
- **判断の記録**: 何を採用し、何を採用しなかったか（先送りを含む）を、理由とともに必ず開発ログに残す。
- **担当 AI の必須記載**: セッションの `担当` 欄には、作業した **AI ツール名・モデル名・役割** を必ず明記する（モデル名が不明な場合は「不明」と記し、推測しない）。
- 詳細・テンプレートは [docs/devlog/README.md](docs/devlog/README.md) を参照する。

## Git・実行環境と改行コード

- **Git 操作は Windows 側を使用する。** WSL 側の Linux `git` でステージ・コミット・チェックアウト等の書き込み操作を行わない。
- **ビルド・テスト環境の分担**: Android（`android/`）のビルド・実機操作は **Windows 側**（Android Studio / Windows JDK / `adb.exe`）で行い、Python（`stitcher/`）の実行・`pytest` は **WSL2 側の `.venv`** で行う。
- 改行コードは `.gitattributes` に従い、基本 **CRLF（UTF-8）**、`gradlew`・`*.sh` は **LF** とし、ファイル内で混在させない。
- **PR 作成時のレビュー確認**: Pull Request を新規作成したときは、作成後に **3 分（180 秒）のタイマーを予約** し、経過後に自動でレビュー・コメントを取得して結果を確認・報告する（作成時は自動レビューが走るため `/gemini review` の投稿は不要。180 秒後にレビューが付いていなければ投稿し、もう一度 180 秒後に確認する）。
- **PR 更新時のレビュー依頼**: Pull Request のブランチへ新規コミットを push して PR を更新したときは、PR コメントに単独行で `/gemini review` を付けてコードレビューをトリガーする。投稿後は **3 分（180 秒）のタイマー（`schedule` 等）を予約** し、経過後に自動でレビュー・コメントを取得して結果を確認・報告する。

## 並列オーケストレーション（herdr）運用

- **長い指示の受け渡し**: 他ペインへの長い指示は編集ツール（`write_file` 等）でリポジトリ外の一時ファイル（例：`/tmp/herdr-work/lca/req-<ID>.txt`）へ書く。`python3 -c ... > file` のような Python リダイレクトやヒアドキュメントで指示ファイルを作らない。
- **指示送信コマンドの統一**: 単独コマンドとして `herdr agent prompt <pane_id> "<ファイルパス> を読んで指示どおり実行してください" --wait --timeout <ms>` を実行する。コマンド置換（`$(...)`）・リダイレクト（`>`）・シェル連結（`;` / `&&`）を混ぜない（`command(herdr *)` のプレフィックス一致で許可確認なしに実行できるようにするため）。`herdr agent prompt` 非対応環境のみ、`herdr pane send-text <pane_id> "<短文>"` → 短い待機 → `herdr pane send-keys <pane_id> enter` へフォールバックする。
- **編集範囲と作業記録の分離**: 並列ワーカー同士で編集対象ファイルを完全分離し、各ワーカーは専用作業記録（`/tmp/herdr-work/lca/worklog-<ID>.md`）へ結果を出力する。共有ファイル（`docs/devlog/`・`docs/plan.md`）の更新と Git 書き込み操作はオーケストレーター単独で行う。

## 厳守・禁止事項

- 実 LINE キャプチャ画像、セッションデータ、出力 PDF、個人情報・認証情報を Git に入れず、開発ログにも記載せず、外部 LLM へ送信しない。テストには `samples/` の合成ダミーデータのみを使う。
- `session.json` は作成後不変とし、`stitcher/`（PC 側）からは元画像・`session.json`・`capture.jsonl` のすべてを不変（読み取り専用）として扱う。手動微調整は別ファイル `adjustments.json` に保存する。
- `android/` には外部 CV ライブラリを追加しない。
- 既存テストの期待値を根拠なく書き換えない。テストを削除・スキップしない。
- 実行していないテストを「成功した」と報告しない。
- 仕様が不明・曖昧な点や、前提と異なる挙動を見つけた場合は、推測で実装を進めずに報告して確認を取る。
