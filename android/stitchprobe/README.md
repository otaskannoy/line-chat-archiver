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

PC 側では、`stitcher/` で `PYTHONPATH=src` を指定し、`python ../android/stitchprobe/src/main/python/probe.py <sessions> <out>` を実行すると同じ処理になります。
