# 実装計画・タスク一覧

[architecture.md](architecture.md)（v0.2）および [session-format.md](session-format.md)（v0.2）に基づく実装ロードマップとタスク一覧です。
仕様・データ形式の正本は上記 2 文書とし、本書は**作業順序・実行環境・役割分担・モジュール分割・完了条件**を管理します。

## 1. 進め方（2 段階計画）と役割分担

### 2 段階計画

実機検証（Phase 0）の結果によって Android 側の採用パラメータや一部方式が変わるため、作業を 2 段階に分け、**実機に依存しない設計・構造はすべて事前に固定**して実装開始後の手戻りを防ぎます。

- **今すぐ着手可能**
  - **Phase 0**: 実機検証（`P0-0`〜`P0-9`）
  - **Step 2 先行**: `samples/` 合成ダミーデータ生成と `stitcher/`（PC 側結合・PDF 出力）の実装（`session-format.md` v0.2 で境界契約が確定済みのため並行着手可）
- **Phase 0 の実測結果を見て確定表（第 7 節）を埋めて着手**
  - **Step 1**: `android/` 最小撮影ロガーの本実装（クラス構成は第 3 節で事前固定済み）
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
   - **依頼パケット**: 正本（`AGENTS.md`・`architecture.md`・`session-format.md`・`plan.md`・`handover.md`）を丸ごと渡さず、`[Main]` が依頼ごとに次をまとめたパケットを作って渡す：タスクの目的、編集対象ファイルと現状の内容、`S2-1` で固定した関数シグネチャ・データクラス、正本のうちタスクに必要な節だけの抜粋、厳守事項（推測禁止・テスト期待値の変更禁止・Git 操作禁止）、完了確認コマンド。15K トークンはこのパケット全体（依頼文＋抜粋＋対象ファイル）で数える。
3. **曖昧時の停止**: 依頼文や正本（`architecture.md` / `session-format.md`）にない仕様・定数が必要になった場合は、推測で作らず未決事項を報告して止まる。
4. **原本照合**: 完了報告をうのみにせず、`[Main]` が実差分と `pytest` の実行結果を毎回照合してから取り込む。

## 2. 実行環境・ブランチ運用・データ管理（事前固定）

### ビルド・テスト実行環境の分担

| 領域 | 実行環境 | 方針 |
| --- | --- | --- |
| Android（`android/`） | **Windows 側**（Android Studio / Windows JDK / `adb.exe`） | ビルド・APK インストール・実機操作・`logcat` 回収は Windows 側で行う。ソース編集のみ WSL2 と作業ツリーを共有する |
| Python（`stitcher/`） | **WSL2 側**（リポジトリ直下の `.venv`、Python 3.11+） | リポジトリ直下で `.venv/bin/python -m pip install -e "./stitcher[dev]"` を実行し、`.venv/bin/python -m pytest` と `.venv/bin/python -m stitcher` で WSL2 側にてテスト・CLI を実行する |
| Git / GitHub | **Windows 側**（`git.exe`）＋ `gh` CLI | 書き込み系 Git 操作はすべて Windows 側 `git.exe` を使用する。WSL2 から Windows `.exe` を呼ぶ際は `< /dev/null` を付ける |

### ブランチ・PR 運用ルール

- 実装開始後は、まとまりのあるタスク単位（例: `P0-0`、`S2-1`、`S2-2`、`S2-3a〜c`、`S2-4`、`S2-5〜7`、`S1-*`）で feature ブランチを切り PR を作成する。
- PR 更新（新規コミット push）時は `/gemini review` をコメント投稿する。ボットの指摘が仕様正本（`architecture.md` / `session-format.md`）のスコープ外や後続タスクの範囲である場合は、理由を総括コメントに残して収束させる。

### `samples/` の管理方針（Git 肥大化防止）

- 自動テスト（`pytest`）で使う多様な合成ケース（数十〜数百フレーム、動くスタンプ、写真、単色背景、欠損、分割 ZIP 等）は、`stitcher/src/stitcher/synthetic.py` でテスト実行時に固定 seed にて `tmp_path` 上へ動的生成する。
- Git リポジトリの `samples/` には、人間・LLM が実物をすぐ確認できる**極小の合成セッション 1 セット（`samples/minimal_v02/`：小さな合成画像 4 枚程度＋`session.json`＋`capture.jsonl`＋`adjustments.json`、合計数十 KB 以内）**のみをコミットし、大きなバイナリ画像はコミットしない。

## 3. 技術スタック・モジュール設計（事前固定）

### `stitcher/`（PC 側・Python 3.11 以上）

- **使用パッケージ（最小構成）**:
  - 実行依存: `numpy`（縮小・縦エッジ・パッチ分散・Trimmed Mean SAD 計算）、`Pillow`（WebP / PNG 読み書き、PDF 埋め込み用の PNG / JPEG エンコード）
  - 開発・テスト依存: `pytest`
  - 上記以外の外部パッケージ（`opencv-python` 等）は原則追加しない。追加が必要な場合は事前に `[Human]` の承認を取る。
- **ディレクトリ配置（src レイアウト）**:
  ```text
  stitcher/
  ├─ pyproject.toml      # パッケージ名 stitcher、dev 依存に pytest
  ├─ README.md
  ├─ src/stitcher/       # 本体パッケージ（下記モジュール）
  └─ tests/              # pytest
  ```
  - `stitcher/src/stitcher/__main__.py` は `from stitcher.cli import main; raise SystemExit(main())` のみとし、`python -m stitcher` で CLI を起動する。
  - リポジトリ直下にも同名の `stitcher/` フォルダがあるため、`S2-1` の smoke テストでリポジトリ直下からの `.venv/bin/python -m stitcher --help` が成功することを確認する。
- **モジュール構成（10 モジュール＋`__main__.py`・1 タスク 1〜2 ファイル対応）**:
  - `stitcher/src/stitcher/config.py`: アルゴリズム定数・設定データクラス `StitchConfig`（マジックナンバーの散在を禁止し全初期値をここに集約）
  - `stitcher/src/stitcher/models.py`: データクラス（`Rect`, `SessionMeta`, `FrameRecord`, `EventRecord`, `AdjustmentOverride`, `CandidateDy`, `TransitionResult`, `PageSpan`, `StitchReport`）と例外階層（`StitcherError`, `ValidationError`, `SecurityViolationError`）
  - `stitcher/src/stitcher/crc_and_path.py`: IEEE CRC-32 計算・検証、`file` パス正規表現・拡張子・シンボリックリンク検証
  - `stitcher/src/stitcher/adjustments.py`: `adjustments.json` 読込と厳格バリデータ
  - `stitcher/src/stitcher/session_loader.py`: セッションフォルダ／単一 ZIP／分割 ZIP（`part001.zip` 連番検出・複数指定）のホワイトリスト読込、`session.json` / `capture.jsonl` パーサ
  - `stitcher/src/stitcher/synthetic.py`: 固定 seed の合成ダミーセッション生成器（フォルダ／単一 ZIP／分割 ZIP 出力対応）
  - `stitcher/src/stitcher/overlap.py`: 重なり推定エンジン、`dy ≈ 0` 重複破棄（直前の有効基準フレーム維持）、`i↔i+2` 復旧
  - `stitcher/src/stitcher/assembler.py`: 全フレームからの `baseRoi` 統一切り出し範囲計算、`adjustments.json` 優先統合、診断 `report.json` 生成、`LOW`/`FAILED` 区間の継ぎ目比較プレビュー画像（PNG）出力
  - `stitcher/src/stitcher/pdf_writer.py`: スマート改ページ位置決定、横幅 `baseRoi` 固定・縦可変長ページの順次レンダリング PDF 書き出し（OOM 防止）、分割 PNG/WebP 出力
  - `stitcher/src/stitcher/cli.py`: CLI エントリポイント（終了コード変換はここで行う）
  - `stitcher/src/stitcher/__main__.py`: `python -m stitcher` 用の起動口（`cli.main()` を呼ぶだけ）
- **CLI インターフェース（確定）**:
  ```text
  python -m stitcher <input_path> [extra_part_zips...] \
    -o <output.pdf> \
    [--adjustments <adjustments.json>] \
    [--report <report.json>] \
    [--seam-previews <preview_dir>] \
    [--pages-dir <pages_dir>] \
    [--pages-format webp|png] \
    [--pdf-compression lossless|jpeg]
  ```
  - `<input_path>`: セッションフォルダ、単一 `<session_id>.zip`、または分割先頭 `<session_id>.part001.zip`（同フォルダの連番 `part002.zip`... を自動検出。明示的に複数渡すことも可）
  - `--adjustments`: 指定した場合はそのファイルのみを使い、セッションフォルダ／ZIP 内の `adjustments.json` は使わない（使用したファイルを標準エラー出力と `report.json` の `adjustmentsSource` に記録）。
  - `--pdf-compression`: 既定 `lossless`（PNG 予測付き `FlateDecode`）。`jpeg` は共有用（`quality=95`, `subsampling=0`）。
  - 終了コード: `0`＝正常完了（`LOW` のみ残る場合も `0`、警告を記録）、`1`＝未解決の `FAILED` 区間が残存（`-o` の PDF は書かず `<stem>.draft.pdf`・`<stem>.report.json`・`<stem>_seams/` を出力して手動微調整を促す）、`2`＝入力・スキーマ・パス・ZIP マニフェスト・バリデーションエラー（出力なし）。詳細は [architecture.md](architecture.md) の「スマート改ページPDF」節。

### `android/`（Android 11 / API 30 以上・Kotlin）

- **プロジェクト基本設定（`P0-0` と Step 1 で共通骨格を使い回す）**:
  - `namespace` / `applicationId`: `io.github.otaskannoy.linechatarchiver`
  - `minSdk = 30`、`compileSdk = 35`、`targetSdk = 35`
  - UI: 軽量な標準 View + `WindowManager` オーバーレイ（Compose 不要、外部 CV ライブラリなし、JSON は標準 `org.json`）
- **パッケージ・クラス構成（事前固定）**:
  - `io.github.otaskannoy.linechatarchiver`（共通・本実装パッケージ）
    - `MainActivity`: アクセシビリティ有効案内・制限付き設定解除ガイド・サイレントモード案内・保存済みセッション一覧と ZIP/SAF エクスポート導線
    - `RoiPrefs`: `baseRoi` 上下位置（初期値は画面高さ比率、ガイド線調整後に `SharedPreferences` 保存）と撮影設定の保持
    - `OverlayController`: 撮影開始前の `baseRoi` 上下 2 本のドラッグ調整ガイド線＋開始ボタン、撮影中の ROI 外停止ボタン、`FLAG_KEEP_SCREEN_ON`
    - `CaptureAccessibilityService`: `AccessibilityService` 本体（撮影ループ統括）
    - `ScrollDispatcher`: `dispatchGesture()` による下向きステップスクロール＋終端ホールド
    - `FramePersistence`: `session.json` 生成、`*.tmp` 書込→`sync()`→atomic rename→`capture.jsonl` 追記＋`sync()`、CRC-32（`%08x`, `Locale.US`）、再開時リカバリ
    - `BottomDetector`: `cropRect` 基準の `baseRoi` 中央 70% 切り出し・再利用バッファでの 64×128 グレースケール MAD 判定（再開アンカー除外対応）
    - `ZipExporter`: 無圧縮（`STORE`）ZIP 生成・500 フレーム分割（`part001.zip` にメタデータ一式＋先頭チャンク、`part002.zip` 以降はフレームのみ、全パートに `export/partNNN.json` マニフェスト）＋SAF 保存／共有。一時停止中のみ実行可
  - `io.github.otaskannoy.linechatarchiver.probe`（Phase 0 専用隔離パッケージ）
    - `Phase0ProbeController`: `P0-1`〜`P0-10` の個別計測トリガーと構造化 `Logcat`（タグ `Phase0Probe`）出力。本体コードと混ぜず、Phase 0 完了後に隔離または削除できる構成にする。

## 4. マイルストーンと合格条件

| フェーズ | 状態 | 主な成果物 | 合格条件・完了条件 | 依存 |
| --- | --- | --- | --- | --- |
| Phase 0 | 完了（Pixel 7 / Android 17 / LINE 26.20.0 で全 10 項目実測・確定表反映済み） | `android/` 共通骨格＋`probe` パッケージ、実測ログ | 10 項目すべての実測値・判断結果を `devlog-0001.md` に記録し、第 7 節の確定表をすべて埋める | なし |
| Step 2（先行） | 完了（PR #6〜#9 マージ済み、`511 passed`） | `samples/minimal_v02/`、`stitcher/` 全機能・テスト | 合成データ（フォルダ/単一ZIP/分割ZIP）で継ぎ目ズレ 0 件、可変長 PDF・`report.json`・継ぎ目プレビュー・不正入力拒否が全件通る | なし |
| Step 1 | 完了（PR #12・#13 マージ済み、`77 passed`、実機 43 枚＋再開＋SAF ZIP＋PDF 目視確認済み） | `android/` 最小撮影ロガー | 実機 LINE で ROI ガイド線合わせ後 30 フレーム以上を誤爆・メモリリークなく撮影、最下部で自動一時停止、`adb pull` または分割対応 ZIP で転送できる | Phase 0 |
| Step 3 | 完了（PR #14・#15 マージ済み、`S3-1`〜`S3-3` 実機通し検証・510 枚分割 ZIP 完了） | 再開フロー・統合確認 | 数百フレーム完走、中断/クラッシュ再開（`full` アンカー＋最下部カウント除外）、プレビュー目視からの `adjustments.json` 微調整、PDF 出力が機能する | Step 1, Step 2 |

## 5. Phase 0: 実機検証タスク（今すぐ着手可）

### 準備と人間／LLM の作業境界

- [x] `P0-0` `[Main]`: `android/` 共通 Gradle 骨格と `probe` パッケージの作成
  - 本番共通のプロジェクト設定（`io.github.otaskannoy.linechatarchiver`, `minSdk 30`）を作成し、`probe` サブパッケージに `P0-1`〜`P0-10` 計測用パネルと構造化 `Logcat`（タグ `Phase0Probe`）を実装する。
  - `[Human]` 向けに Windows 側 Android Studio でのビルド・実機導入手順、`adb.exe logcat -s Phase0Probe` コマンド、10 項目の計測チェックリストを提示する。
- 実機操作 `[Human]` → ログ解析・記録 `[Main]`:
  - `[Human]` が実機で `P0-1`〜`P0-10` を動かし、`Phase0Probe` ログと目視結果（誤タップ有無・写り込み等）を共有する。
  - `[Main]` が結果を整理して [devlog-0001.md](devlog/devlog-0001.md) に `[FACT]` 記録し、第 7 節の確定表を更新する。

### 実機計測（10 項目）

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
| `P0-10` | 画面タイムアウト・自動ロック防止 | `[Human]+[Main]` | 画面タイムアウト最短（例: 30 秒）超過で `FLAG_KEEP_SCREEN_ON` が効き続けるか、`P0-2` で `INVISIBLE` 化時の持続、一時停止中のロック許容と再開導線 | 最短タイムアウト超過でも撮影が止まらず、一時停止後の再開導線が成立すること（切れる場合は WakeLock 等を採用） |

## 6. Step 2 先行: `samples/` + `stitcher/` タスク（今すぐ着手可）

`S2-1` で `[Main]` が骨格・型・設定クラスを確定した後は、`[Assistant可]` タスクを 1 つずつ Qwen4 等へ切り出せます。各タスクの完了確認は WSL2 の `.venv` 上で `pytest` を実行して行います。

- [x] `S2-1` `[Main]`: Python プロジェクト骨格・設定クラス・共通型・テスト基盤の確定
  - 対象: `stitcher/pyproject.toml`, `stitcher/src/stitcher/__init__.py`, `stitcher/src/stitcher/__main__.py`, `stitcher/src/stitcher/config.py`, `stitcher/src/stitcher/models.py`, `stitcher/tests/test_smoke.py`
  - 全データクラス・例外階層・`StitchConfig` 初期定数（ZIP サイズ上限を含む）・各モジュールの関数シグネチャを確定する。
  - `adjustments.py` のシグネチャは、`capture.jsonl` の有効な frame index 集合と `baseRoi` 高さを引数で受け取る形に固定する（例: `load_adjustments(path: Path, valid_indices: frozenset[int], base_roi_height: int) -> tuple[list[AdjustmentOverride], list[str]]`）。これによりローダ（`S2-3c`）を待たずに `S2-3b` を切り出せる。`S2-3b` で ZIP 内読込用の `parse_adjustments_bytes` も追加する。
  - smoke テストでリポジトリ直下からの `.venv/bin/python -m stitcher --help` 成功も確認する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_smoke.py`
- [x] `S2-2` `[Assistant可]`（`S2-1` 後）: 合成ダミーセッション生成器と最小フィクスチャ作成
  - 対象: `stitcher/src/stitcher/synthetic.py`, `stitcher/tests/test_synthetic.py`, `samples/minimal_v02/`（数十 KB 以内の極小フィクスチャ 1 セット）
  - 固定 seed で吹き出し・写真風領域・動くスタンプ模倣・単色背景・日付区切り（35〜90px）・`full`（ヘッダ/フッタ模倣付き）と `captureRoi` の混在・欠損フレーム・重複フレーム・単一/分割 ZIP（`export/partNNN.json` マニフェスト付き）を生成できるようにする。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_synthetic.py`
- [x] `S2-3a` `[Assistant可]`（`S2-1` 後）: CRC-32 検証と `file` パス検証の実装
  - 対象: `stitcher/src/stitcher/crc_and_path.py`, `stitcher/tests/test_crc_and_path.py`
  - IEEE CRC-32（`"123456789"` → `"cbf43926"`）と、`file` 正規表現（`^frames/\d{5,}\.(webp|png)$`、`"%05d".format(index)` 一致、`imageFormat` 拡張子一致、シンボリックリンク拒否）を実装する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_crc_and_path.py`
- [x] `S2-3b` `[Assistant可]`（`S2-1` 後。有効 index 集合を引数で受け取るシグネチャのため `S2-3c` を待たずに着手可）: `adjustments.json` ローダ＆厳格バリデータの実装
  - 対象: `stitcher/src/stitcher/adjustments.py`, `stitcher/tests/test_adjustments.py`
  - [session-format.md](session-format.md) の 4 エラー条件（項目番号とペア付きエラー）および `dy >= baseRoi高さ` 警告を実装する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_adjustments.py`
- [x] `S2-3c` `[Assistant可]`（`S2-3a` 後）: セッションフォルダ／単一 ZIP／分割 ZIP ローダの実装
  - 対象: `stitcher/src/stitcher/session_loader.py`, `stitcher/tests/test_session_loader.py`
  - フォルダ・単一 ZIP・500 フレーム分割 ZIP（`part001.zip` からの連番自動検出および複数指定）をホワイトリスト検証付きで読み込み、不完全最終行の警告破棄・CRC 不一致/欠損フレーム判定を行う。
  - [session-format.md](session-format.md) の ZIP 規則（エクスポートマニフェストによるパート不足・余剰・世代混入の検出、ディレクトリエントリ、同名重複、`STORE` 以外の拒否、エントリ／合計サイズ上限、再圧縮 ZIP の拒否）と、`--adjustments` の優先順位を実装する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_session_loader.py`
- [x] `S2-4` `[Main]`（`S2-2`, `S2-3a〜c` 後）: 重なり推定エンジンの実装
  - 対象: `stitcher/src/stitcher/overlap.py`, `stitcher/tests/test_overlap.py`
  - 1/2 粗探索→等倍 ±4px 再評価、1 次/2 次探索窓、輝度＋縦エッジ、横 5 列×縦パッチ低分散除外＋Trimmed Mean SAD、`HIGH`/`LOW`/`FAILED` 判定、`dy ≈ 0` 重複破棄（直前の有効基準フレーム維持）、`i↔i+2` 復旧を実装する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_overlap.py`
- [x] `S2-5` `[Main]`（`S2-4` 後）: `baseRoi` 統合計算・診断 `report.json`・継ぎ目プレビュー画像出力
  - 対象: `stitcher/src/stitcher/assembler.py`, `stitcher/tests/test_assembler.py`
  - 全フレーム（`full` / `captureRoi`）から `baseRoi` 範囲のみを出力対象として統合し（ヘッダ・フッタ除外）、`adjustments.json` 優先適用（`dy == 0` 起点維持、`toIndex > fromIndex` スキップ）、`report.json`（上位候補 `dy`、`adjustmentsSource`、`exitCode` 付き）、`LOW`/`FAILED` 区間の継ぎ目比較プレビュー PNG 出力を実装する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_assembler.py`
- [x] `S2-6` `[Main]`（`S2-5` 後）: スマート改ページ・可変長ページ PDF 順次出力と CLI 実装
  - 対象: `stitcher/src/stitcher/pdf_writer.py`, `stitcher/src/stitcher/cli.py`, `stitcher/tests/test_pdf_and_cli.py`
  - 横幅 `baseRoi` 固定・縦可変長ページのスマート改ページ（目標 3000px、日付区切り孤立防止、1.3 倍延長・強制分割警告）、分割 PNG/WebP 副出力、CLI 引数・終了コード（`0`/`1`/`2`）を実装する。
  - PDF は Pillow の PDF 出力を使わず、外部依存なしの最小 PDF ライターでページごとに書き出して解放し、最後に xref を書く（OOM 防止）。画像は既定で PNG 予測付き `FlateDecode`（可逆）、`--pdf-compression jpeg` で `DCTDecode`（`quality=95`, `subsampling=0`）。
  - 未解決 `FAILED` 時は `-o` を書かず `<stem>.draft.pdf`（未結合の継ぎ目で強制改ページ＋`UNJOINED <from>-><to>` 区切り帯）・`<stem>.report.json`・`<stem>_seams/` を出力する。
  - テスト: 可逆モードで PDF 内の画像ストリームを展開して元のページ画素と完全一致すること、ページ数を 10 と 50 で変えてもピークメモリがほぼ変わらない（差が 1 ページ分の生 RGB サイズ未満）こと、`FAILED` 時に `-o` が作られず `draft.pdf` が作られることを確認する。
  - 完了確認: `.venv/bin/python -m pytest -q stitcher/tests/test_pdf_and_cli.py`
- [x] `S2-7` `[Assistant可]`（`S2-6` 後、`[Main]` レビュー）: 合成データ通し回帰テストの拡充・実行回収
  - 対象: `stitcher/tests/test_regression.py`
  - 動くスタンプ・写真・単色背景での継ぎ目ズレ 0 件、分割 ZIP 入力、`LOW`/`FAILED` 時の `report.json`＋継ぎ目プレビュー出力→`adjustments.json` 再実行での解決、各種不正入力拒否を通しで検証する。
  - 完了確認: `.venv/bin/python -m pytest -q`

## 7. Step 1: `android/` 最小撮影ロガー（Phase 0 結果で表を埋めて着手）

クラス構成は第 3 節で固定済みです。Phase 0 完了時に下表の「確定結果」を埋めるだけで迷わず実装に入れます。

### Phase 0 で確定するパラメータ表

（実測環境：Pixel 7 / Android 17 / API 37 / 1080×2400 / densityDpi 460 / LINE `26.20.0`）

| Phase 0 項目 | 確定対象 | 現状の仮案 | 確定結果 |
| --- | --- | --- | --- |
| `P0-1` | 撮影最短間隔・リトライ設定 | 300→600→1200ms バックオフ、最大 3 回 | **確定**：`delay=400ms` で 10/10 成功（平均 121ms）。`0ms`=1/10、`200ms`=7/10（`errorCode=3`）。既存リトライ維持 |
| `P0-2` | オーバーレイ写り込み対策 | ROI 外配置（必要に応じ撮影直前 `INVISIBLE` 化） | **確定**：表示時 `4761/4761` 写込、`INVISIBLE` 時 `0/4761`。ROI 外配置＋撮影直前 `INVISIBLE` 化を採用 |
| `P0-3` | 輝度最小化の採否 | RGB 変化なしなら検討、変化ありなら不採用 | **確定（採用可）**：目視で暗転確認、`259,200 px`×2 回で `dimMaxChannelDiff=0`（省電力オプション） |
| `P0-4` | 転送の第一経路 | `adb pull` 第一候補、分割対応 ZIP+SAF 必須代替 | **暫定確定**：Debug `adb pull` 成功（`28B / 0.004〜0.009s`）。Release 版は署名鍵導入時に追加確認。ZIP+SAF 必須代替維持 |
| `P0-5` | サイドロード解除手順 | Android 13+ 制限付き設定解除手順の文書化 | **確定**：`adb install` 時は制限なし。直接 APK 導入時の解除案内は継続維持 |
| `P0-6` | 終端ホールド実装方式 | 単一ストローク vs `continueStroke()` 分割 | **確定**：`continueStroke()` 分割（400ms+120ms 保持）。実測 `670〜686px`（5/5 窓内）。単一は `913〜920px`（0/5 窓外） |
| `P0-7` | スワイプ開始座標・速度 | X=50%、ドラッグ 400ms、終端ホールド 120ms | **確定**：写真・リンク・スタンプ上で 5/5 完了・誤爆 0 回 |
| `P0-8` | `settleWaitMs` | 900ms（800〜1000ms） | **確定**：`1300ms` へ引上げ（実測 `1052〜1054ms` でバッジ消滅、`1403ms` 完全静止） |
| `P0-9` | `imageFormat` と保存 I/O 方式 | `WEBP_LOSSLESS`（遅延大なら `PNG`、必要時のみ上限付き非同期 I/O） | **確定**：`WEBP_LOSSLESS`（`quality=50`、`captureRoi` 実測 `103ms / 522KB`。PNG は `204ms / 580KB`） |
| `P0-10` | 画面タイムアウト・自動ロック対策 | オーバーレイ `FLAG_KEEP_SCREEN_ON`（`INVISIBLE` 時に切れるなら WakeLock 等）・一時停止中はロック許容 | **確定**：`INVISIBLE` 時は `FLAG_KEEP_SCREEN_ON` が切れてロックされる。**撮影中のみ `VISIBLE`・完全透明 1×1 px 専用ビューへ `FLAG_KEEP_SCREEN_ON` を常駐**、一時停止時は削除してロック許容 |

### タスク一覧（`P0-0` の共通骨格上に実装）

- [x] `S1-1` `[Main]`: `RoiPrefs` と `OverlayController` 実装（画面比率の初期枠＋開始前オーバーレイの上下 2 本ガイド線ドラッグ調整＋`SharedPreferences` 保存、撮影中の ROI 外停止ボタン＋撮影直前 `INVISIBLE` 化、撮影中のみ `VISIBLE` 透明 1×1 px `FLAG_KEEP_SCREEN_ON` 専用ビュー、再開確認フローティングパネル、省電力輝度最小化オプション）
- [x] `S1-2` `[Main]`: `MainActivity` 実装（アクセシビリティ有効化導線、`P0-5` 解除手順案内、サイレントモード推奨案内、設定 UI、セッション一覧表示）
- [x] `S1-3` `[Main]`: `ScrollDispatcher` 実装（`baseRoi` 高さ 38% の下向きステップスクロール、`continueStroke()` 400ms+120ms 確定方式）
- [x] `S1-4` `[Main]`: `CaptureAccessibilityService` 撮影ループと `takeScreenshot()` リトライ・`settleWaitMs=1300ms`・`WEBP_LOSSLESS q=50`・`HardwareBuffer`/`Bitmap` 確実解放（`use`）・`ACTION_SCREEN_OFF` 停止・ジェスチャ連続失敗停止
- [x] `S1-5` `[Main]`: `FramePersistence` 実装（`session.json` 生成、`*.tmp`→`sync()`→atomic rename→`capture.jsonl` 追記＋`sync()`、CRC-32［`%08x`, `Locale.US`］、先頭 3 枚 `full` / 通常 `captureRoi`）
- [x] `S1-6` `[Main]`: `BottomDetector` とリソース監視実装（`cropRect` 基準 `baseRoi` 中央 70% の 64×128 再利用バッファ MAD < 2.0 が 2 回連続、最大フレーム数［初期 1000・設定変更可］、最大時間、空き容量 1GB 未満、`THERMAL_STATUS_SEVERE` 以上、手動停止 → すべて `event: "pause"`＋`reason`）
- [x] `S1-7` `[Assistant可]`（単体ロジック）＋`[Main]+[Human]`（実機確認）: `ZipExporter`（無圧縮 `STORE`・500 フレーム分割 `part001.zip`…・全パートに `export/partNNN.json`・一時停止中のみ実行＋SAF 保存／共有）実装と、実機 LINE 30 フレーム以上完走テスト（`P0-10` 消灯防止を含む）※Pixel 7 で 35 枚完走（リトライ 0・誤爆 0・消灯なし・`max_frames` 停止）→ 再開 +8 枚（`full` アンカー・`manual_stop`）→ SAF ZIP（約 26.7 MB）→ WSL2 `stitcher`（exit 0・`41/41 HIGH`・11 ページ PDF 目視確認 OK）を完了

## 8. Step 3: 長時間運用・再開・手動微調整（Step 1 + Step 2 統合）

- [x] `S3-1` `[Main]`: Android 再開フロー実装（一時停止中操作禁止の UI 案内、残留 `*.tmp` 削除、不完全最終行切詰め、孤立画像上書き、`resume`［`user_resume` / `crash_recovery`］記録、最下部判定カウンタリセット＋スクロール前 `full` アンカー 1 枚目撮影＆カウント除外）※他アプリ切替停止ガード・`ZipExporter` 単体一時停止検証・自動停止トーストも硬化済み
- [x] `S3-2` `[Main]`: PC 側再開境界照合（`dy ≈ 0` 重複破棄、わずかなずれの自動復帰、`dy < 0` 等の `FAILED` 検出＋継ぎ目プレビュー出力）と `adjustments.json` 手動微調整の再実行確認※Pixel 7 実機再開境界 `34→35→36` での `i→i+2` 自動復旧（`-12 px` ずれ）も確認済み
- [x] `S3-3` `[Human]+[Main]`: 実機数百フレーム完走・分割 ZIP 転送・中断/クラッシュ再開・可変長 PDF 出力の通し検証 ※Pixel 7 実機で `app_switched` 自動停止・`bottom_reached` 自動停止・`am force-stop` 後の `crash_recovery` 再開・`dimScreen` 暗転確認付き 91 枚完走（3 分 19 秒・リトライ 0）・510 枚合成セッションの 2 パート SAF 分割 ZIP → WSL2 `stitcher` 自動連番検出（`509/509 HIGH`・32 ページ PDF）を全件確認済み
