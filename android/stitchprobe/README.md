# stitchprobe（Issue #16 G1・G2 の試作）

`stitcher/` を Chaquopy で Android に組み込み、端末上で PC 版と同じ結果が出るかを確かめる検証用アプリです。撮影アプリ（`:app`）とは別のアプリとして導入されます。**合成データ専用**です。

- 構成：Chaquopy 17.2.0 / Python 3.13 / NumPy 1.26.2 / Pillow 11.0.0（`arm64-v8a` のみ）
- `stitcher/src` を複製せずに参照します。
- Chaquopy 配布の Pillow は WebP に対応していないため、`android_webp.py` で Android の `BitmapFactory` を使って読み込みます。

## ビルド

Windows 側に Python 3.13 が必要です。`py -3.13` で見つからない場合は、`android/local.properties`（Git 対象外）で場所を指定します。

```properties
chaquopy.buildPython=C:/path/to/python.exe
```

```powershell
.\gradlew.bat :stitchprobe:assembleDebug
```

## 実行

1. 合成セッションのフォルダを `sessions/` に入れて tar にし、`adb push` で `/data/local/tmp/` へ送ります。
2. `adb shell run-as io.github.otaskannoy.linechatarchiver.stitchprobe` で、アプリの `files/` に展開します。
3. アプリを起動すると `files/sessions/` をすべて結合し、`files/out/` に PDF・`report.json`・`summary.json`（所要時間と版）を書きます。

### 連続実行と計測（G2）

```powershell
adb.exe shell am start -S -n io.github.otaskannoy.linechatarchiver.stitchprobe/.ProbeActivity --ei minutes 10
```

- `--ei minutes N`：N 分が過ぎるまで `files/sessions/` の結合を繰り返します（実行中の 1 回は終えてから止まります）。指定しなければ各セッションを 1 回ずつ実行します。
- `-S` はアプリを停止してから起動します。起動済みの画面には指定が届かないことがあるため、付けてください。
- 端末のロックを解除してから起動し、終了まで画面を前面のままにします（実行中は自動消灯しません）。
- 発熱状態が SEVERE 以上になると、次の実行を始めずに止まります。

結果は `files/out/` に書きます。

| ファイル | 内容 |
|---|---|
| `summary.json` | 実行ごとの記録（`runs`：セッション名・枚数・秒数・秒/枚・開始からの経過秒・終了コード）、`averageSecondsPerFrame`、`metrics`（発熱・PSS・電池温度の最大値と `VmHWM`）、`stoppedReason`（`completed` / `time_limit` / `thermal_severe` / `error`）。1 回ごとに更新し、異常終了した場合は `running` が残ります |
| `metrics.csv` | 2 秒ごとの経過秒・`currentThermalStatus`・PSS（KB）・電池温度（℃）・充電中か |

```powershell
adb.exe exec-out run-as io.github.otaskannoy.linechatarchiver.stitchprobe cat files/out/summary.json
```

USB 接続中は充電で発熱が増えることがあります。

PC 側では、`stitcher/` で `PYTHONPATH=src` を指定し、`python ../android/stitchprobe/src/main/python/probe.py <sessions> <out>` を実行すると同じ処理になります。
