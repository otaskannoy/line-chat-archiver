# line-chat-archiver

LINEのトーク履歴を、吹き出し・写真・スタンプ・日付など、画面で見たまま保存するための個人用ツールです。

![line-chat-archiver 使い方とデータフロー](docs/images/overview.png)

自動スクロールしながら画面を撮影するAndroidアプリ（`android/`）と、撮影したフレームの重なりを推定して可変長・可逆PDFなどへ結合するPC側ツール（`stitcher/`）の、1リポジトリ2段構成です。

## 使い方（概要）

1. **Android 側で撮影**：アプリでアクセシビリティを有効化し、LINE の過去位置を開いて上下の赤いガイド線（`baseRoi`）を合わせて撮影開始。最下部や別アプリ切替で自動一時停止し、中断・クラッシュ後も再開できます。
2. **PC へ転送**：一時停止中のセッションをアプリ内「ZIP 保存」（無圧縮・500 枚ごと自動分割・SAF）または `adb pull` で PC へ取り出します。
3. **PC 側で結合・PDF 出力**（WSL2 / Python 3.11 以上）：

```bash
.venv/bin/python -m stitcher <セッションフォルダ or ZIPファイル> -o output.pdf \
  --report report.json --seam-previews seams/
```

   - 分割 ZIP の場合は先頭の `*.part001.zip` を渡すと連番パートを自動検出します。
   - 未解決の `FAILED` が残る場合は `output.draft.pdf` と継ぎ目プレビューを出力するため、`adjustments.json` に補正を書いて再実行します。

## 方針

- ローカル完結。撮影画像やトーク内容を外部へ送信しない
- root不要。LINEの内部データや非公開APIを使わない
- 実際のLINEキャプチャ、セッションデータ、出力PDFはGitに入れない
- テストには合成画像のみを使う
- 対応環境: Android 11（API 30）以上 / Python 3.11 以上

## 構成

```text
line-chat-archiver/
├─ android/      # Kotlin製の自動撮影ロガー
├─ stitcher/     # Python製の結合・PDF出力ツール
├─ docs/         # 設計書・図解・開発ログ
│  ├─ images/    # 概要図など
│  └─ devlog/    # 開発ログ・引継ぎサマリ
└─ samples/      # 合成ダミーデータのみ
```

設計の詳細は [docs/architecture.md](docs/architecture.md) を参照してください。実装計画とタスクは [docs/plan.md](docs/plan.md) を参照してください。開発ログと現在の引継ぎは [docs/devlog/handover.md](docs/devlog/handover.md)（運用ルールは [docs/devlog/README.md](docs/devlog/README.md)）を確認してください。

## 現在の状態

**v1 完成**（Phase 0・Step 1〜Step 3 全マイルストーン完了、Pixel 7 / Android 17 / LINE `26.20.0` で実機通し検証済み）。

- `stitcher/`（Python）: `519 passed`
- `android/`（Kotlin）: `92 passed`
- 実機確認済み: 連続撮影・画面暗転（`dimScreen`）・消灯防止・別アプリ切替停止・最下部自動停止・通常再開・クラッシュ復旧・500 枚分割 SAF ZIP → PC 自動連番結合・可逆 PDF 出力

## 注意

本プロジェクトはLINEヤフー株式会社とは関係のない、非公式の個人用ツールです。
