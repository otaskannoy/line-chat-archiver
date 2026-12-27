# line-chat-archiver

LINEのトーク履歴を、吹き出し・写真・スタンプ・日付など、画面で見たまま保存するための個人用ツールです。

![line-chat-archiver 使い方とデータフロー](docs/images/overview.png)

**Android アプリ 1 本（`android/`）で、自動スクロール撮影から端末内での結合・可逆 PDF 作成まで完結**します（Chaquopy 経由で `stitcher/` をアプリ内に内蔵）。手動微調整や PC 側での結合を行いたい場合は、`stitcher/`（Python）を任意オプションとしてそのまま利用できます。

## 使い方（概要）

### スマホ 1 台で完結（Android アプリ・標準）

1. **撮影前の準備**：通知の写り込みや意図しない一時停止を防ぐため、**サイレントモードをオン**（過去の写真・スタンプの読み込み抜けを防ぐため、基本は機内モードではなく通信オンのままを推奨）にし、Pixel 端末では **「マジックサジェスト（Magic Cue）」をオフ**（必要に応じて「ライブ翻訳」もオフ）にします。
2. **自動撮影**：アプリでアクセシビリティを有効化し、LINE の過去位置を開いて上下の赤いガイド線（`baseRoi`）を合わせて開始します。画面暗転（`dimScreen`）・消灯防止に対応し、最下部や別アプリ切替で自動一時停止し、中断・クラッシュ後も再開できます。
3. **端末内で事前チェック＆PDF 作成**（Android 15 以上 / `arm64-v8a`）：一時停止中のセッションで「PDF にする」を押すと、まず全継ぎ目を事前チェックし、未結合がなければ照合キャッシュを再利用して「ダウンロード」へ可変長・可逆 PDF を保存します。つながらない箇所があれば「継ぎ目を確認・調整する」から候補画像または手動 `dy` で調整でき（元データは不変・ZIP 非同梱）、完了後は「PDF を開く」「PDF を共有」「削除」「継ぎ目の調整をやり直す」が使えます。

### PC 側で結合・手動微調整する場合（任意オプション）

一時停止中のセッションをアプリ内「ZIP 保存」（無圧縮・500 枚ごと自動分割・SAF）または `adb pull` で PC へ取り出し、`stitcher/`（WSL2 / Python 3.11 以上）で実行できます。

```bash
.venv/bin/python -m stitcher <セッションフォルダ or ZIPファイル> -o output.pdf \
  --report report.json --seam-previews seams/
```

- 分割 ZIP の場合は先頭の `*.part001.zip` を渡すと連番パートを自動検出します。
- 未解決の `FAILED` が残る場合は `output.draft.pdf` と継ぎ目プレビューを出力するため、`adjustments.json` に補正を書いて再実行します（元データ・`session.json`・`capture.jsonl` は常に読み取り専用）。

## 方針

- ローカル完結。撮影画像やトーク内容を外部へ送信しない
- root不要。LINEの内部データや非公開APIを使わない
- 実際のLINEキャプチャ、セッションデータ、出力PDFはGitに入れない
- ビルド済み APK は Git リポジトリに置かない（配布時はリリース署名を整備のうえ GitHub Releases を利用予定）
- テストには合成画像のみを使う
- 対応環境: 撮影 Android 11（API 30）以上 / 端末内 PDF 作成 Android 15 以上・`arm64-v8a` / PC 結合 Python 3.11 以上

## 構成

```text
line-chat-archiver/
├─ android/      # Kotlin製の自動撮影ロガー＆端末内PDF作成アプリ（Chaquopyでstitcherを同梱）
├─ stitcher/     # Python製の結合・PDF出力エンジン（アプリ内蔵およびPC単体実行の両対応）
├─ docs/         # 設計書・図解・開発ログ
│  ├─ images/    # 概要図など
│  └─ devlog/    # 開発ログ・引継ぎサマリ
└─ samples/      # 合成ダミーデータのみ
```

設計の詳細は [docs/architecture.md](docs/architecture.md)、Android アプリのビルド・導入手順は [android/README.md](android/README.md)、実装計画とタスクは [docs/plan.md](docs/plan.md)、開発ログと現在の引継ぎは [docs/devlog/handover.md](docs/devlog/handover.md)（運用ルールは [docs/devlog/README.md](docs/devlog/README.md)）を参照してください。

## 現在の状態

**v2（Android 1 本完結）実装済み・夜間長時間運用（`G4`）確認中**（v1 は Phase 0・Step 1〜Step 3 完了済み。Pixel 7 / Pixel 10 Pro で実機検証）。

- `android/`（Kotlin）: `156 passed`（2026-12-26 時点）
- `stitcher/`（Python）: `568 passed`（2026-12-25 時点）
- 実機確認済み: 連続撮影・画面暗転（`0.0001f`）・消灯防止・別アプリ切替停止と診断（マジックサジェスト / ライブ翻訳起因を特定）・最下部自動停止・通常再開・クラッシュ復旧・端末内 PDF 作成（246 枚撮影→PDF 作成含む）・セッション個別削除・老眼向け UI 視認性改善・アプリアイコン表示・500 枚分割 SAF ZIP → PC 自動連番結合・可逆 PDF 出力

## 注意

本プロジェクトはLINEヤフー株式会社とは関係のない、非公式の個人用ツールです。
