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

1. `C:\Users\plk\Git\line-chat-archiver\android` を開きます。
2. Gradle Sync の完了を待ちます（AGP 9.5.3 / Gradle 9.9.4）。
3. 端末の「開発者向けオプション」で USB デバッグを有効にして接続します。
4. `app` を選び、Run で導入します。

### CLI（PowerShell）

```powershell
cd C:\Users\plk\Git\line-chat-archiver\android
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

- [ ] **`P0-1` 最短撮影間隔**: 連続撮影の成否、`errorCode`、`elapsedMs`、実効間隔を確認する。`INTERVAL_TIME_SHORT` が出る条件を調べ、1 サイクル約 1.4 秒より十分短い間隔で安定することを確認する。
- [ ] **`P0-2` オーバーレイ写り込み**: 表示時と `INVISIBLE` 時のマーカー検出数を比べる。ROI 内に写り込む場合は `INVISIBLE` 化または ROI 外配置を採用する。
- [ ] **`P0-3` 輝度最小化の影響**: 通常輝度 2 枚（対照差分 `controlMeanAbsDiff` / `controlMaxChannelDiff`）と最小輝度 1 枚（輝度差分 `dimMeanAbsDiff` / `dimMaxChannelDiff`）で比べる。RGB 値が 1 でも変われば不採用とする。静止した画面で実行する。
- [ ] **`P0-4` `adb pull` 可否**: Debug と Release の両方で確認する（下記コマンド）。Release で不可なら無圧縮 ZIP + SAF を第一経路にする。
- [ ] **`P0-5` 制限付き設定解除**: 上記の手順を実機で再現し、実際の項目名と違いを記録する。OS バージョン・機種名もログで確認する。
- [ ] **`P0-6` 終端ホールド方式**: 単一ストロークと `continueStroke()` 分割を比べる。`dy` がすべて `plannedDy` の 0.75〜1.25 倍に収まり、慣性滑りが少ない方式を選ぶ。
- [ ] **`P0-7` 誤タップ・長押し誤爆**: X=50% 開始、ドラッグ 400ms、終端ホールド 120ms で、写真・リンク・スタンプの上からスクロールする。誤爆が 1 回でもあれば条件を見直す。
- [ ] **`P0-8` 日付バッジ・追加読込**: スクロール後 0〜1500ms の差分から静止時刻を調べる。過去位置付近の読込遅延やジャンプも目視する。900ms を超える場合は `settleWaitMs` を引き上げる。
- [ ] **`P0-9` WebP / PNG 比較**: `WEBP_LOSSLESS`（`quality` 0 / 50 / 100）と `PNG` のエンコード時間とバイト数を比べる。WebP の遅延が撮影サイクルを圧迫するなら PNG を採用する。
- [ ] **`P0-10` 画面タイムアウト・自動ロック防止（Issue #5）**: 下記の手順で確認する。

### `P0-10` の手順

1. 端末の画面タイムアウトを最短（例: 30 秒）にします。
2. 充電中に画面を消さない設定（開発者向けオプションの「スリープモードにしない」）は OFF にします。USB ケーブルは外すと確実です。
3. `FLAG_KEEP_SCREEN_ON` ありで開始し、端末に触れずにタイムアウト時間を超えて待ちます。消灯・ロックされないことを確認します。
4. `INVISIBLE` 切替（150ms 周期）を有効にして、同じ確認をします。
5. 停止（一時停止相当）し、自動ロックされることを確認します。ロック解除後に操作を再開できることも確認します。
6. ログの `isInteractive` / `isKeyguardLocked` / 経過秒数を記録します。効かない場合は WakeLock などを検討します。

終わったら、画面タイムアウトと開発者向けオプションを元の設定に戻してください。

## `P0-4` 確認コマンド

アプリの確認用ボタンで `probe_adb_test.txt` を、計測パネルの `P0-4` で `probe_service_test.txt` を書き出してから、PC 側で取得します。

```powershell
adb.exe pull /sdcard/Android/data/io.github.otaskannoy.linechatarchiver/files/probe_adb_test.txt "$env:USERPROFILE\Documents\"
adb.exe pull /sdcard/Android/data/io.github.otaskannoy.linechatarchiver/files/probe_service_test.txt "$env:USERPROFILE\Documents\"
```

Release の確認には署名済み APK が必要です（現在の Gradle 設定には署名設定がありません）。Android Studio の「Generate Signed App Bundle / APK」で作成し、キーストアはリポジトリの外に保管してください。Debug 版と署名が異なるため、先に `adb.exe uninstall io.github.otaskannoy.linechatarchiver` が必要です（アプリのファイルも削除されます）。
