# 実装計画・タスク一覧

[architecture.md](architecture.md)（v0.2）および [session-format.md](session-format.md)（v0.2）に基づく実装ロードマップとタスク一覧です。
仕様・データ形式の正本は上記 2 文書とし、本書は**作業順序・役割分担・モジュール分割・完了条件**を管理します。

## 1. 進め方（2 段階計画）と役割分担

### 2 段階計画

実機検証（Phase 0）の結果によって Android 側の実装方式や採用パラメータが変わるため、作業を 2 段階に分けて手戻りを最小化します。

- **今すぐ着手可能**
  - **Phase 0**: 実機検証（`P0-0`〜`P0-9`）
  - **Step 2 先行**: `samples/` 合成ダミーデータ生成と `stitcher/`（PC 側結合・PDF 出力）の実装（`session-format.md` v0.2 で境界契約が確定済みのため並行着手可）
- **Phase 0 の実測結果を見て詳細を確定**
  - **Step 1**: `android/` 最小撮影ロガーの本実装（方式・パラメータ確定後）
  - **Step 3**: 長時間運用・中断/再開・手動微調整（Step 1 と Step 2 の統合検証）

### LLM・人間の役割分担

| 役割ラベル | 担当 | 受け持つ範囲 | 任せないこと |
| --- | --- | --- | --- |
| `[Main]` | メイン LLM（Gemini Neon） | 骨格・型・CLI 仕様の確定、複雑なアルゴリズム（重なり推定・改ページ・Android 制御）、未確定定数の初期値設計、アシスタント成果物の差分・テスト原本照合、開発ログ統括 | 最終仕様変更の独断承認、実機の物理操作 |
| `[Assistant可]` | アシスタント LLM（Qwen4 ローカル LLM 等、またはメイン） | `[Main]` が骨格・関数シグネチャ・テスト環境を固定した後の **1〜2 ファイル完結タスク**、仕様確定済みのバリデータ・パーサ・合成データ生成、定型テスト（`pytest`）の実行と結果回収 | 未確定仕様の推測実装、複数モジュール横断の設計変更、テスト期待値の書き換え、Git 操作（ステージ・コミット・push） |
| `[Human]` | ユーザー（人間） | Android 実機へのインストール・権限/制限付き設定解除・LINE 画面操作・ログ回収、設計変更（`[DECISION]`）と最終承認 | ― |

#### アシスタント（Qwen4）へ切り出すときの運用原則

1. **事前固定**: 先に `[Main]` が `S2-1` でディレクトリ・データクラス・例外型・関数シグネチャ・`pytest` 実行環境を確定してから切り出す。
2. **粒度制限**: 1 依頼＝1 サブタスク（編集対象 1〜2 ファイル、コンテキスト 15K トークン未満目安）とし、依頼ごとに新しい会話（`/new`）で実行する。
3. **曖昧時の停止**: 依頼文や正本（`architecture.md` / `session-format.md`）にない仕様・定数が必要になった場合は、推測で作らず未決事項を報告して止まる。
4. **原本照合**: 完了報告をうのみにせず、`[Main]` が実差分と `pytest` の実行結果を毎回照合してから取り込む。

## 2. 技術スタック・実装規約（ブレ防止）

### `stitcher/`（PC 側・Python 3.11 以上）

- **使用パッケージ（最小構成）**:
  - 実行依存: `numpy`（縮小・縦エッジ・パッチ分散・Trimmed Mean SAD 計算）、`Pillow`（WebP / PNG 読み書き、および複数ページ PDF 出力）
  - 開発・テスト依存: `pytest`
  - 上記以外の外部パッケージ（`opencv-python` 等）は原則追加しない。追加が必要な場合は事前に `[Human]` の承認を取る。
- **想定モジュール分割（1 タスク 1〜2 ファイル対応）**:
  - `stitcher/models.py`: データクラス（`SessionMeta`, `FrameRecord`, `EventRecord`, `AdjustmentOverride`, `OverlapResult` 等）と例外型
  - `stitcher/crc_and_path.py`: IEEE CRC-32 計算・検証、`file` パス正規表現・拡張子・シンボリックリンク検証
  - `stitcher/adjustments.py`: `adjustments.json` 読込と厳格バリデータ
  - `stitcher/session_loader.py`: セッションフォルダ／ZIP ホワイトリスト展開、`session.json` / `capture.jsonl` ローダ
  - `stitcher/synthetic.py`: `samples/` 用の合成ダミーセッション生成器
  - `stitcher/overlap.py`: 重なり推定エンジン、`dy ≈ 0` 重複破棄、`i↔i+2` 復旧
  - `stitcher/pdf_writer.py`: スマート改ページ計算、ページ単位の順次 PDF 書き出し・分割 PNG/WebP 出力
  - `stitcher/cli.py`: CLI エントリポイント（終了コード変換はここで行う）
- **想定 CLI インターフェース**:
  - `python -m stitcher <session_dir_or_zip> -o <output.pdf> [--adjustments <path>] [--pages-dir <dir>] [--report <report.json>]`
  - 終了コード: `0`＝正常完了、`1`＝自動結合 `FAILED` 区間が残存（要手動微調整）、`2`＝入力・スキーマ・パス・バリデーションエラー
  - 低信頼度（`LOW` / `FAILED`）や `dy >= baseRoi高さ` などの警告は標準エラー出力に表示し、`--report` 指定時は JSON にも書き出す。
- **未確定アルゴリズム定数の扱い**:
  - `architecture.md` で範囲・目安として記されている定数（パッチ縦サイズ、低分散除外閾値、輝度と縦エッジの重み比、`HIGH`/`LOW` マージン閾値、改ページ余白分散閾値など）は、`[Main]` が設定データクラス（定数定義）として一箇所に切り出して妥当な初期値を置き、合成回帰テスト（`S2-7`）で調整する（コード中へのマジックナンバー散在は禁止）。

### `android/`（Android 11 / API 30 以上・Kotlin）

- 外部 CV ライブラリは追加しない。
- JSON の読み書きは Android 標準の `org.json`（または最小限の標準構成）を使い、Phase 0 プローブ（`P0-0`）は最小限の View ベースで構成する。
- `gradlew`・`*.sh` の改行コードは `.gitattributes` に従い LF を維持する。

## 3. マイルストーンと合格条件

| フェーズ | 状態 | 主な成果物 | 合格条件・完了条件 | 依存 |
| --- | --- | --- | --- | --- |
| Phase 0 | 未着手（着手可） | 最小検証プローブ、実測ログ（`devlog-0001.md`） | 9 項目すべての実測値・判断結果を記録し、Step 1 の採用方式・パラメータを確定 | なし |
| Step 2（先行） | 未着手（着手可） | `samples/` 生成器、`stitcher/` CLI・テスト | 合成データで動くスタンプ・写真・単色背景の継ぎ目ズレ 0 件、低信頼度警告、不正入力拒否が全件通る | なし |
| Step 1 | 未着手（Phase 0 待ち） | `android/` 最小撮影ロガー | 実機 LINE で 30 フレーム以上を誤爆・メモリリークなく撮影、最下部で自動一時停止、`adb pull` または ZIP で転送できる | Phase 0 |
| Step 3 | 未着手（Step 1・2 待ち） | 再開フロー・統合確認 | 数百フレーム完走、中断/クラッシュ再開（`full` アンカー＋最下部カウント除外）、`adjustments.json` 手動微調整、PDF 出力が機能する | Step 1, Step 2 |

## 4. Phase 0: 実機検証タスク（今すぐ着手）

### 準備と人間／LLM の作業境界

- [ ] `P0-0` `[Main]`: 検証用最小 Android プローブの作成
  - 最小 `AccessibilityService`、フローティング操作パネル、`takeScreenshot()`、`dispatchGesture()`（単一ストローク／`continueStroke()` 切替可）、輝度切替、WebP/PNG 保存時間計測、構造化 `Logcat` 出力（タグ `Phase0Probe`）を実装する。
  - あわせて `[Human]` 向けにビルド・インストール手順、`adb logcat -s Phase0Probe` 回収コマンド、各計測の操作手順チェックリストを提示する。
- 実機操作 `[Human]` → ログ解析・記録 `[Main]`:
  - `[Human]` が実機で `P0-1`〜`P0-9` を動かし、`Phase0Probe` のログと目視確認結果（誤タップ有無・オーバーレイ写り込み等）を渡す。
  - `[Main]` が結果を整理して [devlog-0001.md](devlog/devlog-0001.md) に `[FACT]` 記録し、Step 1 の採用値案をまとめる。

### 実機計測（9 項目）

| ID | 項目 | 担当 | 確認内容 | 判断基準（[architecture.md](architecture.md) 準拠） |
| --- | --- | --- | --- | --- |
| `P0-1` | 最短撮影間隔 | `[Human]+[Main]` | `takeScreenshot()` の実測最短間隔と `INTERVAL_TIME_SHORT` 発生条件 | 1 サイクル約 1.4 秒（400+120+900ms）より十分短い間隔で安定撮影できること |
| `P0-2` | オーバーレイ写り込み | `[Human]+[Main]` | 自アプリ停止ボタン等のオーバーレイが撮影画像に写り込むか | ROI 内へ写り込む場合は `INVISIBLE` 化または ROI 外配置を採用 |
| `P0-3` | 輝度最小化の影響 | `[Human]+[Main]` | `screenBrightness` 最小化でスクリーンショットの RGB 値が変わるか | RGB 値が 1 でも変わるなら不採用 |
| `P0-4` | `adb pull` 可否 | `[Human]+[Main]` | Debug / Release それぞれの `/Android/data/<pkg>/files/` への `adb pull` 可否 | Release で不可なら無圧縮 ZIP＋SAF を第一経路へ格上げ |
| `P0-5` | 制限付き設定解除 | `[Human]+[Main]` | Android 13 以降のサイドロード時「制限付き設定」解除手順 | 手順を実機で再現確認し文書化できること |
| `P0-6` | 終端ホールド方式 | `[Human]+[Main]` | 単一ストローク vs `continueStroke()` 分割の慣性抑制・移動量ばらつき | 実測 `dy` がすべて `[plannedDy × 0.75, plannedDy × 1.25]` 内に収まり慣性滑りを抑えられる方式を採用 |
| `P0-7` | 誤タップ・長押し誤爆 | `[Human]+[Main]` | 画面中央 X=50% 開始での写真・リンク・スタンプ誤タップ、長押しメニュー誤爆 | 誤爆が 1 回でも起きれば開始座標・ドラッグ時間・回避策を見直す |
| `P0-8` | 日付バッジ・追加読込 | `[Human]+[Main]` | フローティング日付バッジの消滅時間、過去位置付近や下向き撮影中の描画遅延・ジャンプ | 消滅・安定時間が 900ms 超なら `settleWaitMs` を実測＋余裕へ引き上げ |
| `P0-9` | WebP / PNG 比較 | `[Human]+[Main]` | `WEBP_LOSSLESS` と `PNG` のエンコード速度・容量比較 | `WEBP_LOSSLESS` の保存遅延が撮影サイクルを圧迫するなら `PNG` を採用 |

### 記録ルール

- 端末機種・Android 版・LINE 版・検証条件と実測値（数値・成否のみ。実トーク画像・個人情報・アカウント名は記載禁止）を [devlog-0001.md](devlog/devlog-0001.md) に `[FACT]` として記録する。
- 採用値や方式を変更する場合は、`[Human]` 承認後に `[DECISION]` を記録し、[architecture.md](architecture.md) と本書の「確定結果」欄へ反映する。

## 5. Step 2 先行: `samples/` + `stitcher/` タスク（Phase 0 と並行着手可）

[session-format.md](session-format.md) v0.2 に準拠し、合成ダミーデータのみで開発・検証します。`S2-1` 完了後、`[Assistant可]` タスクは 1 サブタスクずつ Qwen4 等へ切り出せます。

- [ ] `S2-1` `[Main]`: Python プロジェクト骨格・共通型・テスト基盤の確定
  - 対象: `stitcher/pyproject.toml`, `stitcher/__init__.py`, `stitcher/models.py`, `stitcher/tests/test_smoke.py`
  - データクラス・例外階層・各モジュールの関数シグネチャを確定し、`python -m pytest -q` が通る状態を作る。
- [ ] `S2-2` `[Assistant可]`（`S2-1` 後）: `samples/` 合成ダミーセッション生成器の実装
  - 対象: `stitcher/synthetic.py`, `stitcher/tests/test_synthetic.py`
  - 吹き出し、写真風領域、動くスタンプ模倣（局所変化）、単色背景、中央寄せ日付区切り（高さ 35〜90px 相当）、先頭 3 枚・再開アンカーの `full` と通常 `captureRoi` の混在、欠損フレーム（`i↔i+2` 用）、重複フレーム（`dy ≈ 0`）を含む合成セッションを生成する。
- [ ] `S2-3a` `[Assistant可]`（`S2-1` 後）: CRC-32 検証と `file` パス検証の実装
  - 対象: `stitcher/crc_and_path.py`, `stitcher/tests/test_crc_and_path.py`
  - IEEE CRC-32（エンコード後画像バイト列全体、`format(zlib.crc32(data), "08x")`、テストベクタ `"123456789"` → `"cbf43926"`）と、`file` 正規表現（`^frames/\d{5,}\.(webp|png)$`、`"%05d".format(index)` 一致、`imageFormat` 拡張子対応、シンボリックリンク拒否）を実装・単体テストする。
- [ ] `S2-3b` `[Assistant可]`（`S2-1` 後）: `adjustments.json` ローダ＆厳格バリデータの実装
  - 対象: `stitcher/adjustments.py`, `stitcher/tests/test_adjustments.py`
  - [session-format.md](session-format.md) の 4 エラー条件（`toIndex <= fromIndex`、`capture.jsonl` 未存在 index、半開区間 `[fromIndex, toIndex)` 重複、非整数/`dy < 0` → 項目番号とペア付きでエラー停止）および `dy >= baseRoi高さ` の警告を実装・単体テストする。
- [ ] `S2-3c` `[Assistant可]`（`S2-3a` 後）: セッションフォルダ／安全 ZIP ローダの実装
  - 対象: `stitcher/session_loader.py`, `stitcher/tests/test_session_loader.py`
  - `session.json`（`formatVersion: "0.2"`, `direction: "down"`）と `capture.jsonl`（不完全最終行は警告破棄、CRC 不一致・欠損画像は欠損フレーム扱い）を読み込む。
  - ZIP 入力時は許可エントリ名（`session.json`, `capture.jsonl`, `adjustments.json`, `frames/\d{5,}\.(webp|png)`）の通常ファイルのみを受け付け、シンボリックリンク属性・`..`・絶対パス・`\`・展開先外パスを二重検証で拒否する（Zip Slip 対策）。
- [ ] `S2-4` `[Main]`（`S2-2`, `S2-3a〜c` 後）: 重なり推定エンジンの実装
  - 対象: `stitcher/overlap.py`, `stitcher/tests/test_overlap.py`
  - [architecture.md](architecture.md) の 1/2 粗探索→等倍 ±4px 再評価、1 次/2 次探索窓、輝度＋縦エッジ、横 5 列×縦パッチ低分散除外＋Trimmed Mean SAD、`HIGH`/`LOW`/`FAILED` 判定、`dy ≈ 0` 重複破棄（破棄時は直前の有効基準フレームを維持）、`i↔i+2` 直接照合復旧を実装する。
- [ ] `S2-5` & `S2-6` `[Main]`（`S2-4` 後）: `adjustments` 統合・スマート改ページ PDF・CLI 実装
  - 対象: `stitcher/pdf_writer.py`, `stitcher/cli.py`, `stitcher/tests/test_pdf_and_cli.py`
  - `adjustments.json` 優先適用（`dy == 0` 起点維持、`toIndex > fromIndex` スキップ接続）、スマート改ページ PDF 主出力（数百〜数千フレームで OOM にならないよう全結合画像を一括保持せずページ単位で順次生成・書き出し）、分割 PNG/WebP 副出力、警告レポート・終了コードを実装する。
- [ ] `S2-7` `[Assistant可]`（`S2-6` 後、`[Main]` レビュー）: 合成データ通し回帰テストの拡充・実行回収
  - 対象: `stitcher/tests/test_regression.py`
  - 動くスタンプ・写真・単色背景区間で継ぎ目ズレ 0 件、低信頼度警告、クラッシュ途切れ JSONL・不正 `adjustments.json`・Zip Slip 拒否を通しで検証する。

## 6. Step 1: `android/` 最小撮影ロガー（Phase 0 結果で詳細確定）

### Phase 0 で確定する項目

| Phase 0 項目 | 確定対象 | 現状の仮案 | 確定結果 |
| --- | --- | --- | --- |
| `P0-1` | 撮影最短間隔・リトライ設定 | 300→600→1200ms バックオフ、最大 3 回 | 未確定 |
| `P0-2` | オーバーレイ写り込み対策 | ROI 外配置（必要に応じ撮影直前 `INVISIBLE` 化） | 未確定 |
| `P0-3` | 輝度最小化の採否 | RGB 変化なしなら検討、変化ありなら不採用 | 未確定 |
| `P0-4` | 転送の第一経路 | `adb pull` 第一候補、ZIP+SAF 必須代替 | 未確定 |
| `P0-5` | サイドロード解除手順 | Android 13+ 制限付き設定解除手順の文書化 | 未確定 |
| `P0-6` | 終端ホールド実装方式 | 単一ストローク vs `continueStroke()` 分割 | 未確定 |
| `P0-7` | スワイプ開始座標・速度 | X=50%、ドラッグ 400ms、終端ホールド 120ms | 未確定 |
| `P0-8` | `settleWaitMs` | 900ms（800〜1000ms） | 未確定 |
| `P0-9` | `imageFormat` 既定値 | `WEBP_LOSSLESS`（遅延大なら `PNG`） | 未確定 |

### ドラフトタスク（Phase 0 完了後に `[Main]` が 1〜2 ファイル単位へ詳細化）

- [ ] `S1-1` `[Main]`: Kotlin Android プロジェクト初期化（`minSdk 30`、外部 CV ライブラリなし）
- [ ] `S1-2` `[Main]`: `AccessibilityService` とフローティング停止ボタン（ROI 外配置、`FLAG_KEEP_SCREEN_ON`、サイレントモード推奨案内）
- [ ] `S1-3` `[Main]`: `dispatchGesture()` による下向きステップスクロール（`baseRoi` 高さ 38%、Phase 0 確定のホールド方式）
- [ ] `S1-4` `[Main]`: `takeScreenshot()` 撮影・バックオフリトライ・`HardwareBuffer`/`Bitmap` の try-finally（`use`）解放
- [ ] `S1-5` `[Main]`: 永続化パイプライン（`session.json` 初回作成・以降不変、`*.tmp` 書込 → `sync()` → atomic rename → `capture.jsonl` 追記＋`sync()`、IEEE CRC-32［`%08x`, `Locale.US`］、先頭 3 枚 `full` / 通常 `captureRoi`。保存 I/O 方式は `P0-1`・`P0-9` 実測に基づき確定）
- [ ] `S1-6` `[Main]`: 停止条件判定（`cropRect` 基準で ROI 中央 70% を 64×128 グレースケール化し MAD < 2.0 が 2 回連続［縮小用バッファ再利用による GC 抑制、最下部の動くスタンプ対策の要否検討を含む］／最大フレーム数／最大時間／空き容量 1GB 未満／`THERMAL_STATUS_SEVERE` 以上／手動停止 → すべて `event: "pause"`＋`reason`）
- [ ] `S1-7` `[Main]+[Human]`: 転送機能（`adb pull` 対応＋無圧縮 ZIP［500 枚分割可］＋SAF 保存／共有）と実機 30 フレーム以上完走テスト

## 7. Step 3: 長時間運用・再開・手動微調整（Step 1 + Step 2 統合）

- [ ] `S3-1` `[Main]`: Android 再開フロー実装（一時停止中操作禁止の UI 案内、残留 `*.tmp` 削除、不完全最終行切詰め、孤立画像上書き、`resume`［`user_resume` / `crash_recovery`］記録、最下部判定カウンタリセット＋スクロール前 `full` アンカー 1 枚目撮影＆カウント除外）
- [ ] `S3-2` `[Main]`: PC 側再開境界照合（`dy ≈ 0` 重複破棄、わずかなずれの自動復帰、`dy < 0` 等の `FAILED` 検出）と `adjustments.json` 手動微調整の再実行確認
- [ ] `S3-3` `[Human]+[Main]`: 実機数百フレーム完走・中断/クラッシュ再開・PDF 出力の通し検証
