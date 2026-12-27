# 引継ぎサマリ

- 最終更新：2026-12-27
- 反映済み位置：[user-20261227-5131bench（5,131 枚セッションの事前チェック・キャッシュ実測）](devlog-0001.md#user-20261227-5131bench)
- 運用ガイド：[docs/devlog/README.md](README.md)

## 進行中の作業

- `step2-stitcher`: **完了**（PR #6〜#9・#14 `6ab1a63` マージ済み、`519 passed`）。
- `phase0`: **完了**（`e6e6045`、Issue #5 クローズ済み）。[実測・確定記録](devlog-0001.md#user-20261223-p0done)
- `step1-android`: **完了**（PR #12 `76e8144`・PR #13 `4f5a43a` マージ済み、`S1-1`〜`S1-7` 完了）。[完了記録](devlog-0001.md#user-20261224-s1done)
- `step3`: **完了**（PR #15 `7e473e9` マージ済み、`92 passed`、`S3-1`〜`S3-3` すべて完了）。Pixel 7 で `app_switched`・`bottom_reached`・`crash_recovery`・`dimScreen` 暗転確認付き 91 枚完走・510 枚 2 パート SAF 分割 ZIP → `stitcher` 自動連番結合（`509/509 HIGH`）を確認済み。[完了記録](devlog-0001.md#user-20261224-s3done)
- `ops`: Issue [#10](https://github.com/otaskannoy/line-chat-archiver/issues/10) の単独 `herdr agent prompt` 運用と `/gemini review` 後 **3 分（180 秒）** 自動取得ルール（`3b600d7`）を `AGENTS.md` へ反映・運用中。
- `v2-on-device`（Issue #16）: `G0`・`G1`・`G3` 合格、`G2` は速度の目安を見直して受け入れ。アプリ内での PDF 作成は PR #20 `6c729ba`、撮影時間の上限変更は PR #21 `abff787`、Issue #23 修正の [PR #25](https://github.com/otaskannoy/line-chat-archiver/pull/25)（`e2c9d2c`）、Issue #24（アプリ内セッション削除導線）の [PR #26](https://github.com/otaskannoy/line-chat-archiver/pull/26)（`71221f6`）、記録 PR #27（`e944380`）・PR #28（`531615e`）、UI 視認性改善の [PR #29](https://github.com/otaskannoy/line-chat-archiver/pull/29)（`de81767`）、記録 PR #30（`71aa228`）、撮影前案内・`app_switched` 補足の [PR #31](https://github.com/otaskannoy/line-chat-archiver/pull/31)（`fdf1e2d`）、アプリアイコン素材（`92ebaf1`）、アプリアイコン組み込みの [PR #33](https://github.com/otaskannoy/line-chat-archiver/pull/33)（`8fba1ee`、Issue #32 クローズ済み）、README・概要図の [PR #34](https://github.com/otaskannoy/line-chat-archiver/pull/34)（`cdc48a8`）はいずれも **`main` マージ済み**。**Issue #23 はクローズ済み**（暗さ `0.0001f`・マジックサジェスト OFF での 5,131 枚撮影完走を確認）。`G5`〜`G8` は未着手。
- `v2-on-device`（PC 補正）: 5,131 枚セッション `20261226-164232-0d86cb` の未結合 `4502→4503` を `dy=633` で補正し、最終 PDF（1,103 ページ・約 560 MB、`C:\Users\plk\lca-work\out\`）を作成済み。補正した継ぎ目はユーザーの目視確認で成功。`LOW` の `2285→2286` の目視は未実施。この撮影では 1,659 枚目の後に `crash_recovery`（原因未調査）、4,322 枚目の後に `app_switched` があった。大きなセッションは `/mnt/c` ではなく WSL 側ディスクに置いて処理する。[記録](devlog-0001.md#user-20261226-m5k2sf)
- `issue-35`: **完了**（[PR #36](https://github.com/otaskannoy/line-chat-archiver/pull/36) `76102d7` マージ済み、[Issue #35](https://github.com/otaskannoy/line-chat-archiver/issues/35) クローズ済み）。PC 側 5,131 枚セッション実測も完了（初回 30 分 45.47 秒・キャッシュ再チェック 2.22 秒・PDF 出力 5 分 27.48 秒・`delta_bytes=0`）。[記録](devlog-0001.md#user-20261227-5131bench)

## 次の担当へ（v2-on-device）

検証ゲート `G0`〜`G8` の条件と設計方針の正本は [Issue #16](https://github.com/otaskannoy/line-chat-archiver/issues/16)。以下は 2026-12-26 時点の状況。

### 想定する使い方（ユーザー提示、最優先の前提）

- 日中はスマホを常に使える状態にしておく。**就寝前に撮影を始め、次の晩の就寝前に PDF 作成を始めて、朝までに終わればよい**。
- 速度より「夜中に失敗しないこと」を優先する。約 1.2 秒/枚を受け入れ、高速化は行わない。[決定](devlog-0001.md#user-20261225-c1m7qe)

### 次にすること

1. **Android 大規模運用確認（`G4` / `G5` 検討）**：Issue #35（PR #36 `76102d7`）と PC 側 5,131 枚実測（約 17 か月分、実用上十分な大規模データ）は完了済み（[user-20261227-5131bench](devlog-0001.md#user-20261227-5131bench)）。次は Android 端末での大規模・夜間運用（5,131 枚規模のアプリ内 PDF 作成時間や中断時の扱い）と `G5`（途中からの再開）の優先度を確認する。
   - 補足：LINE 上の古い写真が 1 年強で見えなくなる挙動は端末キャッシュが残っていただけの可能性があり公式仕様ではないため、保持期限は未確認事項として断定しない。
   - **Issue #23 はクローズ済み**（`0.0001f` の暗さとマジックサジェスト OFF での 5,131 枚撮影完走を確認済み）。1,659 枚目後の `crash_recovery` は別現象として未調査。
   - 2026-12-25 夜の 56 枚停止は `FLAG_KEEP_SCREEN_ON` 無効ではなく 2 回とも `pause / other / app_switched` だった（詳細は [user-20261226-d3m9kx](devlog-0001.md#user-20261226-d3m9kx)・[user-20261226-r7p4vn](devlog-0001.md#user-20261226-r7p4vn)）。標準 Toast は `TYPE_WINDOW_STATE_CHANGED` を送らないため原因候補から除外済みで、**2 回目の停止原因は未特定**。再発時は `LcaDiag` の `app_switched fullScreen=... kind=... home=... elapsedSec=... frames=...` を確認する。
   - 診断ログの読み方：`kind=other fullScreen=false` はポップアップまたはオーバーレイの可能性、`kind=other fullScreen=true` は名前から判別できない通常画面の可能性。停止理由の正は `capture.jsonl` / `LcaDiag` の `pause` 行とする（`app_switched` 行が `manual_stop` と並ぶ場合がある）。
2. 確認後、一晩の撮影を再試行し、撮れた枚数と停止理由を確認する。
   - 設定済みの上限は 15,000 枚・480 分。`bottom_reached`（最下部）か `max_duration`（8 時間）なら想定どおり。
   - `thermal_severe`・`low_storage`・`app_switched`・`screen_off`・リトライ超過なら、夜間運用の問題として原因を調べる。
3. 次の晩に、その画像で「PDF にする」を実行してもらい、朝までに終わるかを確かめる（`G4`）。Issue #16 の `G4` は「充電なし」だが、夜間は充電しながら使う可能性が高い。条件を変えるかは**未決定**なので、ユーザーに確認する。
4. 結果を見て `G5`（途中からの再開）へ進むか決める。今は中止・発熱・強制終了のたびに最初からやり直しになり、夜間運用では影響が大きい。

### 未確認のこと

- 60 分を超える撮影、1 万枚規模の PDF（作成時のメモリ、ファイルサイズ、スマホで開けるか）。計算上は 8 時間で約 13,400 枚、PDF 作成は約 4.5 時間。
- PDF 作成サービス（`mediaProcessing`）には、OS による 1 日の実行時間の上限（6 時間の想定）がある。約 1.2 秒/枚なら約 18,000 枚で達する計算。
- 通知からの中止・共有、つながらない継ぎ目があるときの表示、発熱による PDF 作成の中止。
- 16KB ページの端末での動作（`libfreetype.so` のみ未対応。Pixel 10 Pro は現在 4KB）。
- 53〜56 枚付近の `app_switched` 停止原因は Pixel のマジックサジェスト（および条件次第でライブ翻訳）と特定済み。夜間のおやすみモード併用・数時間連続での別割り込み有無は一晩撮影で確認する。
- Pixel 10 Pro・Pixel 7 以外の端末での `DIM_BRIGHTNESS = 0.0001f` の挙動（最小輝度へのクランプ・完全消灯しないこと）。
- Android 側大規模セッション（5,131 枚規模）での調整画面・2 回目 `match` 進捗表示・発熱/メモリ挙動（PC 側 5,131 枚実測および 20 枚規模の Pixel 7 通常系・未結合調整・リセット・`seams/` 掃除は確認済み）。
- LINE 上の写真保持期間（1 年強で見えなくなる挙動は端末キャッシュが残っていただけの可能性があり、公式仕様かは未確認）。
- 5,131 枚セッションの 1,659 枚目後に発生した `crash_recovery` の原因（未調査）。
- PR #29（UI 視認性改善）の Pixel 7 標準表示は確認済み。残未確認は文字サイズ「大」・最大での ROI 調整パネル・停止ボタン・案内パネル・削除確認ダイアログ、画面回転時の折りたたみ復元（`U-3`〜`U-7` の要否判定を含む）。
- `app_switched` 診断ログの `home=` 判定値の実機動作。
- Issue #24（セッション削除導線）の残未確認事項（ゴミ箱へ移動した PDF が `openFileDescriptor` で開けるか、1 万枚規模の所要時間、通知からの別インスタンス起動）、および実シンボリックリンクを含むツリーの非追従削除テスト。（通常の不要セッション削除と `sessions_trash/` 残骸ゼロは Pixel 10 Pro で確認済み。）

### ユーザーとの進め方

- 回答・コミットメッセージ・PR 本文は日本語（`feat:` などの種別は残す）。
- ユーザーへ確認・判断を求めるときは、「前回記載の〜」「上の〜」「○○ファイルに記載の〜」といった参照任せにせず、その場で内容が分かる形で **1 項目につき 1 つの推奨案（と簡潔な理由）** を提示する。
- 実機操作の依頼は**一度に一つ**、短く伝えて返事を待つ。
- push・PR 作成・マージ・実機のアプリ更新は、そのつど承認を得てから行う。レビューへの返信もマージの承認とあわせて確認する。
- 採用・不採用・先送りの判断は、理由つきで開発ログに残す。コードの修正と開発ログは同じコミットに入れる。

### この PC での注意

- Android のビルドには Python 3.13 が必要。この PC では `android/local.properties`（Git 対象外）の `chaquopy.buildPython` に設定済み。別の PC では `android/README.md` を参照。
- WSL から `git.exe`・`adb.exe`・`cmd.exe` を呼ぶときは `</dev/null` を付ける（標準入力を読み取ってしまうため）。コミットメッセージはファイルに書き、`git.exe commit -F - < ファイル` で渡す。
- テスト：`android/` で `cmd.exe /c "gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon"`（2026-12-26 時点で `main` `71221f6` 上 155 件）。`stitcher/` は `PYTHONPATH=src ../.venv/bin/python -m pytest`（2026-12-25 時点で 568 件。全体では数分かかるため、ファイル別に並列実行すると速い）。
- 実機の更新は `adb.exe install -r`。署名が合わず失敗しても、撮影データが消えるためアンインストールしない。
- 撮影の診断は `adb.exe logcat -s LcaDiag`（数値と状態のみ）。端末のログは古いものから消えるため、一晩分は残らない場合がある。停止理由は `capture.jsonl` の最後の `pause` 行にも残る。
- `adb` で外部領域に作ったフォルダはアプリから読めない。`run-as` からは外部領域を読めない。合成セッションを撮影アプリへ入れる方法は未整備。
- `gh pr edit` は GraphQL の警告で本文が反映されないことがある。その場合は `gh api -X PATCH repos/otaskannoy/line-chat-archiver/pulls/<番号> -F body=@<ファイル>` を使う。

### 関連する記録

- [想定する使い方](devlog-0001.md#user-20261225-c1m7qe)・[撮影時間の上限](devlog-0001.md#user-20261225-x3f8tb)・[遅い原因の調査](devlog-0001.md#user-20261225-g8r2yn)
- [アプリ内 PDF の設計と採否](devlog-0001.md#user-20261225-z7b3me)・[実機確認](devlog-0001.md#user-20261225-k6p3zd)・[空振り対策の見送り](devlog-0001.md#user-20261225-y2k7gt)
- [G0 結果](devlog-0001.md#user-20261225-h6f9rc)・[G1 記録](devlog-0001.md#user-20261225-c6w2jr)・[G2 判定](devlog-0001.md#user-20261225-w2z5ph)・[G3 記録](devlog-0001.md#user-20261225-g3q8xz)
