package io.github.otaskannoy.linechatarchiver

import android.util.Log
import java.util.Locale

/**
 * 撮影の進み方を端末ログへ残す（Issue #16 G0）。`adb logcat -s LcaDiag` で読む。
 *
 * 再開直後のスクロール空振りの切り分けと、保存時間の確認に使う。
 * 数値と状態だけを出し、画像・トーク内容・セッション ID・アプリ名は出さない。
 */
object CaptureDiagnostics {
    private const val TAG = "LcaDiag"

    fun started(nextIndex: Int, resumed: Boolean, spec: ScrollSpec, settleMs: Int) = log(
        "start next=$nextIndex resumed=$resumed plannedDy=${spec.plannedDy} " +
            "dragMs=${spec.dragDurationMs} holdMs=${spec.holdDurationMs} settleMs=$settleMs",
    )

    fun gesture(afterIndex: Int, outcome: ScrollOutcome, elapsedMs: Long) =
        log("gesture after=$afterIndex outcome=$outcome ms=$elapsedMs")

    fun frame(timing: FrameTiming) = log(formatFrame(timing))

    fun paused(reason: String, detail: String?, nextIndex: Int) =
        log("pause reason=$reason detail=${detail ?: "-"} next=$nextIndex")

    fun appSwitched(
        isFullScreen: Boolean,
        kind: String,
        isHome: Boolean?,
        elapsedSec: Long?,
        frameCount: Int,
    ) = log(formatAppSwitched(isFullScreen, kind, isHome, elapsedSec, frameCount))

    internal fun formatAppSwitched(
        isFullScreen: Boolean,
        kind: String,
        isHome: Boolean?,
        elapsedSec: Long?,
        frameCount: Int,
    ): String =
        "app_switched fullScreen=$isFullScreen kind=$kind home=${isHome ?: "unknown"} " +
            "elapsedSec=${elapsedSec ?: -1} frames=$frameCount"

    /** `mad` は直前のフレームとの画面の差（0〜255）。0 に近ければ画面が動いていない。 */
    internal fun formatFrame(t: FrameTiming): String {
        val mad = t.mad?.let { String.format(Locale.US, "%.2f", it) } ?: "-"
        return "frame index=${t.index} anchor=${t.isResumeAnchor} retry=${t.retryCount} mad=$mad " +
            "encodeMs=${t.encodeMs} writeMs=${t.writeMs} bytes=${t.bytes}"
    }

    private fun log(message: String) {
        Log.i(TAG, message)
    }
}

/** 1 枚の保存にかかった時間など。 */
data class FrameTiming(
    val index: Int,
    val isResumeAnchor: Boolean,
    val retryCount: Int,
    val mad: Double?,
    val encodeMs: Long,
    val writeMs: Long,
    val bytes: Int,
)
