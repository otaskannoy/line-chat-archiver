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

## user-20261221-lbnjdj

- 日時：2026-12-21 20:19 +09:00
- 担当：ユーザー（外部レビュー指摘の検証・記録：Claude Code / Claude Opus 5.5）
- テーマ：Gemini による読み取り専用レビュー指摘（8 件）の事実確認
- 作業識別子：review-gemini-1, phase0
- 確認した統合先のコミット：`d7d7d05`（`main`、`origin/main` より 1 コミット先行・未 push、`ac0a75a` を作者修正で amend 後）
- 前提・参照：[user-20261221-m4p8x2](#user-20261221-m4p8x2)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)、[AGENTS.md](../../AGENTS.md)、`.gitignore`
- 引継ぎ：各指摘はいずれも事実として成立。対応方針（下記 `[PROPOSAL]`）はユーザー未承認。ファイル変更は本ログと `handover.md` のみ。

### [FACT] 指摘内容の確認結果

- コミット作成者：`826ca4e`・`aa35586` と amend 前の `ac0a75a` で author 名・メールアドレスが異なっていた（リポジトリローカルの `user.name` / `user.email` は未設定・未 push）。その後 `d7d7d05` として amend 済み。
- `.gitignore`：`session.json` / `adjustments.json` がスラッシュなしで記載されており全階層に一致するため、`samples/` 配下の合成セッションも除外される。`captures/` が重複記載。`*.pdf`、署名鍵（`*.jks` / `*.keystore`）は未記載。
- 改行コード：WSL 側 `git ls-files --eol` で全 13 ファイルが `i/lf w/crlf`（インデックスは LF、作業ツリーは CRLF）。`.gitattributes` はなく、CRLF は Windows 側 `core.autocrlf` に依存している。WSL 側 `git status` で全ファイルが変更扱いになるが、`git diff --ignore-cr-at-eol` は差分なしで、改行のみの差分と確認。
- スクロール方向：[docs/architecture.md](../architecture.md) は「最下部で自動停止」「最下部確認用 `[0, 30px]`」から古い→新しい方向（下方向）の撮影を示唆する一方、Phase 0 項目 8 は「過去履歴の追加読み込み」を挙げており、撮影方向・`dy` の符号・結合順の定義が文書上にない。
- スキーマ：[docs/session-format.md](../session-format.md) は項目名リストのみ。キーは既存記述から事実上 camelCase だが、`crc32` / `sha256` の選択、`cropRect` の型、時刻形式、撮影状態の列挙値、`adjustments.json` のペア表現は未定義。
- 不変性と再開：`session.json` を不変とする記述（[AGENTS.md](../../AGENTS.md)、[docs/architecture.md](../architecture.md)）と、最終連番からの再開記述が併存し、撮影中の書き込み方式が未定義。
- 対応環境：minSdk・Python バージョンは未記載（`takeScreenshot()` は API 30 以上）。

### [PROPOSAL] 対応案（未承認）

- push 前に Windows 側 Git でリポジトリローカルの作者情報を設定し、`ac0a75a` を `--amend --reset-author` で作り直す（どの作者情報を使うかはユーザーが判断。`d7d7d05` として反映済み）。
- `.gitattributes` に `* text=auto eol=crlf` を追加し、Windows・WSL どちらでも作業ツリーを CRLF に揃える。
- `.gitignore` を整理（`captures/` 重複削除、`!samples/**/session.json` 等の例外、`*.pdf` と `!samples/**/*.pdf`、`*.jks` / `*.keystore`）。
- Step 1 着手前に、撮影方向と `dy` 符号規約、JSON サンプル付きスキーマ、撮影中の追記方式（例：フレーム情報を JSONL で追記し、PC 側からは不変）、minSdk / Python バージョンを [docs/session-format.md](../session-format.md) と [docs/architecture.md](../architecture.md) に追記する。

### [OPEN] 開発ログ記録対象の範囲

- 確認済みの範囲：[AGENTS.md](../../AGENTS.md) の文面では読み取り専用レビューも「調査」に該当し記録対象となるため、本セッションを記録した。
- 次の作業：読み取り専用レビューを記録対象に含めるか、「ファイル変更または実機・技術検証を伴う作業」に絞るかをユーザーが決める。

## user-20261221-r8k5v3

- 日時：2026-12-21 20:28 +09:00
- 担当：ユーザー（レビュー指摘の反映・記録：Antigravity / Gemini）
- テーマ：レビュー指摘（8 件＋補足）の設計・設定・規約への一括反映
- 作業識別子：review-gemini-1, phase0
- 確認した統合先のコミット：`d7d7d05`（`main`）
- 前提・参照：[user-20261221-lbnjdj](#user-20261221-lbnjdj)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)、[AGENTS.md](../../AGENTS.md)
- 引継ぎ：レビュー指摘と設計補足をすべて反映完了（amend 以外のファイル変更は未コミット）。Windows 側 Git で差分確認・コミット後、Phase 0 実機検証へ進む。

### [DECISION] ユーザー承認に基づく 5 項目および設計・設定の反映

- 承認内容と根拠：ユーザーの選択により、次の 5 項目と関連整理を一括反映。
  1. リポジトリローカルの Git 作者情報を `OTAS菅野 <156728881+otaskannoy@users.noreply.github.com>` に設定し、未 push の `ac0a75a` を `--amend --reset-author` で `d7d7d05` に修正。
  2. `.gitattributes` を案 A（基本 CRLF、`gradlew` / `*.sh` は LF、`*.jar` は binary）で追加。
  3. セッション保存構造を `session.json`（作成後不変）＋ `capture.jsonl`（追記専用・`type` 付きイベント同居）へ分離し、「画像書き込み完了 → JSONL 追記」の順序とクラッシュ時 3 パターン復旧を定義。PC 側（`stitcher/`）からは元画像・`session.json`・`capture.jsonl` すべてを不変（読み取り専用）とする。
  4. スクロール方向を **過去 → 最新（下向き・`direction: "down"`）**、最下部で自動停止、`dy > 0` を下方向進行と定義。
  5. 開発ログの必須記録対象を「ファイル変更・実機確認・技術検証を伴う作業」に絞り、読み取り専用レビュー等は任意とする。
- あわせて反映した整理：`.gitignore`（`captures/` 重複削除、`capture.jsonl`・`*.pdf`・署名鍵・APK/AAB・`.env` 追加、`samples/` 配下の合成データ例外追加）、`docs/session-format.md` の JSON 具体スキーマ（`camelCase` / ISO-8601 / `crc32`）、`plannedDy` 探索窓の倍率表記統一（`[plannedDy × 0.75, plannedDy × 1.25]`）、待機時間表記統一（終端ホールド時間・静止待機時間）、対応環境（Android 11 / API 30 以上、Python 3.11 以上）および Phase 0 記録先・判断基準。
- 適用範囲と反映先：`.gitattributes`、`.gitignore`、`AGENTS.md`、`CLAUDE.md`、`README.md`、`stitcher/README.md`、`docs/architecture.md`、`docs/session-format.md`、`docs/devlog/README.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- Windows 側 Git で `ac0a75a` を `d7d7d05` へ amend 済み（作者・メールは `OTAS菅野 <156728881+otaskannoy@users.noreply.github.com>`、対象 6 ファイルのみ）。新規反映分は未コミット・未 push。
- 全 11 ファイル（`.gitattributes`, `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `stitcher/README.md`, `docs/architecture.md`, `docs/session-format.md`, `docs/devlog/README.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 62 件すべてエラー 0 件、`docs/session-format.md` 内 JSON ブロック 2 件・JSONL ブロック 1 件（5 行）のパース成功を確認。
- Windows 側 `git.exe check-ignore -v` で、`sessions/`・`output/`・ルート直下の `session.json` / `capture.jsonl` / `adjustments.json` / `*.pdf` は無視され、`samples/` 直下および `samples/s1/` 配下の同名ファイルは `!samples/**` で除外解除されることを確認。

## user-20261221-k9t2w6

- 日時：2026-12-21 20:36 +09:00
- 担当：ユーザー（設計 v0.2 反映・記録：Antigravity / Gemini）
- テーマ：Opus 再レビュー指摘（9 件＋補足）の反映と設計 v0.2 化
- 作業識別子：review-opus-2, phase0
- 確認した統合先のコミット：`04adfb9`（`main`）
- 前提・参照：[user-20261221-r8k5v3](#user-20261221-r8k5v3)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)
- 引継ぎ：設計 v0.2 化と `.gitignore` 補強を反映完了（未コミット）。Windows 側 Git で差分確認・コミット後、Phase 0 実機検証へ進む。

### [DECISION] 設計 v0.2 化および再レビュー指摘 #1〜#8 の反映

- 承認内容と根拠：ユーザーの承認により、Opus 再レビュー指摘 #1〜#8 および追加 3 点を反映し、設計書・セッションフォーマットを `v0.2` に更新。
  - `event` を `start` / `pause` / `resume` の 3 種に絞り、`reason` 列挙値（`crash_recovery` を含む）を定義。`frame.status` から `error` を削除し `ok` / `retry_ok` のみに統一。
  - 再開時は最下部判定カウンタをリセットし、スクロール前に `full` でアンカー 1 枚目を撮影（最下部判定の連続カウントから除外）。
  - `dy` の数式定義（フレーム `i+1` の `y` 行目 ＝ フレーム `i` の `y + dy` 行目）、`cropRect` 等の半開区間 `[left, right) × [top, bottom)`、`adjustments.json` の `toIndex > fromIndex` 許容を明記。
  - Phase 0 全 9 項目すべてに判断基準を追記。
  - 電源断耐性として「`*.tmp` 書き込み → `sync()` → atomic rename → `capture.jsonl` 追記＋`sync()`」の順と、再開時の残留 `*.tmp` 削除を明記。
  - `.gitignore` に `frames/`・`*.zip`（`*.session.zip` を置換）と `!samples/**/frames/` を追加。
  - `docs/architecture.md`、`docs/session-format.md`、`README.md` のバージョン表記を `v0.2`（`formatVersion: "0.2"`）に統一。
- 適用範囲と反映先：`.gitignore`、`README.md`、`docs/architecture.md`、`docs/session-format.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [CORRECTION] 前回反映時の他 AI セッション本文への追記について

- 元の記録：[user-20261221-lbnjdj](#user-20261221-lbnjdj)（Claude Code / Claude Opus 5.5 担当）
- 訂正内容と根拠：`04adfb9` 反映時、ハッシュ差し替えに加えて amend 結果の補足を同セッションの `[FACT]`・`[PROPOSAL]` にも追記してしまった（担当欄は Claude Code のまま）。コミット済みのため元セッションは改変せず残し、今後は他 AI 担当セッションは最小差替えのみとし補足は自セッションへ追記する。

### [FACT] 反映後の確認結果

- 変更した 6 ファイル（`.gitignore`, `README.md`, `docs/architecture.md`, `docs/session-format.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 66 件すべてエラー 0 件、`docs/session-format.md` 内 JSON ブロック 2 件（ともに `formatVersion: "0.2"`）・JSONL ブロック 1 件（7 行、全行の `type` / `status` / `event` 妥当性含む）のパース成功を確認。
- 一時リポジトリに実ファイルを配置して `git status --short --ignored -uall` を実行し、`samples/frames/00000.webp`・`samples/s1/frames/00000.webp`・`samples/s1/session.json` は追跡対象（`??`）、`capture_part1.zip`・`sessions/s1/session.json`・`x/frames/00001.webp` は除外対象（`!!`）になることを確認。Windows 側 `git.exe status --short` でも対象 6 ファイルのみ変更（`M`）を確認。

## user-20261221-p3n7d4

- 日時：2026-12-21 20:42 +09:00
- 担当：ユーザー（軽微補足反映・記録：Antigravity / Gemini）
- テーマ：Opus 3 回目レビューの軽微な補足 3 点の反映
- 作業識別子：review-opus-3, phase0
- 確認した統合先のコミット：`f47bf4f`（`main`、push 済み）
- 前提・参照：[user-20261221-k9t2w6](#user-20261221-k9t2w6)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)
- 引継ぎ：設計 v0.2 の軽微な補足 3 点を反映完了（未コミット）。次は Phase 0 実機検証へ進む。

### [DECISION] 軽微な補足 3 点の反映

- 承認内容と根拠：ユーザーの指示により、Opus 3 回目レビューの任意補足 3 点を反映。
  1. `docs/session-format.md` の JSONL サンプル直前に `index: 1`〜`2` 省略の注記を追加。
  2. 撮影設定（`settleWaitMs` や ROI など）を変更する場合は既存セッションを書き換えず新しいセッションとして開始する旨を両文書に追記。
  3. Android 側の最下部判定で `full` と `captureRoi` を比較する際は、`cropRect` に基づき元画面座標上の同一範囲（ROI 中央 70%）を切り出して比較する実装注意点を `docs/architecture.md` に追記。
- 適用範囲と反映先：`docs/architecture.md`、`docs/session-format.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- 変更した 4 ファイル（`docs/architecture.md`, `docs/session-format.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 69 件すべてエラー 0 件、`docs/session-format.md` 内 JSON ブロック 2 件（`formatVersion: "0.2"`）・JSONL ブロック 1 件（7 行）のパース成功を確認。
- Windows 側 `git.exe status --short` で対象 4 ファイルのみ変更（`M`）を確認。

## user-20261221-h6v9c2

- 日時：2026-12-21 20:53 +09:00
- 担当：ユーザー（Issue #1 反映・コミット・記録：Antigravity / Gemini）
- テーマ：Issue #1（`session-format` 細部 3 点＋補足）の反映
- 作業識別子：issue-1, phase0
- 確認した統合先のコミット：`361852e`（`main`）
- 前提・参照：[user-20261221-p3n7d4](#user-20261221-p3n7d4)、[docs/session-format.md](../session-format.md)、[docs/architecture.md](../architecture.md)（GitHub Issue #1）
- 引継ぎ：Issue #1 の細部 3 点と補足を反映・コミット完了（未 push、Issue #1 は未クローズ）。次は Phase 0 実機検証へ進む。

### [DECISION] Issue #1 の細部 3 点および補足の反映

- 承認内容と根拠：ユーザーの指示により、GitHub Issue #1（Muse 指摘 3 点）および Opus・Gemini の補足を反映。
  1. CRC-32 を標準 IEEE（多項式 `0xEDB88320`）・エンコード後画像バイト列全体への計算と定義し、Kotlin/Python 参照式とテストベクタ（`"123456789"` → `"cbf43926"`）を明記。
  2. `imageFormat` と拡張子の対応表（`WEBP_LOSSLESS` → `.webp`、`PNG` → `.png`、セッション内混在なし）を追加し、`file` を `^frames/\d{5,}\.(webp|png)$` ＋ `"%05d".format(index)` 一致＋シンボリックリンク拒否に限定。あわせて ZIP 展開時の Zip Slip 対策を明記。
  3. `adjustments.json` の厳格バリデーション（`toIndex <= fromIndex`、`capture.jsonl` 上の未存在 index、半開区間 `[fromIndex, toIndex)` の重複、`dy` が非整数または負はエラー停止）、`dy == 0` の意味（新規行追加なしで起点維持）、`dy >= baseRoi高さ` の警告を明記。
- 適用範囲と反映先：`docs/session-format.md`、`docs/architecture.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- 変更した 4 ファイル（`docs/session-format.md`, `docs/architecture.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 73 件すべてエラー 0 件、`docs/session-format.md` の `### バリデーションとエラー条件` が 1 箇所のみであることを確認。
- `docs/session-format.md` 内 JSON ブロック 2 件（`formatVersion: "0.2"`）・JSONL ブロック 1 件（7 行、うち `frame` 3 行すべての `file` が `^frames/(\d{5,})\.(webp|png)$`・5 桁ゼロ埋め `index`・`.webp` 拡張子に一致）の検証に成功。
- Python 3 `format(zlib.crc32(b"123456789"), "08x")` が `"cbf43926"` を返すことを確認。

## user-20261221-t5m8r2

- 日時：2026-12-21 20:58 +09:00
- 担当：ユーザー（実装計画書作成・記録：Antigravity / Gemini）
- テーマ：実装計画・タスク一覧（`docs/plan.md`）の作成
- 作業識別子：plan, phase0
- 確認した統合先のコミット：`49d4e1e`（`main`、GitHub Issue #1 クローズ済みとのユーザー報告あり）
- 前提・参照：[user-20261221-h6v9c2](#user-20261221-h6v9c2)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)、[docs/plan.md](../plan.md)
- 引継ぎ：2 段階計画（Phase 0 と Step 2 `samples/`+`stitcher/` は今すぐ着手可、Step 1 `android/` 本実装詳細は Phase 0 結果で確定）を `docs/plan.md` に整備（PR 作成）。次はレビュー・マージ後、Phase 0 実機検証または `samples/`+`stitcher/` 先行タスクへ進む。

### [DECISION] 実装計画の置き場所と 2 段階構成

- 承認内容と根拠：ユーザーの指示により、実装計画・タスク一覧を `docs/plan.md` に作成。Phase 0（実機検証）と Step 2 先行（`samples/` + `stitcher/`）を今すぐ着手可能とし、Step 1（`android/` 本実装の詳細・採用パラメータ）は Phase 0 実測結果の後に確定する 2 段階構成を採用。
- 適用範囲と反映先：`docs/plan.md`、`AGENTS.md`、`README.md`、`docs/architecture.md`、`docs/devlog/README.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 確認状況

- ユーザーより GitHub Issue #1 のクローズを確認済みとの報告あり。
- 新規・変更 7 ファイル（`docs/plan.md`, `AGENTS.md`, `README.md`, `docs/architecture.md`, `docs/devlog/README.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 87 件すべてエラー 0 件、`devlog-0001.md` の全 8 セッション見出しを確認。
- Windows 側 `git.exe status --short` で対象 7 ファイルのみ（`?? docs/plan.md`、`M` 6 ファイル）を確認。

## user-20261221-v2q6b8

- 日時：2026-12-21 21:05 +09:00
- 担当：ユーザー（PR #2 レビュー反映・更新・記録：Antigravity / Gemini）
- テーマ：PR #2 レビュー指摘 3 点の `docs/plan.md` への反映
- 作業識別子：plan, pr-2
- 確認した統合先のコミット：`3d167cb`（`docs/implementation-plan`、PR #2）
- 前提・参照：[user-20261221-t5m8r2](#user-20261221-t5m8r2)、[docs/plan.md](../plan.md)（PR #2 `gemini-code-assist[bot]` レビュー）
- 引継ぎ：PR #2 のレビュー指摘 3 点を反映・push し、`/gemini review` で再レビューを依頼済み。

### [DECISION] PR #2 レビュー指摘 3 点の反映

- 承認内容と根拠：ユーザーの承認により、`gemini-code-assist[bot]` の 3 件の指摘を `docs/plan.md` に反映。
  1. `S2-3`: Zip Slip 対策の検証ロジックを具体化（`Path.resolve().is_relative_to()` / `os.path.commonpath` 等、シンボリックリンク拒否含む）。
  2. `S1-5`: Kotlin 側 CRC-32 出力形式を明記（小文字 8 桁ゼロ埋め 16 進数 `%08x`、`Locale.US` 指定）。
  3. `S1-6`: 停止判定での GC 抑制（計算用バッファ・縮小用 `Bitmap` の再利用）を明記。
- 適用範囲と反映先：`docs/plan.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- 変更した 3 ファイル（`docs/plan.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 89 件すべてエラー 0 件、`devlog-0001.md` の全 9 セッション見出しを確認。

## user-20261221-w4x9k1

- 日時：2026-12-21 21:10 +09:00
- 担当：ユーザー（PR #2 再レビュー反映・ルール追記・更新・記録：Antigravity / Gemini）
- テーマ：PR 更新時の `/gemini review` ルール化と PR #2 再レビュー指摘 2 点の反映
- 作業識別子：setup-rules, plan, pr-2
- 確認した統合先のコミット：`80c4ac3`（`docs/implementation-plan`、PR #2）
- 前提・参照：[user-20261221-v2q6b8](#user-20261221-v2q6b8)、[AGENTS.md](../../AGENTS.md)、[docs/devlog/README.md](README.md)、[docs/plan.md](../plan.md)（PR #2 `gemini-code-assist[bot]` 第 2 回レビュー）
- 引継ぎ：`/gemini review` 運用ルールと PR #2 再レビュー指摘 2 点をまとめてコミット・push し、PR #2 へ `/gemini review` をコメント投稿して再レビュー依頼済み。

### [DECISION] PR 更新ルール明文化および PR #2 再レビュー指摘 2 点の反映

- 承認内容と根拠：ユーザーの指示により、以下をまとめて反映。
  1. Pull Request のブランチへ新規コミットを push して PR を更新したときは、PR コメントに単独行で `/gemini review` を付けてコードレビューをトリガーする運用ルールを明文化（`AGENTS.md` / `docs/devlog/README.md`）。
  2. `S2-3`（`docs/plan.md`）: Zip Slip 対策について、ZIP エントリのシンボリックリンク属性の事前拒否＋相対パスの字面的検証（`..`・絶対パス表現・`\` 禁止）＋`os.path.commonpath` 等による二重検証を明記。
  3. `S1-6`（`docs/plan.md`）: 最下部の動くスタンプ等の動的領域を除外する判定（ブロック単位の Trimmed MAD 等）の検討をドラフトタスクに追記（設計 v0.2 本体は未変更、Phase 0 後に確定）。
- 適用範囲と反映先：`AGENTS.md`、`docs/devlog/README.md`、`docs/plan.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- 変更した 5 ファイル（`AGENTS.md`, `docs/devlog/README.md`, `docs/plan.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 93 件すべてエラー 0 件、`devlog-0001.md` の全 10 セッション見出しを確認。

## user-20261221-g7n3p5

- 日時：2026-12-21 21:28 +09:00
- 担当：ユーザー（LICENSE 削除・計画粒度詳細化・記録：Antigravity / Gemini）
- テーマ：`LICENSE`（MIT）の撤回削除と、メイン（Gemini Neon）／アシスタント（Qwen4）体制に向けた `docs/plan.md` の詳細化
- 作業識別子：license, plan, phase0
- 確認した統合先のコミット：`ad41909`（`main`、PR #2 マージ後）
- 前提・参照：[user-20261221-w4x9k1](#user-20261221-w4x9k1)、[docs/plan.md](../plan.md)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)
- 引継ぎ：`LICENSE` 削除および `docs/plan.md` の他 LLM 委任向け詳細化を `main` へ直接コミット。次は Phase 0（`P0-0`）または Step 2 先行（`S2-1`）へ進む。

### [DECISION] MIT ライセンスの撤回と LLM 役割分担に基づく計画詳細化

- 承認内容と根拠：ユーザーの決定により、次の 2 点を反映。
  1. `LICENSE`（MIT）ファイルを削除し、ライセンス未設定（通常の著作権保護・個人用ツール）に戻す。他ドキュメントからの `LICENSE` 参照がないことも事前に `grep` で確認済み。
  2. 開発を担当する LLM の体制を「メイン：Gemini Neon、アシスタント：Qwen4（ローカル LLM）」と定め、アシスタントへ安全に切り出せる粒度になるよう `docs/plan.md` を改訂：
     - 役割分担表（`[Main]` / `[Assistant可]` / `[Human]`）と Qwen4 切り出し原則（`S2-1` での骨格先行固定、1〜2 ファイル・15K トークン未満・会話ごと `/new`、曖昧時の推測禁止、メインによる実差分・テスト原本照合）を追加。
     - 技術スタック（Python: `numpy` + `Pillow` + `pytest` 最小構成、Android: `minSdk 30` + `org.json` + 外部 CV なし）、`stitcher/` の 8 モジュール分割と CLI 引数・終了コード（`0`/`1`/`2`）、未確定定数の設定クラス集約ルール、Phase 0 の人間/LLM 作業境界を明記。
     - `S2-3` を 1 ファイル単位の `S2-3a`（CRC-32・パス検証）・`S2-3b`（`adjustments` 検証）・`S2-3c`（フォルダ/ホワイトリスト ZIP ローダ）に分割し、PR #2 第 3 回レビューの有効観点（ホワイトリスト ZIP 展開、`dy ≈ 0` 基準フレーム維持、ページ単位順次 PDF 出力）も統合。
- 適用範囲と反映先：`LICENSE`（削除）、`docs/plan.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- `LICENSE` ファイルの削除を確認。更新した 3 ファイル（`docs/plan.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）の UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown の相対リンク・アンカー 100 件すべてエラー 0 件、`devlog-0001.md` の全 11 セッション見出しを確認。
- Windows 側 `git.exe status --short` で対象 4 件のみ（`D LICENSE`、`M` 3 ファイル）を確認。

## user-20261221-c8f4j2

- 日時：2026-12-21 21:38 +09:00
- 担当：ユーザー（実装前仕様・計画の事前確定・記録：Antigravity / Gemini）
- テーマ：実装開始後に迷いやすい未決仕様 5 点＋周辺設計・環境分担の事前確定
- 作業識別子：plan, architecture, session-format, phase0
- 確認した統合先のコミット：`8fe577c`（`main`）
- 前提・参照：[user-20261221-g7n3p5](#user-20261221-g7n3p5)、[docs/architecture.md](../architecture.md)、[docs/session-format.md](../session-format.md)、[docs/plan.md](../plan.md)、[AGENTS.md](../../AGENTS.md)
- 引継ぎ：実機計測（Phase 0 の 9 項目）以外の設計・入出力形式・環境分担・クラス/モジュール構成をすべて事前確定済み。これ以降は実装中に仕様で迷わず `P0-0` または `S2-1` からそのまま着手可能。

### [DECISION] 実装前の未決 5 点および構造・運用方針の確定

- 承認内容と根拠：ユーザーの選択（A1〜A5）により、実装開始後の手戻り・混乱を防ぐため以下を事前確定し、それぞれの正本文書へ反映。
  1. **Android `baseRoi` 設定方式**: 画面高さ比率の初期枠をベースに、開始前オーバーレイの上下 2 本のガイド線で調整し `SharedPreferences` に保存して再利用する。あわせて結合出力（PDF・分割画像）に採用する縦範囲は `full`・`captureRoi` とも元画面座標の `baseRoi` に統一し、ステータスバー・ヘッダ・下部入力欄の混入を防ぐ。
  2. **PDF ページサイズ方式**: 横幅は `baseRoi` 幅に固定し、縦は改ページ位置ごとの可変長ページ（余白パディングなし、ページ単位の順次レンダリング・書き出しで OOM 防止）。
  3. **手動微調整（`adjustments.json`）の補助**: GUI は作らず、診断レポート `report.json`（上位候補 `dy` リスト等）と `LOW` / `FAILED` 区間の継ぎ目比較プレビュー画像（`--seam-previews <dir>`）を CLI 出力する。
  4. **500 フレーム分割 ZIP 仕様**: 無圧縮（`STORE`）で `<session_id>.part001.zip` に `session.json`＋`capture.jsonl` 全文＋先頭フレーム群、`part002.zip` 以降はフレーム群のみを格納（同一フォルダ展開で衝突なく復元可、`stitcher/` もフォルダ・単一 ZIP・分割 ZIP の直接読込に対応）。
  5. **ビルド・テスト実行環境の分担**: Android（`android/`）は Windows 側（Android Studio / JDK / `adb.exe`）でビルド・実機操作し、Python（`stitcher/`）は WSL2 側の `.venv` で実行・テストする。
  - あわせて事前固定した構造：`android/` のパッケージ名（`io.github.otaskannoy.linechatarchiver`）と本体クラス構成＋Phase 0 専用 `probe` サブパッケージ分離、`stitcher/` の設定クラス `StitchConfig` を含む全モジュール分割と CLI オプション確定、`samples/` の最小フィクスチャ（`samples/minimal_v02/` のみコミット、テスト用大量データは `tmp_path` に固定 seed で動的生成）方針。
- 適用範囲と反映先：`docs/architecture.md`、`docs/session-format.md`、`docs/plan.md`、`AGENTS.md`、`docs/devlog/devlog-0001.md`、`docs/devlog/handover.md`

### [FACT] 反映後の確認結果

- 更新した 6 ファイル（`docs/architecture.md`, `docs/session-format.md`, `docs/plan.md`, `AGENTS.md`, `docs/devlog/devlog-0001.md`, `docs/devlog/handover.md`）すべての UTF-8 / 純粋な CRLF 統一を確認（混在なし）。
- 全 Markdown 相対リンク・アンカー 101 件すべてエラー 0 件、`docs/session-format.md` 内 JSON ブロック 3 件（`session.json`, `adjustments.json`, `report.json`、すべて `formatVersion: "0.2"`）・JSONL ブロック 1 件（7 行）のパース成功を確認。
- Windows 側 `git.exe status --short` で対象 6 ファイルのみ変更（`M`）を確認。

## user-20261221-jgl0cw

- 日時：2026-12-21 21:46 +09:00
- 担当：ユーザー（plan.md レビュー・技術検証・記録：Claude Code / Claude Opus 5.5）
- テーマ：`docs/plan.md` と関連仕様変更（`361852e..cfa5feb`）のレビュー
- 作業識別子：review-plan-1, step2-stitcher
- 確認した統合先のコミット：`cfa5feb`（`main`）
- 前提・参照：[user-20261221-c8f4j2](#user-20261221-c8f4j2)、[docs/plan.md](../plan.md)、[docs/session-format.md](../session-format.md)、[docs/architecture.md](../architecture.md)
- 引継ぎ：下記 `[PROPOSAL]` はユーザー未承認。`S2-1`（骨格確定）・`S2-6`（PDF 出力）着手前に判断が必要な点を含む。

### [FACT] 技術検証と確認結果

- Pillow 13.0.0（作業用一時 venv）の `PdfImagePlugin._save` は、`save_all=True` 時に `append_images` の全要素をリストへ集めてから書き出す実装であることをソースで確認。ページ画像を生成しながら渡しても、読み込んだ画素データは保存完了まで解放されない。
- 同環境で、既存 PDF に `save(path, append=True, resolution=420)` で 1 ページずつ追記でき、高さの異なるページ（300px / 200〜202px）を混在させて 4 ページの PDF になることを確認。
- `docs/plan.md` の節番号参照に誤りがある（第 1 節で確定表を「第 6 節」、クラス構成を「第 6 節」としているが、実際は確定表が第 7 節、クラス構成が第 3 節）。
- `docs/plan.md` のモジュール一覧に `stitcher/__main__.py` がなく、`python -m stitcher` の CLI 仕様と整合しない。
- GitHub リポジトリは公開（`PUBLIC`）で、`LICENSE` 削除後はライセンス未設定。

### [PROPOSAL] 計画への補足（未承認）

- PDF の省メモリ順次出力は `save_all` + `append_images` ではなく、1 ページ目を通常保存し 2 ページ目以降を `append=True` で追記する方式に固定し、`S2-6` にメモリ使用量の上限テストを加える。
- 分割 ZIP の各パートが含むフレームを `index` 範囲（`partNNN` = `[500×(N−1), 500×N)`）で定義し、`capture.jsonl` から期待されるパートが欠けている場合は欠損フレーム復旧ではなく入力エラー（終了コード `2`）とする。
- 未解決 `FAILED` 時（終了コード `1`）に PDF を出力するか、`LOW` のみの場合の終了コードを明記する。
- `stitcher/` は `stitcher/pyproject.toml` + `stitcher/src/stitcher/`（`__main__.py` を含む）+ `stitcher/tests/` の src レイアウトとする。
- ZIP はアプリが生成したものだけを直接読み込み対象とし、ディレクトリエントリ（`frames/`）は無視・同名エントリ重複は拒否、と明記する。ZIP 内と `--adjustments` の両方に `adjustments.json` がある場合の優先順位も決める。

### [FACT] リポジトリ公開の理由（ユーザー説明）

- リポジトリを公開（`PUBLIC`）にしているのは GitHub Actions を利用するため。ライセンス未設定のまま公開を継続する（上記 `[FACT]` のライセンス指摘は対応不要）。Actions のログ・成果物も公開されるため、ワークフローでは `samples/` と合成データのみを扱う。

### [FACT] 追加検証：Pillow の PDF 画像圧縮方式

- Pillow 13.0.0 の `PdfImagePlugin` は `RGB` / `L` / `CMYK` 画像を `DCTDecode`（JPEG・非可逆）で埋め込む。`quality=95` や `subsampling=0` は反映される（1080×3000px の文字画像で 148KB → 228KB → 264KB）が、可逆にはならない。可逆なのは `1`（CCITT）と `P`（ASCIIHex・256 色）のみ。

### [PROPOSAL] 推奨案（review-plan-1 の 1〜4、未承認）

1. PDF：`stitcher/pdf_writer.py` に依存なしの最小 PDF ライター（`FlateDecode` 可逆圧縮・ページ単位で書き出し、最後に xref を書く）を実装する。可逆性とメモリ一定を同時に満たす。代替は Pillow の `append=True`（JPEG `quality=95`, `subsampling=0`）で、可逆な原本は分割 PNG/WebP 出力とする。どちらでも、ページ数を変えてピークメモリが増えないことを `S2-6` のテストで確認する。
2. 分割 ZIP：`partNNN` は index `[500×(N−1), 500×N)` を格納。ファイル名の接頭辞は `sessionId` と一致必須。`capture.jsonl` の最大 index から必要なパート数を算出し、不足・余剰・範囲外フレームは終了コード `2`。Android 側のエクスポートは一時停止中のみ許可する。
3. `FAILED`：`LOW` のみなら終了コード `0`（警告と `report.json`）。`FAILED` が残る場合は `-o` の PDF を書かず、`<stem>.draft.pdf`（未結合の継ぎ目で強制改ページ＋区切り帯）と `report.json`・継ぎ目プレビューを出力して終了コード `1`。
4. `stitcher/`：`stitcher/pyproject.toml`、`stitcher/src/stitcher/`（`__main__.py` を含む）、`stitcher/tests/` の src レイアウト。`S2-1` の smoke テストにリポジトリ直下からの `python -m stitcher --help` 実行を含める。

### [FACT] Issue 起票

- 本セッションの指摘（PDF 出力方式、分割 ZIP 欠落検出、`FAILED` 時出力、src レイアウト、軽微 3 点）を GitHub Issue #4 に起票した。

## user-20261221-yshlaa

- 日時：2026-12-21 21:58 +09:00
- 担当：ユーザー（Issue #4 コメント検討・技術検証・記録：Claude Code / Claude Opus 5.5）
- テーマ：PDF の可逆圧縮サイズ実測と Issue #3 との重複整理
- 作業識別子：review-plan-1, step2-stitcher
- 確認した統合先のコミット：`1fd8215`（`main`）
- 前提・参照：[user-20261221-jgl0cw](#user-20261221-jgl0cw)、GitHub Issue #3・#4
- 引継ぎ：下記 `[PROPOSAL]` はユーザー未承認。反映時は Issue #3 と #4 をあわせて確認する。

### [FACT] 合成ページでのサイズ比較

- 作業用一時 venv（Pillow 13.0.0）で、1080×3000px の合成ページ（単色背景・吹き出し・文字・写真風ブロック）を各方式で圧縮した。写真風ブロックはランダム画像を拡大・ぼかしたもので、実データの傾向とは異なりうる。
  - 生 RGB：9,720,000 B
  - Flate（予測なし）：2,724,198 B
  - PNG（Flate＋PNG 予測、`optimize=True`）：1,598,646 B
  - WebP lossless（`method=6`）：1,006,928 B
  - JPEG `quality=75`（Pillow 既定）：268,648 B
  - JPEG `quality=95`, `subsampling=0`：770,015 B
- PDF の `FlateDecode` は `/DecodeParms` の `/Predictor 15`（PNG 予測）に対応するため、PNG の IDAT データをそのまま埋め込めば PNG と同程度のサイズで可逆にできる。予測なしの Flate と比べて約 4 割小さい。

### [FACT] Issue #3 との重複

- 先行する Issue #3（Muse）と #4 が、パッケージ配置と `__main__.py`、`FAILED` 時の PDF 出力有無、`adjustments.json` の優先順位で重複している。#4 起票時に #3 を確認していなかった。
- #3 にのみある項目：`S2-3b` の依存（有効 index 集合を引数で受けるシグネチャ）、Qwen4 依頼パケット（抜粋で渡す運用）、ZIP 展開後の総サイズ上限、分割 ZIP のエクスポート世代識別。

### [PROPOSAL] 追加の推奨案（未承認）

- PDF：可逆を既定とし、PNG 予測付き `FlateDecode`（PNG の IDAT を埋め込む方式）で書き出す。共有用にサイズを抑える `--pdf-compression jpeg` 等のオプションを設ける。最終判断は実データで手元計測する（実データは外部へ出さない）。
- 分割 ZIP：ファイル名だけでの照合では古い世代のパート混入を防げないため、各パートに `export/partNNN.json`（`sessionId`, `exportId`, `partNumber`, `partCount`, index 範囲）を格納し、全パートの `exportId` 一致と `partCount` の充足を確認する。ホワイトリストに `^export/part\d{3}\.json$` を追加する。#4 の 2 番の提案（ファイル名照合）はこれで置き換える。

### [FACT] Issue 返信

- 本セッションのサイズ実測と Issue #3 との重複整理を、GitHub Issue #4 にコメントとして投稿した。

## user-20261221-xqqoia

- 日時：2026-12-21 22:04 +09:00
- 担当：ユーザー（Issue #3・#4 の反映・記録：Claude Code / Claude Opus 5.5）
- テーマ：Issue #3・#4 の指摘を `plan.md`・`session-format.md`・`architecture.md` へ一括反映
- 作業識別子：review-plan-1, step2-stitcher
- 確認した統合先のコミット：`af3d791`（`main`）
- 前提・参照：[user-20261221-jgl0cw](#user-20261221-jgl0cw)、[user-20261221-yshlaa](#user-20261221-yshlaa)、GitHub Issue #3・#4
- 引継ぎ：#3・#4 の全項目を反映。push 後に両 Issue をクローズする。次は `S2-1`（`stitcher/` 骨格確定）または `P0-0`。

### [DECISION] Issue #3・#4 の反映内容

- 承認内容と根拠：Issue #4 上で Muse と方針が合意し、ユーザーが反映を指示（「進めて」）。
  1. PDF：Pillow の PDF 出力は使わず、外部依存なしの最小 PDF ライターでページごとに書き出す。既定は可逆（PNG 予測付き `FlateDecode`）、共有用に `--pdf-compression jpeg`（`quality=95`, `subsampling=0`）。
  2. 未解決 `FAILED`：`-o` の PDF は書かず `<stem>.draft.pdf`（強制改ページ＋`UNJOINED <from>-><to>` 区切り帯）・`<stem>.report.json`・`<stem>_seams/` を出力し終了コード `1`。`LOW` のみは終了コード `0`。
  3. 分割 ZIP：パート `N` は index `[500×(N−1), 500×N)`。単一 ZIP を含む全パートに `export/partNNN.json`（`sessionId`, `exportId`, `partNumber`, `partCount`, `frameIndexRange`）を格納し、世代混入・不足・余剰は終了コード `2`。エクスポートは一時停止中のみ。500 フレーム以下は単一 ZIP。
  4. ZIP 安全対策：再圧縮 ZIP の拒否、ディレクトリエントリは `frames/`・`export/` のみ無視、同名重複・`STORE` 以外は拒否、サイズ上限（1 エントリ `64 MiB`、1 アーカイブ合計 `2 GiB`、`StitchConfig` で変更可）。
  5. `adjustments.json`：`--adjustments` 指定時はそれのみ使用。使用元を標準エラー出力と `report.json` の `adjustmentsSource` に記録。
  6. `stitcher/`：src レイアウト（`stitcher/pyproject.toml`、`stitcher/src/stitcher/`、`stitcher/tests/`）と `__main__.py`。リポジトリ直下の `.venv` に editable install。`S2-1` の smoke テストでリポジトリ直下からの `python -m stitcher --help` を確認。
  7. `S2-3b`：有効 index 集合と `baseRoi` 高さを引数で受け取るシグネチャを `S2-1` で固定し、`S2-3c` を待たずに着手可。
  8. Qwen4 依頼パケット：正本を丸ごと渡さず、`[Main]` が必要な節の抜粋とシグネチャ・完了確認コマンドをまとめて渡す。15K トークンはパケット全体で数える。
  9. `plan.md` の節番号参照を修正（確定表は第 7 節、クラス構成は第 3 節）、モジュール数の表記を「10 モジュール＋`__main__.py`」に修正。
- 適用範囲と反映先：[docs/plan.md](../plan.md)、[docs/session-format.md](../session-format.md)、[docs/architecture.md](../architecture.md)

### [FACT] 反映後の確認結果

- 更新した 3 文書と本ログ・`handover.md` の UTF-8 / CRLF 統一を確認（混在なし）。
- `docs/session-format.md` の JSON ブロック 4 件（`session.json`、エクスポートマニフェスト、`adjustments.json`、`report.json`）と JSONL ブロック（7 行）のパース成功、3 文書の相対リンク切れなしを確認。

## user-20261222-s2p1a7

- 日時：2026-12-22 20:12 +09:00
- 担当：ユーザー（統括・レビュー・Git/PR：Antigravity / Gemini Neon、実装：Claude Code / Opus 5.6）
- テーマ：`S2-1`（`stitcher/` Python 骨格・設定・共通型・スタブ・smoke テスト）実装と PR-A 作成
- 作業識別子：step2-stitcher, s2-1
- 確認した統合先のコミット：`60d13b8`（`main`）
- 前提・参照：[user-20261221-xqqoia](#user-20261221-xqqoia)、[docs/plan.md](../plan.md)、[docs/session-format.md](../session-format.md)
- 引継ぎ：`S2-1` 完了・PR-A（`feat/s2-1-skeleton`）作成済み。次は `feat/s2-2-3-loader-and-synthetic` で `S2-3a` → `S2-3b` → `S2-3c` → `S2-2` を Qwen4（`w6:p3`）へ 1 タスクずつ切り出す。

### [FACT] 実装・検証結果

- リポジトリ直下に `.venv`（Python 3.14.4、`numpy 2.5.5`、`Pillow 13.0.0`、`pytest 9.2.0`、`setuptools 84.2.1`）を作成し、`stitcher/` を editable install 済み。
- `w6:p2`（Claude Code / Opus 5.6）が `stitcher/` 配下に 11 ファイル（`pyproject.toml`, `__init__.py`, `__main__.py`, `config.py`, `models.py`, `cli.py`, スタブ 4 本 `crc_and_path.py`/`adjustments.py`/`session_loader.py`/`synthetic.py`, `tests/test_smoke.py`）を作成。
- 統括側で再検証：`.venv/bin/python -m pytest -q stitcher/tests/test_smoke.py` → `32 passed in 0.33s`（終了コード `0`）、リポジトリ直下からの `.venv/bin/python -m stitcher --help` 成功（終了コード `0`）。
- 全 11 ファイル＋更新文書の UTF-8 / 純粋 CRLF を確認。Python 3.11〜3.13 での動作は未確認。
- `cli.py` の未実装暫定終了コードは `70`（`S2-6` で置換）。`docs/plan.md` 内の Pillow 用途記述の残り（PDF 出力）を修正。
- `S2-3b` で `parse_adjustments_bytes` を追加し、ZIP 内 `adjustments.json` の `adjustmentsSource` は `<zip名>:adjustments.json` とする方針に整理。

## user-20261222-s23b4k

- 日時：2026-12-22 20:22 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Sonnet 5.6）
- テーマ：`S2-3b`（`adjustments.py` ローダ＆厳格バリデータ）実装完了と並列体制拡張
- 作業識別子：step2-stitcher, s2-3b
- 確認した統合先のコミット：`da741fc`（`feat/s2-1-skeleton` → `feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s2p1a7](#user-20261222-s2p1a7)、[docs/session-format.md](../session-format.md)
- 引継ぎ：`S2-3b` 完了。`w6:p4`（Sonnet 5.6）は続けて `S2-3c`（`session_loader.py`）へ着手。`w6:p2`（Opus 5.6）は `S2-2`、`w6:p3`（Qwen4）は `S2-3a` を並列実行中。

### [DECISION] 並列オーケストレーションと専用作業記録の運用開始

- 編集対象ファイルの完全分離＋各ワーカー専用作業記録（`/tmp/herdr-work/lca/worklog-*.md`）＋共有ファイル（`devlog` / `handover` / `plan`）と Git 操作はオーケストレーター単独の運用を採用。
- 追加ペイン `w6:p4`（Claude Code / Sonnet 5.6）を軽〜中量実装担当として組み込み、3 並列稼働へ移行。

### [FACT] `S2-3b` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-3B-01.md`（所要 46 秒）。
- 変更・作成：`stitcher/src/stitcher/adjustments.py`（`parse_adjustments_bytes` 追加＋`load_adjustments` 実装）、`stitcher/tests/test_adjustments.py`（UTF-8 / CRLF）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_adjustments.py` → `62 passed in 0.25s`（終了コード `0`）。
- 実装確認：`type(v) is int` での `bool` 拒否、全エラーメッセージへの配列インデックスと `(fromIndex, toIndex)` 付与、半開区間 `[fromIndex, toIndex)` 重複検出、`dy == 0` 許容・`dy >= base_roi_height` 警告、`RecursionError` 変換を確認。
- 仕様判断：BOM 付き UTF-8 は正本（UTF-8）通り `ValidationError` で拒否を維持（Windows 手編集で困った場合に再検討）。

## user-20261222-s22m9q

- 日時：2026-12-22 20:23 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Opus 5.6）
- テーマ：`S2-2`（合成ダミーセッション生成器・極小フィクスチャ `samples/minimal_v02/`）実装完了
- 作業識別子：step2-stitcher, s2-2
- 確認した統合先のコミット：`da741fc`（`feat/s2-1-skeleton` → `feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s23b4k](#user-20261222-s23b4k)、[docs/session-format.md](../session-format.md)
- 引継ぎ：`S2-2` 完了。`w6:p2`（Opus 5.6）は `S2-4`（`overlap.py`）へ並列着手。`w6:p4`（Sonnet 5.6）は `S2-3c`、`w6:p3`（Qwen4）は `S2-3a` を実行中。

### [FACT] `S2-2` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-2-01.md`（所要 3 分 36 秒）。
- 変更・作成：`stitcher/src/stitcher/synthetic.py`、`stitcher/tests/test_synthetic.py`、`samples/minimal_v02/`（7 ファイル、合計 41,807 バイト）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_synthetic.py` → `26 passed in 4.43s`（終了コード `0`）、`samples/minimal_v02` の総サイズ `41,807` バイトを確認。
- 主な設計確認：縦長仮想トークからのオンデマンド描画、`corrupt_indices` の中央 1 バイト反転（サイズ不変で CRC のみ不一致）、負の `dys` 許容（`dy < 0` テスト用）、固定日時での決定論 `STORE` ZIP 生成（全パート `export/partNNN.json` 格納）。
- 未確認：500 フレーム超の実サイズ分割は未実行（`frames_per_part=2` で確認済み）。

## user-20261222-s23c8p

- 日時：2026-12-22 20:26 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Sonnet 5.6）
- テーマ：`S2-3c`（`session_loader.py` フォルダ／単一 ZIP／分割 ZIP ローダ）実装完了と `S2-3a` タイムアウト引継ぎ
- 作業識別子：step2-stitcher, s2-3c, s2-3a
- 確認した統合先のコミット：`da741fc`（`feat/s2-1-skeleton` → `feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s22m9q](#user-20261222-s22m9q)、[docs/session-format.md](../session-format.md)
- 引継ぎ：`S2-3c` 完了。`S2-3a` は `w6:p3`（Qwen4）が 10 分タイムアウトのため中断し、`crc_and_path.py` レビューと `test_crc_and_path.py` 作成を `w6:p4`（Sonnet 5.6）へ引き継ぐ。`w6:p2`（Opus 5.6）は `S2-4`（`overlap.py`）を実行中。

### [FACT] `S2-3c` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-3C-01.md`（所要 3 分 3 秒）。
- 変更・作成：`stitcher/src/stitcher/session_loader.py`、`stitcher/tests/test_session_loader.py`（UTF-8 / CRLF）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_session_loader.py` → `84 passed in 1.88s`（終了コード `0`）。
- 仕様・セキュリティ確認：`orig_filename` による Zip Slip / NUL / `\` / `..` / 絶対パス / ドライブ名 / 末尾改行検査、`S_ISLNK` シンボリックリンク拒否、全エントリ名先検査による再圧縮 ZIP 案内、`STORE` 強制とサイズ上限・ヘッダ整合性、マニフェスト `partNumber` 連番と `frameIndexRange` 被覆検証、`type(value) is not int` での `bool` 拒否、`parse_adjustments_bytes` 連携と `adjustmentsSource` 記録を確認。
- 仕様判断の確認：ZIP 構造／CRC 破損は `ValidationError`、`capture.jsonl` の `crc32`／`byteSize` 不一致は `missing_indices` 扱い、`export/` 内非マニフェストファイルは警告して無視。

### [OPEN] `S2-3a` タイムアウトと引継ぎ

- `w6:p3`（OpenCode / Qwen4-35B-A3B）の `TASK-S2-3A-01` は 10 分の待ち上限に到達（`crc_and_path.py` は作成済み、`test_crc_and_path.py` 未作成）。
- ルールに従い `w6:p3` を中断し、`w6:p4`（Sonnet 5.6）へ `TASK-S2-3A-02`（`crc_and_path.py` 確認・`test_crc_and_path.py` 作成）を引き継ぐ。

## user-20261222-s23a2f

- 日時：2026-12-22 20:28 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、初期実装：OpenCode / Qwen4-35B-A3B、仕上げ・レビュー・テスト：Claude Code / Sonnet 5.6）
- テーマ：`S2-3a`（`crc_and_path.py`）完了と PR-B（`feat/s2-2-3-loader-and-synthetic`）統合準備
- 作業識別子：step2-stitcher, s2-3a, pr-b
- 確認した統合先のコミット：`da741fc`（`feat/s2-1-skeleton` → `feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s23c8p](#user-20261222-s23c8p)、[docs/session-format.md](../session-format.md)
- 引継ぎ：PR-B 対象（`S2-2`・`S2-3a`・`S2-3b`・`S2-3c`）の 246 件テストがすべて通過。`overlap.py` 以外を明示ステージして PR-B を作成する。`w6:p2`（Opus 5.6）は引き続き `S2-4`（`overlap.py`）を実行中。

### [FACT] `S2-3a` 仕上げ・PR-B 全体検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-3A-02.md`（所要 41 秒）。
- `w6:p3`（Qwen4）は 12 分 28 秒（8.6 tok/s）時点で二重 `Escape` により中断（`crc_and_path.py` のみ作成済み、テスト未作成）。以後、Qwen4 には軽量な確認／単一コマンド系を優先し、複数ファイルの実装は Claude 系へ配分する。
- レビュー修正：`validate_frame_path` で `index=True`/`False` が `"00001"`/`"00000"` に一致してすり抜ける不具合を Sonnet 5.6 が検出し、`type(index) is not int or index < 0` を `ValidationError` で拒否するよう修正。
- 作成：`stitcher/tests/test_crc_and_path.py`（42 テスト、UTF-8 / CRLF）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_smoke.py stitcher/tests/test_synthetic.py stitcher/tests/test_crc_and_path.py stitcher/tests/test_adjustments.py stitcher/tests/test_session_loader.py` → `246 passed in 4.83s`（終了コード `0`）。
- 未確認：Windows Python 上での実行、Windows ジャンクションの `ensure_not_symlink` 挙動。

## user-20261222-s24o6v

- 日時：2026-12-22 20:32 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Opus 5.6）
- テーマ：PR-B（#7）作成、`S2-4`（`overlap.py` 重なり推定エンジン）実装完了
- 作業識別子：step2-stitcher, pr-b, s2-4, pr-c
- 確認した統合先のコミット：`37d5cbb`（`feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s23a2f](#user-20261222-s23a2f)、[docs/architecture.md](../architecture.md)
- 引継ぎ：PR-B [#7](https://github.com/otaskannoy/line-chat-archiver/pull/7) 作成済み（未マージ）。`S2-4` 完了を受け、`feat/s2-4-overlap` へ切り替えて全件テスト回収後に PR-C を作成し、続けて PR-D（`S2-5`〜`S2-7`）へ進む。

### [FACT] PR-B 作成

- コミット `37d5cbb`（18 ファイル、2405 insertions / 29 deletions）を `origin/feat/s2-2-3-loader-and-synthetic` へ push。
- PR [#7](https://github.com/otaskannoy/line-chat-archiver/pull/7)（`feat/s2-2-3-loader-and-synthetic` → `feat/s2-1-skeleton`）を作成。

### [FACT] `S2-4` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-4-01.md`（所要 7 分 12 秒）。
- 作成：`stitcher/src/stitcher/overlap.py`、`stitcher/tests/test_overlap.py`（UTF-8 / CRLF、`config.py` 未変更）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_overlap.py` → `51 passed in 9.77s`（終了コード `0`）。
- 未学習 seed（300〜315、内容 6 種、1920 ペア）での参考評価：範囲内 1152 ペアすべて 1 位正答（HIGH 1140 / LOW 11 / FAILED 1）、範囲外 768 ペア（FAILED 717 / LOW 50 / 誤 HIGH 1）。
- 閾値（`OverlapThresholds` 6 個）：`min_patch_variance=4.0`、`high_max_score=5.0`、`failed_min_score=7.0`、`high_min_margin=0.7`、`high_min_gap=2.0`、`high_min_patches=3`（合成データ基準、実データ未検証）。

### [DECISION] `S2-4` 設計判断の承認

- 低分散パッチ除外を「片側でも単色」ではなく「両側とも単色」のみに変更する判断を承認（まばらな画面で誤った `dy` が HIGH になるのを 16 件→1 件へ大幅低減）。
- `estimate_session_transitions` は `crop_rect` 参照のため `frames: Sequence[FrameRecord]` を受け取る形を承認。
- 粗探索は 1/2 縮小の開始行を 1px ずらした組も併用し、奇数 `dy` の候補漏れを防止。

## user-20261222-s25a4m

- 日時：2026-12-22 20:42 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Sonnet 5.6）
- テーマ：PR-C（#8）作成、`S2-5`（`assembler.py`）完了、Sonnet 2 ペイン（`w6:p5`/`w6:p6`）追加
- 作業識別子：step2-stitcher, pr-c, s2-5, s2-7, audit
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap` → `feat/s2-5-7-assembler-pdf-cli`）
- 前提・参照：[user-20261222-s24o6v](#user-20261222-s24o6v)、[docs/session-format.md](../session-format.md)
- 引継ぎ：PR-C [#8](https://github.com/otaskannoy/line-chat-archiver/pull/8) 作成済み（未マージ）。`S2-5` 完了。`w6:p2`（Opus 5.6）で `S2-6`（`pdf_writer.py` + `cli.py`）を実行中。追加された `w6:p5`（Sonnet 5.6）へ `S2-7`（`test_regression.py`）、`w6:p6`（Sonnet 5.6）へ PR-A〜C 読み取り専用監査を並列投入する。

### [FACT] PR-C 作成

- コミット `8650d4e`（5 ファイル、792 insertions / 4 deletions）を `origin/feat/s2-4-overlap` へ push。
- PR [#8](https://github.com/otaskannoy/line-chat-archiver/pull/8)（`feat/s2-4-overlap` → `feat/s2-2-3-loader-and-synthetic`）を作成。全テスト `297 passed in 13.01s`。

### [FACT] `S2-5` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-5-01.md`（所要 2 分 34 秒）。
- 作成：`stitcher/src/stitcher/assembler.py`、`stitcher/tests/test_assembler.py`（UTF-8 / CRLF）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_assembler.py` → `26 passed in 4.46s`（終了コード `0`）。
- 継ぎ目プレビュー PNG を合成データで 1 枚生成し、`w6:p4` が目視確認済み。

### [DECISION] `S2-5` 設計判断の承認

- `dy == 0` の手動指定・自動重複破棄フレームは自動推定の基準 `anchor` を維持しつつ、同位置フレームの `index` も後続手動指定の `fromIndex` 起点として扱うことで仕様書（`13->14` 有効）と両立させる。
- `fromIndex` が欠損等で起点にならない適用不能な手動指定は、黙殺せず `ValidationError`（CLI 終了コード `2`）とする。
- `toIndex` が欠損の `dy == 0` 指定は `missingFrames` との二重計上を避け `dedupFrames` には数えず、`manualOverrides` のみ加算する。
- `report.json` の `pages` には仕様書の例に合わせて `heightPx` も含める。

### [FACT] 並列ペイン拡張

- ユーザーにより Claude Code / Sonnet 5.6 の 2 ペイン（`w6:p5`, `w6:p6`）を追加。`w6:p5` は `S2-7` 回帰テスト実装、`w6:p6` は PR-A〜C 読み取り専用仕様・セキュリティ監査へ割り当てる。

## user-20261222-s26p3k

- 日時：2026-12-22 20:43 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、実装：Claude Code / Opus 5.6）
- テーマ：`S2-6`（`pdf_writer.py`・`cli.py`）実装完了と PR-D 監査着手
- 作業識別子：step2-stitcher, s2-6, audit
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap` → `feat/s2-5-7-assembler-pdf-cli`）
- 前提・参照：[user-20261222-s25a4m](#user-20261222-s25a4m)、[docs/architecture.md](../architecture.md)
- 引継ぎ：`S2-6` 完了。`w6:p4`（Sonnet 5.6）で PR-D（`assembler.py`・`pdf_writer.py`・`cli.py`）読み取り専用監査、`w6:p5`（Sonnet 5.6）で `S2-7`、`w6:p6`（Sonnet 5.6）で PR-A〜C 監査を並列実行中。

### [FACT] `S2-6` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-6-01.md`（所要 4 分 33 秒）。
- 作成・変更：`stitcher/src/stitcher/pdf_writer.py`（新規）、`stitcher/src/stitcher/cli.py`（`_EXIT_NOT_IMPLEMENTED = 70` 削除・本処理実装）、`stitcher/tests/test_pdf_and_cli.py`（新規、32 テスト）。すべて UTF-8 / CRLF。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_pdf_and_cli.py stitcher/tests/test_assembler.py stitcher/tests/test_smoke.py` → `90 passed in 15.30s`（終了コード `0`）。
- 必須要件確認：可逆 PDF（PNG 予測 `Predictor 15` / `FlateDecode`）のストリーム展開画素完全一致、`tracemalloc` 10 ページ vs 50 ページのピーク差 < 1 ページ生 RGB サイズ、終了コード `0`/`1`/`2`（`FAILED` 時に `-o` 未作成・`<stem>.draft.pdf` / `<stem>.report.json` / `<stem>_seams/` 自動作成・`--pages-dir` スキップ）を確認。
- 参考計測（1080×2400、16 フレーム）：結合計算 8.9 秒、5 ページ出力 1.7 秒、最大メモリ 195 MB、強制分割 0 件。

### [DECISION] `S2-6` 設計判断の承認

- 改ページ位置：単色背景での同点を避けるため、余白とみなせる行のうち目標 3000px に最も近い位置を選択。
- 端数回避：残りが目標 +100px 以内なら 1 ページにまとめる。
- 入力保護：出力先が入力 ZIP や `session.json` / `capture.jsonl` / `adjustments.json` / `frames/` / `export/` 等と衝突する場合は処理前に終了コード `2`。
- 未確認・既知リスク：実 PDF ビューアでの表示確認、写真壁紙での余白検出率、数百フレーム規模の時間・メモリ計測、プレビュー書込後のディスク不足等では先に書いたファイルが残る点。

## user-20261222-aud1bc

- 日時：2026-12-22 20:44 +09:00
- 担当：ユーザー（統括・記録：Antigravity / Gemini Neon、独立監査：Claude Code / Sonnet 5.6）
- テーマ：PR-A〜C（`S2-1`〜`S2-4`）独立仕様・セキュリティ監査結果
- 作業識別子：step2-stitcher, audit, pr-a, pr-b, pr-c
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap`）
- 前提・参照：[user-20261222-s26p3k](#user-20261222-s26p3k)、[docs/session-format.md](../session-format.md)
- 引継ぎ：重大指摘は 0 件。`S2-7`（`w6:p5`）および PR-D 監査（`w6:p4`）の完了待ち。

### [FACT] 監査結果（`/tmp/herdr-work/lca/worklog-AUDIT-PRABC-01.md`）

- 判定：**重大 0 / 中 2 / 軽微 5**（リポジトリ変更なし・読み取り専用、所要 1 分 45 秒）。
- 問題なし確認：キー名・型（`bool` 拒否）・半開区間・`dy` 符号・イベント `reason`・不完全最終行処理・`adjustments` 4 エラー条件と優先順位・マニフェスト検証・ZIP ホワイトリスト／Zip Slip／`STORE`／上限・読み取り専用保護。
- M-2（`overlap.py` が `override` を受け取らない点）は `S2-5`（`assembler.py`）側で直接処理・交差回避済み。

### [OPEN] 監査で見つかった改善候補（非ブロッカー）

- **M-1**：`session_loader.py` が `baseRoi ⊆ captureRoi`・`baseRoi ⊆ cropRect` を検証していない（1 枚セッションで `overlap.py` の検査を通らない可能性）。
- **L-1**：5000 桁のフレーム名や ZIP 汎用フラグ bit 5 で `ValueError` / `NotImplementedError` が `StitcherError` 外に漏れる。
- **L-2**：`OverlapThresholds` が `StitchConfig` に未統合（`plan.md` 記載との整理）。
- **L-3**：`adjustments.json` の重複 JSON キーが後勝ちで受理される。
- **L-4**：BOM 付き UTF-8 の `adjustments.json` を拒否する（`[DECISION]` 通り仕様維持中）。
- **L-5**：`overlap.py` で 1 枚飛ばした先が重複の場合、次の `steps` が 1 多くなる。
- 境界条件整理（0 枚・全欠損の終了コード仕様、巨大寸法画像、連続欠損 3 枚以上等）も `worklog-AUDIT-PRABC-01.md` に記録済み。

## user-20261222-s27r9t

- 日時：2026-12-22 20:45 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、テスト実装：Claude Code / Sonnet 5.6）
- テーマ：`S2-7`（`test_regression.py` 合成データ通し回帰テスト）完了
- 作業識別子：step2-stitcher, s2-7, pr-d
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap` → `feat/s2-5-7-assembler-pdf-cli`）
- 前提・参照：[user-20261222-aud1bc](#user-20261222-aud1bc)、[docs/plan.md](../plan.md)
- 引継ぎ：`S2-1`〜`S2-7` 全 9 タスクの実装・単体／通しテストが完了。`w6:p4` の PR-D 監査完了を待って最終確認・PR-D 作成へ進む。

### [FACT] `S2-7` 実装・検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-S2-7-01.md`（所要 2 分 43 秒）。
- 作成：`stitcher/tests/test_regression.py`（新規、UTF-8 / CRLF、24 テスト）。
- シナリオ：5 種 content＋`full`/`captureRoi` 混在 19 フレーム結合、分割 ZIP（`part001` 自動検出・全パート逆順明示）とフォルダ入力の PDF バイト列一致、重複＋欠損（CRC 破損／欠落）、`FAILED`（過大シフト／上方向戻り）→終了 `1`・`-o` 未作成・既存 `-o` 不変・`draft.pdf`/`report.json`/`_seams/` 自動出力→`--adjustments` 再実行で終了 `0`、不正入力拒否（終了 `2`）、`--pages-dir`（`png`/`webp`）×`--pdf-compression`（`lossless`/`jpeg`）、`samples/minimal_v02` 読み取り専用通し実行（全ファイルハッシュ不変）。
- オーケストレーター照合：`.venv/bin/python -m pytest -q stitcher/tests/test_regression.py` → `24 passed in 16.20s`（終了コード `0`）。
- 補足：初回実行の 2 件失敗は重複破棄後の区間を `3→4` としたテスト側誤りで、仕様通り `2→4` へ修正済み。CLI 経由の `LOW`-only ケースと画素直接比較は未追加（`[OPEN]` 扱い）。

## user-20261222-aud2d8

- 日時：2026-12-22 20:46 +09:00
- 担当：ユーザー（統括・記録：Antigravity / Gemini Neon、監査：Claude Code / Sonnet 5.6）
- テーマ：PR-D（`assembler.py`・`pdf_writer.py`・`cli.py`）監査結果と重大 H1・中 M1 の修正着手
- 作業識別子：step2-stitcher, audit, pr-d
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap` → `feat/s2-5-7-assembler-pdf-cli`）
- 前提・参照：[user-20261222-s27r9t](#user-20261222-s27r9t)、[docs/architecture.md](../architecture.md)
- 引継ぎ：重大 H1・中 M1（＋L1 `samefile`）を `w6:p2`（Opus 5.6）で最小修正中。修正後に全テスト・CRLF 正規化・PR-D 作成へ進む。

### [FACT] 監査結果（`/tmp/herdr-work/lca/worklog-AUDIT-PRD-01.md`）

- 判定：**重大 1 / 中 2 / 軽微 9**（リポジトリ変更なし・所要 1 分 33 秒）。注：`assembler.py` は `w6:p4` 自身の実装のため自己レビュー扱い、`pdf_writer.py` / `cli.py` は独立監査。
- **H1（重大・再現済み）**：`part001.zip -o <prefix>.part002.zip` で自動検出された `part002.zip` が上書きされる（原本不変違反）。
- **M1（中・再現済み）**：`--report` の親がファイルの場合や `pages_dir/page_0001.webp` がディレクトリの場合、終了コード `2` でも `-o` PDF が残る。
- **M2（中）**：`dy == 0` 手動指定後に `toIndex` の画像ではなく元 `anchor` の画像で自動推定する点（`[DECISION]` 方針どおりだが仕様書との整理余地あり）。
- 問題なし確認：PDF 構造（オブジェクト番号・Kids・xref・startxref・`/Length`）、`FlateDecode`＋`Predictor 15` / `DCTDecode`、ページ単位メモリ解放、`FAILED` 時出力、1 枚／0 枚／連続 `FAILED`。

### [OPEN] 監査で見つかった軽微項目（PR-D 非ブロッカー）

- L2：想定外例外が終了コード `1` になり `FAILED` と区別しづらい。
- L3：`pyproject.toml` に `Pillow>=10.1` の下限指定がない。
- L4：`toIndex` が欠損の `dy == 0` で `duplicates` が増えず次の `steps` が 1 多い。
- L5：改ページ分散閾値 `4.0` 等の仕様書反映。
- L6：再実行成功時に前回の `draft.pdf`/`report.json`/`_seams/` が残る旨の警告。
- L7：巨大な手動 `dy` での大量白ページ生成上限。
- L8：極端な `densityDpi` 時の MediaBox 範囲検査。
- L9：`load_base_roi_rgb` の線形探索を辞書化。

## user-20261222-fixh1m

- 日時：2026-12-22 20:49 +09:00
- 担当：ユーザー（統括・レビュー・記録：Antigravity / Gemini Neon、修正：Claude Code / Opus 5.6）
- テーマ：PR-D 監査指摘 H1・M1・L1 の修正完了、全 394 テスト通過、PR-D 作成準備
- 作業識別子：step2-stitcher, pr-d, fix
- 確認した統合先のコミット：`8650d4e`（`feat/s2-4-overlap` → `feat/s2-5-7-assembler-pdf-cli`）
- 前提・参照：[user-20261222-aud2d8](#user-20261222-aud2d8)、[docs/architecture.md](../architecture.md)
- 引継ぎ：Step 2（`S2-1`〜`S2-7`）全 9 タスク完了。PR-A（#6）・PR-B（#7）・PR-C（#8）・PR-D の 4 本（すべて未マージ）を人間レビューへ引き継ぐ。次は Windows Android Studio 導入および Phase 0（`P0-0`〜`P0-9`・Issue #5）。

### [FACT] H1・M1・L1 修正と全テスト結果

- 作業記録：`/tmp/herdr-work/lca/worklog-FIX-PRD-H1.md`（所要 1 分 55 秒）。
- 変更：`stitcher/src/stitcher/cli.py`、`stitcher/src/stitcher/pdf_writer.py`、`stitcher/tests/test_pdf_and_cli.py`（回帰テスト 15 件追加、計 47 件）。
- **H1 修正**：`session_loader._detect_parts` を再利用し、自動検出パート（および複数指定時の未指定パート）をすべて保護対象へ追加。修正を無効化すると `-o`/`--report` 保護テスト 2 件が失敗することを確認済み。
- **L1 修正**：入力保護・出力衝突判定に `os.path.samefile` を併用（`/mnt/c` の大文字小文字同一視・ハードリンク防御を確認）。
- **M1 修正**：出力先途中のファイル衝突の事前拒否、`before_commit` コールバック＋`StreamingPdfWriter.finish()` により確定順を「PDF 一時ファイル完成 → ページ画像衝突検査 → プレビュー → `report.json`（一時＋replace） → ページ画像移動 → PDF 確定」へ変更。
- 全テスト実行：`.venv/bin/python -m pytest -q` → `394 passed in 34.88s`（終了コード `0`、0 failed / 0 skipped）。
- 残制約：確定途中の I/O 失敗時はプレビュー／`report.json`／ページ画像の一部や空フォルダが残りうる（PDF 本体は最後に確定するため残らない）。監査 M2・L2〜L9 および PR-A〜C 監査 M-1・L-1〜L-5 は非ブロッカー `[OPEN]` として保持。

## user-20261222-revpr7

- 日時：2026-12-22 21:31 +09:00
- 担当：ユーザー（統括・記録：Antigravity / Gemini Neon、実装・テスト：Claude Code / Sonnet 5.6）
- テーマ：PR #7 レビュー指摘対応（Muse・gemini-code-assist）
- 作業識別子：step2-stitcher, pr-b, review
- 確認した統合先のコミット：`37d5cbb`（`feat/s2-2-3-loader-and-synthetic`）
- 前提・参照：[user-20261222-s23a2f](#user-20261222-s23a2f)、PR [#6](https://github.com/otaskannoy/line-chat-archiver/pull/6)、PR [#7](https://github.com/otaskannoy/line-chat-archiver/pull/7)
- 引継ぎ：PR #7 の修正コミットを push し `/gemini review` を投稿。続けて PR #8・PR #9 を順次リベース・修正する。

### [FACT] 修正内容と検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-REV-PR7-LOADER.md`（1 分 26 秒）、`/tmp/herdr-work/lca/worklog-REV-PR7-SYNTH.md`（36 秒）。
- `session_loader.py`：
  - `baseRoi ⊆ captureRoi`・`baseRoi ⊆ cropRect` 包含検証（Muse 中 1）。
  - フォルダ経路で `compute_crc32_file` を使用し、JSON・マニフェスト・フレーム・フォルダ内 `adjustments.json`・`frame_reader` へ `max_zip_entry_bytes` 上限を追加（Muse 中 2 / Bot）。
  - 単一・複数・自動検出すべての ZIP パートへ `ensure_not_symlink` 適用（壊れたリンクのパートも検出して拒否、Muse 中 3）。
  - マニフェスト名 `export/partNNN.json` と `partNumber` の一致、`session.json` / `capture.jsonl` が `partNumber == 1` にあることを検証（Muse 低 4）。
  - `scroll` 値域・`plannedDy <= baseRoi高さ` を検証（Muse 低 5）。
  - `frames/`・`export/` ディレクトリエントリは圧縮方式を問わず無視（Muse 低 6）。
  - 巨大桁数フレーム番号の `ValueError` と `zipfile` の `NotImplementedError`/`RuntimeError`/`ValueError` を `ValidationError` へ変換（Audit L-1）。
- `adjustments.py`：`formatVersion` の `"0.2"` ハードコードを廃止し `StitchConfig().format_version`（省略可能引数 `format_version` 付き）へ変更（Muse PR #6）。
- `synthetic.py`：`ZipInfo.create_system = 3` を明示設定（Bot）、`include_adjustments: bool = False` を追加（Muse 低 7）。
- 不採用判断：ZIP 検証の `ZipInfo.CRC` 比較（Bot）はヘッダ自己申告値で実データ破損を見逃すため不採用とし、実バイト検証を維持。
- テスト：`.venv/bin/python -m pytest -q` → `292 passed in 6.95s`（終了コード `0`）。

## user-20261222-revpr8

- 日時：2026-12-22 21:44 +09:00
- 担当：ユーザー（統括・記録：Antigravity / Gemini Neon、実装・評価・テスト：Claude Code / Opus 5.6）
- テーマ：PR #8 レビュー指摘対応（`overlap.py` 範囲外素通り抑制・大スタンプ救済・`steps>=2` 上限緩和・`StitchConfig` 統合）
- 作業識別子：step2-stitcher, pr-c, review
- 確認した統合先のコミット：`29ae34f`（PR #7 `fb043f1` 上へリベース済み）
- 前提・参照：[user-20261222-revpr7](#user-20261222-revpr7)、PR [#8](https://github.com/otaskannoy/line-chat-archiver/pull/8)
- 引継ぎ：PR #8 を `--force-with-lease` push し `/gemini review` を投稿。続けて PR #9 をリベース・修正し、`assembler.py` 側にも L-5（`steps` 計算）を反映する。

### [FACT] 修正内容と定量評価（Before → After）

- 作業記録：`/tmp/herdr-work/lca/worklog-REV-PR8-01.md`（所要 9 分 28 秒）。
- 変更：`stitcher/src/stitcher/config.py`、`stitcher/src/stitcher/overlap.py`、`stitcher/tests/test_overlap.py`（69 passed、+18 件）、`docs/architecture.md`（UTF-8 / CRLF）。
- 未学習 seed（300〜315、内容 6 種。閾値調整は別 seed 400〜415 のみ）：
  - `steps=1` 範囲内（1152）：1 位正答 `1152 → 1152`（HIGH `1140 → 1111` / LOW `11 → 36` / FAILED `1 → 5`）。
  - `steps=1` 範囲外（768）：誤 HIGH `1 → 0`、誤 LOW `50 → 3`（素通り **6.6% → 0.4%**）。
  - `steps=2` 範囲内（384）：**誤 HIGH `19 → 0`**（1 位正答 `365 → 368`、FAILED `3 → 32`）。
  - `steps=2` 範囲外（384）：誤 HIGH `3 → 1`、誤 LOW `46 → 7`。
  - 大スタンプ 160×200px 範囲内（384）：FAILED **`158 → 78`**（1 位正答 `384 → 384`）。範囲外（128）：誤判定 `0 → 0`。
- 主な修正：`clear_max_score=0.1` 超でのマージン・パッチ数不足を `FAILED` 化、スコア `7〜14` の高マージン救済、2 位候補最大 5 件の等倍評価、粗探索分散閾値 `1.0` 分離＋全滅時等倍フォールバック、`steps>=2` 上限 `max(H*0.85, H-128px)`、L-5（`anchor` 同画面最終 index から `steps` 算出）、`StitchConfig` 統合（`OverlapThresholds.from_config`）、`docs/architecture.md` 同期。
- 全体テスト：`.venv/bin/python -m pytest -q` → `361 passed in 13.69s`（終了コード `0`）。
- 残制約：吹き出しが極端に少ない画面での範囲外素通り（`steps=1`: LOW 3、`steps=2`: LOW 7 / HIGH 1）、1 ペア処理時間（0.6〜1.4 秒、高速化未対応）、実データ未検証。

## user-20261222-revpr9

- 日時：2026-12-22 22:06 +09:00
- 担当：ユーザー（統括・記録：Antigravity / Gemini Neon、実装・テスト：Claude Code / Opus 5.6・Sonnet 5.6）
- テーマ：PR #9 レビュー指摘対応（Muse・gemini-code-assist）完了、全 511 テスト通過
- 作業識別子：step2-stitcher, pr-d, review
- 確認した統合先のコミット：`c3b8309`（PR #8 `06af8a2` 上へリベース済み）
- 前提・参照：[user-20261222-revpr8](#user-20261222-revpr8)、PR [#9](https://github.com/otaskannoy/line-chat-archiver/pull/9)
- 引継ぎ：PR #9 を `--force-with-lease` push し `/gemini review` を投稿。PR #6（無修正マージ可）・#7・#8・#9 すべてレビュー待ち（未マージ）。

### [FACT] 修正内容と検証結果

- 作業記録：`/tmp/herdr-work/lca/worklog-REV-PR9-ASM.md`（2 分 5 秒）、`/tmp/herdr-work/lca/worklog-REV-PR9-CLI.md`（4 分 32 秒）、`/tmp/herdr-work/lca/worklog-REV-PR9-REG.md`（3 分 8 秒）。
- `models.py` / `assembler.py`（Sonnet 5.6）：
  - `dy == 0` 手動指定で `toIndex` が欠損でなければ配置せず `anchor` を `toIndex` へ切替（Muse 低〜中 4）。
  - `last_same_index` から `steps = max(1, target.index - last_same_index)` を算出（Audit L-5）。
  - `StitchSummary.skipped_frames` / `report.json` の `skippedFrames` を追加（Muse 低〜中 6）。
  - `load_base_roi_rgb` を `session._frames_by_index` 辞書引き化（Bot / Audit L9）、`overrides_by_from.pop` を明示 `for` ループ化（Bot）。
- `config.py` / `pdf_writer.py` / `cli.py` / docs（Opus 5.6）：
  - 出力先検査を成否確定前・確定後に分割し、使わない出力先の状態で終了コード `2` にならないよう修正（Muse 中 1）。
  - 出力先同士の入れ子・画像名衝突検出を追加（Muse 中 2）。
  - `report.json` も一時ファイルで保持し、`.bak` 退避＋逆順復元で「ページ画像 → PDF → `report.json`」確定順を実装（Muse 中 3）。
  - `abort()` の `try/except OSError/finally` 確実削除（Bot）、`_encode_png_idat` の `list[bytes]` 返却（Bot）。
  - 改ページ閾値 5 項目を `StitchConfig` へ統合し、`docs/architecture.md`・`docs/session-format.md`（`skippedFrames`・`heightPx`）を同期（Muse 低〜中 5）。
  - 既存未更新 `seam_*.png` 残存警告（Muse 低 7）、10 vs 40 フレーム `tracemalloc` end-to-end メモリテスト追加（Muse 低 8）。
- `test_regression.py`（Sonnet 5.6、24 → 29 テスト）：
  - `used + dedup + missing + skipped == total` 不変条件を全成功・FAILED ケースで確認。
  - `LOW`-only CLI 実行（終了 `0`＋`--seam-previews`）、単一／分割 ZIP 内 `adjustments.json` 優先順位テストを追加。
- 不採用判断：`cli.py` での無条件 `except ValueError`（Bot）は内部バグを握りつぶす恐れがあるため不採用とし、`except (StitcherError, OSError)` を維持。
- 全テスト実行：`.venv/bin/python -m pytest -q` → **`511 passed in 41.13s`**（終了コード `0`、0 failed / 0 skipped）。
- 残制約：継ぎ目プレビューは復元対象外、置換中の強制終了・電源断時は `.<名前>.<pid>.bak` が残りうる、Windows 上の Python / 実 PDF ビューア / 実データ未検証。

## muse-20261222-cautions

- 日時：2026-12-22 22:35 +09:00
- 担当：Muse（Muse Spark、レビュー・助言）
- テーマ：Step 2 マージ完了後の注意点（Muse の意見）
- 作業識別子：step2-stitcher, phase0, review
- 確認した統合先のコミット：`e26e7be`（PR #6〜#9 マージ済み、オープン PR 0 件）
- 前提・参照：[user-20261222-revpr9](#user-20261222-revpr9)、Issue [#5](https://github.com/otaskannoy/line-chat-archiver/issues/5)
- 引継ぎ：次は Phase 0（`P0-0` 共通 Gradle 骨格＋プローブ）から。以下の注意点を実機検証の判断基準に使う。

### [OPINION] Phase 0・Step 1 で先に潰すべきもの

- 誤タップ・長押し誤爆：中央 X ドラッグでリンク・画像を開いたりリアクションが付いたりしないか。1 回でも起きたら開始座標・ドラッグ時間を見直す。
- オーバーレイの写り込み：停止ボタンが撮影に入ると全フレームに残る。ROI 外配置か `INVISIBLE` 化かを Phase 0 で確定する。
- 画面ロック：Issue #5 の通り、`FLAG_KEEP_SCREEN_ON` が効き続けるか画面タイムアウト最短設定で確認する。
- 日付バッジと古い履歴の読み込みジャンプ：安定化が 900ms を超えるなら `settleWaitMs` を上げる。

### [OPINION] 運用上の注意

- 実データ（実キャプチャ・セッションデータ・出力 PDF）は Git・devlog・外部 LLM に入れない。合成データのみ。
- 撮影中は通知が写り込むため、サイレントモード推奨の案内を入れる。
- 数百〜1000 フレームは発熱・電池消費が大きい。充電しながらの撮影は発熱停止を招きやすいため、充電なし・残量十分が無難。
- アクセシビリティ自動操作は自分のアカウント・自分のトークの範囲に留める。

### [OPINION] PC 側の残課題

- 範囲外素通りの残存（約 0.4%）があるため、実データでは `report.json` の LOW 継ぎ目を目視確認する運用にする。
- 重なり推定は約 0.95 秒/ペアで 1000 フレーム約 16 分超。Step 3 までに高速化するか許容するか決める。
- 実 PDF ビューアでの表示確認と Windows 上の Python 実行は未確認。

## user-20261223-iss510

- 日時：2026-12-23 19:33 +09:00
- 担当：ユーザー（統括・編集・記録：Antigravity / Gemini Neon）
- テーマ：PR #6〜#9 マージ完了、Windows Android 環境・実機接続確認、Issue #5・#10 のドキュメント反映
- 作業識別子：step2-stitcher, phase0, ops, issue-5, issue-10
- 確認した統合先のコミット：`e26e7be`（`main`、PR #6〜#9 マージ済み）
- 前提・参照：[muse-20261222-cautions](#muse-20261222-cautions)、Issue [#5](https://github.com/otaskannoy/line-chat-archiver/issues/5)、Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10)
- 引継ぎ：Issue #5・#10 とも完了条件（実機確認／実運用での許可確認なし確認）未達のため OPEN のまま維持。次は `P0-0`（`android/` 共通 Gradle 骨格＋`P0-1`〜`P0-10` 計測パネル）へ着手可能。

### [FACT] Step 2 マージ・Windows Android 環境準備

- PR [#6](https://github.com/otaskannoy/line-chat-archiver/pull/6)（`efc8164`）・[#7](https://github.com/otaskannoy/line-chat-archiver/pull/7)（`60e7dcd`）・[#8](https://github.com/otaskannoy/line-chat-archiver/pull/8)（`fab0580`）・[#9](https://github.com/otaskannoy/line-chat-archiver/pull/9)（`e26e7be`）をすべて Merge commit で `main` へマージ済み（全体テスト `511 passed in 41.13s`、Muse 再レビュー通過）。
- Windows 側へ Android Studio `2026.2.3.7`、SDK（`platforms;android-35`・`build-tools;35.0.1`・`platform-tools` 37.0.3・`cmdline-tools;latest`）、同梱 JDK（OpenJDK `25.0.4.1`）を導入し、`ANDROID_HOME`・`JAVA_HOME`・`Path` を設定済み。
- Pixel 7 実機の USB デバッグ接続（`adb devices` → `device` 認識）を確認済み（シリアル番号は非記載）。

### [DECISION] Issue #10・Issue #5 の反映

- **Issue #10**（[AGENTS.md](../../AGENTS.md)）：長い指示は編集ツールで `/tmp/herdr-work/lca/req-<ID>.txt` 等へ書き（Python リダイレクト・ヒアドキュメント禁止）、指示送信は `herdr agent prompt <pane_id> "<ファイルパス> を読んで指示どおり実行してください" --wait --timeout <ms>` をコマンド置換・リダイレクト・連結なしの単独コマンドで統一（`herdr agent prompt` 非対応環境のみ `pane send-text`＋`send-keys enter`）。
- **Issue #5**（[architecture.md](../architecture.md)・[plan.md](../plan.md)）：Phase 0 に **`P0-10`（撮影中の画面タイムアウト・自動ロック防止、`FLAG_KEEP_SCREEN_ON`）** を追加（全 10 項目）。`plan.md` 第 4 節の Step 2 状態も「完了（PR #6〜#9 マージ済み、`511 passed`）」へ同期し、`S1-1`・`S1-7` へ `P0-10` 参照を補足。
- 実運用確認（Issue #10）と Pixel 7 実機確認（Issue #5）は後続の `P0-0`・Phase 0 実行時に確認する。

## user-20261223-p00app

- 日時：2026-12-23 19:48 +09:00
- 担当：ユーザー（統括・ビルド・記録：Antigravity / Gemini Neon、CORE 実装：Claude Code / Opus 5.6、PROBE 実装・監査修正：Claude Code / Sonnet 5.6、テスト・README・独立監査：Claude Code / Sonnet 5.6）
- テーマ：`P0-0`（`android/` 共通 Gradle 骨格＋`probe/` `P0-1`〜`P0-10`）実装・監査・Pixel 7 導入完了、Issue #10 実運用確認
- 作業識別子：phase0, p0-0, ops, issue-5, issue-10
- 確認した統合先のコミット：`b540f07`（`main` → `feat/p0-0-android-probe`）
- 前提・参照：[user-20261223-iss510](#user-20261223-iss510)、[docs/plan.md](../plan.md)
- 引継ぎ：PR 作成済み（未マージ）。次はユーザーが Pixel 7 上で `P0-1`〜`P0-10` を実測し、`Phase0Probe` ログと目視結果を共有する。

### [FACT] `P0-0` 実装・ビルド・実機導入結果

- Gradle / AGP 構成：**Gradle `9.9.4` + AGP `9.5.3`（Kotlin 内蔵）+ OpenJDK `25.0.4.1`**、`minSdk=30` / `compileSdk=35` / `targetSdk=35`、外部 CV ライブラリ／Compose／AndroidX なし（`canRetrieveWindowContent="false"`、`allowBackup="false"`）。
- 3 並列作成（作業記録）：`worklog-P0-0-CORE.md`（Opus 5.6、2 分 21 秒）、`worklog-P0-0-PROBE.md`（Sonnet 5.6、2 分 48 秒）、`worklog-P0-0-TESTS.md`（Sonnet 5.6、1 分 20 秒）。
- 初回 Windows ビルド：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 52s`（41 タスク、コンパイルエラー 0、`22 passed, 0 failed`）。
- 独立監査（`worklog-AUDIT-P0-0.md`、Sonnet 5.6、1 分 31 秒）：**重大 0 / 中 5 / 軽微 7**。`HardwareBuffer`/`Bitmap` リーク・外部 CV 混入・個人情報ログ・復元漏れはいずれも問題なし。
- 中 5 件修正（`worklog-FIX-P0-0-PROBE.md`、Sonnet 5.6、46 秒）：`P0-9` WebP `quality` 0/50/100 計測、待機中 `BASE_FLAGS` から `FLAG_KEEP_SCREEN_ON` 除外、`P0-10` 実行中の `SCREEN_OFF`/`SCREEN_ON`/`USER_PRESENT` 受信＋`deltaMs`、`P0-3` 通常輝度 2 枚対照差分、`P0-6` `completed=false` 無効除外＋`bestSad`。
- 再ビルド・再インストール：`BUILD SUCCESSFUL in 31s`、JUnit `TOTAL: tests=22, failures=0, errors=0, skipped=0`、Pixel 7（Android 17 / API 37・1080×2400）へ `Performing Streamed Install / Success`（端末シリアル番号非記載）。

### [FACT] Issue #10（`herdr agent prompt` 単独コマンド運用）の実運用確認

- 今回の 5 回のワーカー指示出し（`P0-0-CORE`, `P0-0-PROBE`, `P0-0-TESTS`, `AUDIT-P0-0`, `FIX-P0-0-PROBE`）をすべて `write_file`＋コマンド置換・リダイレクト・連結なしの単独 `herdr agent prompt` コマンドで実行し、全件正常完了した。
- 既知の軽微事項・注意：`android.useAndroidX=false` 非推奨警告（AGP 10 削除予定）、`AUDIT-P0-0` 軽微 7 件、`P0-10` 2 引数 `registerReceiver` の実機確認、`P0-4` Release 署名 APK 準備、`adb install` 時の Play プロテクト確認（開発者向けオプション「USB 経由でインストールされたアプリを確認する」で制御可能）。

## user-20261223-revpr11

- 日時：2026-12-23 19:58 +09:00
- 担当：ユーザー（統括・ビルド・記録：Antigravity / Gemini Neon、修正：Claude Code / Opus 5.6・Sonnet 5.6×2）
- テーマ：PR #11 レビュー指摘対応（Muse Major 1・Medium 4・Low 7、Bot 3 件）と Pixel 7 再導入
- 作業識別子：phase0, p0-0, review
- 確認した統合先のコミット：`ec16a29`（`feat/p0-0-android-probe`）
- 前提・参照：[user-20261223-p00app](#user-20261223-p00app)、PR [#11](https://github.com/otaskannoy/line-chat-archiver/pull/11)
- 引継ぎ：PR #11 を push し `/gemini review` を投稿済み（未マージ）。Pixel 7 には最新版 Debug APK が導入済みのため、そのまま `P0-1`〜`P0-10` 実機計測を開始可能。

### [FACT] 修正内容と検証結果

- 作業記録：`worklog-REV-PR11-CORE.md`（Opus 5.6、22 秒）、`worklog-REV-PR11-PROBE.md`（Sonnet 5.6、39 秒）、`worklog-REV-PR11-DOCSTEST.md`（Sonnet 5.6、46 秒）。
- `MainActivity.kt` / `CaptureAccessibilityService.kt`：`openSettings` で `SecurityException` を含む `Exception` を捕捉（Bot #2）、`takeScreenshot` 呼び出しを `try/catch (IllegalStateException)` で保護し例外型名のみログ出力（Bot #3）。
- `Phase0ProbeController.kt`：`BASE_FLAGS` に `FLAG_NOT_TOUCH_MODAL` を明示（Muse Major #1。注：Android 仕様上 `FLAG_NOT_FOCUSABLE` は同フラグを暗黙包含する旨も記録）、`hide()` の `removeView` で `IllegalArgumentException` 捕捉（Bot #1）、`P0-10` に `INVIS` 3 モード（`NONE` / `BLINK` / `ALWAYS` 60 秒自動復帰、Muse Medium #2）、`P0-6` を各方式 5 回交互計 10 回へ増強（Muse Medium #3）、`P0-9` で `full`＋`captureRoi` 切り出しの両方計測・`runsMs` 出力（Muse Medium #5）、`runP03` の `params == null` 終了・ドラッグ画面内クランプ・`fail()` 例外型名化（Muse Low）。
- `Phase0ProbeLogger.kt` / テスト / `android/README.md`：非有限 Float/Double の `JSONObject.NULL` 変換、非有限値・200 行上限・空/フラット配列テスト追加、個人 Windows パス除去、`P0-1`/`P0-3`/`P0-6`/`P0-9`/`P0-10` の計測前提・目視確認手順を追記。
- `gradle-wrapper.properties`：Gradle 9.9.4 公式 `distributionSha256Sum` を追加。
- ビルド・テスト・実機：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 41s`、JUnit `TOTAL: tests=26, failures=0, errors=0, skipped=0`（22 → 26）、Pixel 7 `adb.exe install -r` → `Success`。

## user-20261223-mrgp11

- 日時：2026-12-23 20:05 +09:00
- 担当：ユーザー（統括・編集・記録：Antigravity / Gemini Neon）
- テーマ：PR #11（`P0-0`）`main` マージ完了、`AGENTS.md` へ `/gemini review` 後 5 分自動取得ルール追記
- 作業識別子：phase0, p0-0, ops
- 確認した統合先のコミット：`2b22a70`（`main`、PR #11 マージ済み）
- 前提・参照：[user-20261223-revpr11](#user-20261223-revpr11)、PR [#11](https://github.com/otaskannoy/line-chat-archiver/pull/11)
- 引継ぎ：次は Pixel 7 上での `P0-1`〜`P0-10` 実機計測（Issue #5 含む）。

### [FACT] PR #11 マージと残件判断

- Muse 再レビュー「マージ可」を受け、PR [#11](https://github.com/otaskannoy/line-chat-archiver/pull/11) を Merge commit で `main`（`2b22a70`）へマージ、作業ブランチ削除済み。
- **不採用**：Bot の `P0-8` 中央 50% 縮小案は、画面上端付近に出る LINE フローティング日付バッジの消滅時間計測が目的のため範囲外となり不採用（`baseRoi` 全体を維持）。
- **留保（非ブロッカー）**：Bot `show()` の `BadTokenException` 保護、Muse Low 2 件（`unregisterSkipped` の型名統一、`P0-6` 複数回集計運用）。

### [DECISION] `/gemini review` 後の 5 分自動取得ルール

- [AGENTS.md](../../AGENTS.md) に、`/gemini review` コメント投稿後は 5 分（300 秒）のタイマー（`schedule` 等）を予約し、経過後に自動で PR のレビュー・コメントを取得して報告する運用を追記。

## user-20261223-p0done

- 日時：2026-12-23 20:50 +09:00
- 担当：ユーザー（実機操作・承認）、統括・ログ解析・記録：Antigravity / Gemini Neon
- テーマ：Phase 0 実機検証（`P0-1`〜`P0-10`・Issue #5）完了とパラメータ確定
- 作業識別子：phase0, issue-5, step1
- 確認した統合先のコミット：`897b468`（`main`）
- 前提・参照：[user-20261223-mrgp11](#user-20261223-mrgp11)、Issue [#5](https://github.com/otaskannoy/line-chat-archiver/issues/5)、[docs/plan.md](../plan.md)
- 引継ぎ：Phase 0 確定表を反映し Issue #5 をクローズ。続けて Step 1（PR-S1A：`S1-3`/`S1-5`/`S1-6`/`S1-7` コア → PR-S1B：`S1-1`/`S1-2`/`S1-4`/`S1-7` UI/SAF）の自律実装へ着手。

### [FACT] 実機計測結果（Pixel 7 / Android 17 / API 37 / 1080×2400 / densityDpi 460 / LINE `26.20.0`）

- 端末シリアル番号・トーク本文は非記載。
- **`P0-1` 最短撮影間隔**：`delay=0ms` 1/10、`200ms` 7/10（`errorCode=3`）、`400ms` **10/10 成功**（所要平均 `121.2ms`、`82〜176ms`）。
- **`P0-2` オーバーレイ写り込み**：表示時 `4761/4761 px`、`INVISIBLE` 時 **`0/4761 px`**。
- **`P0-3` 輝度最小化**：2 回とも目視で暗転確認、`259,200 px` で `controlMaxChannelDiff=0` / **`dimMaxChannelDiff=0`**。
- **`P0-4` `adb pull`**：Debug 版成功（`28 bytes / 0.004〜0.009s`）。Release 版は署名鍵導入時に追加確認。
- **`P0-5` 制限付き設定**：`adb install` 経由ではブロックなし（直接 APK 導入時の案内は維持）。
- **`P0-6` 終端ホールド A/B**（`plannedDy=711px`、窓 `533〜889px`）：単一ストローク `919/916/913/920/919px`（**0/5 窓外**）vs `continueStroke()` 分割 `686/683/672/670/683px`（**5/5 窓内**）。
- **`P0-7` 誤タップ・長押し誤爆**：写真・リンク・スタンプ上で 5/5 完了、**誤爆 0 回**。
- **`P0-8` 日付バッジ・静止時間**：`351ms` `diff=0` → `702ms` `0.0005` → **`1052〜1054ms` `0.318`（消滅完了）** → **`1403ms` `diff=0`（完全静止）**。目視バッジ消滅は約 0.5 秒だが描画更新は 1054ms 付近。
- **`P0-9` WebP / PNG 比較**：`captureRoi`（1080×2052）`WEBP_LOSSLESS` q=0 `88.0ms/540KB`、q=50 **`102.5ms/522KB`**、q=100 `230.5ms/433KB`、`PNG` `203.6ms/580KB`。`full`（1080×2400）q=0 `111.8ms/646KB`、q=50 `118.6ms/624KB`、q=100 `255.7ms/490KB`、PNG `226.2ms/623KB`。
- **`P0-10` 画面消灯防止（Issue #5）**：`adaptive_sleep=1`（画面アテンション）を避けた状態で検証。待機中は 30 秒で正常に自動ロック＆解除後パネル残存。一方、**`INVIS=常時60s` では `FLAG_KEEP_SCREEN_ON` が無効となりロックされ、解除後もパネルが非表示**になることを確認。

### [DECISION] Step 1 採用パラメータ確定（ユーザー承認済み）

- `settleWaitMs`: `900ms` → **`1300ms`**。
- `imageFormat` / `quality`: **`WEBP_LOSSLESS` / `quality=50`**。
- `P0-10` 消灯防止：停止ボタンとは分離し、**撮影中のみ `VISIBLE` かつ完全透明な 1×1 px 専用オーバーレイへ `FLAG_KEEP_SCREEN_ON` を常駐**（一時停止時は削除して自動ロック許容）。
- `P0-6` スクロール方式：**`continueStroke()` 分割（400ms ドラッグ＋120ms 保持）**。
- `P0-2` 写り込み対策：ROI 外配置＋撮影直前 `INVISIBLE` 化。`P0-3` 輝度最小化は省電力オプションとして採用可。

## user-20261223-prs1a

- 日時：2026-12-23 21:03 +09:00
- 担当：ユーザー（統括・ビルド・互換検証・記録：Antigravity / Gemini Neon、`S1-5`：Claude Code / Opus 5.6、`S1-3`/`S1-6`・監査：Claude Code / Sonnet 5.6、`S1-7` ZIP：Claude Code / Sonnet 5.6）
- テーマ：Step 1 PR-S1A（`S1-3`/`S1-5`/`S1-6`/`S1-7` 純粋ロジック・永続化・分割 ZIP）完了と Kotlin↔Python 相互互換確認
- 作業識別子：step1-android, s1-3, s1-5, s1-6, s1-7, pr-s1a
- 確認した統合先のコミット：`e6e6045`（`main` → `feat/s1-core-logic`）
- 前提・参照：[user-20261223-p0done](#user-20261223-p0done)、[docs/session-format.md](../session-format.md)
- 引継ぎ：PR-S1A 作成（未マージ）。続けて PR-S1B（`S1-1` `OverlayController`、`S1-4` 撮影ループ、`S1-2`+`S1-7` SAF UI）を分岐実装する。

### [FACT] 実装・ビルド・相互互換結果

- 作業記録：`worklog-S1A-PERSIST.md`（Opus 5.6、5 分 16 秒）、`worklog-S1A-SCROLL.md`（Sonnet 5.6、1 分 12 秒）、`worklog-S1A-ZIP.md`（Sonnet 5.6、1 分 29 秒）。
- 初回 Gradle ビルドは `assembleDebug` 成功、`FramePersistenceTest.kt` の 2 行（Android `org.json` 非対応の `keySet()` / `similar()`）を Opus 5.6 が 39 秒で修正。
- 再ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 33s`**、JUnit XML **`TOTAL: tests=68, failures=0, errors=0, skipped=0`**（`BottomDetectorTest`: 9、`FramePersistenceTest`: 22、`RoiPrefsTest`: 10、`ScrollDispatcherTest`: 4、`ZipExporterTest`: 7、`Phase0MathTest`: 12、`Phase0ProbeLoggerTest`: 4）。
- **Kotlin ↔ Python 実データ相互互換検証**：Windows JDK 25 でコンパイル済み `FramePersistence`・`ZipExporter` を実行して `samples/minimal_v02` 画像 4 枚を書き出し、WSL2 Python `stitcher.session_loader.load_session` で読み込み：
  - `folder`: `frames=4, events=2, manifests=0, missing=0, warnings=0`
  - `single_zip`: `frames=4, events=2, manifests=1, missing=0, warnings=0`
  - `split_zip_auto`: `frames=4, events=2, manifests=2, missing=0, warnings=0`

### [OPEN] 監査（`worklog-AUDIT-S1A.md`：重大 0 / 中 2 / 軽微 8）のフォロー項目

- 注：`ScrollDispatcher`/`BottomDetector`/`ResourceMonitor` は `w6:p3` 自身の実装のため自己点検扱い。
- 中 1：`FramePersistence.writeFrame` へ `meta` 照合（`cropRect` 画面内＆`baseRoi` 包含、`imageFormat` 一致）を追加するとさらに堅牢。
- 中 2：`ZipExporter.writePartToStream` にも一時停止状態のチェックを追加する（`S1-2` 結合時に必須対応予定）。

## user-20261223-prs1b

- 日時：2026-12-23 21:12 +09:00
- 担当：ユーザー（統括・ビルド・実機導入・記録：Antigravity / Gemini Neon、`S1-1` OVERLAY・修正：Claude Code / Opus 5.6、`S1-4` SERVICE・修正・UI 監査：Claude Code / Sonnet 5.6、`S1-2`/`S1-7` UI・修正・SVC 監査：Claude Code / Sonnet 5.6）
- テーマ：Step 1 PR-S1B（`S1-1`/`S1-2`/`S1-4`/`S1-7` オーバーレイ・撮影ループ・SAF UI）実装・クロスチェック監査修正・Pixel 7 導入
- 作業識別子：step1-android, s1-1, s1-2, s1-4, s1-7, pr-s1b
- 確認した統合先のコミット：`6b8d203`（`feat/s1-core-logic` → `feat/s1-ui-service`）
- 前提・参照：[user-20261223-prs1a](#user-20261223-prs1a)、PR [#12](https://github.com/otaskannoy/line-chat-archiver/pull/12)
- 引継ぎ：PR-S1B を `feat/s1-core-logic` 向けに作成（未マージ）。次はユーザーが Pixel 7 上で LINE 30 フレーム以上の完走テスト（`S1-7`、および再開・分割 ZIP 保存）を実施する。

### [FACT] 並列実装・クロスチェック監査・修正結果

- 並列実装（3 ワーカー）：`worklog-S1B-OVERLAY.md`（Opus 5.6、2 分 24 秒：`RoiPrefs.kt`・`OverlayController.kt`）、`worklog-S1B-SERVICE.md`（Sonnet 5.6、2 分 46 秒：`CaptureAccessibilityService.kt`）、`worklog-S1B-UI.md`（Sonnet 5.6、2 分 24 秒：`MainActivity.kt`・`strings.xml`）。
- 初回ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 35s`**、JUnit XML **`TOTAL: tests=68, failures=0, errors=0, skipped=0`**。
- 読み取り専用クロスチェック監査：
  - `worklog-AUDIT-S1B-UI.md`（Sonnet 5.6 / `w6:p3`）：Critical 1 / Medium 2 / Low 6（C1：再開時の 3 秒自動撮影が LINE 以外を誤撮影する恐れ、M1：画面再生成時の分割保存中断通知なし、M2：新規開始の `moveTaskToBack` 依存）。
  - `worklog-AUDIT-S1B-SVC.md`（Sonnet 5.6 / `w6:p4`）：Critical 0 / Medium 3 / Low 6（M1：消灯・他アプリ切替で停止しない、M2：ジェスチャ連続失敗で停止しない、M3：再開 1 枚目にトースト写り込み懸念）。`HardwareBuffer`/`Bitmap` 解放・1×1 px 透明 `VISIBLE` `FLAG_KEEP_SCREEN_ON` 分離・`pause` 追記後の `PAUSED` 遷移・個人情報ログなしを確認。
- 並列修正（3 ワーカー）：`worklog-S1B-FIX-OVERLAY.md`（Opus 5.6、50 秒）、`worklog-S1B-FIX-SERVICE.md`（Sonnet 5.6、1 分 15 秒）、`worklog-S1B-FIX-UI.md`（Sonnet 5.6、1 分 0 秒）。
  - 再開確認フローティングパネル（`OverlayController.showResumePrompt` / `CaptureState.WAITING_RESUME`）を追加し、LINE を開いてから「再開」を押すまで撮影しない方式へ変更（`1300ms` 待機後 `full` アンカー撮影、トーストは `LENGTH_SHORT`）。
  - 撮影中の `ACTION_SCREEN_OFF` 受信で `other` / `screen_off` 一時停止、ジェスチャ 3 回連続失敗で `other` / `gesture_failed` 一時停止、撮影前非表示待ちを `120ms` に統一、`addView` の `RuntimeException` 捕捉・キャンセル時の直前状態復帰、`onSaveInstanceState` による分割保存中断案内、ZIP 書き込み `completed`＋`finally` クリーンアップを追加。
- 修正後ビルド・テスト・実機導入：
  - `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 33s`**、JUnit XML **`TOTAL: tests=68, failures=0, errors=0, skipped=0`**。
  - Pixel 7 へ `adb.exe install -r` → **`Performing Streamed Install / Success`**（端末シリアル番号非記載）。
- 残課題（非ブロッカー・実機確認項目）：
  - 撮影中のホーム操作・他アプリ切替の自動停止（`TYPE_WINDOW_STATE_CHANGED` パッケージ判定）は、誤停止リスク回避のため実機確認後に要否判断する。
  - `OverlayController` の `dimScreen`（1×1 ウィンドウ上の `screenBrightness=0.01f`）実効性と、再開パネル・新規開始の `moveTaskToBack` 戻り先の挙動を実機で確認する。

## user-20261223-revs1ab

- 日時：2026-12-23 21:41 +09:00
- 担当：ユーザー（承認）、統括・修正・ビルド・実機導入・記録：Antigravity / Gemini Neon
- テーマ：PR #12（PR-S1A）・PR #13（PR-S1B）レビュー指摘対応（Muse・`gemini-code-assist`）と再ビルド・Pixel 7 再導入
- 作業識別子：step1-android, pr-s1a, pr-s1b, review
- 確認した統合先のコミット：`2dab8e1`（`feat/s1-core-logic`）、リベース後の `feat/s1-ui-service`
- 前提・参照：[user-20261223-prs1b](#user-20261223-prs1b)、PR [#12](https://github.com/otaskannoy/line-chat-archiver/pull/12)、PR [#13](https://github.com/otaskannoy/line-chat-archiver/pull/13)
- 引継ぎ：両 PR を更新し `/gemini review` を投稿・5 分後自動確認タイマーを予約済み（未マージ）。次はレビュー再確認と Pixel 7 実機 LINE 30 フレーム以上完走テスト（`S1-7`）。

### [FACT] 修正内容と検証結果

- **PR #12（`feat/s1-core-logic`、`2dab8e1`）**：
  - `FramePersistence.kt`：`writeFrame` で画像ファイル有無によらず `frameIndexes` を検査＆`captureLock` 内追記直前に再検査（Muse Medium 1）、`imageFormat` 一致・`cropRect` 画面内＆`cropRect ⊇ baseRoi` を検証（Muse Medium 2）、`readCaptureLog` 全体を `captureLock` 同期化（Bot High #1）＆JSONL 必須フィールド型・値検証を追加（Muse Medium 3）、クラス KDoc に単一ライター前提を明記。
  - `FramePersistenceTest.kt`：画像欠損・記録済み index 拒否、`imageFormat` 不一致、`cropRect` 不正、意味的に壊れた中間 JSONL 行拒否の 4 テストを追加（22 → 26）。
  - `ZipExporter.kt`：`NonClosingOutputStream` を `FilterOutputStream` から `OutputStream` 直接継承へ変更（Bot Medium #2）。
  - `docs/plan.md` の `S1-7`（Bot Medium #3）は SAF UI と実機 30 フレーム完走テストを含むため `[ ]` 維持。
  - ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 31s`、JUnit `TOTAL: tests=72, failures=0, errors=0, skipped=0`。
- **PR #13（`feat/s1-ui-service`、PR #12 上へリベース＋修正）**：
  - `MainActivity.kt`：`openOutputStreamForWrite` を追加し、`"wt"` で `IllegalArgumentException`/`UnsupportedOperationException` 時に `"w"` へフォールバック（Bot Medium #1）。
  - `strings.xml` / `OverlayController.kt`：ハードコード文字列 7 件を `strings.xml` へ抽出（Bot Medium #2/#3）。
  - `CaptureAccessibilityService.kt`：`ioExecutor` を `var` 化し、`onServiceConnected()` で終了済みなら再生成（Muse Low）。
  - `OverlayControllerTest.kt`（新規）：`normalizeRatios`・`computeStopButtonBand` の境界テスト 5 件を追加（`widest()` は上下同幅で下側を返す仕様に合わせて期待値確定）。
  - ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 24s`、JUnit `TOTAL: tests=77, failures=0, errors=0, skipped=0`。
  - Muse Medium 1（他アプリ／ホーム切替停止）・2（`dimScreen` 実効性）は予定どおり実機確認後に判断。
  - Pixel 7 再導入：`adb.exe install -r` → `Performing Streamed Install / Success`（端末シリアル番号非記載）。

## user-20261223-s1real35

- 日時：2026-12-23 21:55 +09:00
- 担当：ユーザー（Pixel 7 実機操作・目視確認）、統括・修正・ビルド・実機導入・記録：Antigravity / Gemini Neon
- テーマ：ROI 調整前フローティング案内パネル UX 修正、Pixel 7 実機 LINE 35 枚完走確認、PR #12/#13 第 2 回 `/gemini review` 修正
- 作業識別子：step1-android, s1-7, pr-s1a, pr-s1b, review
- 確認した統合先のコミット：`706ffd4`（`feat/s1-core-logic`）、リベース後の `feat/s1-ui-service`
- 前提・参照：[user-20261223-revs1ab](#user-20261223-revs1ab)、PR [#12](https://github.com/otaskannoy/line-chat-archiver/pull/12)、PR [#13](https://github.com/otaskannoy/line-chat-archiver/pull/13)
- 引継ぎ：両 PR へ push ＆ `/gemini review` 投稿・5 分後自動確認タイマー予約済み（未マージ）。残りの `S1-7` 確認は再開・SAF ZIP 転送。

### [FACT] 実機 UX 発見と修正・35 フレーム完走結果

- 実機 UX バグ（ユーザー発見）：ホーム画面から「ROI 調整して新規撮影開始」を押すと直前のホーム画面上に全画面 ROI 調整枠が被さり、LINE を開けなかった。
- 修正（`OverlayController.kt`・`CaptureAccessibilityService.kt`・`strings.xml`）：再開確認パネルと共通の非全画面フローティングパネル `showRoiStartPrompt`（「LINE で撮影したいトーク画面を開いてから『範囲を調整』を押してください」／「範囲を調整」「キャンセル」）を追加し、LINE を開いてから全画面 ROI 調整へ進む動線へ変更。
- **Pixel 7 実機 LINE 撮影結果**（端末シリアル番号・セッション ID・トーク本文・実画像は非記載）：
  - 設定：`max_frames=35`、`baseRoi` `top=267 / bottom=2069`、`captureRoi` `top=147 / bottom=2129`、`plannedDy=684`、`WEBP_LOSSLESS`、`settleWaitMs=1300ms`。
  - 結果：**35 枚完走**（`index 0〜2`: `full`、`index 3〜34`: `captureRoi`）、全枚 `status: "ok"`（エラー・リトライ 0 件）、所要約 **76 秒**（約 2.2 秒/枚）、`pause` / `reason: "max_frames"`（`lastFrameIndex: 34`）。
  - 目視確認（ユーザー）：消灯・誤タップ・長押し誤爆いずれも問題なし。

### [FACT] PR #12 / PR #13 第 2 回 `/gemini review` 修正

- **PR #12（`706ffd4`）**：`FramePersistence.writeFrame` の二重 `readCaptureLog` 呼び出しを単一 `synchronized(captureLock)` 内（重複検査→画像保存→JSONL 追記）へ統合、`ZipExporter` の `readFrames` / `writePartToStream`（パート 1）に `capture.jsonl` の `isFile` 検査を追加、`ZipExporter.moveReplacing` を `IOException` 捕捉＋`renameTo` フォールバックへ統一（`BUILD SUCCESSFUL in 31s`、`TOTAL: tests=72, failures=0, errors=0, skipped=0`）。
- **PR #13（`feat/s1-ui-service`）**：`MainActivity.kt` に `deleteDocumentAsync` を追加し、`onActivityResult` のメインスレッド呼び出し 2 箇所を `ioExecutor` へ移行（`writeExportPart` のバックグラウンド `finally` 内の同期削除は維持）。

## user-20261223-mrgs1

- 日時：2026-12-23 22:02 +09:00
- 担当：ユーザー（承認）、統括・マージ・記録：Antigravity / Gemini Neon
- テーマ：PR #12（PR-S1A）・PR #13（PR-S1B）の `main` マージ完了と `AGENTS.md` レビュー確認タイマー短縮（180 秒）
- 作業識別子：step1-android, pr-s1a, pr-s1b, ops
- 確認した統合先のコミット：`4f5a43a`（`main`、PR #12・#13 マージ済み）
- 前提・参照：[user-20261223-s1real35](#user-20261223-s1real35)、PR [#12](https://github.com/otaskannoy/line-chat-archiver/pull/12)、PR [#13](https://github.com/otaskannoy/line-chat-archiver/pull/13)
- 引継ぎ：Step 1 本体（`S1-1`〜`S1-6` および `S1-7` 実装＋Pixel 7 35 枚完走）が `main` に統合済み。次は `S1-7` 残確認（再開フロー／SAF ZIP 保存・PC `stitcher` 結合）または Step 3。

### [FACT] マージ結果と収束判断

- `AGENTS.md` 更新（`3b600d7`）：`/gemini review` 投稿後の自動確認タイマーを **5 分（300 秒）→ 3 分（180 秒）** へ変更。
- PR [#12](https://github.com/otaskannoy/line-chat-archiver/pull/12)（`76e8144`、`feat/s1-core-logic` → `main`）：最終 `/gemini review` 3 件（`writeFrame` の `readCaptureLog`・`readSessionMeta` の必須検証・`writePartToStream` 単体ガード）はいずれも非ブロッカー・設計どおりのため収束させて Merge commit でマージし、リモート／ローカルブランチを削除済み。
- PR [#13](https://github.com/otaskannoy/line-chat-archiver/pull/13)（`4f5a43a`、`feat/s1-ui-service` → `main` へリターゲット後）：最終 `/gemini review` 1 件（`resumeSession` の `readSessionMeta`）は非ブロッカーとして留保し、Merge commit でマージしてリモート／ローカルブランチを削除済み。
- 留保・実機フォローアップ項目：撮影中の他アプリ／ホーム切替停止（Muse M1）、1×1 透明ウィンドウ上 `screenBrightness=0.01f` の実効性（Muse M2）、`ZipExporter.writePartToStream` 単体の一時停止チェック（Step 3 以降で検討）。

## user-20261224-s1done

- 日時：2026-12-24 19:45 +09:00
- 担当：ユーザー（Pixel 7 実機操作・PDF 目視確認）、統括・ローカル結合・記録：Antigravity / Gemini Neon
- テーマ：Step 1（`S1-7`）実機再開・SAF ZIP 保存・WSL2 `stitcher` 実 PDF 結合・目視確認完了
- 作業識別子：step1-android, s1-7, step3, s3-2
- 確認した統合先のコミット：`2c57fcf`（`main`）
- 前提・参照：[user-20261223-mrgs1](#user-20261223-mrgs1)、[docs/plan.md](../plan.md)
- 引継ぎ：Step 1（`S1-1`〜`S1-7`）全タスク完了。次は Step 3（`S3-1`/`S3-2` の実装済み項目確認および `S3-3` 実機数百フレーム完走・分割 ZIP・クラッシュ再開・`adjustments.json` 微調整の通し検証）。

### [FACT] 実機再開・SAF ZIP・ローカル `stitcher` 結合結果

- 端末シリアル番号・実セッション ID・トーク本文・実画像/PDF は非記載（出力はリポジトリ外のローカルフォルダに限定）。
- **再開＋手動停止テスト**：
  - 前日 35 枚セッション（`pause` / `max_frames`、`lastFrameIndex: 34`）から「再開」→ 確認パネル経由で `resume`（`reason: "user_resume"`）を記録。
  - 再開 1 枚目（`index 35`）をスクロール前に `imageType: "full"`（`0..1080 × 0..2400`）で撮影、続けて `index 36〜42`（`captureRoi`）の 7 枚を撮影。全 43 枚 `status: "ok"`、`.tmp` 残留 0 件。
  - 右端の赤い停止ボタン押下で `pause` / `reason: "manual_stop"`（`lastFrameIndex: 42`）を確認。
- **SAF ZIP エクスポート**：
  - アプリ内「ZIP 保存」で Downloads へ約 **26.7 MB**（`26,704,251 bytes`）の無圧縮 ZIP（1/1）を保存、`adb pull` でリポジトリ外ローカルフォルダへ取り出し（`0.765s`）。
- **WSL2 `stitcher` 結合・PDF 出力**（手動微調整なし）：
  - 終了コード **`0`**、処理時間 **`23.3 秒`**（43 枚）。
  - 信頼度：**`HIGH` 41 / 41**（`LOW: 0`、`FAILED: 0`、継ぎ目プレビュー `0 枚`、`missingFrames: 0`、`forced_breaks: 0`、`warnings: 0`）。
  - 実測 `dy`：最小 **`643 px`** / 中央値 **`653 px`** / 最大 **`666 px`**（`plannedDy = 684 px`）。
  - 出力 PDF：**`11 ページ`**（高さ `652〜3239 px`・合計縦長 `28,573 px`・約 **11.1 MB** / `11,131,327 bytes`）。
  - 目視確認（ユーザー）：継ぎ目・オーバーレイ写り込み・改ページともに問題なし。

### [FACT] 再開境界（`34 → 35 → 36`）での知見（`S3-2`）

- 数値解析（画像内容非読取）により、`34 → 35` が `dy = -12 px` 相当（`660 - 648`）のわずかな戻りずれで `FAILED`（`no_match`）、`35 → 36` が `dy = 660`、`34 → 36` が `dy = 648`（`HIGH`、`score = 0.128`）となっていたことを確認。
- `stitcher` の `i → i+2` 自動復旧（`recovered_by_skip` / `skipped_frame:35`、`skippedFrames: 1`）が機能し、手動微調整なしで継ぎ目ズレなく結合完了した。

## user-20261224-stitchfix

- 日時：2026-12-24 19:58 +09:00
- 担当：ユーザー（承認）、数値品質検査・修正・検証・記録：Antigravity / Gemini Neon
- テーマ：ローカル PDF 数値品質チェックで判明した 2 件のバグ修正（重なり中央切り替え・最小余白高さ）
- 作業識別子：step2-stitcher, step3, bugfix
- 確認した統合先のコミット：`ea7b171`（`main` → `fix/stitcher-seam-midpoint-and-gap`）
- 前提・参照：[user-20261224-s1done](#user-20261224-s1done)
- 引継ぎ：PR 作成済み（未マージ）。次はユーザーによる修正後 PDF の確認・PR マージ、および `S3-3` 実機通し検証。

### [FACT] 発見した不具合・修正内容・前後比較

- 端末シリアル番号・実セッション ID・トーク本文・実画像/PDF は非記載（外部送信ゼロのローカル Python 数値解析のみ）。
- **不具合 1（`assembler.py`）**：`baseRoi` 下端 1 px（`screen_y = 2068`）に LINE 入力欄境界の純白線（`RGB=[255,255,255]`）が掛かっており、前フレーム最下端で切り替える現行実装では途中の会話へ毎フレーム 1 px 白線が焼き込まれていた。
  - 修正：`FramePlacement` の切り替え位置を**重なり区間の中央**（`y_start + overlap // 2`、`previous.y_bottom` を短縮）へ変更し、`baseRoi` 上下端の境界線を途中に残さないようにした。
- **不具合 2（`config.py`・`pdf_writer.py`）**：`_Rows.read()` に最小余白高さがなく、上記 1 px 白線を余白と誤認して 10 箇所中 7 箇所がコンテンツ直上・直下で改ページされていた。
  - 修正：`StitchConfig.break_min_gap_px = 8` を追加し、8 px 未満の細い横線・枠線を改ページ候補から除外。
- **単体テスト**：`test_assembler.py`（`test_stitch_full_and_capture_roi` 期待値更新＋`test_midpoint_seam_drops_bottom_and_top_edge_artifacts` 追加）・`test_pdf_and_cli.py`（`test_thin_blank_line_below_min_gap_is_ignored` 追加）→ **`513 passed in 51.00s`**（511 → 513）。
- **実データ（ローカル ZIP 43 枚）数値品質チェック前後比較**：
  - 途中の純白 1 px 行（`[255,255,255]`）：毎フレーム混入 → **`0 行`**（最終行 `28572` のみ）
  - 改ページ：`CLEAN 3 / CONTENT 7 / FORCED 0`（11 ページ） → **`CLEAN 8 / CONTENT 0 / FORCED 1`**（10 ページ、ページ 8 強制分割を正しく警告）
  - PDF サイズ：`11,131,327 bytes`（11.13 MB） → **`10,027,439 bytes`（10.03 MB、−10%）**
  - 継ぎ目アラート：`0 件`（`max_ratio = 1.88`）、停止ボタン赤画素（`#C62828`）：`0 px`、カバレッジ `min=1 / max=1 / gaps=0`。

## user-20261224-s3prep

- 日時：2026-12-24 20:15 +09:00
- 担当：ユーザー（自律進行承認）、統括・修正・ビルド・実機導入・記録：Antigravity / Gemini Neon、監査（`AUDIT-PR14` / `AUDIT-S3`）：Claude Code / Opus 5.6、実装（`TASK-S3-GUARD` / `TASK-S3-ZIP-UI`）：Claude Code / Sonnet 5.6×2
- テーマ：PR #14 監査修正収束、PR #15（Step 3 硬化：`S3-1` / `S3-2` 完了）実装・監査・Pixel 7 導入
- 作業識別子：step2-stitcher, step3, s3-1, s3-2, pr-14, pr-15
- 確認した統合先のコミット：`ff28394`（`fix/stitcher-seam-midpoint-and-gap`）、`ea7b171`（`main` → `feat/s3-1-hardening`）
- 前提・参照：[user-20261224-s1done](#user-20261224-s1done)、PR [#14](https://github.com/otaskannoy/line-chat-archiver/pull/14)
- 引継ぎ：PR #14・PR #15 とも作成済み（未マージ）。次はユーザーによるマージ承認および `S3-3` 実機通し検証（別アプリ切替停止・クラッシュ再開・数百フレーム＆500 枚分割 ZIP）。

### [FACT] PR #14 監査修正結果

- `worklog-AUDIT-PR14.md`（Opus 5.6）：Critical 0 / Medium 2 / Low 5。
- M-1（`pdf_writer.py` 読み取り窓上限を `limit + break_min_gap_px` へ拡張）、M-2（`docs/architecture.md` へ中央切り替え・`break_min_gap_px = 8`・実測結果同期）、L-3（`dy=1/ROI_H-1/ROI_H`・`7px/8px`・`384..394` 境界テスト）、L-5（`_render_seam` docstring 注記）を反映。
- 検証：`.venv/bin/python -m pytest -q` → **`519 passed in 42.67s`**、Muse「マージ可」・`gemini-code-assist`（`ff28394`）指摘 0 件。

### [FACT] PR #15（`feat/s3-1-hardening`）実装・監査・実機導入結果

- 並列実装：`worklog-S3-GUARD.md`（Sonnet 5.6 / `w6:p3`：`TYPE_WINDOW_STATE_CHANGED` の `packageName` のみ参照する他アプリ切替停止ガード・理由別自動停止トースト・`CaptureGuardTest.kt`）、`worklog-S3-ZIP-UI.md`（Sonnet 5.6 / `w6:p4`：`ZipExporter.checkPausedOnDisk` を `buildPlan`・`writePartToStream` へ追加・`ZipExporterTest.kt`・`strings.xml` `sessions_guide` 更新）。
- 監査：`worklog-AUDIT-S3.md`（Opus 5.6 / `w6:p2`）：Critical 0 / Medium 1 / Low 9。プライバシー要件（ノード本文不取得・パッケージ名不記録）と ZIP 停止確認が要件どおりであることを確認。
- 監査修正：M-1（`screenTurnedOff`/`appSwitchedAway` を `@Volatile` 化し `saveFrame()` 先頭・`writeFrame()` 直前で再確認）、L-4（自動停止トースト `LENGTH_LONG`・未知 `other` 文言分離）、L-5（`checkPausedOnDisk` で最後の有効行が `pause` か検証）、L-7（`ZipExporterTest` へ破損途中行・途切れ `pause`・`pause` 後 `frame` 拒否テスト 3 件追加）、L-9（`accessibility_service_description` へ識別名ローカル参照・非記録を明記）。
- 検証：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 22s`**、JUnit XML **`TOTAL: tests=92, failures=0, errors=0, skipped=0`**（77 → 92）。Pixel 7 へ `adb.exe install -r` → **`Performing Streamed Install / Success`**（端末シリアル番号非記載）。
- `docs/plan.md`：`S3-1`・`S3-2` を `[x]` 更新（`S3-3` は実機通し検証待ちのため `[ ]` 維持）。

## user-20261224-mrg1415

- 日時：2026-12-24 20:19 +09:00
- 担当：ユーザー（承認）、統括・マージ・記録：Antigravity / Gemini Neon
- テーマ：PR #14（`stitcher` 中央切り替え・最小余白高さ）・PR #15（Step 3 硬化）の `main` マージ完了
- 作業識別子：step2-stitcher, step3, pr-14, pr-15
- 確認した統合先のコミット：`7e473e9`（`main`、PR #14・#15 マージ済み）
- 前提・参照：[user-20261224-s3prep](#user-20261224-s3prep)、PR [#14](https://github.com/otaskannoy/line-chat-archiver/pull/14)、PR [#15](https://github.com/otaskannoy/line-chat-archiver/pull/15)
- 引継ぎ：残るマイルストーンは `S3-3` 実機通し検証のみ（別アプリ切替停止・クラッシュ再開・数百フレーム＆500 枚分割 ZIP）。

### [FACT] マージ結果

- PR [#14](https://github.com/otaskannoy/line-chat-archiver/pull/14) → Merge commit `6ab1a63`（リモート／ローカルブランチ削除済み、`519 passed`、Muse「マージ可」・`gemini-code-assist` 指摘 0 件）。
- PR [#15](https://github.com/otaskannoy/line-chat-archiver/pull/15) → `main` リベース後に Merge commit `7e473e9`（リモート／ローカルブランチ削除済み、`92 passed`、Pixel 7 導入済み）。`gemini-code-assist` の `readLines()` 提案は `capture.jsonl` のサイズ（1,000 枚で約 180KB）と厳密な LF 区切り維持のため非ブロッカーとして留保。

## user-20261224-s3done

- 日時：2026-12-24 20:44 +09:00
- 担当：ユーザー（Pixel 7 実機操作・目視確認）、統括・合成データ検証・記録：Antigravity / Gemini Neon
- テーマ：`S3-3` 実機通し検証完了（全マイルストーン Phase 0・Step 1〜3 完了）
- 作業識別子：step3, s3-3
- 確認した統合先のコミット：`54d5e60`（`main`）
- 前提・参照：[user-20261224-mrg1415](#user-20261224-mrg1415)、[docs/plan.md](../plan.md)
- 引継ぎ：計画書上の Phase 0・Step 1・Step 2・Step 3 の全タスクが完了。以降は実運用・必要に応じた機能改善／Release 署名対応（`P0-4` 追試等）。

### [FACT] `S3-3` 実機検証結果（Pixel 7 / Android 17）

- 端末シリアル番号・実セッション ID・トーク本文・実画像/PDF は非記載。
- **別アプリ／ホーム切替停止（`app_switched`）**：撮影中にホームボタン押下で `pause` / `reason: "other"` / `detail: "app_switched"` を記録し誤撮影 0 枚で自動停止。※Android 17 のバックグラウンド `Toast` 抑制仕様によりトーストは非表示だったが停止処理は正常動作。
- **最下部自動停止（`bottom_reached`）**：通常再開後に最下部まで進行し、2 回連続低差分で `pause` / `reason: "bottom_reached"` を確認。また最下部からの再開でも `full` アンカーがカウント除外され 2 スクロール後に停止することを確認。
- **クラッシュ再開（`crash_recovery`）**：撮影中に `am force-stop` で強制終了（`pause` 行なしの `frame` 末尾）→ アプリ上で「ZIP 保存」無効化を確認 → アクセシビリティ再有効化 → 再開で `resume` / `reason: "crash_recovery"`＋`full` アンカー撮影→手動停止を確認。
- **輝度最小化（`dimScreen`）＋実 LINE 連続通し撮影**：1×1 透明 `VISIBLE` ビュー上の `screenBrightness=0.01f` で実機画面が確実に暗転することを目視確認（PR #13 未確認項目クリア）。過去側〜最下部まで **91 枚完走**（所要 3 分 19 秒・リトライ 0 件・`bottom_reached` 自動停止）。
- **500 枚分割 SAF ZIP 実機エクスポート → PC 自動連番結合**（テスト機が 500 画面未満のため 510 枚の軽量合成セッション `20261224-synth-510` を使用）：
  - Pixel 7 アプリ UI の SAF 保存で `part001.zip`（`1,700,388 bytes`）→ 続行ダイアログ → `part002.zip`（`30,616 bytes`）の 2 パート連続保存に成功。
  - WSL2 `stitcher` へ `part001.zip` のみ渡し、自動連番検出で終了コード **`0`**（`16.58s`）・`510/510` フレーム使用・`509/509 HIGH`（全区間 `dy = 182`）・`missingFrames: 0`・`32 ページ` PDF（`1,224,188 bytes`）出力を確認。
  - 検証後、Pixel 7 上の一時ダミー（`20261224-synth-510*`）は削除済み。

## user-20261224-readme-img

- 日時：2026-12-24 20:50 +09:00
- 担当：ユーザー（依頼）、図解生成・README 更新・記録：Antigravity / Gemini Neon（図解生成：`image-generator` サブエージェント）
- テーマ：概要図（`docs/images/overview.png`）の作成、`README.md` の v1 完成状態への更新、Issue #10 クローズ
- 作業識別子：docs, ops, issue-10
- 確認した統合先のコミット：`f7c44a9`（`main`）
- 前提・参照：[user-20261224-s3done](#user-20261224-s3done)、Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10)
- 引継ぎ：全タスク・ドキュメント整備完了。

### [FACT] 実施内容

- Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) をクローズ（`AGENTS.md` 反映および計 15 回以上の実運用確認済み）。
- `docs/images/overview.png` を新規作成（使い方とデータフローの 1 枚図解、日本語文字・レイアウト目視確認済み）し、`README.md` 冒頭へ埋め込み。
- `README.md` のステータス・構成・使い方セクションを v1 完成内容へ更新。

## user-20261224-sub-readmes

- 日時：2026-12-24 22:08 +09:00
- 担当：ユーザー（依頼）、README 更新・記録：Antigravity（モデル名不明・計画策定およびドキュメント更新）
- テーマ：サブディレクトリ README（`stitcher/`・`android/`・`samples/`）の v1 現状反映
- 作業識別子：docs, readme
- 確認した統合先のコミット：`767d324`（`main`）
- 前提・参照：[user-20261224-readme-img](#user-20261224-readme-img)
- 引継ぎ：全 README の v1 状態同期完了。

### [FACT] 実施内容

- `stitcher/README.md`: 「置く予定です」の古い記述を置き換え、v1 完成状態・セットアップ・CLI オプション／終了コード・`src/stitcher/` 全 11 モジュール構成・テスト実行方法を記載。
- `android/README.md`: Phase 0 検証中の古い記述と未チェック項目を置き換え、v1 完成状態・パッケージ／クラス構成・Windows 側ビルド／導入手順・制限付き設定解除・撮影／自動一時停止／再開／SAF 分割 ZIP 手順を記載。
- `samples/README.md`: 同梱の `minimal_v02/` の構成と、`stitcher/src/stitcher/synthetic.py` による動的テストデータ生成方針を追記。

## user-20261225-handover-v2

- 日時：2026-12-25 18:22 +09:00
- 担当：ユーザー（依頼・実機確認）、検証・統括・記録：Antigravity（計画：Gemini Neon、実行：モデル名不明）、独立設計レビュー：Claude Code / Opus 5.6
- テーマ：Issue #16（Android アプリ一本化）の妥当性検証・設計レビュー統合・他 LLM 向け引継ぎ記録
- 作業識別子：issue-16, v2-on-device, handover
- 確認した統合先のコミット：`b2faafb`（`main`）
- 前提・参照：[user-20261224-sub-readmes](#user-20261224-sub-readmes)、Issue [#16](https://github.com/otaskannoy/line-chat-archiver/issues/16)
- 引継ぎ：v1 は `b2faafb` で全完了。次は Issue #16 の未決 2 点（Chaquopy 試作承認・着手順序承認）をユーザー確認のうえ、`G3`（Python 版再開境界の負 `dy` 復旧）→ `G0/G1/G2`（事前検証ゲート）へ進む。

### [FACT] 現状と実運用で得た技術知見（抽象・数値のみ）

- 端末シリアル番号・実セッション ID・トーク本文・実画像/PDF・個人ローカルパスは非記載。
- **v1 リポジトリ状態**：`main` = `b2faafb`（作業ツリークリーン・push 済み）。`stitcher/` `519 passed`、`android/` `92 passed`。全 README（ルート＋`stitcher/`・`android/`・`samples/`）最新化済み。オープン Issue は #16 のみ。
- **長尺実運用（Android 17 端末）で得た一般知見**：
  - 1,000 枚超の連続撮影（約 36 分）がリトライ 0 回で安定稼働。1,030 枚（`baseRoi` `1080×1502`）の WSL2 `stitcher` 結合は全工程 **6 分 12 秒（約 0.36 秒/枚）**、可逆 PDF **192 ページ・約 80 MB**。
  - 再開境界で画面が約 1 スクロール分上へ戻った状態（`-534 px`）と再開直後 1 回目のスクロール空振り／不足が重なると、現行 `i -> i+2`（1 枚スキップ）では届かず `FAILED` となる事象を確認（手動 `adjustments.json` で `i -> i+3` / `dy = +8 px` 接続は可能）。
  - Android のおやすみモード（グレースケール）発動中も、`AccessibilityService.takeScreenshot()` の取得画像自体はフルカラー（RGB）のまま維持されることを数値確認。
  - 潜在ボトルネックとして `FramePersistence.writeFrame()`（`FramePersistence.kt:177`）が毎回 `capture.jsonl` 全体を読み直す構造（O(N²)）を確認（数千枚級運用前の改善対象）。

### [FACT] Issue #16 妥当性検証・設計レビュー結果（Issue 本文へ反映済み）

- **目的の明確化**：「自分が PC なしで撮影〜PDF 化〜共有まで端末内完結できること」。人への配布（APK 導入・制限付き設定・アクセシビリティ権限・開発者確認・高度な保護機能など）は別スコープに切り分け。
- **プライバシー方針整合**：「アプリ自体は外部送信しない。Drive 等への共有は利用者自身の明示操作のみ」。
- **方式比較**：まず **案 A: Chaquopy（Python 組み込み）** を最小試作（`G1/G2`）し、不合格時のみ **案 B: 純 Kotlin 移植** へ切替。
  - Chaquopy 17.2 は AGP 7.3〜9.5・Python 3.10〜3.15・API 24+ 対応（12.0.1 以降は無料 OSS）。PC 上で arm64 配布版と同版の NumPy `1.26.2` + Pillow `11.0.0` + Python `3.12` にて `stitcher` 全 `519 passed` を確認済み。
  - 案 B になった場合は、`stitch.core`（Android 非依存・JVM ゴールデン照合）＋`Bitmap` 色空間変換回避（`copyPixelsToBuffer()`）＋PNG Up 固定＋`Deflater` レベル 6（`IHDR` 検査付き）を採用。
- **合意済み設計方針**：
  1. 撮影中並行推定は不採用（GC/CPU 競合・`settleWaitMs` ブレ・撮影自体の `THERMAL_STATUS_SEVERE` 停止リスク回避）、**撮影後にアプリ画面のボタンからバックグラウンド結合**。
  2. `targetSdk 35` Foreground Service（`mediaProcessing`、`onTimeout()` 必須、`PARTIAL_WAKE_LOCK` 併用、AndroidX 不要）を **`android:process=":stitch"` へプロセス分離**（撮影中判定はディスク上の `pause` で確認）。
  3. `sessions/<id>/` は完全不変（読み取り専用）を維持。作業領域は `stitch_work/<id>/`（1 ペアごとに `transitions.jsonl` 追記、先頭に `capture.jsonl` 長/ハッシュ・アルゴリズム版・設定ハッシュ記録）。完成 PDF は **`MediaStore.Downloads`（`IS_PENDING`）へ保存**（アンインストール消失防止＋`content://` URI 共有）。
  4. 初期版 PDF 圧縮は **可逆のみ**（必要時のみ `G7` 実測で JPEG 選択を追加）。
  5. 再開境界はスキップ幅拡張ではなく、**`capture.jsonl` の `resume` イベント直後 1 ペアのみ負の `dy` 許容探索（`[-(H-128), H-128]`、`HIGH` のみ＋閉路検査＋基準超過まで出力スキップ）** を Python 正本で先行実装（`G3`）。
  6. 元フレーム削除は失敗 0 件・Downloads 保存・PDF 閲覧確認後の手動操作のみ。ZIP 保存と `stitcher/` は維持。
- **事前検証ゲート**：`G0〜G8` を [Issue #16](https://github.com/otaskannoy/line-chat-archiver/issues/16) に定義済み（`G0〜G3` 合格後に本実装へ入る方針）。

### [NEXT] 次担当 LLM への引継ぎ手順

1. ユーザーへ Issue #16 の未決 2 点を確認する：① Chaquopy 試作（`G1/G2`、外部依存追加）の承認、② 着手順序（`G3` Python 再開境界改善 → `G0/G1/G2` 検証ゲート → 最小導線実装、および `FramePersistence.writeFrame()` O(N²) 改善・再開後 1 回目スクロール空振り調査の組み込み）の承認。
2. 承認内容に従い、まず `G3` または `G0〜G2` から着手する。
3. 別途、ユーザーが手元の長尺撮影の再開・ローカル結合を進める場合は、`AGENTS.md` のプライバシー厳守（実画像・実 PDF・実セッション ID・端末シリアル番号を Git / ログ / 外部 LLM へ出さない）を徹底する。

## user-20261225-k4w9fp

- 日時：2026-12-25 20:00 +09:00
- 担当：ユーザー（承認）、統括・監査・記録：Claude Code / Opus 5.6、実装・調査：Claude Code / Sonnet 5.6（`w6:p4`、ID `FP-ON2`）
- テーマ：Issue #16 の着手承認、`FramePersistence.writeFrame()` の O(N²) 解消、再開後のスクロール空振りのコード調査
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`26352a2`（作業ブランチ `feat/v2-g3-resume-rewind`）
- 前提・参照：[user-20261225-handover-v2](#user-20261225-handover-v2)、Issue [#16](https://github.com/otaskannoy/line-chat-archiver/issues/16)
- 引継ぎ：同じブランチで `G3`（再開境界の復旧）を続ける。空振りの原因確定には実機での切り分けが必要。

### [DECISION] ユーザーの承認

- 着手順序：`G3`（Python 版の再開境界改善）を先に行い、その後 `G0〜G2` の検証ゲート、最小導線の実装へ進む。
- Chaquopy の試作（`G1/G2`）のために `android/` へ外部依存を追加してよい。
- 並列開発では、ワーカーは専用作業記録だけを書き、開発ログとコミットはオーケストレーターが担当する。コミットは目的ごとの変更と開発ログを 1 組にする。

### [FACT] writeFrame() の変更

- 直近に書いた 1 セッション分の記録済み index を保持し、`capture.jsonl` のパス・長さ・更新時刻が最後の書き込み直後と一致する間は全体を読み直さない。イベント追記・復旧・例外発生時は保持を破棄する。書き込み順序、ロック、例外、公開 API は変更なし。
- 制約：外部から長さも更新時刻も変えずに書き換えた場合は検知できない（撮影中にアプリ以外が書くことは想定していない）。
- 検証：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` をオーケストレーターが再実行し `BUILD SUCCESSFUL`、JUnit XML `tests=101, failures=0, errors=0, skipped=0`（92 → 101）。連続書き込み中の全読み込みが 0 回であることを回数で確認。実機での時間計測は未実施。

### [FACT] 再開後 1 回目のスクロール空振り（コード読解のみ）

- 再開だけに 1 回目のスクロールを弱める処理は見つからなかった。「開始」または「再開」を押した後の待ち時間とジェスチャ送出の経路は、新規撮影と同じ。
- アプリ側に画面を上へ戻す処理も見つからなかった。
- ジェスチャが 1〜2 回キャンセルされても記録に残らず、同じ画面をもう 1 枚保存して進む（`scrollToNext`）。このため、現状のログからは空振りの原因を判別できない。

### [OPEN] 空振りの原因と対策

- 原因候補（推測）：LINE 側の追加読み込みや位置の再調整、直前の手動スクロールの慣性、開始点がスクロール領域の外、OS による最初の注入ジェスチャの欠落。
- 次の作業：`G0` の実機確認時に「ポインタの位置」表示を有効にし、手動スクロール直後の再開と 10 秒待った後の再開を比べる。先にジェスチャの成否をログへ残す変更を入れると判別しやすい。

### [PROPOSAL] 対策案

- 再開時だけ初回待ちを延ばす、または 1 回目の移動がほぼ 0 なら最下部判定に数えず再スクロールする。原因を確定してから選ぶ。

## user-20261225-r7m2sd

- 日時：2026-12-25 20:10 +09:00
- 担当：ユーザー（承認）、統括・監査・記録：Claude Code / Opus 5.6、実装：Claude Code / Sonnet 5.6（`w6:p3`、ID `G3-TEST`）
- テーマ：合成セッションで一時停止と再開を表せるようにする（`G3` の準備）
- 作業識別子：v2-on-device, issue-16, g3
- 確認した統合先のコミット：`26352a2`（作業ブランチ `feat/v2-g3-resume-rewind`）
- 前提・参照：[user-20261225-k4w9fp](#user-20261225-k4w9fp)
- 引継ぎ：これを使い、再開境界の復旧と受入テストを入れる。

### [FACT] 変更と検証

- `SyntheticSpec.resume_after` を追加。指定した index のフレーム行の直後に `pause`（`manual_stop`）と `resume`（`user_resume`）を書く。未指定時は従来と同じイベント行のみを出力する。
- `tests/test_synthetic.py` に、行の位置・内容・時系列、イベント行以外が変わらないこと、範囲外エラーのテストを追加。同ファイル 36 件すべて合格。

## user-20261225-g3q8xz

- 日時：2026-12-25 20:10 +09:00
- 担当：ユーザー（承認）、設計・復旧本体の実装・検証・記録：Claude Code / Opus 5.6、受入テスト：Claude Code / Sonnet 5.6（`w6:p3`、ID `G3-TEST`）
- テーマ：`G3` 撮影再開時に画面が上へ戻った場合の自動復旧
- 作業識別子：v2-on-device, issue-16, g3
- 確認した統合先のコミット：`26352a2`（作業ブランチ `feat/v2-g3-resume-rewind`）
- 前提・参照：[user-20261225-r7m2sd](#user-20261225-r7m2sd)、[architecture.md「一時停止からの再開ルール」](../architecture.md)
- 引継ぎ：`G3` は合成データで合格。実セッションでの確認は未実施。次は `G0/G1/G2`。

### [FACT] 実装

- `resume` 直後の 1 ペアが通常の照合で `HIGH` にならないとき、`[-(H-128), H-128]` を探索する。上への戻りなら後続フレームをつないで累計の位置を追い、再開前の最終フレームより下へ初めて出たフレームへ直接つなぐ。直接照合が `HIGH` で、累計との差が ±2px 以内の場合だけ採用する。
- 復旧したつなぎの `warnings` に `resume_rewind` と、飛ばしたフレームの index を記録する。復旧できなければ従来の照合へ戻る。
- Issue #16 の案との違い：広い探索で下への移動と出た結果は採用しない。別経路の照合で確かめられず、無関係な画面 1,920 組の照合で誤った `HIGH` が 4 件（うち下方向 2 件）出たため。下側の範囲は、紛らわしい候補がないかの確認にだけ使う。

### [FACT] 検証（合成データのみ）

- 実機相当の寸法（幅 1080、`baseRoi` 高さ 1502、`plannedDy` 571）で、戻り量 -100 / -534 / -1000px × 空振り 0〜2 回の 9 通りをすべて復旧。`dy` と全画素が正解と一致。移動不足と 2 回の再開も復旧。
- 無関係な画面 20 組の受入テストで誤結合 0 件。別に行った 330 件の測定でも、この復旧による誤結合は 0 件。
- `stitcher` 全テスト：565 件すべて合格（ファイルごとに並列実行。519 → 565）。追加した受入テスト 41 件は約 80〜100 秒かかる。

### [OPEN] 残る確認

- 上記 330 件のうち 4 件は、変更前からある通常の照合・1 枚飛ばし照合で誤結合した（`HIGH` 2 件、`LOW` 2 件）。いずれも吹き出しがごくまばらな素材。今回は変更していない。
- 動くスタンプを含む既定の合成素材を実寸へ拡大すると、再開と関係のないペアも `FAILED` になる。スタンプが実物より大きくなる素材側の条件によるものと見ているが、`G0` の実データで `FAILED` の件数を確認する。
- 戻り量が `H-128` を超える場合と、戻ったままセッションが終わる場合は `FAILED` のまま。

## user-20261225-p5c3vn

- 日時：2026-12-25 20:10 +09:00
- 担当：ユーザー（依頼）、記録：Claude Code / Opus 5.6
- テーマ：PR 作成時のレビュー確認ルールを `AGENTS.md` へ追加
- 作業識別子：ops
- 確認した統合先のコミット：`26352a2`（作業ブランチ `feat/v2-g3-resume-rewind`）
- 前提・参照：[AGENTS.md](../../AGENTS.md)
- 引継ぎ：今回の PR から適用する。

### [DECISION] 承認された判断

- PR を新規作成したときも、180 秒後にレビュー・コメントを取得して確認・報告する。
- コミットメッセージと回答は日本語で書く。

### [FACT] 根拠

- 従来の規則は PR 更新時だけが対象だった。PR #15 では作成の約 1 分半後に自動レビューが付いたため、作成時の `/gemini review` は不要とし、180 秒後にレビューがない場合だけ投稿する。

## user-20261225-m8t1hb

- 日時：2026-12-25 20:16 +09:00
- 担当：ユーザー（承認）、レビュー対応・マージ・記録：Claude Code / Opus 5.6
- テーマ：PR #17（`G3` 再開境界の自動復旧、`writeFrame()` の O(N²) 解消）の `main` マージ
- 作業識別子：v2-on-device, issue-16, g3, pr-17
- 確認した統合先のコミット：`9ecfff0`（`main`、PR #17 マージ済み）
- 前提・参照：[user-20261225-g3q8xz](#user-20261225-g3q8xz)、[user-20261225-k4w9fp](#user-20261225-k4w9fp)、PR [#17](https://github.com/otaskannoy/line-chat-archiver/pull/17)
- 引継ぎ：次は `G0`（実機の撮影確認）と `G1/G2`（Chaquopy 最小試作）。

### [FACT] マージとレビューの結果

- PR [#17](https://github.com/otaskannoy/line-chat-archiver/pull/17) → Merge commit `9ecfff0`。マージ後の再テストは行っていない（`main` に他の変更はなく、内容は検証済みのブランチと同じ）。
- `gemini-code-assist` のレビューは 2 回。指摘は `FramePersistence.kt` の実質 1 件（medium）で、`G3` への指摘はなし。

### [DECISION] レビュー指摘の扱い

- 保持した index を使う前の、`capture.jsonl` の長さと更新時刻の確認を省く提案は採用しない。省ける処理はごくわずかと見込まれ、想定外の変更を検知する安全策を優先する。理由は PR に返信済み。
- `G0` で書き込み時間を測り、問題があれば見直す。

## user-20261225-c6w2jr

- 日時：2026-12-25 20:25 +09:00
- 担当：ユーザー（承認）、試作・検証・記録：Claude Code / Opus 5.6
- テーマ：`G1` Chaquopy 最小試作（端末と PC の出力一致）
- 作業識別子：v2-on-device, issue-16, g1
- 確認した統合先のコミット：`e666d4a`（作業ブランチ `feat/v2-g1-chaquopy`）
- 前提・参照：[user-20261225-m8t1hb](#user-20261225-m8t1hb)、[android/stitchprobe/README.md](../../android/stitchprobe/README.md)
- 引継ぎ：`G1` 合格。次は `G2`（速度・発熱・メモリ）で、速度が最大の懸念。

### [FACT] 試作の構成

- 撮影アプリに影響しないよう、別アプリ `android/stitchprobe` として作成。外部依存の追加はこのモジュールだけに限る。`stitcher/` のソースは変更せずに参照する。
- Chaquopy 17.2.0 / Python 3.13 / NumPy 1.26.2 / Pillow 11.0.0。Issue の事前確認は 3.12 だったが、Chaquopy が 16KB ページ対応に 3.13 以降を勧めているため 3.13 にした。
- ビルド用 Python は、公式 NuGet 配布版 3.13.17 を `%LOCALAPPDATA%\line-chat-archiver-tools` に展開し、`android/local.properties` で指定（インストールはしていない）。

### [FACT] 検証結果（Pixel 7 / Android 17、合成データのみ）

- Pillow は WebP 非対応だった。`BitmapFactory` で読む部品を Pillow に登録し、`stitcher` を変更せずに解決。
- 20 枚の合成セッション 3 種（小寸法・動くスタンプ・重複・再開の戻りを含むもの、実寸、実寸で動くスタンプを含むもの）で、`report.json`（生成日時を除く）が完全一致、PDF はバイト単位で一致。小寸法を Display P3 プロファイル付き WebP にした場合も PDF が一致。
- 比較した PC 側は Python 3.14 / NumPy 2.5.5 / Pillow 13.0.0。
- 所要時間（20 枚）：端末は小寸法 1.1 秒、実寸 16.8 秒と 20.2 秒（約 0.84 / 1.01 秒/枚）。PC は実寸 14.1 秒と 16.0 秒（3 本同時実行）。
- 試作 APK は約 37MB、撮影アプリは約 2.8MB（いずれも debug）。
- `:app` は JUnit `tests=101, failures=0, errors=0, skipped=0`、`assembleDebug` 成功。

### [OPEN] G2 へ持ち越す点

- 速度：Pixel 7 では `G2` の目安（平均 0.6 秒/枚以下）を超えている。目安の対象は Pixel 10 Pro。合成データは PC でも実データの記録（約 0.36 秒/枚）より遅いため、実データに近い条件で測り直す。
- 16KB ページ：ネイティブライブラリ 96 個のうち `libfreetype.so` だけが 4KB 整列。16KB ページの端末では、文字を描く処理（`draft.pdf` の区切り帯など）が失敗する可能性がある。
- 端末上の NumPy 1.26.2 で、行列積の `RuntimeWarning: invalid value` が出る。結果は PC と一致しており、原因は未調査。
- 端末に検証用アプリ「Stitch Probe」が残っている（`G2` で使う）。

## user-20261225-v9d4ke

- 日時：2026-12-25 20:32 +09:00
- 担当：ユーザー（承認）、レビュー判断・記録：Claude Code / Opus 5.6、修正：Claude Code / Sonnet 5.6（`w6:p4`）
- テーマ：PR #18（`G1` 試作）のレビュー指摘への対応
- 作業識別子：v2-on-device, issue-16, g1, pr-18
- 確認した統合先のコミット：`e666d4a`（作業ブランチ `feat/v2-g1-chaquopy`）
- 前提・参照：[user-20261225-c6w2jr](#user-20261225-c6w2jr)、PR [#18](https://github.com/otaskannoy/line-chat-archiver/pull/18)
- 引継ぎ：`G2` の計測を別ブランチ `feat/v2-g2-performance` で続ける。

### [FACT] 対応内容

- 採用：画面の回転で `ProbeActivity` が作り直され、結果が表示されなくなる問題を、`android:configChanges` の指定で防いだ。
- 不採用：WebP のヘッダだけを先に読む変更。`stitcher` は 1 枚ずつ読み、圧縮データは既にメモリ上にあるため効果が小さい。色プロファイル付きの画像では、先頭 1,024 バイトだけでは大きさを読めない可能性もある（未検証）。

## user-20261225-n3x7qa

- 日時：2026-12-25 20:46 +09:00
- 担当：ユーザー（承認）、監査・計測・記録：Claude Code / Opus 5.6、実装：Claude Code / Sonnet 5.6（`w6:p4`、ID `G2-PROBE`）
- テーマ：`G2` の計測機能と、Pixel 7 での 10 分連続計測
- 作業識別子：v2-on-device, issue-16, g2
- 確認した統合先のコミット：`e666d4a`（作業ブランチ `feat/v2-g2-performance`、`G1` の PR #18 に積み重ね）
- 前提・参照：[user-20261225-v9d4ke](#user-20261225-v9d4ke)、[android/stitchprobe/README.md](../../android/stitchprobe/README.md)
- 引継ぎ：メモリが目安を超えたため、続けて対策する。

### [FACT] 変更

- `stitchprobe` に、指定した分数だけ結合を繰り返すモードと、発熱状態・メモリ・電池温度の 2 秒ごとの記録を追加。
- PR #18 の再レビューの指摘のうち、終了後に開き直しても処理が始まらない問題を修正（端末で再実行されることを確認）。入力フォルダがない場合の専用メッセージは、開発者用ツールなので見送り。

### [FACT] 計測結果（Pixel 7、合成データ 101 枚・実寸、USB 接続）

- 10 分連続（8 回、618.8 秒）：平均 0.766 秒/枚（0.746 → 0.796 と徐々に増加）、発熱状態は 0 のまま、電池温度は最大 32.8℃、PSS は最大 419.8MB・中央値 211MB。メモリの上位は、ほとんどが各回の終盤（PDF 出力の時間帯）。
- 全 8 回が終了コード 0。`report.json`（生成日時を除く）と PDF は PC 版と完全一致。
- 同じセッションの PC での所要時間は 42.5 秒（約 0.42 秒/枚）。

### [FACT] 速度改善の試行（いずれも不採用、コードは変更なし）

- 処理時間の約 7 割は照合スコアの計算。
- 行ブロックに分けた計算は約 1 割の改善に留まり、小さい画像では悪化。
- スレッド並列は、等倍の照合で最大約 1.6 倍速くなるが、粗い探索ではほぼ効果がない。スレッド切り替え間隔の短縮も効果なし。

## user-20261225-t6b8yu

- 日時：2026-12-25 20:46 +09:00
- 担当：ユーザー（承認）、実装・計測・記録：Claude Code / Opus 5.6
- テーマ：端末上の結合で使うメモリの削減
- 作業識別子：v2-on-device, issue-16, g2
- 確認した統合先のコミット：`e666d4a`（作業ブランチ `feat/v2-g2-performance`）
- 前提・参照：[user-20261225-n3x7qa](#user-20261225-n3x7qa)
- 引継ぎ：`G2` の最終判定には Pixel 10 Pro での計測が必要。

### [FACT] 変更と結果

- WebP の読み込みごとに確保していた約 7MB の Java バッファを使い回すようにした。1 スレッドでの結合が前提。
- Pixel 7 で 101 枚を 2 回連続：メモリの最大は 222MB（変更前は 10 分計測で 420MB）、平均 0.78 秒/枚、PDF は PC 版と一致。計測時間が前回より短いため、10 分での最大値は未確認。
- この計測では発熱状態が 1（LIGHT）、電池温度は最大 34.4℃。前の計測の直後で、端末が温まっていた。
- PR #18 の指摘に対応し、Bitmap の行末に余白がある端末でも読めるようにした。余白のある端末での動作は未確認。

### [OPEN] G2 の判定

| 項目 | 目安 | Pixel 7 |
| --- | --- | --- |
| 速度 | 0.6 秒/枚以下 | 0.77〜0.78 秒/枚（超過） |
| 発熱 | `SEVERE` 未到達 | 最大 `LIGHT` |
| メモリ | 400MB 以下 | 最大 222MB（変更後） |
| APK 増加 | 80MB 以下 | 試作 APK 全体で約 37MB |
| 16KB ページ | 適合 | `libfreetype.so` のみ未対応 |

- 目安の対象は Pixel 10 Pro。同機で超過した場合に、照合計算の見直しを検討する。

## user-20261225-w2z5ph

- 日時：2026-12-25 21:17 +09:00
- 担当：ユーザー（承認・端末接続）、計測・判定・記録：Claude Code / Opus 5.6
- テーマ：Pixel 10 Pro での `G2` 計測、PR #18 のマージ、PR #19 のレビュー対応
- 作業識別子：v2-on-device, issue-16, g2, pr-18, pr-19
- 確認した統合先のコミット：`2db3acc`（`main`、PR #18 マージ済み）
- 前提・参照：[user-20261225-t6b8yu](#user-20261225-t6b8yu)、PR [#19](https://github.com/otaskannoy/line-chat-archiver/pull/19)
- 引継ぎ：速度・発熱・メモリは目安内。次は `G0`（撮影の実機確認）と最小導線の設計。

### [FACT] 計測結果（Pixel 10 Pro / Android 17、合成データ 101 枚・実寸、USB 接続）

| 項目 | 目安 | 結果 |
| --- | --- | --- |
| 速度 | 0.6 秒/枚以下 | 平均 0.55 秒/枚（10 分・11 回連続） |
| 発熱 | `SEVERE` 未到達 | 発熱状態 0 のまま、電池温度は最大 35.6℃ |
| メモリ | 400MB 以下 | PSS 最大 276MB |
| APK 増加 | 80MB 以下 | 試作 APK 全体で約 37MB |
| 16KB ページ | 適合 | `libfreetype.so` のみ未対応（同機のページサイズは 4KB） |

- 全 11 回が終了コード 0。`report.json`（生成日時を除く）と PDF は PC 版と完全一致。
- 1 回ごとの速度は 0.534 から 0.585 秒/枚へ、約 6 分以降に少しずつ低下した。目安までの余裕は小さく、10 分を超える結合で 0.6 秒を超える可能性がある。
- 定期記録（2 秒ごとの `Debug.getPss()`）を止めた 1 回は 0.569 秒/枚。直前の 0.585 秒/枚との差は約 3% で、温度の違いと区別できない程度。

### [FACT] PR の状況

- PR [#18](https://github.com/otaskannoy/line-chat-archiver/pull/18) → Merge commit `2db3acc`。
- PR #19 のレビュー 4 件はコード変更なし。記録処理の影響は上記の実測で確認。バッファの再利用条件は、画像サイズが全画面用と通常用の 2 種類で固定のため現状で足りる。

### [OPEN] 残る確認

- 実データ（写真の多いトークなど）での速度と、1,000 枚規模・画面オフでの完走（`G4`）。
- 16KB ページの端末では、`draft.pdf` の区切り帯の文字描画が失敗する可能性がある。Pixel 10 Pro の現在の設定では該当しない。

## user-20261225-d8s4mk

- 日時：2026-12-25 21:26 +09:00
- 担当：ユーザー（承認）、実装・検証・記録：Claude Code / Opus 5.6
- テーマ：`G0` に向けた撮影アプリの診断ログ追加、PR #19 のマージ
- 作業識別子：v2-on-device, issue-16, g0, pr-19
- 確認した統合先のコミット：`9308cbc`（`main`、PR #19 マージ済み。作業ブランチ `feat/v2-g0-diagnostics`）
- 前提・参照：[user-20261225-w2z5ph](#user-20261225-w2z5ph)、[空振りのコード調査](#user-20261225-k4w9fp)
- 引継ぎ：Pixel 10 Pro に導入し、`adb logcat -s LcaDiag` を記録しながら `G0` の撮影を行う。

### [FACT] 変更

- 端末ログ（タグ `LcaDiag`）に、撮影の開始・スクロールの結果・1 枚ごとの保存・一時停止を出す。ファイルには残さず、セッション形式も変えない。
- スクロールは、完了・ドラッグ失敗・保持失敗と所要時間を区別する。1 枚ごとに、直前との画面の差（`mad`）、エンコード時間、書き込み時間、バイト数を出す。
- 出すのは数値と状態だけで、画像・トーク内容・セッション ID・アプリ名は含めない。撮影の流れと停止条件は変更なし。

### [FACT] 検証

- `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL`、JUnit `tests=103, failures=0, errors=0, skipped=0`（101 → 103）。実機での動作は未確認。
- PR [#19](https://github.com/otaskannoy/line-chat-archiver/pull/19) → Merge commit `9308cbc`。再レビューの medium 5 件は、理由を返信して見送り。

### [PROPOSAL] ログの読み方

| ログ | 考えられる原因 |
| --- | --- |
| スクロールが `COMPLETED` で、次の `mad` がほぼ 0 | LINE 側が動かなかった（追加読み込みなど） |
| `DRAG_FAILED` / `HOLD_FAILED` | 操作のキャンセル、または送出の失敗 |
| `COMPLETED` で `mad` は大きいが、結合の `dy` が小さい | 移動量の不足 |

## user-20261225-h6f9rc

- 日時：2026-12-25 21:41 +09:00
- 担当：ユーザー（Pixel 10 Pro 実機操作）、計測・分析・記録：Claude Code / Opus 5.6
- テーマ：`G0` Pixel 10 Pro での 101 枚撮影、空振りの切り分け、実セッションでの `G3` 確認
- 作業識別子：v2-on-device, issue-16, g0, g3
- 確認した統合先のコミット：`6b2812a`（作業ブランチ `feat/v2-g0-diagnostics`）
- 前提・参照：[user-20261225-d8s4mk](#user-20261225-d8s4mk)
- 引継ぎ：撮影・結合は良好。PDF の目視（写り込み）が残る。続けて、開始直後の空振り対策を行う。

### [FACT] 撮影結果（Pixel 10 Pro / Android 17、数値のみ）

- 101 枚（新規 52 枚 → 再開 19 枚 → 再開 30 枚）。撮影リトライ 0 件、スクロールの失敗 0 件。
- 予定移動量 652px に対し、通常の移動は 616〜630px（中央値 624px）で、目安の ±25% 以内。
- 最初の 52 枚では、エンコードは中央値 130ms、書き込みは中央値 5ms・最大 8ms。書き込みは枚数が増えても遅くならなかった。

### [FACT] 空振りは開始直後の 1 回目に限って起きる

| 開始の仕方 | 1 回目の画面の差（`mad`） | 2 回目 |
| --- | --- | --- |
| 新規撮影 | 2.38 | 36.33 |
| 手動スクロール直後に再開 | 4.02 | 86.73 |
| 手動スクロールの 10 秒後に再開 | 2.23 | 56.75 |

- 3 回中 3 回とも、スクロールは `COMPLETED` なのに画面がほぼ動かなかった。結合でも、うち 2 回は移動量 0 の重複と判定された。残る 1 回は復旧時に飛ばしたフレームに含まれる。
- 10 秒待っても起きたため、手動スクロールの慣性が原因という候補は考えにくい。再開に限らず新規撮影でも起きる。画面が動かない仕組みは未確認。

### [FACT] 結合結果（PC、実セッション）

- 終了コード 0、`FAILED` 0 件、`LOW` 0 件、21 ページ、49.6 秒。使用 97 枚、重複 2 枚、スキップ 2 枚。
- 2 回目の再開では画面が上へ戻っており、`G3` の自動復旧（`resume_rewind`）が働いて 70 → 73 を `dy = 93`・`HIGH` でつないだ。実セッションで初めて確認。

### [PROPOSAL] 対策

- 開始・再開直後の 1 回目で画面がほぼ動かなければ、その画像を保存せず、もう一度スクロールする。最下部の場合に備え、やり直しは 1 回だけにする。

## user-20261225-y2k7gt

- 日時：2026-12-25 21:45 +09:00
- 担当：ユーザー（目視確認・決定）、提案・記録：Claude Code / Opus 5.6
- テーマ：`G0` 合格と、開始直後の空振り対策の見送り
- 作業識別子：v2-on-device, issue-16, g0
- 確認した統合先のコミット：`8214304`（作業ブランチ `feat/v2-g0-diagnostics`）
- 前提・参照：[user-20261225-h6f9rc](#user-20261225-h6f9rc)
- 引継ぎ：最小導線（アプリ内での結合と PDF 保存）の実装へ進む。

### [FACT] G0 の判定

- ユーザーが PDF を目視し、停止ボタンや通知などの写り込みがないことを確認。リトライ率・移動量の目安も満たしており、`G0` は合格。

### [DECISION] 空振り対策は行わない

- 前セッションで提案した「1 回目が動かなければスクロールをやり直す」対策は見送る。
- 理由：空振りしても次のスクロールで先へ進み、余分な 1 枚は結合時に重複として捨てられる。再開時につながらない問題は `G3` で解決済み。損は開始ごとに 1 枚・約 2 秒に留まる。
- やり直しを入れると、動いた画面を「動いていない」と誤判定したときに 1 画面分を飛ばし、つながらなくなるおそれがある。
- 見直す条件：開始直後の空振りが原因で、早すぎる最下部停止や `FAILED` が起きた場合。診断ログ `LcaDiag` は残す。

## user-20261225-q4n8vx

- 日時：2026-12-25 21:50 +09:00
- 担当：ユーザー（承認）、実装・検証・記録：Claude Code / Opus 5.6
- テーマ：`stitcher` に進み具合の通知を追加（アプリ内結合の準備）
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`688351e`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-y2k7gt](#user-20261225-y2k7gt)
- 引継ぎ：Android 側の結合ボタン・進捗通知・Downloads 保存・共有を実装する。

### [FACT] 変更と検証

- `main()`・`assemble_session()`・`write_pages_and_pdf()` に、省略可能な引数 `progress` を追加。照合は枚数、PDF 作成は縦の長さで進み具合を渡す。
- `progress` の中で例外を投げると中断でき、書きかけの出力は残らない。指定しない場合の動作と出力は従来どおり。
- `tests/test_progress.py` を 3 件追加。`stitcher` の全テストをファイル別に並列実行し、合計 568 件合格（565 → 568）。

### [DECISION] 採否（ユーザーの「進めて」を受け、実装上の判断として採用）

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `stitcher` 本体に通知用の引数を足す | 採用 | PC 版とアプリで同じ処理を使い続けられる。中断も同じ仕組みで済む |
| アプリ側で `stitcher` の内部関数を差し替えて進捗を取る | 不採用 | 内部の変更で気付かないうちに壊れる |
| 進捗を出さず「処理中」だけを表示する | 不採用 | 1,000 枚では約 10 分かかり、止まったのか判断できない |

## user-20261225-z7b3me

- 日時：2026-12-25 21:52 +09:00
- 担当：ユーザー（承認・記録方針の指示）、実装・検証・記録：Claude Code / Opus 5.6
- テーマ：アプリ内での結合・PDF 保存・共有（最小導線）の実装
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`eceb387`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-q4n8vx](#user-20261225-q4n8vx)、Issue #16 の「固めた設計方針」
- 引継ぎ：実機では未確認。Pixel 10 Pro に導入し、101 枚の実セッションで PDF 作成・表示・共有を確かめる。

### [FACT] 変更

- 一時停止中のセッションに「PDF にする」を追加。進み具合は画面と通知に出し、どちらからも中止できる。完成した PDF は「ダウンロード」に保存し、「開く」「共有」で渡せる。
- 結合は `StitchService`（別プロセス `:stitch`）が行い、セッションは読み取るだけ。作業ファイルは `stitch_work/` に置き、終了時に消す。
- つながらない継ぎ目があれば、赤い帯入りの PDF を「_未結合あり」の名前で保存し、件数を表示する。発熱が `SEVERE` に達したら中止する。
- 結合中は、撮影の開始・再開と ZIP 保存をできなくした。
- `android_webp.py` を `:app` へ移し、`:stitchprobe` と共用にした。

### [FACT] 検証

- `:app:testDebugUnitTest :app:assembleDebug :stitchprobe:assembleDebug` → `BUILD SUCCESSFUL`、JUnit `tests=107, failures=0, errors=0, skipped=0`（103 → 107）。
- APK は約 37 MB。APK の権限は、フォアグラウンドサービス 2 種・通知・スリープ抑止のみで、通信（`INTERNET`）は含まれない。

### [DECISION] 判断の記録方針（ユーザー指示）

- 何を採用し、何を採用しなかったかは大切な記録なので、必ず開発ログに残す。

### [DECISION] 採否（ユーザーの「進めて」を受け、実装上の判断として採用）

| 案 | 判断 | 理由 |
| --- | --- | --- |
| Chaquopy を `:app` に組み込む | 採用 | `G1`・`G2` で PC 版との一致と性能を確認済み |
| 別プロセス `:stitch` で動かす | 採用 | メモリ不足などで落ちても、撮影サービスを巻き込みにくい（Issue の方針どおり。`G8` で確認する） |
| `mediaProcessing` 種別のサービス | 採用 | Issue の方針どおり。Android 15 未満では「PDF にする」を無効にする |
| `dataSync` 種別で旧 OS にも対応 | 不採用 | 初期の対象は Pixel 10 Pro のみ |
| 状態をファイルで画面へ伝える | 採用 | プロセスをまたげて、画面を開き直しても結果が残る。`Messenger` などの常時接続より単純 |
| 対応 CPU を `arm64-v8a` だけにする | 採用 | 実機は 2 台とも arm64。APK の増加を抑える |
| 途中からの再開（`transitions.jsonl`） | 先送り | 100 枚なら約 1 分でやり直せる。まず一連の流れを確かめ、`G5` の段階で実装する |
| JPEG 圧縮の選択・PDF の分割・元画像の削除 | 先送り | `G6`・`G7` の結果を見て、必要なら追加する |

## user-20261225-e5t9uk

- 日時：2026-12-25 21:56 +09:00
- 担当：ユーザー（Pixel 10 Pro 実機操作）、検証・記録：Claude Code / Opus 5.6
- テーマ：実セッション 101 枚での、アプリ内 PDF 作成の確認
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`61bd083`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-z7b3me](#user-20261225-z7b3me)、[G0 の撮影](#user-20261225-h6f9rc)
- 引継ぎ：「開く」「共有」「中止」は未確認。画面オフ時の速度を `G4` で測る。

### [FACT] 結果（数値のみ）

- 「PDF にする」から「ダウンロード」への保存まで完了。21 ページ、つながらない継ぎ目 0 件。画面の % 表示は進み、途中で画面をロックして解除しても処理は続いた（ユーザー確認）。
- 端末で作った PDF は、同じセッションから PC で作った PDF と SHA-256 が一致（9,242,829 バイト）。
- 完了後も、撮影アプリのアクセシビリティサービスの設定は有効のまま。
- 所要時間は約 121 秒（約 1.2 秒/枚）。`G2` の合成データ・画面点灯での 0.55 秒/枚の約 2 倍。途中の画面ロックで遅くなった可能性があるが、ロックしていた時間を測っておらず、原因は未確認。

### [DECISION] 速度の扱い（作業上の判断）

- 今回は速度を改善せず、`G4`（画面オフでの継続）で条件を分けて測ってから決める。原因が分からないまま変えると、効果を確かめられないため。

## user-20261225-j3w6ra

- 日時：2026-12-25 22:00 +09:00
- 担当：ユーザー（Pixel 10 Pro 実機操作）、検証・記録：Claude Code / Opus 5.6
- テーマ：アプリ内 PDF の「開く」「共有」「中止」の確認
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`13c671b`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-e5t9uk](#user-20261225-e5t9uk)
- 引継ぎ：PR を作成し、その後 `G4`（画面オフでの継続と速度）へ進む。

### [FACT] 結果

- 「PDF を開く」で PDF が表示された。「PDF を共有」で共有先の選択画面が出た（実際の送信は行っていない）。
- 作成途中の「中止」で、中止の表示が出た。書きかけの PDF と作業ファイルは残らず、サービスも終了。先に作った PDF は変わっていない。
- 最小導線（結合 → 進捗 → 保存 → 共有画面）は、画面上の操作をひととおり確認できた。通知からの中止・共有、つながらない継ぎ目があるときの表示、発熱による中止は、実機では未確認。

## user-20261225-u8c2pf

- 日時：2026-12-25 22:02 +09:00
- 担当：ユーザー（不具合の発見）、修正・検証・記録：Claude Code / Opus 5.6
- テーマ：中止後に、作成済みの PDF を開けなくなる不具合の修正
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`1510fc4`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-j3w6ra](#user-20261225-j3w6ra)
- 引継ぎ：修正版を Pixel 10 Pro に導入し、中止後も開けることを確認してから PR を作成する。

### [FACT] 原因と修正

- 新しく作り始めると、状態ファイルごと前回の PDF の場所を消していた。PDF 自体は「ダウンロード」に残るが、アプリの「PDF を開く」「PDF を共有」が消えた。
- 最後に完成した PDF を別ファイル（`stitch_last_pdf.json`）に記録し、後の作成が中止・失敗しても使えるようにした。どの PDF か分かるよう、ファイル名も表示する。
- `:app:testDebugUnitTest :app:assembleDebug` → `BUILD SUCCESSFUL`、JUnit `tests=108, failures=0, errors=0, skipped=0`（107 → 108）。実機では未確認。

### [DECISION] 採否（作業上の判断）

| 案 | 判断 | 理由 |
| --- | --- | --- |
| 最後に完成した PDF を 1 件だけ覚える | 採用 | 今回の不具合を小さな変更で直せる |
| セッションごとに PDF を覚え、一覧の各行から開けるようにする | 先送り | 複数のトークを保存するようになれば便利だが、今回の修正には不要。過去の PDF は「ダウンロード」から開ける |
| 中止時に前回の状態ファイルを書き戻す | 不採用 | 強制終了では書き戻せず、同じ不具合が残る |

## user-20261225-n5d7hs

- 日時：2026-12-25 22:13 +09:00
- 担当：ユーザー（Pixel 10 Pro 実機操作）、検証・記録：Claude Code / Opus 5.6
- テーマ：中止後も PDF を開けることの確認、所要時間の 2 回目
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`9ba7ec1`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[user-20261225-u8c2pf](#user-20261225-u8c2pf)
- 引継ぎ：PR を作成する。その後、所要時間が `G2` の約 2 倍になる原因を `G4` で調べる。

### [FACT] 結果

- 作成完了 → 作り直して途中で中止 → 「PDF を開く」で PDF が表示された。不具合の修正を実機で確認。中止後に作業ファイルとサービスは残っていない。
- 作り直した PDF も PC 版と一致（SHA-256 の先頭 12 桁で照合）。
- 所要時間は約 118 秒（1 回目は約 121 秒）。2 回とも約 1.2 秒/枚で、たまたま遅かったわけではなさそう。2 回目の画面の状態は確認しておらず、原因は未確認。

### [PROPOSAL] 調べる点： 遅い原因の候補

- 画面のロック、画面に出ていないプロセスへの CPU 割り当ての制限、合成データと実データの違い。

## user-20261225-r8v4lc

- 日時：2026-12-25 22:17 +09:00
- 担当：ユーザー（PR 作成の指示）、修正・検証・記録：Claude Code / Opus 5.6、レビュー：Gemini Code Assist
- テーマ：PR #20 の作成とレビュー対応
- 作業識別子：v2-on-device, issue-16, pr-20
- 確認した統合先のコミット：`origin/main` = `9308cbc`（作業ブランチ `feat/v2-on-device-pdf`）
- 前提・参照：[PR #20](https://github.com/otaskannoy/line-chat-archiver/pull/20)、[user-20261225-n5d7hs](#user-20261225-n5d7hs)
- 引継ぎ：修正版を実機で確認し、push・返信・マージの承認を得る。

### [FACT] 修正と検証

- 作成の終わり際に次の作成が始まると、それを取りこぼすか止めてしまう可能性があった。終了処理をメインスレッドにまとめ、最後に受け付けた開始番号で終了するようにした。
- `:app:testDebugUnitTest :app:assembleDebug` → `BUILD SUCCESSFUL`、JUnit `tests=108, failures=0, errors=0, skipped=0`。修正版の実機確認は未実施。

### [DECISION] レビュー 5 件の採否（作業上の判断）

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| 終了後も `worker` が残り、次の開始を無視する | 採用（別の方法） | 提案の `isAlive` だけでは、中止の状態が次の作成へ残る。終了時に両方を戻す形にした |
| サービス破棄時にスレッドを止める | 一部採用 | 中断の指示だけを出す。`interrupt()` は Python の計算を止められないため使わない |
| `optString` が文字列 "null" を返す | 不採用 | 書き込みは `putOpt` で、値がなければ項目自体を書かない。読むのも自分で書いたファイルだけ |
| 開始時に `Exception` 全体を捕まえる | 不採用 | 必要な権限は宣言済みで、広く捕まえると実装の誤りを隠す。代わりに、実行時間の上限で開始できない場合をサービス側で処理した |
| 1 秒ごとの `getRunningServices` が重い | 不採用 | 画面の表示中に 1 秒 1 回だけで、異常終了も検知できる。負荷は未計測で、カクつきが見られたら見直す |

## user-20261225-b9x2wg

- 日時：2026-12-25 22:23 +09:00
- 担当：ユーザー（PR 更新・再レビューの指示）、確認・記録：Claude Code / Opus 5.6、レビュー：Gemini Code Assist
- テーマ：PR #20 の再レビュー結果と採否
- 作業識別子：v2-on-device, issue-16, pr-20
- 確認した統合先のコミット：`2e68ed8`（PR #20 の先頭）
- 前提・参照：[user-20261225-r8v4lc](#user-20261225-r8v4lc)
- 引継ぎ：終了処理の修正版を実機で確認し、マージの承認を得る。

### [FACT] 結果

- `2e68ed8` を push して再レビューを依頼。medium 5 件、high 0 件。前回指摘された終了処理の不具合は、再指摘なし。

### [DECISION] 採否（作業上の判断。コード変更なし）

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| 時間切れ後の WakeLock 解放で落ちうる | 不採用 | 時間切れは 6 時間後で、その前にサービスの実行時間の上限で止まる見込み。1,000 枚でも約 20 分の見積もり |
| 1 秒ごとの `getRunningServices` が重い（再指摘） | 不採用 | 前回と同じ。負荷は未計測で、カクつきが見られたら見直す |
| PDF を開く Intent に `clipData` も付ける | 不採用 | 開く対象は `data` で渡しており、読み取り許可はそこに付く。実機でも表示できた |
| 通知の許可を Android 13 以上に限る | 不採用 | 「PDF にする」は Android 15 以上でしか押せず、古い OS ではここに来ない |
| 1 秒ごとの状態ファイルの読み込みが重い | 不採用 | 数百バイトのファイルを画面の表示中だけ読む。負荷は未計測で、カクつきが見られたら見直す |

## user-20261225-k6p3zd

- 日時：2026-12-25 22:28 +09:00
- 担当：ユーザー（判断の承認、Pixel 10 Pro 実機操作）、検証・記録：Claude Code / Opus 5.6
- テーマ：PR #20 修正版の実機確認と、再レビューの採否の承認
- 作業識別子：v2-on-device, issue-16, pr-20
- 確認した統合先のコミット：`17a60c2`（アプリのコードは `2e68ed8` と同じ）
- 前提・参照：[再レビューの採否](#user-20261225-b9x2wg)、[修正内容](#user-20261225-r8v4lc)
- 引継ぎ：PR #20 のマージの承認を得る。次は `G4`（画面オフでの継続と、所要時間の原因調べ）。

### [DECISION] 再レビュー 5 件の採否（ユーザー承認）

- 5 件とも変更しない判断を、理由の説明を受けたうえでユーザーが承認した。2 件（1 秒ごとのサービス確認と状態ファイルの読み込み）は負荷を測っていないため、画面のカクつきが見られたら見直す。

### [FACT] 実機確認（Pixel 10 Pro、101 枚の実セッション）

- 作成 → 中止 → 約 2 秒後に再び作成 → 保存まで完了。中止の状態は次の作成に残らなかった。
- できた PDF は PC 版と SHA-256 が一致。作業ファイルとサービスは残らず、アクセシビリティサービスの設定も有効のまま。
- 所要時間は約 116 秒（これまで約 121 秒・118 秒）。
- 終了処理の最中に次の開始が届く、ごく短い重なりそのものは再現していない。

## user-20261225-g8r2yn

- 日時：2026-12-25 22:36 +09:00
- 担当：ユーザー（マージの承認、実機操作）、計測・分析・記録：Claude Code / Opus 5.6
- テーマ：PR #20 のマージと、アプリ内 PDF 作成が遅い原因の調査（`G4` の準備）
- 作業識別子：v2-on-device, issue-16, g4, pr-20
- 確認した統合先のコミット：`6c729ba`（`main`、PR #20 マージ済み。作業ブランチ `feat/v2-g4-screen-off`）
- 前提・参照：[user-20261225-e5t9uk](#user-20261225-e5t9uk)、[G2 判定](#user-20261225-w2z5ph)
- 引継ぎ：1,000 枚の用意の仕方を決め、画面オフ・充電なしで完走を確かめる。

### [FACT] PR #20

- レビューの指摘 10 件へ採否の理由を返信し、マージした（Merge commit `6c729ba`）。

### [FACT] 計測（101 枚の実セッション、USB 給電あり）

| 条件 | 照合の速度 |
| --- | --- |
| 画面オン | 58 枚を 58 秒（1.0 秒/枚） |
| 画面オフ | 39 枚を 49 秒（1.26 秒/枚。再開位置の復旧で、余分に照合する区間を含む） |

- 画面オフでも処理は止まらず、CPU 使用率は約 97%、1 スレッドのまま。画面を消したことによる大きな低下は見られない。
- 作成処理は、画面オン・オフとも CPU 2〜6 で動いていた。このサービスが属する `foreground` 枠で使えるのは CPU 0〜6 で、最速の CPU 7（最大 3.78 GHz、他は最大 3.05 GHz）は前面アプリだけが使える。
- PC での比較：合成 101 枚は 46.6 秒、実セッション 101 枚は 59.8 秒。実データは約 1.3 倍かかる。

### [FACT] G2 の目安との関係

- `G2` の 0.55 秒/枚は、前面に表示した試作アプリと合成データでの値。実際の使い方では約 1.2 秒/枚で、目安の「平均 0.6 秒/枚以下（1,000 枚で 10 分以内）」を満たさない。1,000 枚では約 20 分の見込み。
- 残る差（約 1.6 倍）は最速の CPU を使えないことが主因と推測するが、試作アプリがどの CPU で動いていたかは測っておらず、確定ではない。

### [PROPOSAL] 速度の扱い（未承認）

- 画面を閉じて待てるため、まずは約 20 分を受け入れ、完走できるかを先に確かめる。短縮が必要なら、照合を複数の CPU に分ける方式を検討する。

## user-20261225-c1m7qe

- 日時：2026-12-25 22:40 +09:00
- 担当：ユーザー（使い方の提示）、経緯の確認・記録：Claude Code / Opus 5.6
- テーマ：想定する使い方と、PDF 作成時間の目安の見直し
- 作業識別子：v2-on-device, issue-16, g2, g4
- 確認した統合先のコミット：`bad8667`（作業ブランチ `feat/v2-g4-screen-off`）
- 前提・参照：[user-20261225-g8r2yn](#user-20261225-g8r2yn)、[Issue #16](https://github.com/otaskannoy/line-chat-archiver/issues/16)
- 引継ぎ：夜間の撮影を止める 60 分の上限をどうするか、ユーザーに確認する。

### [FACT] 「1,000 枚で 10 分以内」の経緯

- Issue #16 の最初の版（2026-12-24 22:16 JST）には 10 分の目安がなく、AI による設計レビューを反映した同日 22:33 の改訂で、方式を選ぶための合格ラインとして入った。
- なぜ 10 分なのかは Issue・開発ログに記載がなく、ユーザーが希望した記録も見つからなかった。

### [DECISION] 想定する使い方（ユーザー提示）

- 日中はスマホを常に使える状態にしておくため、撮影も PDF 作成も夜間に行う。
- 就寝前に撮影を始めて夜間に画像を取得し、**次の晩の就寝前に PDF 作成を始めて、朝までに終わっていればよい**。
- これにより「1,000 枚で 10 分以内」は目安から外し、「朝までに終わる」に置き換える。約 1.2 秒/枚（1,000 枚で約 20 分の見込み）の速度を受け入れる。

### [DECISION] 採否（使い方を受けた作業上の判断）

| 案 | 判断 | 理由 |
| --- | --- | --- |
| Kotlin への書き直し・複数 CPU への分割による高速化 | 不採用 | 朝までに終わればよく、今の速度で足りる。一晩分が朝までに終わらない場合に見直す |
| 夜間に失敗せず終わることを、速度より優先する | 採用 | 朝に失敗が分かると、やり直しは次の晩になる |

### [FACT] この使い方で問題になる点

- 撮影は、連続 60 分で自動停止する（`ResourceConfig.maxDurationMs`、画面からは変更できない）。約 2.15 秒/枚なら 1,670 枚ほどで止まる計算で、一晩は続かない。
- 撮影枚数の上限は既定 1,000 枚で、こちらは画面から変更できる。
- PDF 作成は、発熱が `SEVERE` に達すると中止し、最初からやり直しになる（途中からの再開は `G5` へ先送り中）。

## user-20261225-x3f8tb

- 日時：2026-12-25 22:43 +09:00
- 担当：ユーザー（承認・判断の記録の指示）、実装・検証・記録：Claude Code / Opus 5.6
- テーマ：連続撮影時間の上限を設定画面で変えられるようにする
- 作業識別子：v2-on-device, issue-16, g4
- 確認した統合先のコミット：`31a14fe`（作業ブランチ `feat/v2-g4-screen-off`）
- 前提・参照：[想定する使い方](#user-20261225-c1m7qe)
- 引継ぎ：実機では未確認。Pixel 10 Pro に導入し、上限を増やして一晩の撮影を試す。その画像で、次の晩に PDF 作成（`G4`）を確かめる。

### [FACT] 変更と検証

- 設定画面に「連続撮影時間の上限（分）」を追加。1〜1,440 分（24 時間）で、既定は従来どおり 60 分。範囲外の値は保存しない。
- 設定画面に、1 時間あたりの枚数の目安と、夜通しなら枚数と時間の両方を増やす必要があることを表示。
- `:app:testDebugUnitTest :app:assembleDebug` → `BUILD SUCCESSFUL`、JUnit `tests=110, failures=0, errors=0, skipped=0`（108 → 110）。

### [DECISION] 採否（上限を変えられるようにすることはユーザー承認。他は実装上の判断）

| 案 | 判断 | 理由 |
| --- | --- | --- |
| 上限を設定画面で変えられるようにする | 採用 | 夜通しの撮影が 60 分で止まるため |
| 発熱・空き容量不足での停止を残す | 採用 | 誰も見ていない夜間ほど必要。設定では変えられない |
| 既定値を一晩分に変える | 不採用 | 意図せず長時間撮影するのを防ぐ。必要な人が増やせばよい |
| 時間の上限をなくす | 不採用 | 最下部を検知できないと、止まらず撮り続けるおそれがある |

### [PROPOSAL] 一晩分の見積もり（計算のみ、未検証）

- 8 時間の撮影で約 13,400 枚（約 2.15 秒/枚）。PDF 作成は約 4.5 時間（約 1.2 秒/枚）で、朝までに終わる見込み。
- 1 万枚を超える PDF のファイルサイズ・メモリ・閲覧のしやすさは未確認。

## user-20261225-f7w5jm

- 日時：2026-12-25 22:52 +09:00
- 担当：ユーザー（PR 作成の指示、実機操作）、修正・検証・記録：Claude Code / Opus 5.6、レビュー：Muse（モデル名不明）
- テーマ：PR #21 の作成とレビュー対応
- 作業識別子：v2-on-device, issue-16, g4, pr-21
- 確認した統合先のコミット：`origin/main` = `6c729ba`（作業ブランチ `feat/v2-g4-screen-off`）
- 前提・参照：[PR #21](https://github.com/otaskannoy/line-chat-archiver/pull/21)、[user-20261225-x3f8tb](#user-20261225-x3f8tb)
- 引継ぎ：Gemini のレビューを確認し、マージの承認を得る。一晩の撮影結果（枚数と停止理由）を確認する。

### [FACT] 実機確認

- Pixel 10 Pro に `0b8ce2e` を導入し、上限 480 分・15,000 枚が保存されていることを確認。60 分を超える撮影は未確認。

### [FACT] レビューと検証

- 作成から 180 秒の時点で Gemini のレビューはなく、Muse のレビューが 1 件（判定はマージ可、任意対応 3 件）。
- 対応後も `BUILD SUCCESSFUL`、JUnit `tests=110, failures=0, errors=0, skipped=0`。

### [DECISION] 採否（作業上の判断）

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| 設定の変更は次の開始・再開から反映されると案内する | 採用 | 撮影中に変えても効かず、一晩を無駄にするおそれがある |
| `architecture.md` の停止条件を実装に合わせる | 採用 | 設計書と実装の食い違いをなくす |
| 保存値を読むときにも範囲内へ丸める | 不採用 | 書き込みは範囲を確かめる 1 か所だけ。上限を変えるときに見直す |

## user-20261225-t4j9qv

- 日時：2026-12-25 22:56 +09:00
- 担当：確認・記録：Claude Code / Opus 5.6、レビュー：Gemini Code Assist・Muse（モデル名不明）
- テーマ：PR #21 の再レビュー結果と採否
- 作業識別子：v2-on-device, issue-16, g4, pr-21
- 確認した統合先のコミット：`f03c1c1`（PR #21 の先頭）
- 前提・参照：[user-20261225-f7w5jm](#user-20261225-f7w5jm)
- 引継ぎ：マージの承認を得る。一晩の撮影結果（枚数と停止理由）を確認する。

### [FACT] 結果

- Muse の再レビュー：マージ可、新しい指摘なし。
- Gemini のレビュー：medium 2 件。どちらも同じ内容で、入力を直しても前のエラー表示が残るという指摘。

### [DECISION] 採否（作業上の判断。コード変更なし）

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| 保存時に前のエラー表示を消す | 不採用 | Android の入力欄は、文字を打ち直すとエラー表示を自動で消す仕様（`TextView.setError` の説明による）。直した欄に表示は残らない見込み。実機では未確認 |

## user-20261225-s2h8zn

- 日時：2026-12-25 23:00 +09:00
- 担当：ユーザー（マージの承認・記録方針の指示）、記録：Claude Code / Opus 5.6
- テーマ：PR #21 のマージと、LLM が交代しても続けられる引継ぎの整備
- 作業識別子：v2-on-device, issue-16, g4, pr-21, handover
- 確認した統合先のコミット：`abff787`（`main`、PR #21 マージ済み。作業ブランチ `docs/v2-handover`）
- 前提・参照：[user-20261225-t4j9qv](#user-20261225-t4j9qv)、[引継ぎサマリ](handover.md)
- 引継ぎ：[引継ぎサマリ](handover.md) の「次の担当へ（v2-on-device）」から再開する。

### [FACT] 状態

- PR #21 の指摘へ理由を返信し、マージした（Merge commit `abff787`）。この時点で未マージの PR はない。
- Pixel 10 Pro の撮影アプリは `0b8ce2e` のビルド。`main` との違いは、設定画面の説明文 1 文だけ。
- 一晩の撮影は、ユーザーが就寝前に始める予定。この記録の時点では結果なし。

### [DECISION] 記録の方針（ユーザー指示）

- 作業する LLM は常に交代しうる前提で記録する。会話を読めない担当でも、開発ログと引継ぎサマリだけで続けられるようにする。
- 全担当に効くよう、この方針と「採用・不採用の判断を必ず残す」方針を `AGENTS.md` に追記した。

## user-20261225-v9e6rk

- 日時：2026-12-25 23:05 +09:00
- 担当：ユーザー（PR 作成と、問題がなければマージすることの指示）、修正・記録：Claude Code / Opus 5.6、レビュー：Gemini Code Assist・Muse（モデル名不明）
- テーマ：PR #22（引継ぎの整備）のレビュー対応
- 作業識別子：v2-on-device, issue-16, pr-22, handover
- 確認した統合先のコミット：`abff787`（`main`。作業ブランチ `docs/v2-handover`、PR の先頭は `a4eaa2a`）
- 前提・参照：[PR #22](https://github.com/otaskannoy/line-chat-archiver/pull/22)、[user-20261225-s2h8zn](#user-20261225-s2h8zn)
- 引継ぎ：PR #22 を `main` へマージする。その後は [引継ぎサマリ](handover.md) の「次の担当へ」から再開する。

### [FACT] 結果

- Gemini は指摘なし。Muse はマージ可で、任意対応 3 件。文書だけの変更のため、テストは実行していない。

### [DECISION] 採否（作業上の判断）

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| 「未マージの PR はない」に時点を添える | 採用 | 後から読むと誤解しうる |
| テスト件数に時点を添える | 採用 | 件数は増えるため、古い数字を正と誤認させない |
| Issue #16 へのリンクを冒頭に置く | 採用 | `G4` などの条件の正本をたどれるようにする |

## user-20261226-d3m9kx

- 日時：2026-12-26 08:42 +09:00
- 担当：ユーザー（実機操作・調査報告・修正承認）、調査・計画：Antigravity / Gemini Neon、実装・検証・記録：Antigravity（実行モデル名不明）
- テーマ：Issue #23 の原因特定（`dimScreen` 明るすぎ・停止理由 `other` の詳細不可視・`app_switched` 誤検知懸念）と修正実装
- 作業識別子：v2-on-device, issue-16, issue-23, g4
- 確認した統合先のコミット：`dcb1c62`（`main`、PR #22 マージ済み。作業ブランチ `fix/issue-23-dim-and-pause-detail`）
- 前提・参照：[Issue #23](https://github.com/otaskannoy/line-chat-archiver/issues/23)、[引継ぎサマリ](handover.md)
- 引継ぎ：PR を作成して自動レビューを確認し、承認を得て `main` へマージする。その後、夜間撮影を再試行して Issue #23 の完了と `G4` を確認する。

### [FACT] 実機調査で判明した原因（Pixel 10 Pro、数値・状態のみ）

- **昨夜の 56 枚セッションの停止理由**：`capture.jsonl` を確認したところ、画面消灯（`screen_off`）ではなく **2 回とも `pause` / `reason="other"` / `detail="app_switched"`** で停止していた。
  - 1 回目：開始から 88 秒後（40 枚）。端末の画面消灯設定は 60 秒（`screen_off_timeout=60000`）であり、**`FLAG_KEEP_SCREEN_ON` は有効に働いていた**。ユーザーは「明るすぎてスマホを移動させたときに止まったので再開した」と報告。
  - 2 回目：再開から 35 秒後（56 枚）。ユーザーは停止のきっかけを認識していない。停止してオーバーレイが外れた後に通常の画面ロックがかかったとみられる。
  - アプリのセッション一覧が `lastReason` のみ表示し `detail` を表示していなかったため、画面上は `other` のみで画面ロック停止に見えていた。
- **画面の明るさ（`dimScreen`）**：`dumpsys display` の `BrightnessEvent` 実測で、1×1 透明ウィンドウの輝度上書き自体は Pixel 10 Pro でも効いていたが、`0.01f` が明るすぎた。
  - 現行 `0.01f`：`brt=0.01 (21.1%), nits=23.29, reason=override(...)`（`brtRange=[0.00038, 0.65]`）。
  - 端末の最小輝度（スライダー 0.0%）：`brt=0.00045 (0.0%), nits=2.00`。
  - すなわち `0.01f` は最小輝度の **約 11 倍** にあたり、暗い寝室で自動輝度が下がっている状態からアプリ側が 23.3 nit へ引き上げていた。
- **その他端末設定の確認値**：`screensaver_enabled=1`、`screensaver_activate_on_sleep=1`、`screensaver_activate_on_dock=0`、`stay_on_while_plugged_in=0`。

### [FACT] 修正内容と検証

- `OverlayController.kt`：`DIM_BRIGHTNESS` を `0.01f` → `0.0001f`（`internal const val`）へ変更。
- `Phase0ProbeController.kt`：`MIN_BRIGHTNESS` を `0.0001f` に揃え、`P0-3` で新値を再検証可能にした。
- `docs/architecture.md`：輝度最小化の記述を `0.0001f` と実測経緯に更新。
- `FramePersistence.kt`：`SessionSummary` / `CaptureLog` に `lastDetail: String? = null` を追加し、`event` 行の `detail` 型検証（文字列・`null`・欠落のみ許容）と保持を実装。
- `MainActivity.kt`：`formatSessionReason()` を追加し、セッション一覧の理由欄に `other (app_switched)` の形式で `detail` を併記。
- `CaptureAccessibilityService.kt` / `CaptureDiagnostics.kt`：非全画面の `Toast` ウィンドウ（`android.widget.Toast` / `android.widget.Toast$TN`）のみを除外する `isTransientToastEvent()` を追加。`app_switched` 発生時に非識別ログ（`isFullScreen` とフレーム数のみ、アプリ名・クラス名なし）を `LcaDiag` へ記録。
- ユニットテスト追加（計 +5 件）：`OverlayControllerTest`、`FramePersistenceTest`（`lastDetail` 読込・不正型拒否）、`CaptureGuardTest`（`isTransientToastEvent`）、`CaptureDiagnosticsTest`（`formatAppSwitched`）、`SessionReasonFormatTest`（新規）。
- ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 46s`、JUnit `tests=115, failures=0, errors=0, skipped=0`（110 → 115）。
- 実機確認（Pixel 10 Pro）：
  - `adb.exe install -r` で上書き導入成功（`Success`）。
  - `P0-3`（`minBrightness=0.0001`・`260,280 px`）：`controlMaxChannelDiff=0`、`dimMaxChannelDiff=0`（RGB 変化完全ゼロ）。
  - `dumpsys display` の `BrightnessEvent`：`brt=4.4858517E-4 (0.0%), nits=2.00, unclampedBrt=1.0E-4, reason=override(...)`（修正前 `23.29 nit / 21.1%` から約 1/11.6 へ低下）。終了後は自動輝度へ正常復帰。
  - ユーザー承認のうえコミット・push・PR 作成を実施。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `DIM_BRIGHTNESS` を `0.0001f` に下げる | 採用 | Pixel 10 Pro の最小輝度下限（`0.0%` / 約 2.0 nit）へ安全にクランプさせ、明るさを約 1/11 に抑えるため |
| `DIM_BRIGHTNESS` を `0.0f`（`BRIGHTNESS_OVERRIDE_OFF`）にする | 不採用 | 端末によってバックライト完全消灯や復帰不能となる不具合を避けるため |
| 黒オーバーレイの暗幕を重ねる | 先送り | 撮影の瞬間に消す必要があり点滅（ストロボ）の懸念があるため、まず約 2.0 nit の実機評価を行う |
| セッション一覧へ `detail` を併記する | 採用 | `other` だけでは `screen_off` / `app_switched` / `gesture_failed` 等を判別できないため |
| 非全画面の `Toast` のみ除外する | 採用 | 放置中の無関係な Toast で `app_switched` 停止しないようにするため |
| 非全画面ダイアログ全般を除外する | 不採用 | ダイアログや共有シートは撮影画像に写り込むため、従来どおり停止させる |
| `app_switched` の非識別診断ログを追加する | 採用 | プライバシーを守りつつ（アプリ名・クラス名を出さず）、再発時の全画面有無と枚数を切り分けるため |

## user-20261226-r7p4vn

- 日時：2026-12-26 09:02 +09:00
- 担当：ユーザー（修正承認・確認ルール指示・離席中の自律進行指示）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、クロスレビュー：Claude Code / Claude Opus 5.6（`w6:p7`）、事前設計調査・テスト補強：Claude Code / Claude Sonnet 5.6（`w6:p3`）、診断ログ修正：Claude Code / Claude Sonnet 5.6（`w6:p4`）、自動レビュー：Gemini Code Assist
- テーマ：PR #25 クロスレビュー指摘対応（Toast 除外削除・診断ログ強化・テスト/文書同期）、確認ルールの明文化、Issue #24 設計調査と方針確定
- 作業識別子：v2-on-device, issue-16, issue-23, issue-24, pr-25, ops
- 確認した統合先のコミット：`dcb1c62`（`main`、作業ブランチ `fix/issue-23-dim-and-pause-detail`、前コミット `f5b5a3e`）
- 前提・参照：[PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)、[user-20261226-d3m9kx](#user-20261226-d3m9kx)、[Issue #24](https://github.com/otaskannoy/line-chat-archiver/issues/24)
- 引継ぎ：PR #25 を push・本文更新し、`/gemini review` と `w6:p7` 再クロスレビューを実施する。`main` へのマージ・実機再導入はユーザー帰還後の承認待ち。Issue #24 は PR #25 の再レビュー修正後に別ブランチ（`feat/issue-24-session-delete`）で先行実装する。

### [CORRECTION]

- [user-20261226-d3m9kx](#user-20261226-d3m9kx) の「非全画面の `Toast` のみ除外する（採用）」は撤回する。AOSP 仕様上、標準 Toast は `TYPE_WINDOW_STATE_CHANGED` を送らずデッドコードだったため、2 回目の `app_switched` 停止原因は未特定とする。
- 同セッションの引継ぎ欄の原文「PR を作成して…」は、`f5b5a3e` 時点で既に PR #25 作成済みのため、以降は「PR #25 作成済み」を正とする。

### [FACT] レビュー結果（PR #25 `f5b5a3e`）

- **Gemini Code Assist 自動レビュー**：指摘なし。
- **独立クロスレビュー（`w6:p7` / Opus 5.6）**：条件付き可（Critical 0 / Major 1 / Medium 1 / Low 5）。
  - `M-1`（Major）：AOSP 仕様上、標準 Toast は `TYPE_NOTIFICATION_STATE_CHANGED` のみを発火し `TYPE_WINDOW_STATE_CHANGED` を送らないため、`isTransientToastEvent` は実質デッドコード。**標準 Toast は原因候補から除外し、2 回目の `app_switched` 停止原因は未特定**へ訂正すべき（Android 17 公開ソースとメーカー独自実装は未確認）。
  - `D-1`（Medium）：`fullScreen=false` だけではダイアログ・ポップアップ・オーバーレイを区別できない。
  - `L-1`〜`L-5`（Low）：`android/README.md` プライバシー説明同期、`appSwitched` 重複出力抑止、`MIN_BRIGHTNESS` の定数参照統一と他機種未確認の明記、テスト補強（`detail` 欠落・`resume` でのリセット・最終行不正型・`reason=null` 時の表示）、`handover.md` の時点/PR リンク/おやすみモード未確認の追記。

### [FACT] 修正内容と検証

- `w6:p4`（Sonnet 5.6）担当：
  - `CaptureAccessibilityService.kt`：`isTransientToastEvent` と呼び出しを削除。`classifyWindowKind`（`dialog` → `popup` → `activity` → `other`）と `isDefaultHomePackage`（ローカル比較のみ、パッケージ名非出力）を追加し、`if (!appSwitchedAway)` のときのみ診断ログを 1 行出力。
  - `AndroidManifest.xml`：ホーム解決のため `<queries>` に `ACTION_MAIN` + `android.intent.category.HOME` を追加（権限追加なし）。
  - `CaptureDiagnostics.kt`：`app_switched fullScreen=... kind=... home=... elapsedSec=... frames=...` 形式へ拡張。
  - `Phase0ProbeController.kt`：`MIN_BRIGHTNESS = OverlayController.DIM_BRIGHTNESS` に参照統一。
  - `android/README.md`：プライバシー注記を実装に同期。
  - `CaptureGuardTest.kt` / `CaptureDiagnosticsTest.kt`：Toast テスト削除、`windowKind` 2 件追加、`formatAppSwitched` 更新。
- `w6:p3`（Sonnet 5.6）担当：
  - `FramePersistenceTest.kt`：3 件追加（`detail` 欠落・`pause→resume` でのクリア・最終行数値 `detail` の切り詰め復旧）。
  - `SessionReasonFormatTest.kt`：`reason=null` かつ `detail` ありのアサーション追加。
  - `docs/architecture.md`：「他機種での `0.0001f` の挙動は未確認」を追記。
- 統括担当：
  - `AGENTS.md`・`docs/devlog/handover.md` に「ユーザーへの確認方法（自己完結・1 項目 1 推奨案）」ルールを追記。
  - ビルド・テスト：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 36s`、JUnit `tests=119, failures=0, errors=0, skipped=0`（115 → 119）。
  - 全変更ファイル CRLF 維持を確認。

### [FACT] Issue #24 事前設計調査と方針承認

- `w6:p3`（Sonnet 5.6）による設計調査で、`stitch_work` は `filesDir/stitch_work/` 単一領域であること、`File.deleteRecursively()` はシンボリックリンクを辿るため使えないこと、「PDF を開いた」記録は未実装であることを確認。
- ユーザー承認済みの 5 方針（実装は PR #25 の再レビュー修正後の別ブランチで行う）：
  1. Downloads の完成 PDF は削除対象外（残る旨をダイアログ表示）。
  2. 初版は新規記録を追加せず、現状で分かる事実（最後の PDF 一致・停止理由・枚数・容量）＋確認ダイアログ 1 回（3 段階警告は第 2 段階）。
  3. 条件未達のセッションもボタン無効化せず、警告を強めて削除許可。
  4. クラッシュ中断（`pause` 以外終了）のセッションも非稼働時は削除許可。
  5. 一覧に出ない壊れたフォルダ（`session.json` 欠損/不正）は Issue #24 の範囲外。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `isTransientToastEvent` を削除し、2 回目停止原因を「未特定」へ訂正 | 採用 | 標準 Toast は `TYPE_WINDOW_STATE_CHANGED` を出さずデッドコードであり、残すと切り分けを誤るため |
| `app_switched` に固定分類値（`kind` / `home` / `elapsedSec`）を追加し 1 行に制限 | 採用 | プライバシーを守りつつ次回の夜間再発時に原因を絞り込めるため |
| `<queries>` に `android.intent.category.HOME` を追加 | 採用 | `Intent.CATEGORY_HOME` の実値文字列。API 30+ のパッケージ可視性のもとで既定ホーム判定を行うため（権限増加なし） |
| `MIN_BRIGHTNESS` を `OverlayController.DIM_BRIGHTNESS` 参照に変更 | 採用 | 検証値と本番値のずれを防ぐため |
| ユーザー確認を「自己完結・1 項目 1 推奨案」とするルールを `AGENTS.md` へ追記 | 採用 | ユーザー指示。参照任せを避けて判断しやすくするため |

## user-20261226-n4v2kp

- 日時：2026-12-26 09:12 +09:00
- 担当：ユーザー（Qwen4 試験担当活用・コンテキスト圧縮注意の指示）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、再クロスレビュー：Claude Code / Claude Opus 5.6（`w6:p7`）、試験実行：OpenCode / Qwen4-35B-A3B（`w6:p8`）、自動レビュー：Gemini Code Assist
- テーマ：PR #25 再クロスレビュー指摘（`N-1`〜`N-6`）対応と Qwen4 試験実行担当の初運用
- 作業識別子：v2-on-device, issue-16, issue-23, pr-25, ops
- 確認した統合先のコミット：`dcb1c62`（`main`、作業ブランチ `fix/issue-23-dim-and-pause-detail`、前コミット `0500034`）
- 前提・参照：[PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)、[user-20261226-r7p4vn](#user-20261226-r7p4vn)
- 引継ぎ：PR #25 へ push し `/gemini review` を投稿・180 秒後確認する（`main` マージ・実機再導入はユーザー承認待ち）。続けて別ブランチ `feat/issue-24-session-delete` で Issue #24 を並列実装・検証・独立レビュー・ローカルコミットまで進める。

### [FACT] レビュー結果（PR #25 `0500034`）

- **Gemini Code Assist 再レビュー**：指摘なし。
- **Opus 5.6 再クロスレビュー（`w6:p7`）**：条件付き可（Critical 0 / Major 0 / Medium 2 [`N-1`, `N-2`] / Low 4 [`N-3`〜`N-6`]）。
  - `N-1`：診断処理が `appSwitchedAway = true` より前に走り、保存遮断にわずかな隙間が広がっていた。
  - `N-2`：既存セッションの引継ぎ欄を直接書き換えており、追記専用ルール（`docs/devlog/README.md`）に反していた。
  - `N-3`：`kind=popup` は標準ポップアップではほぼ出ない（汎用レイアウトクラス名で `other` になる）。
  - `N-4`：既定ホーム未設定時にシステムの選択画面 `android` が返り、`home=false` になり得る。
  - `N-5`：停止処理中の切替では `app_switched` 行と `pause` 行が食い違う場合がある。
  - `N-6`：Issue #24 の着手時期の記述揺れ、および誤字「離籍中」。

### [FACT] 修正と Qwen4 試験実行結果

- `CaptureAccessibilityService.kt`：`appSwitchedAway = true` と `requestPause` を診断ログ出力より先に移動（`N-1`）。`isDefaultHomePackage` で `android` を `null`（`unknown`）へ除外（`N-4`）。
- `docs/devlog/devlog-0001.md`：`user-20261226-d3m9kx` の引継ぎ欄を原文へ復元し、`user-20261226-r7p4vn` へ `### [CORRECTION]` を追記・誤字と着手時期を統一（`N-2`・`N-6`）。
- `docs/devlog/handover.md`：診断ログの読み方（`kind=other` の扱い、`pause` 行を正とすること）を追記（`N-3`・`N-5`）。
- **`w6:p8`（OpenCode / Qwen4-35B-A3B）試験実行**：`../llm-knowledge-base` の知見（1 依頼 1 試験・書き写し禁止・原本照合）に従い、ビルド・ユニットテスト実行を依頼し 5 分 8 秒で完了。統括側で原本（`.exit=0`、`BUILD SUCCESSFUL in 37s`、JUnit `tests=119, failures=0, errors=0, skipped=0`、`git status` 変更 3 ファイルのみ）を直接照合して確認済み。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `appSwitchedAway = true` と `requestPause` を診断ログ出力より先に行う | 採用 | 診断の同期問い合わせが画像保存の遮断を遅らせないようにするため |
| 既定ホーム解決結果が `android` のとき `null`（`unknown`）にする | 採用 | 既定ホーム未設定を `home=false` と誤認させないため |
| `kind=popup` のコードは維持し、`handover.md` に読み方を添える | 採用 | 判別限界を文書化しておけば足り、追加の複雑さを避けられるため |
| Qwen4（`w6:p8`）を試験実行・結果回収専用担当として採用 | 採用 | `../llm-knowledge-base` の知見どおり 1 依頼 1 試験・原本照合でコンテキスト圧縮と書き写し誤りを防げるため |

## user-20261226-i24impl

- 日時：2026-12-26 09:24 +09:00
- 担当：ユーザー（Issue #24 方針 5 点承認・自律進行指示）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、実装：Claude Code / Claude Sonnet 5.6（`w6:p3`・`w6:p4`）、試験実行：OpenCode / Qwen4-35B-A3B（`w6:p8`）、独立クロスレビュー：Claude Code / Claude Opus 5.6（`w6:p7`）、自動レビュー：Gemini Code Assist
- テーマ：PR #25（`2e80e4d`）の Gemini 再レビュー確定、および Issue #24（アプリ内セッション削除導線）の並列実装・検証・独立クロスレビュー完了
- 作業識別子：v2-on-device, issue-16, issue-23, issue-24, pr-25
- 確認した統合先のコミット：`2e80e4d`（PR #25 先頭。作業ブランチ `feat/issue-24-session-delete` をそこから分岐）
- 前提・参照：[PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)、[Issue #24](https://github.com/otaskannoy/line-chat-archiver/issues/24)、[user-20261226-n4v2kp](#user-20261226-n4v2kp)
- 引継ぎ：PR #25 はレビュー完了（マージ・実機再導入待ち）。Issue #24 は `feat/issue-24-session-delete` にローカルコミット済みで、push・PR 作成・GitHub Gemini review・実機確認・マージはユーザー承認待ち。

### [FACT] PR #25（`2e80e4d`）の最終状態

- `/gemini review` に対する Gemini Code Assist の再レビューは **指摘なし** で確定。Opus 5.6 再クロスレビュー指摘（`N-1`〜`N-6`）も解消済み。

### [FACT] Issue #24 実装内容

- 第 1 波（並列 2 ペイン）：
  - `w6:p3`（Sonnet 5.6）：`SessionDeleter.kt`（パス検証・`sessions_trash/` 移動後 `Files.walkFileTree` リンク非追従削除・`purgeTrash`・`cleanDirectoryContents`・整数演算 `formatBytes`）、`SessionDeleterTest.kt`、`FramePersistence.forgetSession()` とテスト。
  - `w6:p4`（Sonnet 5.6）：`SessionDeletePolicy.kt`（`canDelete`・`pdfInfoFor`）、`SessionDeletePolicyTest.kt`。
- 第 2 波（`w6:p3`）：`MainActivity.kt`・`strings.xml` に行ごとの「削除」ボタン、非同期容量計算、確認ダイアログ（セッション ID・作成日時・停止理由・枚数・容量・PDF 状況・復元不可＆Downloads PDF / ZIP 残存案内）、排他ガード（`deleting` / `deletePreparing` / PDF 作成開始直後 2 秒保護）、削除後の `stitch_work` 掃除と `purgeTrash` を実装。
- 仕様・説明追記：`android/README.md`・`docs/architecture.md` に削除仕様および Issue #16 からの段階移行方針を追記。

### [FACT] 検証・独立クロスレビュー

- **初回ビルド・テスト（`w6:p8` Qwen4 `/new` 後、1 分 28 秒）**：統括側で原本照合（`.exit=0`、`BUILD SUCCESSFUL in 41s`、JUnit `tests=150, failures=0, errors=0, skipped=0`）。
- **Opus 5.6 初回クロスレビュー（`w6:p7`）**：要修正（Critical 0 / Major 1 [`M-1`: PDF 作成後の追加撮影を警告なしで `Saved` と表示] / Medium 3 [`D-1`: PDF 実在未確認、`D-2`: クラッシュ中断時の停止理由誤表示、`D-3`: 削除開始直前の再確認漏れ] / Low 6 [`L-1`〜`L-6`]）。
- **指摘修正（`w6:p4`・`w6:p3` 並列）**：`SessionPdfInfo.Outdated`（`capture.jsonl` と `stitch_last_pdf.json` の更新時刻比較）、`openFileDescriptor` による PDF 実在確認、中断時の「⚠ 中断（停止の記録なし）」表示、`deleting = true` 直後の排他再確認、`deleting` 終了検知による一覧更新、`purgeTrash` の一覧表示後分離、「削除しています…」表示、進捗表示と排他猶予の分離、`StitchService.WORK_DIR_NAME` の `internal` 共有、`SessionDeleterTest` 補強（`1049/1050/1TB`・`delete_forgetsRecordedFrames`）。
- **最終ビルド・テスト（`w6:p8` Qwen4 `/new` 後、1 分 30 秒）**：統括側で原本照合（`.exit=0`、`BUILD SUCCESSFUL in 40s`、JUnit **`tests=155, failures=0, errors=0, skipped=0`**）。
- **Opus 5.6 再クロスレビュー（`w6:p7`）**：**マージ可**（Critical 0 / Major 0 / Medium 0 / Low 3 [`R-1`: 実 symlink/`PARTIAL`/移動失敗テスト未実施、`R-2`: `Outdated` に「必要なら先に ZIP 保存」文言なし、`R-3`: ファイルアプリでゴミ箱に入れた PDF が `openFileDescriptor` で開ける可能性]）。
- **未実施・未確認**：実機確認（消してよい合成/不要セッションでの削除、ゴミ箱内 PDF の判定、1 万枚規模の所要時間、通知からの別インスタンス起動）、実シンボリックリンクを含むツリーの非追従削除テスト、Issue #24 の push・PR 作成・GitHub Gemini review。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `sessions_trash/` へ移動後に `Files.walkFileTree`（非追従）で削除 | 採用 | 途中失敗でも欠けたセッションが一覧に残らず、シンボリックリンク追跡による誤削除を防げるため |
| `capture.jsonl` と `stitch_last_pdf.json` の更新時刻比較で `Outdated` 判定 | 採用 | 新規記録ファイルを追加せずに、PDF 作成後の追加撮影を見落とさず警告できるため |
| `openFileDescriptor` で PDF 実在確認 | 採用 | ダウンロードから手動削除済みの PDF を「保存済み」と誤案内しないため |
| クラッシュ中断セッションに「⚠ 中断（停止の記録なし）」と警告表示 | 採用 | `user_resume` 等を停止理由として誤表示せず、条件未達の警告を強めるため |
| `deleting = true` 直後に状態を再確認 | 採用 | 別画面インスタンスからの同時操作による使用中フォルダ削除を防ぐため |
| `Assume` による実シンボリックリンクのスキップテスト（`R-1`） | 不採用 | `AGENTS.md` の「テストをスキップしない」規約に反するため（未検証として開発ログに明記） |
| `R-2`（`Outdated` 文言追記）・`R-3`（`IS_TRASHED` 確認） | 先送り | `Outdated` には既に ⚠ 警告が出ており、ゴミ箱判定は実機挙動を確認してから要否を判断する |

## user-20261226-m26done

- 日時：2026-12-26 09:30 +09:00
- 担当：ユーザー（承認・Pixel 10 Pro 実機確認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、自動レビュー：Gemini Code Assist
- テーマ：PR #25・PR #26 の `main` マージ、Pixel 10 Pro 実機削除確認、Issue #24 クローズ
- 作業識別子：v2-on-device, issue-16, issue-23, issue-24, pr-25, pr-26
- 確認した統合先のコミット：`71221f6`（`main`、PR #26 マージ済み。作業ブランチ `docs/handover-20261226`）
- 前提・参照：[PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)、[PR #26](https://github.com/otaskannoy/line-chat-archiver/pull/26)、[Issue #24](https://github.com/otaskannoy/line-chat-archiver/issues/24)、[user-20261226-i24impl](#user-20261226-i24impl)
- 引継ぎ：この時点で未マージの PR はなし（本記録のブランチ `docs/handover-20261226` は未 push）。次は今夜以降の Pixel 10 Pro 一晩撮影再試行で `0.0001f` の暗さと `app_switched` 再発有無を確認し、問題なければ Issue #23 を閉じる（必要に応じ Pixel 7 での `0.0001f` 動作も確認）。

### [FACT] 完了内容

- **PR #25 マージ**：`e2c9d2c`（Issue #23 は夜間撮影の再試行確認後にクローズ予定）。
- **PR #26 作成・自動レビュー**：`a3cdc47` に対し Gemini Code Assist の自動レビューが medium 1 件（`executeDelete` の `deleting = true` をメインスレッド側へ移動し、完了時の重複 `refreshSessions()` を削除する提案）。
- **Pixel 10 Pro 実機確認**：最新 Debug APK を `adb.exe install -r` で上書き導入（`Success`）。不要セッションを削除して一覧から消えることを確認し、`adb` で端末内の削除完了と `sessions_trash/` 残骸なし（`sessions_count=1` / `trash_exists=no`）を確認。
- **PR #26 マージ・Issue #24 クローズ**：上記 Gemini 指摘へ理由を返信したうえで `main` へマージ（`71221f6`）し、Issue #24 をクローズした。

### [DECISION] 採否

| 指摘 | 判断 | 理由 |
| --- | --- | --- |
| `deleting = true` をメインスレッド側へ移し、完了時の重複 `refreshSessions()` を省く（PR #26 Gemini medium） | 不採用 | `MainActivity.onDestroy()` が `ioExecutor.shutdownNow()` で未実行タスクを破棄するため、メインスレッドで立てると画面回転時に `finally { deleting = false }` が呼ばれず永久ロックされる危険がある。既存の `exportWriting` と同じくタスク内セットを維持し、重複更新は `listGeneration` で無害化されている |

## user-20261226-p7dim

- 日時：2026-12-26 09:44 +09:00
- 担当：ユーザー（Pixel 7 実機操作）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：PR #27 マージと、Pixel 7 での `DIM_BRIGHTNESS = 0.0001f` 実機確認
- 作業識別子：v2-on-device, issue-16, issue-23, pr-27
- 確認した統合先のコミット：`e944380`（`main`、PR #27 マージ済み。作業ブランチ `docs/pixel7-dim-check`）
- 前提・参照：[PR #27](https://github.com/otaskannoy/line-chat-archiver/pull/27)、[user-20261226-m26done](#user-20261226-m26done)
- 引継ぎ：Pixel 10 Pro・Pixel 7 の両機種で `0.0001f` の最小輝度クランプ・完全消灯なし・RGB 変化ゼロ・自動輝度復帰を確認済み。次は今夜以降の Pixel 10 Pro 一晩撮影再試行で `0.0001f` の暗さと `app_switched` 再発有無を確認し、問題なければ Issue #23 を閉じる。

### [FACT] 状態と実測値（Pixel 7、数値・状態のみ）

- **PR #27 マージ**：Gemini Code Assist 自動レビュー指摘なしのため、`e944380` で `main` へマージ済み。
- **Pixel 7 APK 導入**：`adb.exe install -r` で上書き導入成功（`Success`）。
- **`P0-3`（`minBrightness=0.0001`・`259,200 px`）**：`controlMaxChannelDiff=0`、`dimMaxChannelDiff=0`（RGB 変化完全ゼロ）。
- **`dumpsys display` の `BrightnessEvent`**：`brt=1.0E-4(2.4%), nits=2.0996, reason=override(...)`（終了後は自動輝度へ正常復帰）。完全消灯しないことを確認。

## user-20261226-uiread

- 日時：2026-12-26 10:04 +09:00
- 担当：ユーザー（視認性改善の要望・方針承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、実装：Claude Code / Claude Sonnet 5.6（`w6:p3`・`w6:p4`）、試験実行：OpenCode / Qwen4-35B-A3B（`w6:p8`）、独立クロスレビュー：Claude Code / Claude Opus 5.6（`w6:p7`）
- テーマ：老眼でも見やすい UI 視認性改善（文字サイズ・濃さ・行間・押しやすさ・カード枠・折りたたみ整理）
- 作業識別子：v2-on-device, ui-readability
- 確認した統合先のコミット：`531615e`（`main`、PR #28 マージ済み。作業ブランチ `feat/ui-readability`）
- 前提・参照：[引継ぎサマリ](handover.md)
- 引継ぎ：`feat/ui-readability` にローカルコミット済み。次はユーザーの承認を得て、実機への上書き導入（標準および「大」以上の文字サイズでの目視確認）と push・PR 作成へ進む。

### [FACT] 変更内容

- `w6:p3`（Sonnet 5.6）：`MainActivity.kt`・`strings.xml`
  - 見出し `22sp`、本文・ボタン・入力欄・チェックボックス・ダイアログ本文 `17sp`、ログ `14sp`、文字色 `#111111`、行間 `1.3`（カード `1.35`・ログ `1.25`）、ボタン・入力欄の最小高さ `52dp`（すべて `sp` 単位で端末の文字サイズ設定に追従）。
  - 保存済みセッションを 1 件ごとにカード（背景・枠・角丸）で区切り、4 ボタンを配置。
  - 並び順を「未接続警告カード（未接続時のみ表示）→ 撮影 → 保存済みセッション → 撮影設定 → 初期設定・案内（折りたたみ・初期閉じ）→ 開発・診断用（折りたたみ・初期閉じ）」へ整理。開閉状態は `onSaveInstanceState` / `onCreate` で保持・復元。
- `w6:p4`（Sonnet 5.6）：`OverlayController.kt`・`probe/Phase0ProbeController.kt`
  - 開始/再開パネル `17sp`・枠線角丸背景・余白 `12dp`・ボタン最小高さ `52dp`、ROI 調整情報 `16sp`、停止ボタン `16sp`（高さ `44dp` / 最小 `32dp`）。
  - Phase 0 計測パネル幅 `280dp`、文字サイズ `14sp`。
  - `DIM_BRIGHTNESS`（`0.0001f`）・`showKeepScreenOn`・`computeStopButtonBand`・計測ロジックは不変。

### [FACT] 検証・独立クロスレビュー

- **初回ビルド・テスト（`w6:p8` Qwen4 `/new` 後、5 分 3 秒）**：統括側で原本照合（`.exit=0`、`BUILD SUCCESSFUL in 46s`、JUnit `tests=155, failures=0, errors=0, skipped=0`）。
- **Opus 5.6 独立クロスレビュー（`w6:p7`）**：条件付き可（Critical 0 / Major 0 / Medium 1 [`U-1`] / Low 6 [`U-2`〜`U-7`]）。
  - `U-1`（Medium）：未接続警告カードに制限付き設定解除への案内を追加 → **採用・修正**（1 文追加）。
  - `U-2`（Low）：「撮影」見出し下にサイレントモードの 1 行案内を追加 → **採用・修正**。
  - `U-3`〜`U-7`（Low：狭い範囲での ROI パネル重なり、停止ボタン最小高さ `32dp` 時の文字欠け可能性、接続待ち時の一瞬のカード移動、セッション多数時の設定距離、記号の読み上げ）：実機確認後に要否判断（先送り）。
- **`U-1`・`U-2` 反映後の再ビルド・テスト（統括実行）**：`gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → `BUILD SUCCESSFUL in 35s`、JUnit **`tests=155, failures=0, errors=0, skipped=0`**（実機での見た目・文字サイズ「大」以上の確認は未実施）。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| 文字サイズを `sp` 単位で引き上げ（見出し `22` / 本文 `17` / ログ `14`）、濃色 `#111111`・行間 `1.3` に統一 | 採用 | 老眼での見づらさ改善と、端末の文字サイズ設定への追従を両立するため |
| 未接続警告カードに制限付き設定解除の導線文を追加（`U-1`） | 採用 | APK 導入直後にオンにできず迷うのを防ぐため |
| 「撮影」見出し下にサイレントモード 1 行案内を追加（`U-2`） | 採用 | `docs/architecture.md` の「開始時にサイレントモード推奨を案内」と整合させるため |
| `U-3`〜`U-7` の調整 | 先送り | 機能影響や操作不能はなく、実機の文字サイズ標準・「大」・最大での表示を見て判断する |

## user-20261226-pr29done

- 日時：2026-12-26 13:28 +09:00
- 担当：ユーザー（Pixel 7 実機目視確認・マージ承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：PR #29（UI 視認性改善）の Pixel 7 目視確認と `main` マージ
- 作業識別子：v2-on-device, ui-readability, pr-29
- 確認した統合先のコミット：`de81767`（`main`、PR #29 マージ済み。作業ブランチ `docs/pr29-ui-verified`）
- 前提・参照：[PR #29](https://github.com/otaskannoy/line-chat-archiver/pull/29)、[user-20261226-uiread](#user-20261226-uiread)
- 引継ぎ：PR #29 を `main` へマージ済み。次は今夜以降の Pixel 10 Pro 一晩撮影再試行（必要なら PR #29 反映 APK の上書き導入後）と Issue #23 クローズ判定へ進む。

### [FACT] 状態と確認結果

- **Pixel 7 導入・目視確認**：`feat/ui-readability`（`546304e`）の Debug APK を `adb.exe install -r` で上書き導入成功（`Success`）。ユーザーによる目視確認で「問題なし」。
- **PR #29 自動レビュー**：Gemini Code Assist（`546304e`、レビュー ID `6512320613`）は指摘なし（インライン・一般コメントなし）。
- **`main` マージとブランチ整理**：PR #29 を `main`（`de81767`）へマージし、リモート・ローカルの `feat/ui-readability` ブランチを削除済み。
- **残課題の追跡**：先送り項目 `U-3`〜`U-7` および文字サイズ「大」・最大／画面回転時の確認は引き続き `handover.md` の未確認欄で追跡。

## user-20261226-p10ui

- 日時：2026-12-26 13:30 +09:00
- 担当：ユーザー（Pixel 10 Pro 接続・導入承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：Pixel 10 Pro への PR #29（UI 視認性改善）反映済み APK 上書き導入
- 作業識別子：v2-on-device, ui-readability, issue-23
- 確認した統合先のコミット：`de81767`（`main`、PR #29 マージ済み。作業ブランチ `docs/pr29-ui-verified`）
- 前提・参照：[PR #29](https://github.com/otaskannoy/line-chat-archiver/pull/29)、[user-20261226-pr29done](#user-20261226-pr29done)
- 引継ぎ：Pixel 10 Pro にも PR #25・#26・#29 反映済みの最新 APK を導入済み。次は今夜以降の Pixel 10 Pro 一晩撮影再試行と Issue #23 クローズ判定へ進む。

### [FACT] 導入結果

- `Pixel 10 Pro` へ `app-debug.apk`（`de81767` / `546304e` と同一コード）を `adb.exe install -r` で上書き導入成功（`Success`）。

## user-20261226-i23cause

- 日時：2026-12-26 14:16 +09:00
- 担当：ユーザー（Pixel 10 Pro 実機検証・A/B 切り分け・PDF 作成確認・方針承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：Issue #23 の `app_switched` 原因特定（Pixel 10 Pro 実機切り分け）・246 枚撮影＆PDF 作成成功・撮影前案内の改善
- 作業識別子：v2-on-device, issue-16, issue-23
- 確認した統合先のコミット：`71aa228`（`main`、PR #30 マージ済み。作業ブランチ `feat/pre-capture-guide`）
- 前提・参照：[PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)、[user-20261226-p10ui](#user-20261226-p10ui)
- 引継ぎ：`feat/pre-capture-guide` にローカルコミット済み。次はユーザー承認を得て push・PR 作成（必要なら Pixel 10 Pro への上書き導入）を行い、今夜以降の一晩長時間撮影（マジックサジェスト OFF 状態）で完走と `0.0001f` 暗さを確認して Issue #23 クローズを判断する。

### [FACT] Pixel 10 Pro 実機切り分け結果（数値・状態のみ）

- 1 回目：`0.0001f` 暗転確認（`brt=4.4858523E-4 (0.0%), nits=2.00`）。115 秒・53 枚で `pause / other / app_switched`（`fullScreen=false kind=other home=false`）。OS ログ上で Android System Intelligence によるライブ翻訳案内ウィンドウの出現を確認。
- 2 回目（ライブ翻訳 OFF）：同じく 115 秒・53 枚で `pause / other / app_switched`（`fullScreen=false kind=other home=false`）。OS ログ上で Pixel ランチャー側の `Taskbar Overlay`（マジックサジェスト / Ambient Cue）出現を確認。
- 3 回目（ライブ翻訳 OFF ＋ マジックサジェスト OFF）：53 枚付近を通過し 87 枚超まで `retry=0` で継続。
- 4 回目（ライブ翻訳 ON ＋ マジックサジェスト OFF）：53 枚付近を通過し **246 枚まで異常停止なし**・`manual_stop` で一時停止、そのまま端末内 PDF 作成に成功。ライブ翻訳は 1 回目に OS ログ上で停止要因となった事実がある一方、4 回目の ON 状態では出現せず条件依存と確認。
- 自動判定の可否確認：公開 API にはマジックサジェスト／ライブ翻訳の ON/OFF 取得手段なし（`Settings.Secure` 上に非公開キーは見られるが、一般アプリからの読取保証・OS 更新互換性がなく「非公開 API 不使用」方針に反する）。

### [FACT] 変更と検証

- 変更：`strings.xml`（撮影前設定見出し・短縮/詳細案内・開始/再開オーバーレイ文言の更新、`session_app_switched_hint` 追加）、`MainActivity.kt`（`shouldShowAppSwitchedHint` 追加・カード補足表示）、`SessionReasonFormatTest.kt`（単体テスト 1 件追加）、`android/README.md`、`docs/architecture.md`。
- ビルド・単体テスト（Windows 側 `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`）：`BUILD SUCCESSFUL in 30s`、JUnit `files=14 tests=156 failures=0 errors=0 skipped=0`。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| 非公開キーによるマジックサジェスト自動判定 | 不採用 | 非公開 API 不使用方針および OS 更新耐性のため |
| 標準運用を「サイレントモード（通信 ON）＋マジックサジェスト OFF（必要に応じライブ翻訳も OFF）」とし、機内モードは標準推奨にしない | 採用 | 過去写真・スタンプの読み込み抜け防止と着信例外の両立のため |
| 撮影前案内・開始/再開オーバーレイ・`app_switched` 停止カードへチェック文言を追記 | 採用 | 公開 API のみでオフ忘れと停止原因の気付きを支援するため |

## user-20261226-i32icon

- 日時：2026-12-26 14:50 +09:00
- 担当：ユーザー（Issue #32 確認・組み込み承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：Issue #32 アプリアイコン組み込み（`AndroidManifest.xml` 設定・ビルド＆テスト）
- 作業識別子：v2-on-device, issue-32
- 確認した統合先のコミット：`92ebaf1`（`main`、アプリアイコン素材コミット済み。作業ブランチ `feat/issue-32-app-icon`）
- 前提・参照：[Issue #32](https://github.com/otaskannoy/line-chat-archiver/issues/32)、[user-20261226-i23cause](#user-20261226-i23cause)
- 引継ぎ：`feat/issue-32-app-icon` にローカルコミット済み。次はユーザー承認を得て実機への上書き導入（ホーム画面・ランチャーでの円／角丸マスク表示確認）と push・PR 作成へ進む。

### [FACT] 変更と検証

- `AndroidManifest.xml` の `<application>` 要素へ `android:icon="@mipmap/ic_launcher"` と `android:roundIcon="@mipmap/ic_launcher_round"` を追加。
- 素材検証：`ic_launcher_foreground.png`・`ic_launcher_background.png` ともに有効な PNG（`432x432`、8-bit RGBA）。`mipmap-anydpi-v26/ic_launcher.xml`・`ic_launcher_round.xml`・`AndroidManifest.xml` はいずれも完全 CRLF（変換不要）。
- ビルド・単体テスト（Windows 側 `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`）：`BUILD SUCCESSFUL in 32s`、JUnit `files=14 tests=156 failures=0 errors=0 skipped=0`。
- APK 梱包確認：`app-debug.apk` 内に `ic_launcher` 系リソース 14 件が梱包済み。
- 実機でのホーム画面・ランチャー表示確認（円／角丸マスク）は未実施。

## user-20261226-readmev2

- 日時：2026-12-26 15:02 +09:00
- 担当：ユーザー（Pixel 10 Pro アイコン目視確認 OK・PR #33 マージ承認・README/概要図更新および APK 方針承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、図解生成：image-generator（Nano Banana）
- テーマ：PR #33 マージ・Issue #32 クローズ、および README・概要図（`docs/images/overview.png`）の v2 最新化
- 作業識別子：v2-on-device, issue-16, issue-32, pr-33
- 確認した統合先のコミット：`8fba1ee`（`main`、PR #33 マージ済み。作業ブランチ `docs/readme-v2-overview`）
- 前提・参照：[PR #33](https://github.com/otaskannoy/line-chat-archiver/pull/33)、[Issue #32](https://github.com/otaskannoy/line-chat-archiver/issues/32)、[user-20261226-i32icon](#user-20261226-i32icon)
- 引継ぎ：`docs/readme-v2-overview` にローカルコミット済み。ユーザーに新しい概要図・README の仕上がり確認を依頼し、OK なら push・PR 作成へ進む。

### [FACT] 状態と変更内容

- **PR #33・Issue #32 完了**：Gemini Code Assist レビューコメント（`5059091070`）へマージ後コミットで反映する旨を返信したうえで PR #33 を `main`（`8fba1ee`）へマージし、リモート・ローカルの `feat/issue-32-app-icon` ブランチを削除。Pixel 10 Pro のホーム画面・ランチャーで新アイコン表示 OK を確認したため Issue #32 をクローズ済み。
- **`docs/images/overview.png` 再生成**：`image-generator` で「スマホ 1 台で完結（① 自動撮影 → ② 端末内で結合＆PDF 作成）」を主軸・PC 側 `stitcher/` を任意オプションとした 16:9 図解を再生成し、`read_file` で全文字・レイアウト検品の上で差し替え。
- **`README.md` 更新**：v2 の Android 1 本完結フロー、撮影前推奨設定（サイレントモード ON［通信 ON］・Pixel マジックサジェスト OFF）、対応環境（撮影 Android 11+、端末内 PDF 作成 Android 15+ / `arm64-v8a`、PC 結合 Python 3.11+）、APK は Git 管理外とする方針、最新テスト件数（`android/` `156 passed`、`stitcher/` `568 passed`）へ更新。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| ビルド済み APK を Git のソースツリーに置かず、配布したい節目に GitHub Releases へ添付する | 採用 | Chaquopy 同梱で約 37 MB あるため、Git 管理にすると履歴が肥大化して clone / pull が重くなる。現在はデバッグ署名・`0.1.0-probe` のため、リリース署名整備後に Releases を利用する |

## user-20261226-m5k2sf

- 日時：2026-12-26 22:35 +09:00
- 担当：ユーザー（撮影・補正の依頼）、調査・実行・記録：Claude Code / Claude Opus 5.6
- テーマ：Pixel 10 Pro で撮影した 5,131 枚セッションの未結合 1 か所を PC 側で補正し、最終 PDF を作成
- 作業識別子：v2-on-device, issue-16
- 確認した統合先のコミット：`cdc48a8`（`main`）
- 前提・参照：[session-format.md の adjustments.json](../session-format.md)、[user-20261226-readmev2](#user-20261226-readmev2)
- 引継ぎ：最終 PDF は作成済み。継ぎ目 `4502→4503`（手動指定 `dy=633`）はユーザーが確認用画像を目視し「成功」と回答。`2285→2286`（`LOW`、`dy=644`）の目視は未実施（`out\seams\seam_02285_02286.png`）。

### [FACT] 対象と結果

- セッション `20261226-164232-0d86cb`：5,131 枚・約 1.7GB・`baseRoi` `1080×1755`・`plannedDy` 666。欠損・CRC 不一致は 0 件。
- 撮影イベント：16:42 開始、1,659 枚目の後に `crash_recovery` で再開、4,322 枚目の後に `app_switched` で停止し 21 秒後に再開、20:00 に `manual_stop`。`crash_recovery` の原因は未調査。
- 未結合は `4502→4503` の 1 か所。候補 `dy=633`（スコア 0.257）と `dy=267`（0.376）が近く、`no_match`・`low_margin` で `FAILED`。撮影再開の境界ではない。
- `633` と判定した根拠：フレーム群の中央値で固定の壁紙を推定して除き、前景だけを比較した。`267` では重なりの先頭 221 行が連続して不一致。`633` で残る不一致は、正常な継ぎ目にも出る下端約 119 行と細い帯だけ。1 枚飛ばしの比較（`4501→4503`、`4502→4504`）も `633` を前提とした位置のほうが余分な不一致がない。
- 注意：自動照合の `4502→4504` は `907`（`267` 側）を `LOW` で返した。前後フレームの自動推定値だけで判断すると誤る例。
- 結果：終了コード `0`、`failedCount` 0、`lowConfidenceCount` 1（`2285→2286`、`dy=644`）、`manualOverrides` 1、使用 5,128 枚、重複 2 枚、自動復旧で飛ばした 1 枚（285）、1,103 ページ、559,682,768 バイト。余白が見つからない位置での強制分割の警告が複数ある。
- 実画像・継ぎ目画像は AI では開いていない（数値比較のみ）。PDF を PC・スマホのビューアで開く確認は未実施。
- 保存先（Git 対象外）：`C:\Users\plk\lca-work\`（元データのコピーと `out\talk.pdf`・`adjustments.json`・`talk.report.json`・`seams\`）、WSL の `/home/plk/lca-work/`（作業用コピー）。スマホ側は変更していない。

### [FACT] 所要時間

- `adb pull` は 102 秒（16.7 MB/秒）。
- `/mnt/c` 上の画像の順次読込は約 1.2 MB/秒と遅かった（別の結合処理と同時に測定）。WSL 側ディスクへは 16 並列コピーで約 8 秒。大きなセッションは WSL 側ディスクに置いて処理する。
- 照合は単独で約 0.8 秒/組。18 並列で全 5,130 組が 880 秒。並列時は 1 組あたりが大きく遅くなった。
- 照合結果を再利用した最終 PDF 作成は 12 分 45 秒（画像の読込・特徴量抽出は再実行）。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `adjustments.json` をセッションフォルダに入れず、出力フォルダに置いて `--adjustments` で渡す | 採用 | 元データのコピーに手を加えないため |
| `dy=267` で補正する | 不採用 | 前景の比較で重なりの先頭が食い違うため |
| `2285→2286`（`LOW`）も手動指定する | 不採用 | 推定値 644 は前後と同程度で、食い違いを示す根拠がないため |
| 照合の並列化・結果の再利用は一時スクリプトで行い、`stitcher/` は変更しない | 採用 | 今回の依頼は補正であり、機能追加は依頼範囲外のため |

### [PROPOSAL] 今後の改善案（未承認）

- 固定の壁紙を除いて照合すると、似た内容が繰り返す場所の `FAILED` を減らせる可能性がある。
- 照合の並列化、または照合結果の保存・再利用を CLI に加えると、補正後の再実行が速くなる。

## user-20261226-q8c4hv

- 日時：2026-12-26 22:48 +09:00
- 担当：ユーザー（提案・Issue 化の承認）、調査・起票・記録：Claude Code / Claude Opus 5.6
- テーマ：PDF 作成前に継ぎ目をチェック・調整する機能の計画を Issue 化
- 作業識別子：v2-on-device, issue-35
- 確認した統合先のコミット：`b2354f4`（`main`）
- 前提・参照：[Issue #35](https://github.com/otaskannoy/line-chat-archiver/issues/35)、[user-20261226-m5k2sf](#user-20261226-m5k2sf)
- 引継ぎ：起票のみ。コードは未変更で、実装の着手は未承認。`user-20261226-m5k2sf` の継ぎ目 `4502→4503` の補正はユーザーの目視で成功を確認済み。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| PC ツールに「チェックだけ実行」と「照合結果の再利用」を先に加え、使い勝手を確かめてからスマホアプリに選択画面を付ける順番で計画する | 採用（計画のみ） | 作業量が少なく、照合処理は共通なのでスマホ版の土台になるため |
| スマホアプリの選択画面から先に作る | 先送り | 選択画面と照合結果の保存・再開が必要で作業量が多いため。第 1 段階の結果で判断する |
| 固定の壁紙を除く照合 | 先送り（別に検証） | 有効と確認できたのは 1 か所だけで、ほかの継ぎ目への影響が不明なため |

## user-20261226-i35impl

- 日時：2026-12-26 23:25 +09:00
- 担当：ユーザー（Issue #23 クローズ承認・Issue #35 第 1/2 段階自律実装指示）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、並列実装：Claude Code / Claude Sonnet 5.6（`w6:p3`・`w6:p4`）、独立クロスレビュー：Claude Code / Claude Opus 5.6（`w6:p7`）
- テーマ：Issue #23 クローズおよび Issue #35 第 1 段階（`stitcher/`）・第 2 段階（`android/`）の実装・テスト・独立クロスレビュー
- 作業識別子：v2-on-device, issue-16, issue-23, issue-35
- 確認した統合先のコミット：`84bc930`（`main`。作業ブランチ `feat/issue-35-precheck-cache`）
- 前提・参照：[Issue #35](https://github.com/otaskannoy/line-chat-archiver/issues/35)、[Issue #23](https://github.com/otaskannoy/line-chat-archiver/issues/23)、[user-20261226-q8c4hv](#user-20261226-q8c4hv)
- 引継ぎ：`feat/issue-35-precheck-cache` に第 1 段階（`1ebabd1`）と第 2 段階（本セッション）をローカルコミット済み。次はユーザー承認を得て push・PR 作成（自動レビュー確認）と実機への APK 上書き導入・調整画面の目視確認へ進む。

### [FACT] Issue #23 クローズ

- ユーザーより「画面が明るい件は解決」との報告およびクローズ承認を受領。PR #25（`DIM_BRIGHTNESS=0.0001f`・診断ログ）、PR #31（撮影前案内）、5,131 枚撮影完走をもって完了コメント投稿のうえ Issue #23 をクローズ済み（`state: closed` / `completed`）。1,659 枚目後の `crash_recovery` は別現象として未調査のまま追跡。

### [FACT] Issue #35 第 1 段階（`stitcher/`、コミット `1ebabd1`）

- 実装：`match_cache.py`（SHA-256 `fingerprint`・`entriesSha256`・原子的保存）、`assembler.py`（`match_cache` 引数・`candidate_preview_filename`・`expected_preview_filenames`・`include_candidate_stitched`）、`cli.py`（`--check-only`・`--match-cache`・条件付き `-o`）。
- Opus 5.6 クロスレビュー（`w6:p7`）：条件付き可（Critical 0 / Major 0 / Medium 4 [`M-1`〜`M-4`] / Low 6 [`L-1`〜`L-6`]）。`M-1`〜`M-4`・`L-1`〜`L-4`・`L-6` を反映。
- 修正時の発見：`overlap.py` の `step` モードでは最下部付近の探索で負の `candidates.dy` が正当に入るため、`candidates.dy` の検証は `abs(dy) < roi_height` とし、確定 `result.dy` のみ `step` で `>= 0` とした。
- 検証（WSL2 `.venv`）：修正後 4 ファイル `241 passed in 27.10s`、`test_regression.py` `29 passed`、他 8 ファイル `410 passed`（計 `680 passed, 0 failed, 0 skipped`）。

### [FACT] Issue #35 第 2 段階（`android/`）

- 実装：`stitch_job.py`（`run_with_mode`、`check_then_pdf` / `pdf_allow_unjoined`）、`SeamAdjustmentStore.kt`（v0.2 形式 `adjustments.json` 原子的保存・`fd.sync()`・パス検証・`rank` 計算）、`StitchStatus.kt`（`NEEDS_ADJUSTMENT`、`sessionId`/`sessionDir`）、`StitchService.kt`（2 段階実行・`DONE` かつ未結合 0 件時の `seams/` 掃除）、`SeamPreviewRenderer.kt`（手動 `dy` プレビュー描画・非追従検証・`recycle()`）、`SeamAdjustActivity.kt`（候補画像選択・手動 `dy` 調整・回転復元・部分保存）、`MainActivity.kt`（調整起動・`adjustments.json` リセットボタン・削除時 `PARTIAL` 含む掃除）、`strings.xml`、`AndroidManifest.xml`。
- Opus 5.6 クロスレビュー（`w6:p7`）：条件付き可（Critical 0 / Major 1 [`J-1`] / Medium 3 [`M-1`〜`M-3`] / Low 8 [`L-1`〜`L-8`]、第 1 段階修正分 8 件はすべて「対応済み」確認）。
  - 対応済み：`J-1`（調整リセットボタン＋確認ダイアログ、破損時復旧兼用）、`M-1`（`FileOutputStream` + `fd.sync()`）、`M-2`（一部選択時の保存確認＋反映）、`M-3`（`dy=0` 警告＋上下比較画像表示＋手動初期値 `dy>0` 優先）、`L-1`（2 回目 `match` 進捗を 80% 維持）、`L-2`（`sessionDir.isDirectory`・`StitchStartGrace.isStarting` 検査）、`L-3`（`PARTIAL` 時も `removeSeamData()`）、`L-5`（`capture.jsonl` 早期終了）、`L-7`（未使用 `run()` 削除）、`L-8`（`stitcher/tests/test_stitch_job.py` 追加）。
- 検証：
  - Python（WSL2 `.venv`）：`test_stitch_job.py`・`test_match_cache.py`・`test_check_only_and_cache.py` → **`116 passed in 9.22s`**（第 1・第 2 段階テスト合計 `684 passed, 0 failed, 0 skipped`）。
  - Android（Windows 側 `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`）：**`BUILD SUCCESSFUL in 30s`**、JUnit **`files=16 tests=170 failures=0 errors=0 skipped=1`**（`skipped=1` は Windows 環境の symlink 作成権限不足による `writeAdjustmentsRejectsSymbolicLink`）。
  - 実機での調整画面・通知・2 段階実行の目視確認は未実施。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| 照合キャッシュを元セッション外の出力フォルダ（Android は `filesDir/stitch_sessions/<sessionId>/`）へ保存し、`fingerprint`＋`entriesSha256` で検証 | 採用 | 元データ不変の原則を守りつつ、入力・設定・環境変更や破損による誤再利用を確実に防ぐため |
| スマホ側の `adjustments.json` を `filesDir/stitch_sessions/<sessionId>/` に置き、`ZipExporter` には含めない | 採用 | 元セッションを完全に読み取り専用に保つため（必要になれば別途エクスポート対応を検討） |
| 第 1 段階での照合並列化 | 先送り | 18 並列時に 1 組あたりが大きく遅くなった記録があるため。まずキャッシュ再利用で補正後の再照合をなくす |
| 照合途中の定期キャッシュ保存（第 2 段階レビュー `L-4`） | 先送り | 強制終了対策は `G5`（途中からの再開）とあわせて設計する |
| 画面回転時の未採用 `EditText` 入力値復元（`L-6`） | 先送り | 採用済み選択・表示位置は復元済み。実機操作で不便があれば対応する |

## user-20261226-pr36fix

- 日時：2026-12-26 23:45 +09:00
- 担当：統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：PR #36 の Gemini Code Assist レビュー指摘 6 件への対応
- 作業識別子：v2-on-device, issue-35, pr-36
- 確認した統合先のコミット：`84bc930`（`main`。作業ブランチ `feat/issue-35-precheck-cache`）
- 前提・参照：[PR #36](https://github.com/otaskannoy/line-chat-archiver/pull/36)、[user-20261226-i35impl](#user-20261226-i35impl)
- 引継ぎ：push 後に単独行 `/gemini review` を投稿し、180 秒後に再レビューを確認する。

### [FACT] 対応内容と検証

- `SeamAdjustActivity.kt`：`addPreviewFile()` / `renderPreview()` の世代不一致時、`runInBackground()` の破棄後、`showSeam()` の `removeAllViews()` 前、`onDestroy()` で `setImageDrawable(null)` → `!isRecycled` 確認後に `recycle()`（`5061079294`, `5061079304`, `5061079307`）。
- `SeamPreviewRenderer.kt`：デコード・出力 `Bitmap` を `RGB_565` 化しメモリ使用量を半減（`5061079311`, `5061079314`）。
- `stitch_job.py` / `test_stitch_job.py`：`check_report.json`（`5061079317`）および `pdf_report.json` の読込・パースを `try/except (OSError, ValueError, KeyError, TypeError)` で保護（パス漏えい防止のため例外種別のみ返却）し、破損レポートのテスト 1 件を追加。
- 検証：Python `test_stitch_job.py` → **`5 passed in 1.70s`**。Android `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 26s`**、JUnit **`files=16 tests=170 failures=0 errors=0 skipped=1`**（`skipped=1` は Windows の symlink 権限不足）。

## user-20261227-pr36fix2

- 日時：2026-12-27 00:20 +09:00
- 担当：統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：PR #36 の Gemini Code Assist 再レビュー指摘 1 件（`5061101331`）への対応
- 作業識別子：v2-on-device, issue-35, pr-36
- 確認した統合先のコミット：`84bc930`（`main`。作業ブランチ `feat/issue-35-precheck-cache`）
- 前提・参照：[PR #36](https://github.com/otaskannoy/line-chat-archiver/pull/36)、[user-20261226-pr36fix](#user-20261226-pr36fix)
- 引継ぎ：push 後に単独行 `/gemini review` を投稿し、180 秒後に再レビューを確認する。マージは再レビュー確認とユーザー承認後に行う。

### [FACT] 対応内容と検証

- `SeamAdjustActivity.kt`：`load(sessionId)` 内で `workDir` をバックグラウンドスレッドではなくメインスレッドで初期化し、`IllegalArgumentException` は `finishWithMessage(R.string.seam_session_missing)` で終了するよう修正（`5061101331`）。バックグラウンド処理にはローカル変数 `targetWorkDir`・`targetSessionDir` をキャプチャして渡す。
- 検証：Android `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 25s`**、JUnit **`files=16 tests=170 failures=0 errors=0 skipped=1`**（`skipped=1` は Windows の symlink 権限不足による `writeAdjustmentsRejectsSymbolicLink`）。

## user-20261227-pr36fix3

- 日時：2026-12-27 00:26 +09:00
- 担当：ユーザー（対応方針承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：PR #36 の Gemini Code Assist 第 3 回レビュー指摘 3 件への対応（1 件修正・2 件見送り）
- 作業識別子：v2-on-device, issue-35, pr-36
- 確認した統合先のコミット：`84bc930`（`main`。作業ブランチ `feat/issue-35-precheck-cache`）
- 前提・参照：[PR #36](https://github.com/otaskannoy/line-chat-archiver/pull/36)、[review 6515394342](https://github.com/otaskannoy/line-chat-archiver/pull/36#pullrequestreview-6515394342)、[user-20261227-pr36fix2](#user-20261227-pr36fix2)
- 引継ぎ：push 後に単独行 `/gemini review` を投稿し、180 秒後に再レビューを確認する。レビューコメントへの返信はマージ承認時に確認する。

### [FACT] 対応内容と検証

- `SeamAdjustmentStore.kt`：`writeTextAtomically` にて `Files.move(..., ATOMIC_MOVE, REPLACE_EXISTING)` が `UnsupportedOperationException` を投げた場合も `IOException` と同様に `Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING)` へフォールバックするよう修正（`5061318967`）。
- `MainActivity.kt`（`5061318964`）・`StitchService.kt`（`5061318980`）は変更なし。
- 検証：Android `gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon` → **`BUILD SUCCESSFUL in 22s`**、JUnit **`files=16 tests=170 failures=0 errors=0 skipped=1`**（`skipped=1` は Windows の symlink 権限不足による `writeAdjustmentsRejectsSymbolicLink`）。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `MainActivity.kt`（`5061318964`）・`StitchService.kt`（`5061318980`）で `cleanDirectoryContents` の手前に `File.exists()` を追加する | 不採用（見送り） | `SessionDeleter.cleanDirectoryContents` が既に `!Files.exists(dir.toPath(), LinkOption.NOFOLLOW_LINKS) -> true` で不存在時に即 `true` を返しており、手前に `File.exists()` を置くと壊れたシンボリックリンクを見逃すため |
| `SeamAdjustmentStore.kt`（`5061318967`）で `catch (_: Exception)` として非アトミック移動へフォールバックする | 一部採用（限定） | `SecurityException` 等の意図しない例外を握りつぶさないため、`Exception` 全体ではなく `IOException` と `UnsupportedOperationException` のみを捕捉してフォールバックする |

## user-20261227-pr36verify

- 日時：2026-12-27 10:10 +09:00
- 担当：ユーザー（実機確認・レビュー返信/マージ/クローズ承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）、外部レビュー：Muse（PR #36 コメント `8107040019`）
- テーマ：Issue #35 実機確認（Pixel 7・Pixel 10 Pro 導入）、Gemini 第 4 回・Muse レビュー対応、PR #36 マージ準備
- 作業識別子：v2-on-device, issue-35, pr-36
- 確認した統合先のコミット：`84bc930`（`main`。作業ブランチ `feat/issue-35-precheck-cache`）
- 前提・参照：[PR #36](https://github.com/otaskannoy/line-chat-archiver/pull/36)、[Gemini review 6515428964](https://github.com/otaskannoy/line-chat-archiver/pull/36#pullrequestreview-6515428964)、[Muse コメント 8107040019](https://github.com/otaskannoy/line-chat-archiver/pull/36#issuecomment-8107040019)、[user-20261227-pr36fix3](#user-20261227-pr36fix3)
- 引継ぎ：push・レビュー返信・`/gemini review`（180 秒後確認）で問題がなければ PR #36 を `main` へマージし、Issue #35 をクローズする。

### [FACT] レビュー結果と対応

- **Gemini Code Assist 第 4 回（`6515428964`、`11fa33e`）**：`5061318967` 解消を確認。新規 medium 1 件（`5061350311`：`SeamAdjustmentStore.kt` の `is Int` → `is Number` 提案）は見送り。
- **Muse レビュー（`8107040019`、`head 11fa33e`）**：結論「実機確認が済めばマージ可」（Critical / Major なし、別環境で Python **`685 passed`** 確認済み）。Low 1 に従い `overlap.py` 先頭 docstring と `assembler.py` `_stitch` の `def match` 直前へ `stitcher.match_cache.MATCH_ALGO_VERSION` の相互参照コメントを追記。
- **回帰テスト（WSL2 `.venv`）**：`test_match_cache.py`・`test_check_only_and_cache.py`・`test_stitch_job.py`・`test_overlap.py` → **`186 passed in 19.43s`**（0 failed / 0 skipped）。

### [FACT] 実機確認（`11fa33e` デバッグ APK）

- Pixel 10 Pro・Pixel 7 の双方へ `adb.exe install -r` で上書き導入済み（`Success`）。
- Pixel 7 で以下をすべて確認済み（シリアル番号・セッション ID は記録しない）：
  1. 新規 20 枚セッションで通常「PDF にする」完了（事前チェック→キャッシュ再利用→PDF 保存）。
  2. 「再開」＋手動大スクロールで未結合 1 件を作り、「PDF にする」で `NEEDS_ADJUSTMENT`（「継ぎ目を確認・調整する」ボタン表示）を確認（1 回目の小移動は通常終了）。
  3. 調整画面で候補表示・手動 `dy` プレビュー（「この dy でつなぎを確認」）・「この dy を採用する」→「調整を保存して PDF を作成」で PDF 作成成功、一覧画面に「継ぎ目の調整をやり直す」ボタン表示。
  4. 「継ぎ目の調整をやり直す」→「調整を消す」後に `adb run-as` で `adjustments=no`・`match_cache=yes`・`check_report=yes`・`seams_files=5` を確認し、再「PDF にする」でキャッシュ再利用により即「継ぎ目を確認・調整する」へ戻ることを確認。
  5. 再度調整を保存して PDF 作成（未結合 0 件完了）後、`adb run-as` で `seams_files=0`・`match_cache=yes`・`adjustments=yes`・`check_report=yes` となり、`seams/` の自動掃除を確認。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| `SeamAdjustmentStore.kt`（`5061350311`）の `entry.opt(it) is Int` を `is Number` に緩める | 不採用（見送り） | `getInt()` による小数切り捨てや `Int` 範囲外値の暗黙変換を防ぐための意図的な厳密検証であり、`adjustments.json` はアプリ自身が `Int` で書き出すため |
| `overlap.py`・`assembler.py` に `MATCH_ALGO_VERSION` の相互参照コメントを追記する（Muse Low 1） | 採用 | 照合ロジック変更時のバージョン上げ忘れによる古いキャッシュ誤再利用を防ぐため（挙動変更なし） |
| 途中キャッシュ定期保存（`L-4`、Muse Low 3） | 先送り維持（`G5`） | 強制終了対策は `G5` とあわせて設計する。5,131 枚級の所要時間を見て優先度を再判断する |

## user-20261227-5131bench

- 日時：2026-12-27 11:37 +09:00
- 担当：ユーザー（計測指示・規模前提の共有・記録承認）、統括・計画：Antigravity / Gemini Neon、実行：Antigravity（実行モデル名不明）
- テーマ：5,131 枚セッション（約 17 か月分）での PC 側 `--check-only --match-cache` 実測と規模前提の整理
- 作業識別子：v2-on-device, issue-16, issue-35
- 確認した統合先のコミット：`76102d7`（`main`、PR #36 マージ済み）
- 前提・参照：[user-20261226-m5k2sf](#user-20261226-m5k2sf)、[user-20261227-pr36verify](#user-20261227-pr36verify)、[Issue #16](https://github.com/otaskannoy/line-chat-archiver/issues/16)、[Issue #35](https://github.com/otaskannoy/line-chat-archiver/issues/35)
- 引継ぎ：PR #36 実装分の PC 側大規模実測を完了。一時出力は削除済み。元セッション・既存 `out/` は未変更。

### [FACT] 5,131 枚セッション実測結果（WSL2 ext4、`main` `76102d7`）

実画像・プレビュー画像の中身は開かず、終了コード・所要時間・最大 RSS・JSON サマリ・ファイル名とバイト数のみ計測した（新規にセッション ID・端末シリアル番号は記録しない）。

| 実行 | 内容 | 終了コード | 所要時間 | 最大 RSS | 主な出力・検証結果 |
| --- | --- | :---: | ---: | ---: | --- |
| Run 1 | 初回 `--check-only --match-cache`（キャッシュなし） | `1`（期待どおり） | 30 分 45.47 秒（1,845.47s、約 0.36 秒/組） | 189.5 MiB | `failedCount=1`（`4502→4503`）・`lowConfidenceCount=1`（`2285→2286`）、PDF 未作成。`match_cache.json` 4,373,670 bytes（4.17 MiB・5,132 件、`cacheFormatVersion=1`・`matchAlgoVersion=1`）。`seams_1/` 11 ファイル（比較 2 件＋`cand01`〜`cand09`、候補 1 が正解の `dy=633`） |
| Run 2 | 2 回目 `--check-only --match-cache --adjustments`（キャッシュあり） | `0` | 2.22 秒 | 113.2 MiB | `failedCount=0`・`manualOverrides=1`（初回比 約 831 倍高速化）。`seams_2/` は `LOW` 比較 1 件のみ |
| Run 3 | 3 回目 `--match-cache --adjustments -o talk.pdf`（キャッシュあり PDF 出力） | `0` | 5 分 27.48 秒（327.48s） | 187.1 MiB | `pageCount=1103`・559,682,768 bytes（533.76 MiB）。既存 `out/talk.pdf` と `delta_bytes=0`（バイト数完全一致）。以前の一時スクリプト（12 分 45 秒）から半分以下に短縮 |

- 合計所要時間：36 分 16 秒（Run 1〜3 すべて正常完了）。
- 一時出力 `/home/plk/lca-work/bench-i35/` および `/tmp/bench-i35.sh` は確認後に削除済み（元セッション・既存 `out/` は未変更）。

### [FACT] 規模前提の整理（ユーザー共有）

- 今回の 5,131 枚はユーザーの実データで約 17 か月分のトーク履歴に相当し、実用上の大規模データとして十分と確認。
- LINE 上の古い写真が 1 年強で見えなくなる挙動をユーザーが見かけたが、**端末キャッシュが残っていただけの可能性もあり公式仕様ではない**ため、未確認事項として断定せず区別する。

### [DECISION] 採否

| 案 | 判断 | 理由 |
| --- | --- | --- |
| PC 側での途中キャッシュ定期保存（`L-4`）を先行実装する | 不採用（`G5` 先送り維持） | 5,131 枚規模でも初回照合 30 分 45 秒・最大 RSS 189.5 MiB で安定完了したため。優先度は Android 夜間運用側の `G5` とあわせて判断する |
