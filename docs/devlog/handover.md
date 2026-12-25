# 引継ぎサマリ

- 最終更新：2026-12-25
- 反映済み位置：[user-20261225-k4w9fp（Issue #16 着手承認・writeFrame O(N²) 解消）](devlog-0001.md#user-20261225-k4w9fp)
- 運用ガイド：[docs/devlog/README.md](README.md)

## 進行中の作業

- `step2-stitcher`: **完了**（PR #6〜#9・#14 `6ab1a63` マージ済み、`519 passed`）。
- `phase0`: **完了**（`e6e6045`、Issue #5 クローズ済み）。[実測・確定記録](devlog-0001.md#user-20261223-p0done)
- `step1-android`: **完了**（PR #12 `76e8144`・PR #13 `4f5a43a` マージ済み、`S1-1`〜`S1-7` 完了）。[完了記録](devlog-0001.md#user-20261224-s1done)
- `step3`: **完了**（PR #15 `7e473e9` マージ済み、`92 passed`、`S3-1`〜`S3-3` すべて完了）。Pixel 7 で `app_switched`・`bottom_reached`・`crash_recovery`・`dimScreen` 暗転確認付き 91 枚完走・510 枚 2 パート SAF 分割 ZIP → `stitcher` 自動連番結合（`509/509 HIGH`）を確認済み。[完了記録](devlog-0001.md#user-20261224-s3done)
- `ops`: Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) の単独 `herdr agent prompt` 運用と `/gemini review` 後 **3 分（180 秒）** 自動取得ルール（`3b600d7`）を `AGENTS.md` へ反映・運用中。
- `v2-on-device`（Issue #16）: **着手承認済み・`G3` 実装中**（ブランチ `feat/v2-g3-resume-rewind`）。`FramePersistence.writeFrame()` の O(N²) は解消済み（`101 passed`、実機計測は未実施）。次は `G3`（再開境界の負 `dy` 復旧）→ `G0/G1/G2`（Chaquopy 試作は承認済み）→ 最小導線実装。再開後のスクロール空振りはコード調査のみ済みで、`G0` の実機確認時に切り分ける。[承認・調査記録](devlog-0001.md#user-20261225-k4w9fp)
