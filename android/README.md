# android

Kotlin 製の自動撮影ロガーです。慣性を抑えたステップスクロール、静止待機、`AccessibilityService.takeScreenshot()` による撮影、フレームとメタデータの保存、分割 ZIP での SAF 書き出しまでを担当します。重なり推定と PDF 化は `stitcher/`（Python）が担当し、PC のほか、Chaquopy で組み込んだアプリ内でも実行できます。

現在の状態は **v1 完成** です（Pixel 7 / Android 17 / LINE `26.20.0` で実機通し検証済み、単体テスト `92 passed`）。

## パッケージ・クラス構成

| パッケージ / クラス | 内容 |
| --- | --- |
| **`io.github.otaskannoy.linechatarchiver`** | 本実装パッケージ |
| `MainActivity` | アクセシビリティ有効案内・制限付き設定解除ガイド・サイレントモード案内・設定画面・保存済みセッション一覧と再開／ZIP 保存導線 |
| `RoiPrefs` | `baseRoi` 上下位置比率、上限枚数（既定 `1000`）、画面暗転（`dimScreen`）設定の保持 |
| `OverlayController` | 開始前案内パネル、上下 2 本の赤いガイド線（`baseRoi`）ドラッグ調整、再開確認パネル、撮影中停止ボタン、画面暗転・消灯防止 |
| `CaptureAccessibilityService` | `AccessibilityService` 本体（撮影ループ、画面消灯・別アプリ切替ガード、自動一時停止・再開統括） |
| `ScrollDispatcher` | `dispatchGesture()` による下向きステップスクロール＋終端ホールド |
| `FramePersistence` | `session.json` 生成、`*.tmp` 書込→`sync()`→atomic rename→`capture.jsonl` 追記＋`sync()`、CRC-32、再開時リカバリ |
| `BottomDetector` | `baseRoi` 中央領域のグレースケール MAD による最下部到達判定（再開アンカー除外対応） |
| `ResourceMonitor` | 空き容量・発熱・上限枚数・連続時間上限の評価 |
| `ZipExporter` | 一時停止中セッションの無圧縮（`STORE`）ZIP 生成・500 枚自動分割・マニフェスト出力・SAF 保存 |
| `StitchService` / `StitchStatus` | 別プロセス `:stitch` での事前チェック＋結合、進捗通知、「ダウンロード」への PDF 保存、画面への状態の受け渡し |
| `SeamAdjustmentStore` / `SeamPreviewRenderer` / `SeamAdjustActivity` | 事前チェック結果（未結合候補画像）の読込、手動 `dy` プレビュー描画、調整画面と `adjustments.json` の保存・リセット |
| `app/src/main/python/` | `stitcher` を呼ぶ入口（`stitch_job.py`）と WebP 読み込みの補完（`android_webp.py`） |
| **`io.github.otaskannoy.linechatarchiver.probe`** | Phase 0 実機検証用の隔離パッケージ（検証完了済み・参考用） |

- `minSdk 30`（Android 11 以上）、`compileSdk` / `targetSdk` 35
- 外部 CV ライブラリ、Compose、AndroidX は使いません
- PDF 作成のため Chaquopy（Python 3.13、NumPy、Pillow）を同梱します。対象は `arm64-v8a` のみ、PDF 作成は Android 15 以上です
- ビルドには Python 3.13 が必要です。自動検出されない場合は `local.properties` の `chaquopy.buildPython` に `python.exe` のパスを書きます
- 単体テストは `app/src/test/`（JVM、JUnit 4）

## ビルドと導入（Windows 側）

ビルドと実機操作は Windows 側で行います（WSL2 側では Gradle を実行しません）。

### Android Studio

1. `<リポジトリルート>\android` を開きます。
2. Gradle Sync の完了を待ちます（AGP 9.5.3 / Gradle 9.9.4）。
3. 端末の「開発者向けオプション」で USB デバッグを有効にして接続します。
4. `app` を選び、Run で導入します。

### CLI（PowerShell）

```powershell
cd <リポジトリルート>\android
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug
adb.exe install -r app\build\outputs\apk\debug\app-debug.apk
```

## 初回セットアップ

### アクセシビリティサービスの有効化と「制限付き設定」

Android 13 以降では、サイドロードしたアプリのアクセシビリティサービス有効化が「制限付き設定」でブロックされることがあります。

1. アプリを起動し、「アクセシビリティ設定を開く」から有効化を試します。
2. 「制限付き設定」が出たら閉じ、アプリ情報画面（設定 → アプリ → 本アプリ）を開きます。
3. 右上の「⋮」→「制限付き設定を許可」を選び、画面ロックの認証をします。
4. アクセシビリティ設定に戻り、本サービスを有効にします。

※ 撮影中の別アプリ切替検知では、`TYPE_WINDOW_STATE_CHANGED` のパッケージ識別名とクラス名を、端末内での切替判定とウィンドウ種別の固定分類（`activity` / `dialog` / `popup` / `other`）にだけ使います。画面テキストの読み取りや、パッケージ名・クラス名のログ記録は行いません。停止時の診断ログ（`LcaDiag`）に残すのは、全画面かどうか・固定分類・既定のホームアプリかどうか・開始または再開からの経過秒・枚数だけです。

### 撮影前の推奨設定（サイレントモード・Pixel の提案ポップアップ対策）

- 撮影中に通知バナーが写り込まないよう、撮影前はサイレントモード（Do Not Disturb）の有効化を推奨します。過去の写真やスタンプの読み込み抜けを防ぐため、基本は機内モードではなく通信オンのままを推奨します。
- Pixel 端末では「マジックサジェスト（Magic Cue）」のオフを推奨します（必要に応じて「ライブ翻訳」もオフ）。非全画面の提案ポップアップが出ると、別アプリ切替検知（`app_switched`）で一時停止したり、画像に写り込んだりする原因になります。

## 撮影・再開・エクスポートの流れ

1. **新規撮影**: アプリで「新規撮影開始」を押して LINE へ切り替えます。保存したい過去位置を開いてから、フローティング案内パネルの「範囲を調整」を押し、上下 2 本の赤線（`baseRoi`）を合わせて撮影を開始します。
2. **省電力オプション**: 設定で「撮影中に画面を暗くする」（`dimScreen`）を ON にすると、撮影中の輝度を下げて発熱・バッテリー消費を抑えられます（`FLAG_KEEP_SCREEN_ON` により自動消灯・ロックは抑制）。
3. **自動一時停止条件**: 次のいずれかで自動的に一時停止します。
   - 手動停止（ROI 外の停止ボタン）
   - 最下部到達（`bottom_reached`）
   - 別アプリ／ホーム画面への切替（`app_switched` ※ Pixel のマジックサジェストやライブ翻訳の非全画面ポップアップでも発動し得ます。Android 17 ではバックグラウンドのトーストが抑制される場合があります）
   - 画面消灯（`screen_off`）
   - 上限枚数（`max_frames`、既定 `1000` 枚。開始・再開ごとにリセット）
   - 連続時間上限（`max_duration`、既定 60 分。設定画面で最長 24 時間まで変更可。開始・再開ごとにリセット）
   - 空き容量 1 GiB 未満（`low_storage`）
   - 強い発熱（`thermal_severe`）
4. **再開・クラッシュ復旧**: 一時停止中のセッションは一覧の「再開」から続きを撮影できます。強制終了等で `pause` が記録されていないセッションも「再開」→ 停止の操作で安全に復帰できます。
5. **PDF 作成（端末内）**: 一時停止中のセッションで「PDF にする」を押すと、まず PDF を作らずに全継ぎ目を事前チェックします。つながらない箇所がなければそのまま照合キャッシュを再利用して PDF を「ダウンロード」へ保存します。未結合の箇所があれば「継ぎ目を確認・調整する」から候補画像（または手動 `dy` 調整＋確認画像）を選び、調整内容を `filesDir/stitch_sessions/<sessionId>/adjustments.json`（元セッション不変・ZIP 非同梱）へ保存してから PDF を作成できます。必要に応じて「未結合のまま PDF を作る」や「継ぎ目の調整をやり直す」（調整だけを消してキャッシュは保持）も選べます。
6. **PC への取り出し**: 一時停止中（末尾が `pause` の状態）のみ、アプリ内の「ZIP 保存」で無圧縮 ZIP（500 枚ごとに `part001.zip`, `part002.zip`... 自動分割・SAF 保存）を実行できます。Debug ビルド時は `adb.exe pull` での直接取り出しも可能です。
7. **不要セッションの削除**: 撮影・結合・ZIP 保存・削除処理がどれも動いていないとき、保存済みセッションの各行の「削除」から個別に削除できます（クラッシュ中断セッションも対象。確認ダイアログでセッション ID・作成日時・停止理由・枚数・容量・PDF 保存状況を表示）。削除時は `sessions_trash/` へ退避してから消去し、非結合時は `stitch_work/` も掃除します。「ダウンロード」の完成 PDF と保存済み ZIP は削除対象外です（残ります）。一覧に出ない破損フォルダは対象外です。

> **注意**: 実際の LINE のキャプチャ画像、トーク内容、個人情報、端末シリアル番号は、Git・開発ログ・外部 LLM に共有しないでください。`adb.exe devices` の出力にはシリアル番号が含まれます。

## Phase 0 検証機能（参考）

実機検証（`P0-1`〜`P0-10`）はすべて完了済みです。計測パッケージ `io.github.otaskannoy.linechatarchiver.probe` および `Phase0Probe` ログ出力は参考用として残しています。

- 設計仕様・確定値: [docs/architecture.md](../docs/architecture.md)
- 実装計画・マイルストーン: [docs/plan.md](../docs/plan.md)
- Phase 0 実測記録: [docs/devlog/devlog-0001.md](../docs/devlog/devlog-0001.md#user-20261223-p0done)
