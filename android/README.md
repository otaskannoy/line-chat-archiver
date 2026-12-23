# android

Kotlin 製の自動撮影ロガーです。慣性を抑えたステップスクロール、静止待機、`AccessibilityService.takeScreenshot()` による撮影、フレームとメタデータの保存までを担当します。重なり推定や PDF 化は PC 側の `stitcher/` で行います。

現在の段階は **Phase 0（実機検証）** です。撮影ロガー本体（Step 1）は、[実装計画](../docs/plan.md) の計測結果が確定してから実装します。

## 構成

| パッケージ | 内容 |
| --- | --- |
| `io.github.otaskannoy.linechatarchiver` | 本実装でも使う共通骨格（`MainActivity`、`CaptureAccessibilityService`、`RoiPrefs`） |
| `io.github.otaskannoy.linechatarchiver.probe` | Phase 0 専用の隔離パッケージ（`Phase0ProbeController`、`Phase0ProbeLogger`、`Phase0Math`）。Phase 0 完了後に隔離または削除できます |

- `minSdk 30`（Android 11 以上）、`compileSdk` / `targetSdk` 35
- 外部 CV ライブラリ、Compose、AndroidX は使いません
- 単体テストは `app/src/test/`（JVM、JUnit 4）

## ビルドと導入（Windows 側）

ビルドと実機操作は Windows 側で行います（WSL2 側では Gradle を実行しません）。

### Android Studio

1. `<リポジトリルート>\android` を開きます（`<リポジトリルート>` はクローン先のフォルダに読み替えます）。
2. Gradle Sync の完了を待ちます（AGP 9.5.3 / Gradle 9.9.4）。
3. 端末の「開発者向けオプション」で USB デバッグを有効にして接続します。
4. `app` を選び、Run で導入します。

### CLI（PowerShell）

```powershell
cd <リポジトリルート>\android   # クローン先のフォルダに読み替える
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug
adb.exe install -r app\build\outputs\apk\debug\app-debug.apk
```

## アクセシビリティサービスの有効化と「制限付き設定」

Android 13 以降では、サイドロードしたアプリのアクセシビリティサービスを有効にする操作が「制限付き設定」でブロックされることがあります。以下は想定手順です。**`P0-5` で実機確認する予定**で、メーカーや OS バージョンにより画面や項目名が異なる可能性があります。

1. アプリを起動し、「アクセシビリティ設定を開く」からサービスの有効化を試します。
2. 「制限付き設定」のダイアログが出たら閉じます。
3. アプリ情報画面（設定 → アプリ → 本アプリ）を開き、右上の「⋮」→「制限付き設定を許可」を選んで、画面ロックの認証をします。
4. アクセシビリティ設定に戻り、サービスを有効にします。

`adb.exe install` で導入すると制限がかからない場合があります。その場合は、端末に APK をコピーしてファイルアプリから導入し、手順を確認してください。

## ログの取得

構造化ログはタグ `Phase0Probe` に 1 行 1 JSON で出力されます。

```powershell
# 計測前にログを消去
adb.exe logcat -c

# リアルタイム表示（Ctrl+C で終了）
adb.exe logcat -s Phase0Probe

# 計測後にファイルへ保存（リポジトリの外に保存する）
adb.exe logcat -d -s Phase0Probe | Out-File -Encoding utf8 "$env:USERPROFILE\Documents\phase0probe.log"
```

> **注意**: 実際の LINE のキャプチャ画像、トーク内容、個人情報、端末シリアル番号は、Git・開発ログ・外部 LLM に共有しないでください。ログを共有する前に中身を確認してください。`adb.exe devices` の出力にはシリアル番号が含まれます。

## Phase 0 実機計測チェックリスト

判断基準の正本は [設計書](../docs/architecture.md) と [実装計画](../docs/plan.md) です。各項目は計測パネルから実行し、ログと目視結果の両方を記録します。

- [ ] **`P0-1` 最短撮影間隔**: 連続撮影の成否、`errorCode`、`elapsedMs`、実効間隔を確認する。`INTERVAL_TIME_SHORT` が出る条件を調べ、1 サイクル約 1.4 秒より十分短い間隔で安定することを確認する。`elapsedMs` にはメインスレッドで Bitmap をコピーする時間も含まれる（本番も同じ経路）。
- [ ] **`P0-2` オーバーレイ写り込み**: 表示時と `INVISIBLE` 時のマーカー検出数を比べる。ROI 内に写り込む場合は `INVISIBLE` 化または ROI 外配置を採用する。
- [ ] **`P0-3` 輝度最小化の影響**: 通常輝度 2 枚（対照差分 `controlMeanAbsDiff` / `controlMaxChannelDiff`）と最小輝度 1 枚（輝度差分 `dimMeanAbsDiff` / `dimMaxChannelDiff`）で比べる。RGB 値が 1 でも変われば不採用とする。静止した画面で実行する。`FLAG_NOT_FOCUSABLE` のオーバーレイでは `screenBrightness` が無視される可能性があるため、画面が実際に暗くなったことを目視で確認し、暗くならなければその旨を記録する。
- [ ] **`P0-4` `adb pull` 可否**: Debug と Release の両方で確認する（下記コマンド）。Release で不可なら無圧縮 ZIP + SAF を第一経路にする。
- [ ] **`P0-5` 制限付き設定解除**: 上記の手順を実機で再現し、実際の項目名と違いを記録する。OS バージョン・機種名もログで確認する。
- [ ] **`P0-6` 終端ホールド方式**: 単一ストロークと `continueStroke()` 分割を比べる。`dy` がすべて `plannedDy` の 0.75〜1.25 倍に収まり、慣性滑りが少ない方式を選ぶ。
  - 各方式 5 回、交互に計 10 回実行する。
  - 下方向に十分なスクロール余地がある位置から開始する。最下部に達して `dy≈0` になった試行は窓外になる。
  - 動くスタンプのある画面は避ける。
  - 必要に応じて複数回実行し、結果を集計する。
- [ ] **`P0-7` 誤タップ・長押し誤爆**: X=50% 開始、ドラッグ 400ms、終端ホールド 120ms で、写真・リンク・スタンプの上からスクロールする。誤爆が 1 回でもあれば条件を見直す。
- [ ] **`P0-8` 日付バッジ・追加読込**: スクロール後 0〜1500ms の差分から静止時刻を調べる。過去位置付近の読込遅延やジャンプも目視する。900ms を超える場合は `settleWaitMs` を引き上げる。
- [ ] **`P0-9` WebP / PNG 比較**: `full`（全画面）と本番相当の `captureRoi` 切り出しの両方を、`WEBP_LOSSLESS`（`quality` 0 / 50 / 100）と `PNG` で計測し、エンコード時間とバイト数を比べる。ウォームアップの影響は `runsMs`（各回の時間）で切り分ける。WebP の遅延が撮影サイクルを圧迫するなら PNG を採用する。
- [ ] **`P0-10` 画面タイムアウト・自動ロック防止（Issue #5）**: 下記の手順で確認する。

### `P0-10` の手順

パネルの `INVIS` ボタンには 3 つのモードがあります。Issue #5 は、一時的な `INVISIBLE` と常時 `INVISIBLE` の両方で確認します。

| モード | 動作 |
| --- | --- |
| `なし` | パネルを表示したままにする |
| `150ms` | 撮影周期（約 1.4 秒）を模して、150ms だけ `INVISIBLE` にすることを繰り返す |
| `常時60s` | パネルを `INVISIBLE` のままにする。停止ボタンは押せず、60 秒で自動終了して可視に戻る |

1. 端末の画面タイムアウトを最短（例: 30 秒）にします。
2. 充電中に画面を消さない設定（開発者向けオプションの「スリープモードにしない」）は OFF にします。USB ケーブルは外すと確実です。
3. `KEEP_ON=有`、`INVIS=なし` で開始し、端末に触れずにタイムアウト時間を超えて待ちます。消灯・ロックされないことを確認して停止します。
4. `INVIS=150ms` に切り替えて開始し、同じ確認をして停止します。
5. `INVIS=常時60s` に切り替えて開始し、端末に触れずに自動終了（60 秒）まで待ちます。途中で消灯・ロックされないか、終了後にパネルが再表示されるかを確認します。
6. 停止（一時停止相当）した状態で待ち、自動ロックされることを確認します。ロック解除後に操作を再開できることも確認します。
7. モードごとに、目視結果とログの `isInteractive` / `isKeyguardLocked` / 経過秒数を記録します。消灯・復帰は `broadcast` イベントにも記録されます。`deltaMs` が 5 秒より大きく空いた場合は、端末がスリープしていた可能性があります。効かない場合は WakeLock などを検討します。

終わったら、画面タイムアウトと開発者向けオプションを元の設定に戻してください。

## `P0-4` 確認コマンド

アプリの確認用ボタンで `probe_adb_test.txt` を、計測パネルの `P0-4` で `probe_service_test.txt` を書き出してから、PC 側で取得します。

```powershell
adb.exe pull /sdcard/Android/data/io.github.otaskannoy.linechatarchiver/files/probe_adb_test.txt "$env:USERPROFILE\Documents\"
adb.exe pull /sdcard/Android/data/io.github.otaskannoy.linechatarchiver/files/probe_service_test.txt "$env:USERPROFILE\Documents\"
```

Release の確認には署名済み APK が必要です（現在の Gradle 設定には署名設定がありません）。Android Studio の「Generate Signed App Bundle / APK」で作成し、キーストアはリポジトリの外に保管してください。Debug 版と署名が異なるため、先に `adb.exe uninstall io.github.otaskannoy.linechatarchiver` が必要です（アプリのファイルも削除されます）。
