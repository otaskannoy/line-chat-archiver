# セッションフォーマット v0.1

Android 側の撮影ロガーと PC 側の結合ツールを結ぶ、セッションフォルダの形式です。詳細な設計判断は [architecture.md](architecture.md) を参照してください。

## フォルダ構成

```text
<session_id>/
├─ session.json       # セッション全体メタデータ（作成後は不変）
├─ capture.jsonl      # フレーム記録・イベントログ（追記専用・PC 側からは不変）
├─ adjustments.json   # 手動微調整がある場合のみ。元データとは分離
└─ frames/
   ├─ 00000.webp
   ├─ 00001.webp
   └─ ...
```

実際のセッションデータは Git に入れません（テスト用の合成データのみ `samples/` に置きます）。

## 共通規約

- キー命名規則: `camelCase`
- 文字コード: UTF-8
- 時刻: ISO-8601（タイムゾーン付き、例: `2026-12-21T20:30:00+09:00`）
- 座標系: 元画面左上を `(0, 0)` とし、矩形は `{ "left": int, "top": int, "right": int, "bottom": int }`（px 単位）
- チェックサム: `crc32`（8 桁小文字 16 進文字列）
- スクロール方向: `direction: "down"`（過去 → 最新、下向き。`dy > 0` を下方向への進行とする）

## session.json

セッション作成時に一度だけ書き出し、以降は書き換えません。

```json
{
  "formatVersion": "0.1",
  "sessionId": "20261221-sample-001",
  "createdAt": "2026-12-21T20:30:00+09:00",
  "direction": "down",
  "device": {
    "widthPx": 1080,
    "heightPx": 2400,
    "densityDpi": 420
  },
  "baseRoi": {
    "left": 0,
    "top": 240,
    "right": 1080,
    "bottom": 2160
  },
  "captureRoi": {
    "left": 0,
    "top": 120,
    "right": 1080,
    "bottom": 2220
  },
  "scroll": {
    "startX": 540,
    "startY": 1600,
    "endX": 540,
    "endY": 870,
    "dragDurationMs": 400,
    "holdDurationMs": 120,
    "settleWaitMs": 900,
    "plannedDy": 730
  },
  "imageFormat": "WEBP_LOSSLESS"
}
```

- `plannedDy` は `baseRoi` 高さ（`bottom - top`）基準の正の値です。
- `scroll.holdDurationMs` は終端ホールド時間、`scroll.settleWaitMs` は静止待機時間です。
- `imageFormat` は `"WEBP_LOSSLESS"` または `"PNG"` です。

## capture.jsonl

1 行 1 JSON オブジェクトの追記専用ログです。`stitcher/`（PC 側）からは読み取り専用（不変）として扱います。

### 行の種類（`type`）

- **`"frame"`**: 撮影したフレーム 1 枚ごとの記録。最初の 3 枚は `"imageType": "full"`、通常フレームは余白付き `"captureRoi"` を保存します。フレームごとに原点が異なるため、`imageType` と `cropRect` は必須です。
  - `status`: `"ok"` | `"retry_ok"` | `"error"`
- **`"event"`**: 開始・一時停止・再開・完了・エラーなどのセッションイベント記録。
  - `event`: `"start"` | `"pause"` | `"resume"` | `"complete"` | `"error"`

```jsonl
{"type": "event", "event": "start", "occurredAt": "2026-12-21T20:30:01+09:00", "lastFrameIndex": null, "reason": null, "detail": null}
{"type": "frame", "index": 0, "file": "frames/00000.webp", "byteSize": 182400, "crc32": "a1b2c3d4", "capturedAt": "2026-12-21T20:30:02+09:00", "status": "ok", "imageType": "full", "cropRect": {"left": 0, "top": 0, "right": 1080, "bottom": 2400}}
{"type": "frame", "index": 3, "file": "frames/00003.webp", "byteSize": 141200, "crc32": "0f1e2d3c", "capturedAt": "2026-12-21T20:30:08+09:00", "status": "retry_ok", "imageType": "captureRoi", "cropRect": {"left": 0, "top": 120, "right": 1080, "bottom": 2220}}
{"type": "event", "event": "pause", "occurredAt": "2026-12-21T20:45:12+09:00", "lastFrameIndex": 3, "reason": "manual_stop", "detail": null}
{"type": "event", "event": "resume", "occurredAt": "2026-12-21T20:46:00+09:00", "lastFrameIndex": 3, "reason": "user_resume", "detail": null}
```

### 書き込み順とクラッシュ耐性

Android 側は必ず **「画像ファイルの書き込み完了 → `capture.jsonl` に 1 行追記」** の順を守ります。これにより、クラッシュ時の状態を次の 3 パターンで一意に判定できます。

1. `capture.jsonl` に行があり画像も正常 → 有効フレーム。
2. `capture.jsonl` に行がない画像が存在 → 追記前のクラッシュによる孤立ファイル。Android 側は再開時に上書きする。
3. `capture.jsonl` に行があるのに画像が欠損または `crc32` 不一致 → 欠損フレームとして扱い、PC 側は `i↔i+2` 復旧へ回す。

また、`capture.jsonl` の最終行が JSON として不完全な場合（追記途中のクラッシュ）、Android 側は再開時にその行を切り詰めて有効な最終 `index` から再開し、PC 側も警告ログを出してその行を破棄します。

## adjustments.json

手動微調整は、元画像・`session.json`・`capture.jsonl` を書き換えず、別ファイル `adjustments.json` に保存します。再実行時は、自動推定より `adjustments.json` の値を優先します。

```json
{
  "formatVersion": "0.1",
  "updatedAt": "2026-12-21T21:10:00+09:00",
  "overrides": [
    {
      "fromIndex": 12,
      "toIndex": 13,
      "dy": 742,
      "reason": "動くスタンプにより自動推定が LOW となったため手動調整",
      "updatedAt": "2026-12-21T21:10:00+09:00"
    }
  ]
}
```
