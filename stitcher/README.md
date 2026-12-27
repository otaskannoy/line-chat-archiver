# stitcher

Android 側（`android/`）が保存した撮影セッションを読み込み、フレーム間の重なり推定、欠損時の `i↔i+2` 自動復旧、手動微調整、スマート改ページ PDF・分割画像出力を行う PC 側ツールです。

現在の状態は **v1 完成** です（単体テスト `519 passed`）。

## 厳守原則

- 元画像・`session.json`・`capture.jsonl` は読み取り専用として扱い、書き換えません。
- 手動微調整は別ファイル `adjustments.json` に分けて保存します。
- 実画像やトーク内容を外部へ送信しません（ローカル完結）。

## 動作環境・セットアップ

実行・テストは **WSL2 側**（リポジトリ直下の `.venv`、Python 3.11 以上）で行います。実行依存は `numpy` と `Pillow` のみ、開発依存は `pytest` です。

```bash
# リポジトリ直下で実行
.venv/bin/python -m pip install -e "./stitcher[dev]"
```

## CLI の使い方

```bash
.venv/bin/python -m stitcher <input_path> [extra_part_zips...] \
  [-o output.pdf] \
  [--check-only] \
  [--match-cache cache.json] \
  [--adjustments adjustments.json] \
  [--report report.json] \
  [--seam-previews preview_dir] \
  [--pages-dir pages_dir] \
  [--pages-format webp|png] \
  [--pdf-compression lossless|jpeg]
```

- `<input_path>`: セッションフォルダ、単一 `<session_id>.zip`、または分割 ZIP の先頭 `<session_id>.part001.zip` を指定します。分割 ZIP は同じフォルダの連番 `part002.zip`... を自動検出します（`extra_part_zips` で明示指定も可能）。
- `-o`: 出力 PDF のパス（`--check-only` 指定時のみ省略可能）。
- `--check-only`: PDF・`draft.pdf`・ページ画像を作らず、全継ぎ目の照合・診断レポート・`FAILED` 箇所の候補 `dy` 別つなぎ確認画像・照合キャッシュのみ出力します（`--pages-dir` との併用不可）。`-o` を併用した場合は `--report` / `--seam-previews` 未指定時に `<stem>.report.json`・`<stem>_seams/` を既定とします。
- `--match-cache`: 照合結果キャッシュ（JSON）の読込・保存先。入力画像（サイズ・CRC・欠損）・照合設定・処理版・実行環境（NumPy / Pillow の版）・内容ハッシュ（`entriesSha256`）が一致するときのみ再利用し、PDF 出力設定や `adjustments.json` を変えても再照合しません。元セッションフォルダには置かず出力フォルダ側へ保存します。
- `--adjustments`: 指定時はそのファイルのみを使用し、セッション内・ZIP 内の `adjustments.json` は使いません。
- `--report`: 診断レポート（JSON）の出力先。
- `--seam-previews`: `LOW` / `FAILED` 区間の継ぎ目比較プレビュー画像（PNG）の出力先フォルダ。`--check-only` 時は `FAILED` 箇所について、候補 `dy` ごとに実際につないだ確認画像（`seam_XXXXX_YYYYY_candNN_dyZZZ.png`）も出力します。
- `--pages-dir` / `--pages-format`: ページ画像の個別出力先と形式（既定: `webp`）。
- `--pdf-compression`: PDF 埋め込み画像の圧縮方式（既定: `lossless`、`jpeg` は共有向け高画質）。

### 推奨の 2 段階手順（事前チェック → 調整 → PDF 作成）

```bash
# 1. PDF を作らずに全継ぎ目をチェックし、照合キャッシュと候補別つなぎ画像を出力
.venv/bin/python -m stitcher <input_path> -o out/chat.pdf \
  --check-only --match-cache out/match_cache.json

# 2. 未結合があれば out/chat_seams/ の候補画像を確認して out/adjustments.json を作成し、
#    キャッシュを再利用して（再照合なしで）PDF を作成
.venv/bin/python -m stitcher <input_path> -o out/chat.pdf \
  --match-cache out/match_cache.json --adjustments out/adjustments.json
```

### 終了コード

| コード | 意味 |
| --- | --- |
| `0` | 正常完了（`LOW` 区間のみ残る場合も `0`、警告を出力） |
| `1` | 未解決の `FAILED` 区間が残存（`-o` の PDF は書かず、`<stem>.draft.pdf`・`<stem>.report.json`・`<stem>_seams/` を出力） |
| `2` | 入力・スキーマ・パス・ZIP マニフェスト・入出力エラー |

## モジュール構成（`src/stitcher/`）

| ファイル | 役割 |
| --- | --- |
| `config.py` | アルゴリズム定数・`StitchConfig` データクラス（最小余白高さ `break_min_gap_px` 等） |
| `models.py` | 共有データクラスと例外階層 |
| `crc_and_path.py` | IEEE CRC-32 計算・検証、パス正規表現・拡張子・シンボリックリンク検証 |
| `adjustments.py` | `adjustments.json` 読込と厳格バリデータ |
| `session_loader.py` | フォルダ／単一 ZIP／分割 ZIP のホワイトリスト読込とメタデータ解析 |
| `synthetic.py` | 固定 seed の合成ダミーセッション生成器（テスト用） |
| `overlap.py` | 重なり推定、`dy ≈ 0` 重複破棄、`i↔i+2` 復旧、撮影再開をまたぐ照合 |
| `match_cache.py` | 照合結果キャッシュ（SHA-256 フィンガープリント・`entriesSha256` 整合検証・原子的保存） |
| `assembler.py` | `baseRoi` 統一切り出し（重なり中央切り替え）、手動指定統合、診断レポート・継ぎ目／候補別プレビュー生成 |
| `pdf_writer.py` | スマート改ページ判定、縦可変長ページの順次レンダリング PDF 書き出し、分割画像出力 |
| `cli.py` | CLI 引数解析・実行・終了コード変換 |
| `__main__.py` | `python -m stitcher` エントリポイント |

## テスト実行

```bash
# リポジトリ直下で実行
.venv/bin/python -m pytest
```

仕様・形式の詳細は [docs/architecture.md](../docs/architecture.md) および [docs/session-format.md](../docs/session-format.md) を参照してください。
