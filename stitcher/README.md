# stitcher

Python製の結合ツールを置く予定です。

Android側が保存したセッションを読み込み、フレーム間の重なり推定、欠損時の `i↔i+2` 復旧、手動微調整、スマート改ページPDF／分割画像出力を担当します。

元画像・`session.json`・`capture.jsonl` は書き換えず、手動修正は `adjustments.json` に分けて保存します。
