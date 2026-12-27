# セッションフォーマット v0.2

Android 側の撮影ロガーと PC 側の結合ツールを結ぶ、セッションフォルダの形式です。詳細な設計判断は [architecture.md](architecture.md) を参照してください。

## フォルダ構成

```text
<session_id>/
├─ session.json       # セッション全体メタデータ（作成後は不変）
├─ capture.jsonl      # フレーム記録・イベントログ（追記専用・PC 側からは不変）
├─ adjustments.json   # 手動微調整がある場合のみ。元データとは分離
├─ export/            # ZIP を展開して復元した場合のみ（エクスポートマニフェスト）
│  └─ part001.json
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
- 座標系・矩形: 元画面左上を `(0, 0)` とし、矩形（`baseRoi` / `captureRoi` / `cropRect`）は `{ "left": int, "top": int, "right": int, "bottom": int }`（px 単位、**半開区間 `[left, right) × [top, bottom)`**。`right`・`bottom` は含まない。Android `Rect` および Python スライス `img[top:bottom, left:right]` と一致）
- チェックサム: **標準 CRC-32（IEEE、多項式 `0xEDB88320`）** を **保存した画像ファイルのバイト列全体（エンコード後）** に対して計算し、符号なし 32bit 値をゼロ埋め 8 桁小文字 16 進文字列で表す（エンコード前の画素データではない）。
  - Kotlin（Android）: `java.util.zip.CRC32` で計算し `"%08x".format(crc.value)`
  - Python 3（PC）: `format(zlib.crc32(data), "08x")`
  - テストベクタ: ASCII 文字列 `"123456789"` → `"cbf43926"`
- スクロール方向と `dy` の数式定義: `direction: "down"`（過去 → 最新、下向き）。元画面座標（px）において **「フレーム `i+1` の `y` 行目の内容 ＝ フレーム `i` の `y + dy` 行目の内容」** と定義する（下方向への進行が `dy > 0`）。

## session.json

セッション作成時に一度だけ書き出し、以降は書き換えません。撮影設定（`settleWaitMs` や ROI など）を変更する場合は、既存セッションを上書きせず新しいセッションとして開始します。

```json
{
  "formatVersion": "0.2",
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
- `imageFormat` は `"WEBP_LOSSLESS"` または `"PNG"` です。撮影途中で設定を変更しないため、1 セッション内で拡張子が混ざることはありません。

| `imageFormat` | 拡張子 |
| --- | --- |
| `"WEBP_LOSSLESS"` | `.webp` |
| `"PNG"` | `.png` |

## capture.jsonl

1 行 1 JSON オブジェクトの追記専用ログです。`stitcher/`（PC 側）からは読み取り専用（不変）として扱います。

### 行の種類（`type`）

- **`"frame"`**: 画像ファイルの書き込み完了後にのみ記録する、撮影フレーム 1 枚ごとの記録。最初の 3 枚および再開直後のスクロール前 1 枚目は `"imageType": "full"`、通常フレームは余白付き `"captureRoi"` を保存します。フレームごとに原点が異なるため、`imageType` と `cropRect` は必須です。
  - `status`: `"ok"` | `"retry_ok"`（`"error"` は設けない。リトライ超過等の失敗は `event: "pause"` で記録する）
- **`"event"`**: セッションの開始・一時停止・再開の記録。最下部到達や上限到達、異常停止もすべて再開可能な一時停止（`"pause"`）として記録します。
  - `event`: `"start"` | `"pause"` | `"resume"`

#### `event` ごとの `reason` 値

| `event` | 取りうる `reason` | 意味 |
| --- | --- | --- |
| `"start"` | `null` | セッション初回開始 |
| `"pause"` | `"manual_stop"` | 手動停止ボタンによる一時停止 |
| `"pause"` | `"bottom_reached"` | 最下部検出（低差分が 2 回連続）による一時停止 |
| `"pause"` | `"max_frames"` | 最大フレーム数到達による一時停止 |
| `"pause"` | `"max_duration"` | 最大撮影時間到達による一時停止 |
| `"pause"` | `"low_storage"` | 空き容量 1GB 未満による自動一時停止 |
| `"pause"` | `"thermal_severe"` | 発熱（`THERMAL_STATUS_SEVERE` 以上）による自動一時停止 |
| `"pause"` | `"screenshot_retry_exhausted"` | `takeScreenshot()` リトライ上限超過による一時停止 |
| `"pause"` | `"other"` | その他の停止理由（詳細は `detail` に記載） |
| `"resume"` | `"user_resume"` | 一時停止（`pause` 行あり）からの通常再開 |
| `"resume"` | `"crash_recovery"` | クラッシュ・電源断後に `pause` 行なしで再開 |

※ 以下の例では `index: 1`〜`2`（フル画面フレーム）を省略しています。

```jsonl
{"type": "event", "event": "start", "occurredAt": "2026-12-21T20:30:01+09:00", "lastFrameIndex": null, "reason": null, "detail": null}
{"type": "frame", "index": 0, "file": "frames/00000.webp", "byteSize": 182400, "crc32": "a1b2c3d4", "capturedAt": "2026-12-21T20:30:02+09:00", "status": "ok", "imageType": "full", "cropRect": {"left": 0, "top": 0, "right": 1080, "bottom": 2400}}
{"type": "frame", "index": 3, "file": "frames/00003.webp", "byteSize": 141200, "crc32": "0f1e2d3c", "capturedAt": "2026-12-21T20:30:08+09:00", "status": "retry_ok", "imageType": "captureRoi", "cropRect": {"left": 0, "top": 120, "right": 1080, "bottom": 2220}}
{"type": "event", "event": "pause", "occurredAt": "2026-12-21T20:45:12+09:00", "lastFrameIndex": 3, "reason": "manual_stop", "detail": null}
{"type": "event", "event": "resume", "occurredAt": "2026-12-21T20:46:00+09:00", "lastFrameIndex": 3, "reason": "user_resume", "detail": null}
{"type": "frame", "index": 4, "file": "frames/00004.webp", "byteSize": 183100, "crc32": "9a8b7c6d", "capturedAt": "2026-12-21T20:46:01+09:00", "status": "ok", "imageType": "full", "cropRect": {"left": 0, "top": 0, "right": 1080, "bottom": 2400}}
{"type": "event", "event": "resume", "occurredAt": "2026-12-21T21:00:10+09:00", "lastFrameIndex": 4, "reason": "crash_recovery", "detail": "truncated trailing partial line"}
```

### 書き込み順と電源断・クラッシュ耐性

Android 側は必ず **「一時ファイル（`*.tmp`）へ書き込み → `sync()` → 本名ファイルへ atomic rename → `capture.jsonl` へ 1 行追記＋`sync()`」** の順を守ります。これにより、アプリクラッシュや電源断がどこで起きても、再開時の状態を次のルールで一意に判定できます。

1. `frames/` 内に残留する `*.tmp` ファイル → 再開時に削除する。
2. `capture.jsonl` に行があり画像も正常 → 有効フレーム。
3. `capture.jsonl` に行がない本名画像が存在 → rename 後・JSONL 追記前に止まった孤立ファイル。Android 側は再開時に上書きする。
4. `capture.jsonl` に行があるのに画像が欠損または `crc32` 不一致 → 欠損フレームとして扱い、PC 側は `i↔i+2` 復旧へ回す。
5. `capture.jsonl` の最終行が JSON として不完全 → Android 側は再開時にその行を切り詰めて有効な最終 `index` から再開（`resume` イベントの `reason: "crash_recovery"` を記録）し、PC 側も警告ログを出してその行を破棄する。

### パス検証と ZIP アーカイブ仕様（単一・分割・Zip Slip 対策）

#### `file` パス検証
- `frame` 行の `file` は、`^frames/\d{5,}\.(webp|png)$` に一致する POSIX 相対パスに限定します（絶対パス、`../`、`\`、ドライブ名等は自動的に拒否）。
- 数字部分が `"%05d".format(index)`（Python: `f"{index:05d}"`）と文字列一致し、かつ拡張子が `session.json` の `imageFormat` に対応することを確認します。
- `frames/` または対象画像ファイルがシンボリックリンクである場合、PC 側（`stitcher/`）はエラーで拒否します。

#### ZIP アーカイブ形式（無圧縮・500 フレーム分割対応）
- 圧縮方式は無圧縮（`STORE`）とします（画像は既に WebP / PNG で圧縮済みのため）。
- アーカイブ内のパスはすべてセッションルート直下の相対パス（`session.json`, `capture.jsonl`, `frames/00000.webp` 等）で格納します。
- Android 側の ZIP エクスポートは**一時停止中のみ**許可します（撮影中に書き出すと `capture.jsonl` と画像の内容がずれるため）。
- フレーム数が 500 以下なら単一 ZIP、500 を超える場合は分割 ZIP とします。
- **単一 ZIP**: `<session_id>.zip` に `session.json`、`capture.jsonl`、全 `frames/*`、`export/part001.json`（`partCount: 1`）を格納します。
- **分割 ZIP（500 フレーム単位）**: `<session_id>.part001.zip`, `<session_id>.part002.zip`, ...（3 桁ゼロ埋め・1 始まり）に分割します。パート `N` には index が `[500×(N−1), 500×N)` のフレームを格納します。
  - **`part001.zip`**: `session.json` ＋ `capture.jsonl`（エクスポート時点の全文）＋ 先頭チャンクの `frames/*` ＋ `export/part001.json`
  - **`part002.zip` 以降**: 該当チャンクの `frames/*` ＋ `export/partNNN.json`（`session.json` / `capture.jsonl` は重複格納しない）
  - この構成により、全パートを同一フォルダへ展開するだけで衝突なく元のセッションフォルダが復元できます。また `stitcher/` はセッションフォルダ・単一 ZIP・分割 ZIP（`part001.zip` 指定で同フォルダの連番 `partNNN.zip` を自動検出、または複数パス指定）の直接読み込みに対応します。

#### エクスポートマニフェスト（`export/partNNN.json`）

単一 ZIP・分割 ZIP のすべてのパートに、そのパート自身のマニフェストを 1 つ格納します。古いエクスポートのパートの混入、パートの不足・余剰を検出するために使います。

```json
{
  "formatVersion": "0.2",
  "sessionId": "20261221-sample-001",
  "exportId": "20261221T204600-3f9a1c",
  "exportedAt": "2026-12-21T20:46:00+09:00",
  "partNumber": 2,
  "partCount": 3,
  "frameIndexRange": { "start": 500, "end": 1000 }
}
```

- `exportId`: エクスポートごとに一意の文字列（同じセッションを再エクスポートすると変わる）。
- `frameIndexRange`: このパートが格納するフレーム index の半開区間 `[start, end)`。最終パートの `end` は「`capture.jsonl` の最大 `index` ＋ 1」。
- PC 側（`stitcher/`）は ZIP 入力時、および展開済みフォルダに `export/` がある場合に、次をすべて検証し、違反は入力エラー（終了コード `2`）とします。
  1. 全パートの `sessionId` が一致し、`session.json` の `sessionId` とも一致する。
  2. 全パートの `exportId` と `partCount` が一致する。
  3. `partNumber` が `1`〜`partCount` をちょうど 1 回ずつ網羅する（不足・重複・余剰なし）。パート番号はファイル名ではなくマニフェストで判定する。
  4. 各パートの `frames/*` の index がそのパートの `frameIndexRange` に収まり、全パートの範囲が `[0, 最大 index + 1)` を隙間なく覆う。
- パートがそろっていて、その中で特定フレームの画像だけが欠けている場合は、従来どおり欠損フレームとして扱います（`i↔i+2` 復旧）。パートごと欠けている場合は欠損フレーム扱いにせず、入力エラーとします。

#### ZIP 読み込み・展開時の安全対策（ホワイトリスト方式）
- 読み込み対象は本アプリが生成した ZIP のみです。エクスプローラー等で再圧縮した ZIP（先頭に `<session_id>/` フォルダが付く等）はエラーとし、「展開してセッションフォルダとして指定してください」と案内します。
- ZIP 内のエントリは `^(session\.json|capture\.jsonl|adjustments\.json|export/part\d{3}\.json|frames/\d{5,}\.(webp|png))$` に一致する通常ファイルのみを受け付けます。
- ディレクトリエントリ（名前が `/` で終わるもの）は `frames/` と `export/` のみ無視し、それ以外はエラーとします。
- 同名エントリの重複はエラーとします。
- 圧縮方式が `STORE` 以外のエントリはエラーとします（無圧縮に限定することで、展開時の極端な膨張［ZIP bomb］を防ぐ）。
- サイズ上限: 1 エントリあたり `64 MiB`、1 アーカイブの展開後合計 `2 GiB`（いずれも `StitchConfig` で変更可）。ヘッダ上のサイズで事前に検査し、読み込み時も実バイト数がヘッダ値を超えたら中止します。
- シンボリックリンク属性のエントリ、`..` や絶対パス表現や `\` を含むエントリ、および展開先ディレクトリ配下から外れるパスは展開前にすべてエラーで拒否します（Zip Slip 対策）。

### 再開直後のアンカー撮影

一時停止・クラッシュから再開する際は、最下部判定の連続低差分カウンタをリセットし、**スクロール前に 1 枚目を `imageType: "full"` で撮影**します。この 1 枚目は直前と同一画面になりうるため、Android 側の最下部判定の連続カウントには含めません。

## adjustments.json

手動微調整は、元画像・`session.json`・`capture.jsonl` を書き換えず、別ファイル `adjustments.json` に保存します。再実行時は、自動推定より `adjustments.json` の値を優先します。

- 読み込み元の優先順位: CLI の `--adjustments <path>` を指定した場合はそのファイルのみを使い、セッションフォルダ／ZIP 内の `adjustments.json` は使いません。指定がなければセッションフォルダ／ZIP 内の `adjustments.json` を使います（なければ手動微調整なし）。
- どのファイルを使ったか（または使わなかったか）を標準エラー出力に表示し、`report.json` の `adjustmentsSource` に記録します。

- `fromIndex` / `toIndex` は隣接ペア（`toIndex = fromIndex + 1`）だけでなく、欠損フレームを飛ばしてつなぐペア（`toIndex > fromIndex`、例: `fromIndex + 2`。間のフレームはスキップ扱い）も許容します。

### バリデーションとエラー条件

読み込み時に以下を検証し、違反があれば**該当項目番号（配列インデックス）と `(fromIndex, toIndex)` ペアを含むエラーメッセージ**を出して停止します（暗黙の上書き・無視はしません）。

1. `toIndex <= fromIndex`
2. `fromIndex` または `toIndex` が `capture.jsonl` の有効な `frame` 行に存在しない（結合途中の重複破棄の有無とは独立に、`capture.jsonl` 上の存在で判定）
3. 各 override が覆う半開区間 `[fromIndex, toIndex)` 同士が重なる（同一ペア重複、`20→22` と `21→22`、`20→22` と `20→21` など）。連結点での接続（例: `12→13` と `13→14`、`[12, 13)` と `[13, 14)`）は許容
4. `dy` が整数でない、または `dy < 0`

- `dy >= 0` を許容します。`dy == 0` は「`toIndex` のフレームから新しい行を足さない」ことを意味し、`toIndex` 自体は次のつなぎの起点として残ります（`12→13` に `dy: 0` を指定しつつ `13→14` を続ける指定も有効）。
- `dy >= baseRoi高さ`（`baseRoi.bottom - baseRoi.top`）の場合は 2 枚の間に重なりがなく隙間が生じるため、打ち間違い検知のためエラーではなく**警告**を出します。

```json
{
  "formatVersion": "0.2",
  "updatedAt": "2026-12-21T21:10:00+09:00",
  "overrides": [
    {
      "fromIndex": 12,
      "toIndex": 13,
      "dy": 742,
      "reason": "動くスタンプにより自動推定が LOW となったため手動調整",
      "updatedAt": "2026-12-21T21:10:00+09:00"
    },
    {
      "fromIndex": 20,
      "toIndex": 22,
      "dy": 1460,
      "reason": "フレーム 21 の CRC 不一致による欠損のため 20→22 で接続",
      "updatedAt": "2026-12-21T21:12:00+09:00"
    }
  ]
}
```

## 診断レポート（report.json・PC 側出力）

`stitcher/` は元セッションデータを書き換えず、指定された出力先（`--report <path>`）に結合診断レポートを出力できます。`LOW` / `FAILED` 区間の候補 `dy` を記録し、継ぎ目比較プレビュー画像（`--seam-previews <dir>`）と組み合わせて `adjustments.json` の作成を補助します。

- 未解決の `FAILED` 区間が残った場合（終了コード `1`）は、`--report` / `--seam-previews` の指定がなくても、`-o` で指定した PDF と同じフォルダに `<stem>.report.json` と `<stem>_seams/` を出力します（`<stem>` は `-o` のファイル名から拡張子を除いたもの）。
- `--check-only` を指定した場合は、PDF・`<stem>.draft.pdf`・ページ画像を作らず、診断レポート（`pages: []`, `summary.pageCount: 0`）・継ぎ目比較画像（`seam_XXXXX_YYYYY.png`）に加え、`FAILED` 箇所の各候補 `dy` で実際につないだ確認用画像（`seam_XXXXX_YYYYY_candNN_dyZZZ.png`、`NN` は画像を作れる候補内の 1 始まり順位）を出力します。`-o` は `--check-only` 時のみ省略可能です。
- `--match-cache <path>` を指定すると、照合結果の中間キャッシュ（元セッションデータ外へ保存）を読み書きします。`cacheFormatVersion`・`matchAlgoVersion`・入力／照合設定／実行環境（NumPy・Pillow）の SHA-256 `fingerprint`・`entriesSha256` が一致する場合のみ再利用し、不一致・破損時は警告を出して自動再照合します。
- `adjustmentsSource` は使用した `adjustments.json` のパス（使用しなかった場合は `null`）、`exitCode` は CLI の終了コード（`0` / `1`）です。
- `summary.skippedFrames` は、`i↔i+2` 復旧、再開時の上への戻りの復旧、手動指定で飛ばし、結合に使わなかったフレームの数です（重複・欠損は含みません）。`totalFrames` = `usedFrames` + `dedupFrames` + `missingFrames` + `skippedFrames` が成り立ちます。
- 再開時の上への戻りを復旧したつなぎは、`warnings` に `recovered_by_skip`・`resume_rewind` と、飛ばした各フレームの `skipped_frame:<index>` を記録します。
- `pages[].topPx` / `bottomPx` は全区間を上から順に並べた通し座標、`heightPx` はその差（`bottomPx - topPx`）です。`draft.pdf` の区切り帯の高さは含みません。

```json
{
  "formatVersion": "0.2",
  "sessionId": "20261221-sample-001",
  "generatedAt": "2026-12-21T21:05:00+09:00",
  "adjustmentsSource": null,
  "exitCode": 0,
  "summary": {
    "totalFrames": 35,
    "usedFrames": 33,
    "dedupFrames": 1,
    "missingFrames": 1,
    "manualOverrides": 0,
    "lowConfidenceCount": 1,
    "failedCount": 0,
    "pageCount": 8,
    "skippedFrames": 0
  },
  "transitions": [
    {
      "fromIndex": 12,
      "toIndex": 13,
      "dy": 740,
      "confidence": "LOW",
      "score": 4.82,
      "margin": 0.06,
      "candidates": [
        {"dy": 740, "score": 4.82},
        {"dy": 742, "score": 5.11}
      ],
      "previewFile": "seam_00012_00013.png",
      "warnings": ["low_margin"]
    }
  ],
  "pages": [
    {"pageNumber": 1, "topPx": 0, "bottomPx": 2984, "heightPx": 2984, "forcedBreak": false}
  ]
}
```
