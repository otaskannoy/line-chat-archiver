package io.github.otaskannoy.linechatarchiver

import android.accessibilityservice.GestureDescription
import android.graphics.Path

/** 1 ステップのスクロール操作。座標は元画面 px。 */
data class ScrollSpec(
    val startX: Int,
    val startY: Int,
    val endX: Int,
    val endY: Int,
    val dragDurationMs: Long = 400L,
    val holdDurationMs: Long = 120L,
    val plannedDy: Int,
)

/** [ScrollDispatcher.dispatchStep] の結果。失敗は、キャンセルと送出不可の両方を含む。 */
enum class ScrollOutcome { COMPLETED, DRAG_FAILED, HOLD_FAILED }

/** 終端ホールド付きの下向きステップスクロール（Phase 0 `P0-6` / `P0-7` の確定方式）。 */
object ScrollDispatcher {

    const val DEFAULT_DRAG_MS = 400L
    const val DEFAULT_HOLD_MS = 120L

    /** スクロール完了後に撮影するまでの静止待ち（`P0-8`）。 */
    const val DEFAULT_SETTLE_MS = 1300L

    /**
     * `baseRoi` の中央で、指を下から上へ `plannedDy` 動かす操作を組み立てる。
     * 座標は `baseRoi` の `[top, bottom)` 内へ収めるため、`ratio` が大きい場合の実移動量は `plannedDy` より短くなる。
     */
    fun buildSpec(
        baseRoi: RoiRect,
        screenWidth: Int,
        dragDurationMs: Long = DEFAULT_DRAG_MS,
        holdDurationMs: Long = DEFAULT_HOLD_MS,
        ratio: Float = 0.38f,
    ): ScrollSpec {
        require(baseRoi.height >= 2) { "baseRoi height must be >= 2: ${baseRoi.height}" }
        val plannedDy = RoiPrefs.computePlannedDy(baseRoi, ratio)
        val x = screenWidth / 2
        val centerY = (baseRoi.top + baseRoi.bottom) / 2
        val startY = (centerY + plannedDy / 2).coerceIn(baseRoi.top + 1, baseRoi.bottom - 1)
        val endY = (startY - plannedDy).coerceIn(baseRoi.top, startY - 1)
        return ScrollSpec(x, startY, x, endY, dragDurationMs, holdDurationMs, plannedDy)
    }

    /**
     * ドラッグ（指を離さない）と終端保持の 2 ストロークを順に送る。
     * どちらかがキャンセル・送出不可なら、その段階を [ScrollOutcome] で返す。
     */
    fun dispatchStep(
        service: CaptureAccessibilityService,
        spec: ScrollSpec,
        onFinished: (outcome: ScrollOutcome) -> Unit,
    ) {
        val dragPath = Path().apply {
            moveTo(spec.startX.toFloat(), spec.startY.toFloat())
            lineTo(spec.endX.toFloat(), spec.endY.toFloat())
        }
        val drag = GestureDescription.StrokeDescription(dragPath, 0L, spec.dragDurationMs, true)
        service.runGesture(gestureOf(drag)) { dragged ->
            if (!dragged) {
                onFinished(ScrollOutcome.DRAG_FAILED)
            } else {
                // 保持は 1px の移動で表す。パスは負の座標を使えないため、上端では下へ動かす
                val holdEndY = if (spec.endY > 0) spec.endY - 1 else spec.endY + 1
                val holdPath = Path().apply {
                    moveTo(spec.endX.toFloat(), spec.endY.toFloat())
                    lineTo(spec.endX.toFloat(), holdEndY.toFloat())
                }
                val hold = drag.continueStroke(holdPath, 0L, spec.holdDurationMs, false)
                service.runGesture(gestureOf(hold)) { held ->
                    onFinished(if (held) ScrollOutcome.COMPLETED else ScrollOutcome.HOLD_FAILED)
                }
            }
        }
    }

    private fun gestureOf(stroke: GestureDescription.StrokeDescription): GestureDescription =
        GestureDescription.Builder().addStroke(stroke).build()
}
