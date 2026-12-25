# 引継ぎサマリ

- 最終更新：2026-12-25
- 反映済み位置：[user-20261225-h6f9rc（G0 Pixel 10 Pro 101 枚撮影）](devlog-0001.md#user-20261225-h6f9rc)
- 運用ガイド：[docs/devlog/README.md](README.md)

## 進行中の作業

- `step2-stitcher`: **完了**（PR #6〜#9・#14 `6ab1a63` マージ済み、`519 passed`）。
- `phase0`: **完了**（`e6e6045`、Issue #5 クローズ済み）。[実測・確定記録](devlog-0001.md#user-20261223-p0done)
- `step1-android`: **完了**（PR #12 `76e8144`・PR #13 `4f5a43a` マージ済み、`S1-1`〜`S1-7` 完了）。[完了記録](devlog-0001.md#user-20261224-s1done)
- `step3`: **完了**（PR #15 `7e473e9` マージ済み、`92 passed`、`S3-1`〜`S3-3` すべて完了）。Pixel 7 で `app_switched`・`bottom_reached`・`crash_recovery`・`dimScreen` 暗転確認付き 91 枚完走・510 枚 2 パート SAF 分割 ZIP → `stitcher` 自動連番結合（`509/509 HIGH`）を確認済み。[完了記録](devlog-0001.md#user-20261224-s3done)
- `ops`: Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) の単独 `herdr agent prompt` 運用と `/gemini review` 後 **3 分（180 秒）** 自動取得ルール（`3b600d7`）を `AGENTS.md` へ反映・運用中。
- `v2-on-device`（Issue #16）: **`G1`・`G2`・`G3` 完了**（PR #17〜#19）。Chaquopy 方式で進める。**`G0` は撮影・結合とも良好**（ブランチ `feat/v2-g0-diagnostics`。Pixel 10 Pro で 101 枚、リトライ 0 件、`FAILED` 0 件、`G3` の復旧も実セッションで動作）。残りは PDF の目視確認。空振りは「開始・再開直後の 1 回目」に 3 回中 3 回発生し、次にその対策を行う。その後、最小導線（結合ボタン → 進捗通知 → Downloads 保存 → 共有）を実装する。[G0 結果](devlog-0001.md#user-20261225-h6f9rc)・[G2 判定](devlog-0001.md#user-20261225-w2z5ph)・[G1 記録](devlog-0001.md#user-20261225-c6w2jr)・[G3 記録](devlog-0001.md#user-20261225-g3q8xz)
