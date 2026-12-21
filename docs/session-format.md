# セッションフォーマット v0.1

Android側の撮影ロガーとPC側の結合ツールを結ぶ、セッションフォルダの形式です。詳細な設計判断は [architecture.md](architecture.md) を参照してください。

## フォルダ構成

```text
<session_id>/
├─ session.json
├─ adjustments.json   # 手動微調整がある場合のみ。元データとは分離
└─ frames/
   ├─ 00000.webp
   ├─ 00001.webp
   └─ ...
```

実際のセッションデータはGitに入れません。

## session.json

セッション全体には、少なくとも次を記録します。

- `formatVersion`
- セッションID、作成日時
- 端末解像度、DPI
- `baseRoi`、`captureRoi`
- ドラッグ開始・終了座標、ドラッグ時間、終端ホールド時間、静止待機時間
- `plannedDy`（`baseRoi` 高さ基準）

各フレームには、少なくとも次を記録します。

- `index`
- `file`
- `byteSize`
- `crc32` または `sha256`
- 撮影時刻、撮影状態
- `imageType`: `full` または `captureRoi`
- `cropRect`: 元画面座標での切り出し範囲（left / top / right / bottom）

最初の3枚はフル画面、通常フレームは余白付き `captureRoi` を保存します。フレームごとに原点が異なるため、`imageType` と `cropRect` は必須です。

## adjustments.json

手動微調整は、元画像や `session.json` を書き換えず、別ファイルに保存します。

- 対象フレーム（indexペア）
- 修正後の `dy`
- 理由
- 更新日時

再実行時は、自動推定より `adjustments.json` の値を優先します。
