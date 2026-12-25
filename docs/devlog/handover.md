# 引継ぎサマリ

- 最終更新：2026-12-25
- 反映済み位置：[user-20261225-t4j9qv（PR #21 の再レビュー）](devlog-0001.md#user-20261225-t4j9qv)
- 運用ガイド：[docs/devlog/README.md](README.md)

## 進行中の作業

- `step2-stitcher`: **完了**（PR #6〜#9・#14 `6ab1a63` マージ済み、`519 passed`）。
- `phase0`: **完了**（`e6e6045`、Issue #5 クローズ済み）。[実測・確定記録](devlog-0001.md#user-20261223-p0done)
- `step1-android`: **完了**（PR #12 `76e8144`・PR #13 `4f5a43a` マージ済み、`S1-1`〜`S1-7` 完了）。[完了記録](devlog-0001.md#user-20261224-s1done)
- `step3`: **完了**（PR #15 `7e473e9` マージ済み、`92 passed`、`S3-1`〜`S3-3` すべて完了）。Pixel 7 で `app_switched`・`bottom_reached`・`crash_recovery`・`dimScreen` 暗転確認付き 91 枚完走・510 枚 2 パート SAF 分割 ZIP → `stitcher` 自動連番結合（`509/509 HIGH`）を確認済み。[完了記録](devlog-0001.md#user-20261224-s3done)
- `ops`: Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) の単独 `herdr agent prompt` 運用と `/gemini review` 後 **3 分（180 秒）** 自動取得ルール（`3b600d7`）を `AGENTS.md` へ反映・運用中。
- `v2-on-device`（Issue #16）: `G0`・`G1`・`G3` 合格、最小導線（アプリ内で結合 → 進捗 → Downloads 保存 → 共有）は PR #20 `6c729ba` でマージ済み。**`G4` に着手**（ブランチ `feat/v2-g4-screen-off`）。画面オフでも処理は続くが、実際の使い方では約 1.2 秒/枚（1,000 枚で約 20 分の見込み）で。**想定する使い方は「就寝前に撮影 → 次の晩の就寝前に PDF 作成 → 朝までに完了」**（ユーザー提示）で、この速度を受け入れ、「10 分以内」の目安は外した。連続撮影時間の上限（既定 60 分）は設定画面で変更可能にした（`android` 110 件合格、実機で設定の保存を確認。PR #21 はレビュー対応済み、マージ待ち）。次は一晩の撮影と、その画像での PDF 作成を実機で確認する。`G5`〜`G8` は未着手、途中からの再開は `G5` へ先送り。[PR #21 再レビュー](devlog-0001.md#user-20261225-t4j9qv)・[PR #21 対応](devlog-0001.md#user-20261225-f7w5jm)・[撮影時間の上限](devlog-0001.md#user-20261225-x3f8tb)・[使い方と目安の見直し](devlog-0001.md#user-20261225-c1m7qe)・[遅い原因の調査](devlog-0001.md#user-20261225-g8r2yn)・[修正版の確認](devlog-0001.md#user-20261225-k6p3zd)・[最小導線と採否](devlog-0001.md#user-20261225-z7b3me)・[G0 結果](devlog-0001.md#user-20261225-h6f9rc)・[G2 判定](devlog-0001.md#user-20261225-w2z5ph)
