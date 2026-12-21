# line-chat-archiver

LINEのトーク履歴を、吹き出し・写真・スタンプ・日付など、画面で見たまま保存するための個人用ツールです。

自動スクロールしながら画面を撮影するAndroidアプリと、撮影したフレームの重なりを推定して複数ページPDFなどへ結合するPC側ツールの、1リポジトリ2段構成を予定しています。

## 方針

- ローカル完結。撮影画像やトーク内容を外部へ送信しない
- root不要。LINEの内部データや非公開APIを使わない
- 実際のLINEキャプチャ、セッションデータ、出力PDFはGitに入れない
- テストには合成画像のみを使う
- 対応環境（予定）: Android 11（API 30）以上 / Python 3.11 以上

## 構成

```text
line-chat-archiver/
├─ android/   # Kotlin製の自動撮影ロガー（予定）
├─ stitcher/  # Python製の結合・PDF出力ツール（予定）
├─ docs/      # 設計書・開発ログ
│  └─ devlog/ # 開発ログ・引継ぎサマリ
└─ samples/   # 合成ダミーデータのみ
```

設計の詳細は [docs/architecture.md](docs/architecture.md) を参照してください。実装計画とタスクは [docs/plan.md](docs/plan.md) を参照してください。開発ログと現在の引継ぎは [docs/devlog/handover.md](docs/devlog/handover.md)（運用ルールは [docs/devlog/README.md](docs/devlog/README.md)）を確認してください。

## 現在の状態

設計 v0.2 を固めた段階です。本実装の前に、撮影間隔、スクロール移動量、誤タップ、転送方法などを実機で確認する Phase 0 検証を行います。

## 注意

本プロジェクトはLINEヤフー株式会社とは関係のない、非公式の個人用ツールです。
