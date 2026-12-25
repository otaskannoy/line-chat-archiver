# 引継ぎサマリ

- 最終更新：2026-12-25
- 反映済み位置：[user-20261225-k6p3zd（PR #20 修正版の実機確認）](devlog-0001.md#user-20261225-k6p3zd)
- 運用ガイド：[docs/devlog/README.md](README.md)

## 進行中の作業

- `step2-stitcher`: **完了**（PR #6〜#9・#14 `6ab1a63` マージ済み、`519 passed`）。
- `phase0`: **完了**（`e6e6045`、Issue #5 クローズ済み）。[実測・確定記録](devlog-0001.md#user-20261223-p0done)
- `step1-android`: **完了**（PR #12 `76e8144`・PR #13 `4f5a43a` マージ済み、`S1-1`〜`S1-7` 完了）。[完了記録](devlog-0001.md#user-20261224-s1done)
- `step3`: **完了**（PR #15 `7e473e9` マージ済み、`92 passed`、`S3-1`〜`S3-3` すべて完了）。Pixel 7 で `app_switched`・`bottom_reached`・`crash_recovery`・`dimScreen` 暗転確認付き 91 枚完走・510 枚 2 パート SAF 分割 ZIP → `stitcher` 自動連番結合（`509/509 HIGH`）を確認済み。[完了記録](devlog-0001.md#user-20261224-s3done)
- `ops`: Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) の単独 `herdr agent prompt` 運用と `/gemini review` 後 **3 分（180 秒）** 自動取得ルール（`3b600d7`）を `AGENTS.md` へ反映・運用中。
- `v2-on-device`（Issue #16）: `G0`〜`G3` 合格（PR #17〜#19）。**アプリ内での結合 → 進捗通知 → Downloads 保存 → 共有を実装済み。Pixel 10 Pro の実セッション 101 枚で保存まで成功し、PDF は PC 版と一致**（ブランチ `feat/v2-on-device-pdf`。`android` 108 件・`stitcher` 568 件合格）。「開く」「共有」「中止」も確認済み。中止後に前回の PDF を開けなくなる不具合も修正し、実機で確認済み。PR #20 を作成し、レビュー指摘を修正済み。再レビューの medium 5 件は理由を記録して見送り（ユーザー承認）。修正版も実機で確認済みで、マージ待ち。所要時間は 2 回とも約 1.2 秒/枚と `G2` の約 2 倍で、`G4` で原因を調べる。`G4`〜`G8` は未着手。途中からの再開は `G5` へ先送り。[修正版の確認](devlog-0001.md#user-20261225-k6p3zd)・[再レビュー](devlog-0001.md#user-20261225-b9x2wg)・[PR #20 対応](devlog-0001.md#user-20261225-r8v4lc)・[修正の確認](devlog-0001.md#user-20261225-n5d7hs)・[中止後の修正](devlog-0001.md#user-20261225-u8c2pf)・[操作の確認](devlog-0001.md#user-20261225-j3w6ra)・[実機確認](devlog-0001.md#user-20261225-e5t9uk)・[最小導線と採否](devlog-0001.md#user-20261225-z7b3me)・[stitcher 進捗通知](devlog-0001.md#user-20261225-q4n8vx)・[空振りの決定](devlog-0001.md#user-20261225-y2k7gt)・[G0 結果](devlog-0001.md#user-20261225-h6f9rc)・[G2 判定](devlog-0001.md#user-20261225-w2z5ph)
