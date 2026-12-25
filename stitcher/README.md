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
  -o output.pdf \
  [--adjustments adjustments.json] \
  [--report report.json] \
  [--seam-previews preview_dir] \
  [--pages-dir pages_dir] \
  [--pages-format webp|png] \
  [--pdf-compression lossless|jpeg]
```

- `<input_path>`: セッションフォルダ、単一 `<session_id>.zip`、または分割 ZIP の先頭 `<session_id>.part001.zip` を指定します。分割 ZIP は同じフォルダの連番 `part002.zip`... を自動検出します（`extra_part_zips` で明示指定も可能）。
- `--adjustments`: 指定時はそのファイルのみを使用し、セッション内・ZIP 内の `adjustments.json` は使いません。
- `--report`: 診断レポート（JSON）の出力先。
- `--seam-previews`: `LOW` / `FAILED` 区間の継ぎ目比較プレビュー画像（PNG）の出力先フォルダ。
- `--pages-dir` / `--pages-format`: ページ画像の個別出力先と形式（既定: `webp`）。
- `--pdf-compression`: PDF 埋め込み画像の圧縮方式（既定: `lossless`、`jpeg` は共有向け高画質）。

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
| `assembler.py` | `baseRoi` 統一切り出し（重なり中央切り替え）、手動指定統合、診断レポート・継ぎ目プレビュー生成 |
| `pdf_writer.py` | スマート改ページ判定、縦可変長ページの順次レンダリング PDF 書き出し、分割画像出力 |
| `cli.py` | CLI 引数解析・実行・終了コード変換 |
| `__main__.py` | `python -m stitcher` エントリポイント |

## テスト実行

```bash
# リポジトリ直下で実行
.venv/bin/python -m pytest
```

仕様・形式の詳細は [docs/architecture.md](../docs/architecture.md) および [docs/session-format.md](../docs/session-format.md) を参照してください。
