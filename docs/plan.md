# 実装計画・タスク一覧

[architecture.md](architecture.md)（v0.2）および [session-format.md](session-format.md)（v0.2）に基づく実装ロードマップとタスク一覧です。

## 1. 進め方（2 段階計画）

実機検証（Phase 0）の結果によって Android 側の実装方式や採用パラメータが変わるため、作業を 2 段階に分けて手戻りを最小化します。

- **今すぐ着手可能**
  - **Phase 0**: 実機検証（9 項目）
  - **Step 2 先行**: `samples/` 合成ダミーデータ生成と `stitcher/`（PC 側結合・PDF 出力）の実装（`session-format.md` v0.2 で境界契約が確定済みのため並行着手可）
- **Phase 0 の実測結果を見て詳細を確定**
  - **Step 1**: `android/` 最小撮影ロガーの本実装（方式・パラメータ確定後）
  - **Step 3**: 長時間運用・中断/再開・手動微調整（Step 1 と Step 2 の統合検証）

## 2. マイルストーンと合格条件

| フェーズ | 状態 | 主な成果物 | 合格条件・完了条件 | 依存 |
| --- | --- | --- | --- | --- |
| Phase 0 | 未着手（着手可） | 最小検証プローブ、実測ログ（`devlog-0001.md`） | 9 項目すべての実測値・判断結果を記録し、Step 1 の採用方式・パラメータを確定 | なし |
| Step 2（先行） | 未着手（着手可） | `samples/` 生成器、`stitcher/` CLI・テスト | 合成データで動くスタンプ・写真・単色背景の継ぎ目ズレ 0 件、低信頼度警告、不正入力拒否が全件通る | なし |
| Step 1 | 未着手（Phase 0 待ち） | `android/` 最小撮影ロガー | 実機 LINE で 30 フレーム以上を誤爆・メモリリークなく撮影、最下部で自動一時停止、`adb pull` または ZIP で転送できる | Phase 0 |
| Step 3 | 未着手（Step 1・2 待ち） | 再開フロー・統合確認 | 数百フレーム完走、中断/クラッシュ再開（`full` アンカー＋最下部カウント除外）、`adjustments.json` 手動微調整、PDF 出力が機能する | Step 1, Step 2 |

## 3. Phase 0: 実機検証タスク（今すぐ着手）

### 準備

- [ ] `P0-0`: 検証用最小 Android プローブの準備（最小 `AccessibilityService`、フローティングオーバーレイ、`takeScreenshot()`、`dispatchGesture()`、計測ログ出力。外部 CV ライブラリなし）

### 実機計測（9 項目）

| ID | 項目 | 確認内容 | 判断基準（[architecture.md](architecture.md) 準拠） | 反映先 |
| --- | --- | --- | --- | --- |
| `P0-1` | 最短撮影間隔 | `takeScreenshot()` の実測最短間隔とエラー条件（`INTERVAL_TIME_SHORT` の発生条件・バックオフ） | 1 サイクル約 1.4 秒（400+120+900ms）より十分短い間隔で安定撮影できること | Step 1 撮影ループ |
| `P0-2` | オーバーレイ写り込み | 自アプリ停止ボタン等のオーバーレイが撮影画像に写り込むか | ROI 内へ写り込む場合は `INVISIBLE` 化または ROI 外配置を採用 | Step 1 UI・撮影制御 |
| `P0-3` | 輝度最小化の影響 | `screenBrightness` 最小化でスクリーンショットの RGB 値が変わるか | RGB 値が 1 でも変わるなら不採用 | Step 1 省電力設定 |
| `P0-4` | `adb pull` 可否 | Debug / Release それぞれの `/Android/data/<pkg>/files/` への `adb pull` 可否 | Release で不可なら無圧縮 ZIP＋SAF を第一経路へ格上げ | Step 1 転送方式 |
| `P0-5` | 制限付き設定解除 | Android 13 以降のサイドロード時「制限付き設定」解除手順 | 手順を実機で再現確認し文書化できること | 利用手順ドキュメント |
| `P0-6` | 終端ホールド方式 | 単一ストローク vs `continueStroke()` 分割の慣性抑制・移動量ばらつき | 実測 `dy` がすべて `[plannedDy × 0.75, plannedDy × 1.25]` 内に収まり慣性滑りを抑えられる方式を採用 | Step 1 スクロール制御 |
| `P0-7` | 誤タップ・長押し誤爆 | 画面中央 X=50% 開始での写真・リンク・スタンプ誤タップ、長押しメニュー誤爆 | 誤爆が 1 回でも起きれば開始座標・ドラッグ時間・回避策を見直す | Step 1 ジェスチャ座標 |
| `P0-8` | 日付バッジ・追加読込 | フローティング日付バッジの消滅時間、過去位置付近や下向き撮影中の描画遅延・ジャンプ | 消滅・安定時間が 900ms 超なら `settleWaitMs` を実測＋余裕へ引き上げ | Step 1 待機時間 |
| `P0-9` | WebP / PNG 比較 | `WEBP_LOSSLESS` と `PNG` のエンコード速度・容量比較 | `WEBP_LOSSLESS` の保存遅延が撮影サイクルを圧迫するなら `PNG` を採用 | `imageFormat` 既定値 |

### 記録ルール

- 結果は端末機種・Android 版・LINE 版・検証条件と実測値（数値・成否のみ。実トーク画像・個人情報・アカウント名は記載禁止）を [devlog-0001.md](devlog/devlog-0001.md) に `[FACT]` として記録する。
- 採用値や方式を変更する場合は、ユーザー承認後に `[DECISION]` を記録し、[architecture.md](architecture.md) と本書の「確定結果」欄へ反映する。

## 4. Step 2 先行: `samples/` + `stitcher/` タスク（Phase 0 と並行着手可）

[session-format.md](session-format.md) v0.2 に準拠し、実データなし（合成ダミーのみ）で開発・検証します。

- [ ] `S2-1`: Python 3.11+ プロジェクト基盤整備（`stitcher/pyproject.toml`、`pytest` 実行構成、パッケージ構成）
- [ ] `S2-2`: `samples/` 合成ダミーセッション生成器の作成（`session.json` + `capture.jsonl` + `frames/`）
  - 吹き出し、写真風領域、動くスタンプ模倣（局所変化）、単色背景、中央寄せ日付区切り（高さ 35〜90px 相当）を含む
  - 先頭 3 枚および再開アンカーの `full` と通常 `captureRoi` の混在、意図的な欠損フレーム（`i↔i+2` 復旧用）、重複フレーム（`dy ≈ 0`）を生成可能にする
- [ ] `S2-3`: セッションローダ＆厳格バリデータの実装
  - `session.json` 読み込み（`formatVersion: "0.2"`、`direction: "down"`、`imageFormat` と拡張子の対応）
  - `capture.jsonl` 読み込み（不完全な最終行は警告を出して破棄）
  - `file` パス検証（`^frames/\d{5,}\.(webp|png)$`、`"%05d".format(index)` 一致、`imageFormat` 対応拡張子、シンボリックリンク拒否）
  - ZIP 展開時の Zip Slip 対策（ZIP エントリのシンボリックリンク属性を事前に拒否したうえで、各エントリの相対パスに `..`・絶対パス表現・`\` が含まれないことを字面的に検証し、さらに展開先絶対パスが展開先ディレクトリ配下に収まることを `os.path.commonpath` 等で二重検証して拒否）
  - IEEE CRC-32 検証（エンコード後画像バイト列全体、`format(zlib.crc32(data), "08x")`、テストベクタ `"123456789"` → `"cbf43926"`、不一致・欠損時は欠損フレーム扱い）
  - `adjustments.json` バリデータ（`toIndex <= fromIndex`・`capture.jsonl` 未存在 index・半開区間 `[fromIndex, toIndex)` 重複・非整数/`dy < 0` は該当項目番号とペア付きでエラー停止、`dy >= baseRoi高さ` は警告）
- [ ] `S2-4`: 重なり推定エンジンの実装
  - `dy` 定義式（フレーム `i+1` の `y` 行目 ＝ フレーム `i` の `y + dy` 行目）、`cropRect` 半開区間 `[left, right) × [top, bottom)` に準拠
  - 1/2 縮小粗探索 → 上位 5 極小を等倍 ±4px 再評価
  - 1 次探索窓 `[plannedDy × 0.75, plannedDy × 1.25]` ＋ `[0, 30px]` → 非 HIGH 時は 2 次 `[0, plannedDy × 1.35]`
  - グレースケール輝度＋縦エッジ、横 5 列×縦パッチ（低分散除外）＋上位 20〜25% 棄却 Trimmed Mean SAD
  - 信頼度判定（`HIGH` / `LOW` / `FAILED`、±15px 除外後の 2 位極小マージン）
  - `dy ≈ 0`（±2px かつ高一致）重複破棄、`dy < 0` / 上限超え `FAILED`、LOW/FAILED 時の `i↔i+2` 復旧
- [ ] `S2-5`: `adjustments.json` 優先適用（`dy == 0` は新規行追加なしで起点維持、`toIndex > fromIndex` のスキップ接続）と低信頼度・警告レポート出力
- [ ] `S2-6`: 出力機能の実装
  - 主出力: スマート改ページ PDF（目標高さ約 3000px、前後 -400〜+100px の画素分散最小余白帯探索、直上 35〜90px 中央寄せ日付区切りの孤立防止繰り上げ、余白なし巨大画像は 1.3 倍まで延長後に縦エッジ最小行で強制分割＋警告）
  - 副出力: 分割 PNG / WebP
- [ ] `S2-7`: 合成データ回帰テストの整備
  - 動くスタンプ・写真・単色背景区間で継ぎ目ズレ 0 件、低信頼度箇所に警告が出ること
  - クラッシュ途切れ JSONL、CRC 不一致、不正 `file` パス、シンボリックリンク、Zip Slip、`adjustments.json` の全エラー/警告条件のユニットテスト

## 5. Step 1: `android/` 最小撮影ロガー（Phase 0 結果で詳細確定）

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

### ドラフトタスク（Phase 0 完了後に詳細化・確定）

- [ ] `S1-1`: Kotlin Android プロジェクト初期化（`minSdk 30` / Android 11 以上、外部 CV ライブラリなし、`gradlew` は `.gitattributes` により LF 維持）
- [ ] `S1-2`: `AccessibilityService` とフローティング停止ボタン（ROI 外配置、`FLAG_KEEP_SCREEN_ON`、サイレントモード推奨案内）
- [ ] `S1-3`: `dispatchGesture()` による下向きステップスクロール（`baseRoi` 高さ 38%、Phase 0 確定のホールド方式）
- [ ] `S1-4`: `takeScreenshot()` 撮影・バックオフリトライ・`HardwareBuffer`/`Bitmap` の try-finally（`use`）解放
- [ ] `S1-5`: 永続化パイプライン（`session.json` 初回作成・以降不変、`*.tmp` 書込 → `sync()` → atomic rename → `capture.jsonl` 追記＋`sync()`、IEEE CRC-32 計算［小文字 8 桁ゼロ埋め 16 進数 `%08x`、`Locale.US` 指定］、先頭 3 枚 `full` / 通常 `captureRoi`）
- [ ] `S1-6`: 停止条件判定（`cropRect` 基準で元画面座標の ROI 中央 70% を 64×128 グレースケール化し MAD < 2.0 が 2 回連続［最下部の動くスタンプ等の動的領域を除外する判定（ブロック単位の Trimmed MAD 等）の検討、計算用バッファや縮小用 `Bitmap` の再利用による GC 抑制を考慮］／最大フレーム数［初期 1000・変更可］／最大時間／空き容量 1GB 未満／`THERMAL_STATUS_SEVERE` 以上／手動停止 → すべて `event: "pause"`＋`reason` で記録）
- [ ] `S1-7`: 転送機能（`adb pull` 対応＋無圧縮 ZIP［500 枚分割可］＋SAF 保存／共有）と実機 30 フレーム以上完走テスト

## 6. Step 3: 長時間運用・再開・手動微調整（Step 1 + Step 2 統合）

- [ ] `S3-1`: Android 再開フロー実装（一時停止中は画面に触らない旨の UI 案内、残留 `*.tmp` 削除、不完全最終行切詰め、孤立画像上書き、`resume`［`user_resume` / `crash_recovery`］記録、最下部判定カウンタリセット＋スクロール前 `full` アンカー 1 枚目撮影＆カウント除外）
- [ ] `S3-2`: PC 側再開境界照合（`dy ≈ 0` 重複破棄、わずかなずれの自動復帰、`dy < 0` 等の `FAILED` 検出）と `adjustments.json` 手動微調整の再実行確認
- [ ] `S3-3`: 実機数百フレーム完走・中断/クラッシュ再開・PDF 出力の通し検証
