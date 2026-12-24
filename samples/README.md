# samples

テスト用の合成ダミーデータだけを置きます。

実際の LINE キャプチャ、セッションデータ、出力 PDF は置かないでください。

## 同梱データ

- `minimal_v02/`: 形式・構造確認用の極小合成セッション（[session-format.md](../docs/session-format.md) v0.2 準拠）
  - `frames/`: `00000.webp`〜`00003.webp`（合成画像 4 枚）
  - `session.json` / `capture.jsonl` / `adjustments.json`

## テスト用データの生成方針

自動テスト（`pytest`）で使用する多様な合成ケース（大量フレーム、動くスタンプ、写真、単色背景、欠損、分割 ZIP 等）はリポジトリ肥大化を防ぐためコミットせず、[stitcher/src/stitcher/synthetic.py](../stitcher/src/stitcher/synthetic.py) でテスト実行時に固定 seed にて一時ディレクトリへ動的生成します。
