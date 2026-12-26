package io.github.otaskannoy.linechatarchiver.probe

import android.accessibilityservice.GestureDescription
import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.ContextThemeWrapper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import io.github.otaskannoy.linechatarchiver.CaptureAccessibilityService
import io.github.otaskannoy.linechatarchiver.OverlayController
import io.github.otaskannoy.linechatarchiver.RoiPrefs
import io.github.otaskannoy.linechatarchiver.RoiRect
import org.json.JSONArray
import java.io.ByteArrayOutputStream
import java.io.File
import kotlin.math.abs

/**
 * Phase 0 の計測パネル（`P0-1`〜`P0-10`）。公開メソッドはメインスレッドから呼ぶこと。
 * 撮影画像は計測値の抽出後すぐ破棄し、保存しない。
 */
class Phase0ProbeController(private val service: CaptureAccessibilityService) {

    private val windowManager = service.getSystemService(WindowManager::class.java)
    private val handler = Handler(Looper.getMainLooper())

    private var root: LinearLayout? = null
    private var params: WindowManager.LayoutParams? = null
    private lateinit var body: LinearLayout
    private lateinit var marker: View
    private lateinit var status: TextView
    private lateinit var collapseButton: Button

    /** 実行中プローブの世代。終了・中断で進め、古いコールバックを無効化する。 */
    private var generation = 0
    private var activeProbe: String? = null
    private var lastCaptureRequestMs = 0L
    private var watchdog: Runnable? = null
    private var restore: (() -> Unit)? = null

    private var p01DelayIndex = 0
    private var p10KeepScreenOn = true
    private var p10InvisMode = InvisMode.NONE

    private enum class InvisMode(val label: String) { NONE("なし"), BLINK("150ms"), ALWAYS("常時60s") }

    fun isShowing(): Boolean = root != null

    fun show() {
        if (root != null) return
        val layoutParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            BASE_FLAGS,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = dp(8)
            y = dp(80)
        }
        val view = buildPanel(ContextThemeWrapper(service, android.R.style.Theme_DeviceDefault_Light))
        windowManager.addView(view, layoutParams)
        params = layoutParams
        root = view
    }

    fun hide() {
        val view = root ?: return
        finishProbe("aborted")
        root = null
        params = null
        try {
            windowManager.removeView(view)
        } catch (_: IllegalArgumentException) {
            // ウィンドウトークン無効化などで削除済み
        }
    }

    // ---- パネル ----

    private fun buildPanel(context: Context): LinearLayout {
        val panel = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.argb(235, 250, 250, 250))
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }

        val header = LinearLayout(context).apply { gravity = Gravity.CENTER_VERTICAL }
        marker = View(context).apply { setBackgroundColor(MARKER_COLOR) }
        header.addView(marker, LinearLayout.LayoutParams(dp(24), dp(24)))
        val handle = TextView(context).apply {
            text = "≡ Phase0"
            setTextColor(Color.BLACK)
            textSize = 14f
            setPadding(dp(8), dp(8), dp(8), dp(8))
        }
        attachDrag(handle)
        header.addView(handle, LinearLayout.LayoutParams(0, WRAP, 1f))
        collapseButton = smallButton(context, "−") { setCollapsed(body.visibility == View.VISIBLE) }
        header.addView(collapseButton, LinearLayout.LayoutParams(dp(48), WRAP))
        header.addView(smallButton(context, "×") { hide() }, LinearLayout.LayoutParams(dp(48), WRAP))
        panel.addView(header, LinearLayout.LayoutParams(dp(PANEL_WIDTH_DP), WRAP))

        body = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }
        status = TextView(context).apply {
            text = "待機中"
            setTextColor(OverlayController.TEXT_COLOR_PRIMARY)
            textSize = 14f
            setLineSpacing(0f, 1.25f)
        }
        body.addView(status)

        val delayButton = smallButton(context, "P0-1 delay=${P01_DELAYS[p01DelayIndex]}") {}
        delayButton.setOnClickListener {
            p01DelayIndex = (p01DelayIndex + 1) % P01_DELAYS.size
            delayButton.text = "P0-1 delay=${P01_DELAYS[p01DelayIndex]}"
        }
        addRow(context, smallButton(context, "P0-1 間隔") { runP01() }, delayButton)
        addRow(
            context,
            smallButton(context, "P0-2 写込") { runP02() },
            smallButton(context, "P0-3 輝度") { runP03() },
        )
        addRow(
            context,
            smallButton(context, "P0-4 pull") { runP04() },
            smallButton(context, "P0-5 環境") { runP05() },
        )
        addRow(
            context,
            smallButton(context, "P0-6 A/B") { runP06() },
            smallButton(context, "P0-7 誤爆") { runP07() },
        )
        addRow(
            context,
            smallButton(context, "P0-8 静止") { runP08() },
            smallButton(context, "P0-9 形式") { runP09() },
        )
        val keepButton = smallButton(context, keepLabel()) {}
        keepButton.setOnClickListener {
            if (activeProbe == null) {
                p10KeepScreenOn = !p10KeepScreenOn
                keepButton.text = keepLabel()
            }
        }
        val blinkButton = smallButton(context, blinkLabel()) {}
        blinkButton.setOnClickListener {
            if (activeProbe == null) {
                p10InvisMode = InvisMode.values()[(p10InvisMode.ordinal + 1) % InvisMode.values().size]
                blinkButton.text = blinkLabel()
            }
        }
        addRow(context, keepButton, blinkButton)
        addRow(context, smallButton(context, "P0-10 開始/停止") { toggleP10() })
        panel.addView(body, LinearLayout.LayoutParams(dp(PANEL_WIDTH_DP), WRAP))
        return panel
    }

    private fun keepLabel() = "KEEP_ON=${if (p10KeepScreenOn) "有" else "無"}"

    private fun blinkLabel() = "INVIS=${p10InvisMode.label}"

    private fun smallButton(context: Context, label: String, onClick: () -> Unit) =
        Button(context).apply {
            text = label
            textSize = 14f
            isAllCaps = false
            setOnClickListener { onClick() }
        }

    private fun addRow(context: Context, vararg buttons: Button) {
        val row = LinearLayout(context)
        buttons.forEach { row.addView(it, LinearLayout.LayoutParams(0, WRAP, 1f)) }
        body.addView(row)
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun attachDrag(handle: View) {
        var downX = 0f
        var downY = 0f
        var startX = 0
        var startY = 0
        handle.setOnTouchListener { _, event ->
            val lp = params ?: return@setOnTouchListener false
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = event.rawX
                    downY = event.rawY
                    startX = lp.x
                    startY = lp.y
                }
                MotionEvent.ACTION_MOVE -> {
                    // パネルが画面外へ出ないようにする
                    val bounds = screenBounds()
                    val maxX = (bounds.width() - (root?.width ?: 0)).coerceAtLeast(0)
                    val maxY = (bounds.height() - (root?.height ?: 0)).coerceAtLeast(0)
                    lp.x = (startX + (event.rawX - downX).toInt()).coerceIn(0, maxX)
                    lp.y = (startY + (event.rawY - downY).toInt()).coerceIn(0, maxY)
                    applyParams()
                }
            }
            true
        }
    }

    private fun setCollapsed(collapsed: Boolean) {
        body.visibility = if (collapsed) View.GONE else View.VISIBLE
        collapseButton.text = if (collapsed) "＋" else "−"
    }

    private fun applyParams() {
        val view = root ?: return
        val lp = params ?: return
        windowManager.updateViewLayout(view, lp)
    }

    private fun setPanelVisible(visible: Boolean) {
        root?.visibility = if (visible) View.VISIBLE else View.INVISIBLE
    }

    // ---- 実行管理 ----

    private fun startProbe(probeId: String, keepScreenOn: Boolean = true): Boolean {
        activeProbe?.let {
            status.text = "$it 実行中"
            return false
        }
        activeProbe = probeId
        generation++
        status.text = "$probeId 実行中"
        if (keepScreenOn) {
            params?.let { it.flags = BASE_FLAGS or WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON }
            applyParams()
        }
        Phase0ProbeLogger.log(probeId, "start")
        return true
    }

    /** 正常終了・失敗・中断のすべてで通る後始末（可視性・輝度・フラグ・タイマーを復元）。 */
    private fun finishProbe(result: String) {
        val probeId = activeProbe ?: return
        activeProbe = null
        generation++
        handler.removeCallbacksAndMessages(null)
        watchdog = null
        try {
            params?.let { it.flags = BASE_FLAGS }
            restore?.invoke()
            applyParams()
        } finally {
            restore = null
            setPanelVisible(true)
            status.text = "$probeId $result"
            Phase0ProbeLogger.log(probeId, "end", mapOf("result" to result))
        }
    }

    private fun fail(e: Exception) {
        activeProbe?.let {
            Phase0ProbeLogger.log(it, "error", mapOf("type" to e.javaClass.simpleName))
        }
        finishProbe("failed")
    }

    private inline fun guarded(gen: Int, block: () -> Unit) {
        if (gen != generation) return
        try {
            block()
        } catch (e: Exception) {
            fail(e)
        }
    }

    private fun later(delayMs: Long, block: () -> Unit) {
        val gen = generation
        handler.postDelayed({ guarded(gen, block) }, delayMs)
    }

    /** コールバックが返らない場合でもパネルを必ず復帰させる。 */
    private fun armWatchdog(timeoutMs: Long = WATCHDOG_MS) {
        disarmWatchdog()
        val gen = generation
        val task = Runnable { guarded(gen) { finishProbe("timeout") } }
        watchdog = task
        handler.postDelayed(task, timeoutMs)
    }

    private fun disarmWatchdog() {
        watchdog?.let { handler.removeCallbacks(it) }
        watchdog = null
    }

    /** OS の撮影間隔制限を避けて 1 枚撮影し、[extract] の後に必ず `recycle()` する。 */
    private fun <T> capture(
        extract: (Bitmap) -> T,
        minIntervalMs: Long = MIN_CAPTURE_INTERVAL_MS,
        onDone: (T?, Int?) -> Unit,
    ) {
        val wait = (lastCaptureRequestMs + minIntervalMs - SystemClock.elapsedRealtime()).coerceAtLeast(0)
        later(wait) {
            val gen = generation
            armWatchdog()
            lastCaptureRequestMs = SystemClock.elapsedRealtime()
            service.captureScreenBitmap { bitmap, errorCode ->
                try {
                    guarded(gen) {
                        disarmWatchdog()
                        onDone(bitmap?.let(extract), errorCode)
                    }
                } finally {
                    bitmap?.recycle()
                }
            }
        }
    }

    /** [capture] の失敗時はログを残してプローブを終了する。 */
    private fun <T : Any> captureOrFail(extract: (Bitmap) -> T, onSuccess: (T) -> Unit) {
        capture(extract) { value, errorCode ->
            if (value == null) {
                Phase0ProbeLogger.log(activeProbe.orEmpty(), "captureFailed", mapOf("errorCode" to errorCode))
                finishProbe("failed")
            } else {
                onSuccess(value)
            }
        }
    }

    // ---- 画面・ジェスチャ ----

    private fun screenBounds(): Rect = windowManager.maximumWindowMetrics.bounds

    private fun baseRoi(): RoiRect {
        val bounds = screenBounds()
        return RoiPrefs(service).computeCurrentBaseRoi(bounds.width(), bounds.height())
    }

    private data class Swipe(val x: Float, val startY: Float, val endY: Float)

    private fun plannedSwipe(roi: RoiRect): Swipe {
        val plannedDy = RoiPrefs.computePlannedDy(roi)
        val startY = (roi.top + roi.bottom) / 2f + plannedDy / 2f
        // 下向きに読み進めるため、指は下から上へ動かす
        return Swipe(screenBounds().width() * 0.5f, startY, startY - plannedDy)
    }

    /** パネルを隠してからジェスチャを送る（開始座標でパネルが受けないようにする）。 */
    private fun performSwipe(swipe: Swipe, continued: Boolean, onDone: (Boolean) -> Unit) {
        setPanelVisible(false)
        later(HIDE_SETTLE_MS) {
            val gen = generation
            armWatchdog()
            val done: (Boolean) -> Unit = { completed ->
                guarded(gen) {
                    disarmWatchdog()
                    onDone(completed)
                }
            }
            val movePath = Path().apply {
                moveTo(swipe.x, swipe.startY)
                lineTo(swipe.x, swipe.endY)
            }
            if (!continued) {
                val stroke = GestureDescription.StrokeDescription(movePath, 0, DRAG_MS)
                service.runGesture(gestureOf(stroke)) { done(it) }
            } else {
                val move = GestureDescription.StrokeDescription(movePath, 0, DRAG_MS, true)
                service.runGesture(gestureOf(move)) { moved ->
                    if (!moved) {
                        done(false)
                    } else {
                        // 中断されても指を離すため、世代に関係なく後続ストロークは送る
                        val holdPath = Path().apply {
                            moveTo(swipe.x, swipe.endY)
                            lineTo(swipe.x, swipe.endY - 1f)
                        }
                        val hold = move.continueStroke(holdPath, 0, HOLD_MS, false)
                        service.runGesture(gestureOf(hold)) { done(it) }
                    }
                }
            }
        }
    }

    private fun gestureOf(stroke: GestureDescription.StrokeDescription) =
        GestureDescription.Builder().addStroke(stroke).build()

    private fun pixelsOf(bitmap: Bitmap, rect: Rect): IntArray {
        val r = Rect(rect)
        if (!r.intersect(0, 0, bitmap.width, bitmap.height)) return IntArray(0)
        val pixels = IntArray(r.width() * r.height())
        bitmap.getPixels(pixels, 0, r.width(), r.left, r.top, r.width(), r.height())
        return pixels
    }

    private fun rowLuma(bitmap: Bitmap, roi: RoiRect): FloatArray {
        val top = roi.top.coerceIn(0, bitmap.height)
        val bottom = roi.bottom.coerceIn(top, bitmap.height)
        // スクロールバーの影響を避けるため左右 5% を除外する
        val left = bitmap.width / 20
        val width = bitmap.width - left * 2
        val line = IntArray(width)
        return FloatArray(bottom - top) { row ->
            bitmap.getPixels(line, 0, width, left, top + row, width, 1)
            var sum = 0f
            var count = 0
            for (i in 0 until width step 2) {
                val p = line[i]
                sum += 0.299f * Color.red(p) + 0.587f * Color.green(p) + 0.114f * Color.blue(p)
                count++
            }
            sum / count
        }
    }

    /** [Phase0Math.estimateRowSadDy] と同じ定義で、指定 `dy` の重なり部分の平均絶対差を返す。 */
    private fun rowSadAt(prevRows: FloatArray, currRows: FloatArray, dy: Int): Double {
        val from = maxOf(0, -dy)
        val until = minOf(currRows.size, currRows.size - dy)
        if (until <= from) return Double.NaN
        var sum = 0.0
        for (y in from until until) {
            sum += abs(currRows[y] - prevRows[y + dy]).toDouble()
        }
        return sum / (until - from)
    }

    private fun roiRect(roi: RoiRect) = Rect(roi.left, roi.top, roi.right, roi.bottom)

    // ---- P0-1 最短撮影間隔 ----

    private fun runP01() {
        if (!startProbe("P0-1")) return
        val delayMs = P01_DELAYS[p01DelayIndex]
        var previousRequest: Long? = null

        fun shot(index: Int) {
            val gen = generation
            armWatchdog()
            val requested = SystemClock.elapsedRealtime()
            val interval = previousRequest?.let { requested - it }
            previousRequest = requested
            lastCaptureRequestMs = requested
            service.captureScreenBitmap { bitmap, errorCode ->
                try {
                    guarded(gen) {
                        disarmWatchdog()
                        Phase0ProbeLogger.log(
                            "P0-1", "capture",
                            mapOf(
                                "index" to index,
                                "delayMs" to delayMs,
                                "ok" to (bitmap != null),
                                "errorCode" to errorCode,
                                "elapsedMs" to SystemClock.elapsedRealtime() - requested,
                                "intervalMs" to interval,
                            ),
                        )
                        if (index < P01_COUNT) later(delayMs) { shot(index + 1) } else finishProbe("done")
                    }
                } finally {
                    bitmap?.recycle()
                }
            }
        }
        // 直前の別プローブの撮影が 1 回目に影響しないよう間を空ける
        later(P01_START_DELAY_MS) { shot(1) }
    }

    // ---- P0-2 オーバーレイ写り込み ----

    private fun runP02() {
        if (!startProbe("P0-2")) return
        // ステータス更新後のレイアウト確定を待ってからマーカー位置を取る
        later(HIDE_SETTLE_MS) {
            val location = IntArray(2)
            marker.getLocationOnScreen(location)
            val rect = Rect(location[0], location[1], location[0] + marker.width, location[1] + marker.height)
            val hits: (Bitmap) -> Pair<Int, Int> = { bitmap ->
                val pixels = pixelsOf(bitmap, rect)
                Phase0Math.countColorHits(pixels, MARKER_COLOR) to pixels.size
            }
            captureOrFail(hits) { (visibleHits, total) ->
                // 撮影間隔の待ちを先に済ませ、INVISIBLE 化から正確に 120ms 後に撮る
                later(MIN_CAPTURE_INTERVAL_MS) {
                    setPanelVisible(false)
                    later(INVISIBLE_CAPTURE_DELAY_MS) {
                        captureOrFail(hits) { (hiddenHits, _) ->
                            Phase0ProbeLogger.log(
                                "P0-2", "marker",
                                mapOf(
                                    "markerPixels" to total,
                                    "hitsVisible" to visibleHits,
                                    "hitsInvisible" to hiddenHits,
                                    "left" to rect.left,
                                    "top" to rect.top,
                                    "width" to rect.width(),
                                    "height" to rect.height(),
                                ),
                            )
                            finishProbe("done")
                        }
                    }
                }
            }
        }
    }

    // ---- P0-3 輝度最小化 ----

    private fun runP03() {
        if (!startProbe("P0-3")) return
        val lp = params ?: return finishProbe("failed")
        val originalBrightness = lp.screenBrightness
        val originalY = lp.y
        val wasCollapsed = body.visibility != View.VISIBLE
        // 輝度指定は可視ウィンドウでのみ効くため隠さず、中央サンプルに重ならない上端へ縮小する
        setCollapsed(true)
        lp.y = 0
        applyParams()
        restore = {
            lp.screenBrightness = originalBrightness
            lp.y = originalY
            applyParams()
            setCollapsed(wasCollapsed)
        }
        val bounds = screenBounds()
        val sample = Rect(bounds.width() / 4, bounds.height() * 2 / 5, bounds.width() * 3 / 4, bounds.height() * 3 / 5)
        later(BRIGHTNESS_WAIT_MS) {
            captureOrFail({ pixelsOf(it, sample) }) { before ->
                // 通常輝度の 2 枚目（画面自体の変化を測る対照）
                captureOrFail({ pixelsOf(it, sample) }) { control ->
                    lp.screenBrightness = MIN_BRIGHTNESS
                    applyParams()
                    later(BRIGHTNESS_WAIT_MS) {
                        captureOrFail({ pixelsOf(it, sample) }) { dimmed ->
                            Phase0ProbeLogger.log(
                                "P0-3", "diff",
                                mapOf(
                                    "originalBrightness" to originalBrightness,
                                    "minBrightness" to MIN_BRIGHTNESS,
                                    "samplePixels" to before.size,
                                    "controlMeanAbsDiff" to Phase0Math.computeMeanAbsDiff(before, control),
                                    "controlMaxChannelDiff" to Phase0Math.computeMaxChannelDiff(before, control),
                                    "dimMeanAbsDiff" to Phase0Math.computeMeanAbsDiff(control, dimmed),
                                    "dimMaxChannelDiff" to Phase0Math.computeMaxChannelDiff(control, dimmed),
                                ),
                            )
                            finishProbe("done")
                        }
                    }
                }
            }
        }
    }

    // ---- P0-4 / P0-5 ----

    private fun runP04() {
        if (!startProbe("P0-4", keepScreenOn = false)) return
        guarded(generation) {
            val dir = service.getExternalFilesDir(null)
            if (dir == null) {
                Phase0ProbeLogger.log("P0-4", "write", mapOf("ok" to false, "path" to null))
                finishProbe("failed")
            } else {
                val file = File(dir, "probe_service_test.txt")
                file.writeText("phase0 synthetic probe file\n")
                Phase0ProbeLogger.log(
                    "P0-4", "write",
                    mapOf("ok" to file.isFile, "path" to file.absolutePath, "bytes" to file.length()),
                )
                finishProbe("done")
            }
        }
    }

    private fun runP05() {
        if (!startProbe("P0-5", keepScreenOn = false)) return
        guarded(generation) {
            val bounds = screenBounds()
            Phase0ProbeLogger.log(
                "P0-5", "environment",
                mapOf(
                    "release" to Build.VERSION.RELEASE,
                    "sdkInt" to Build.VERSION.SDK_INT,
                    "manufacturer" to Build.MANUFACTURER,
                    "model" to Build.MODEL,
                    "screenWidth" to bounds.width(),
                    "screenHeight" to bounds.height(),
                    "densityDpi" to service.resources.configuration.densityDpi,
                    "serviceConnected" to (CaptureAccessibilityService.instance != null),
                ),
            )
            finishProbe("done")
        }
    }

    // ---- P0-6 終端ホールド方式 A/B ----

    private fun runP06() {
        if (!startProbe("P0-6")) return
        val roi = baseRoi()
        val plannedDy = RoiPrefs.computePlannedDy(roi)
        val swipe = plannedSwipe(roi)
        val inWindow = mutableMapOf("single" to 0, "continued" to 0)
        val validTrials = mutableMapOf("single" to 0, "continued" to 0)

        fun trial(index: Int) {
            if (index >= P06_TRIALS_PER_METHOD * 2) {
                Phase0ProbeLogger.log(
                    "P0-6", "summary",
                    mapOf(
                        "trialsPerMethod" to P06_TRIALS_PER_METHOD,
                        "singleValid" to validTrials["single"],
                        "continuedValid" to validTrials["continued"],
                        "singleInWindow" to inWindow["single"],
                        "continuedInWindow" to inWindow["continued"],
                    ),
                )
                finishProbe("done")
                return
            }
            // 会話内容の偏りを抑えるため A/B を交互に実行する
            val continued = index % 2 == 1
            val method = if (continued) "continued" else "single"
            setPanelVisible(false)
            later(INVISIBLE_CAPTURE_DELAY_MS) {
                captureOrFail({ rowLuma(it, roi) }) { before ->
                    performSwipe(swipe, continued) { completed ->
                        val settle = SETTLE_MS + if (continued) 0L else HOLD_MS
                        later(settle) {
                            captureOrFail({ rowLuma(it, roi) }) { after ->
                                val h = before.size
                                val dy = Phase0Math.estimateRowSadDy(before, after, -h / 4, h * 3 / 4)
                                // 未完了のジェスチャは判定・集計の対象外
                                val ok = if (completed) Phase0Math.isWithinDyWindow(dy, plannedDy) else null
                                if (completed) validTrials[method] = validTrials.getValue(method) + 1
                                if (ok == true) inWindow[method] = inWindow.getValue(method) + 1
                                Phase0ProbeLogger.log(
                                    "P0-6", "trial",
                                    mapOf(
                                        "method" to method,
                                        "trial" to index / 2 + 1,
                                        "completed" to completed,
                                        "valid" to completed,
                                        "plannedDy" to plannedDy,
                                        "measuredDy" to dy,
                                        "bestSad" to rowSadAt(before, after, dy),
                                        "withinWindow" to ok,
                                    ),
                                )
                                later(BETWEEN_TRIALS_MS) { trial(index + 1) }
                            }
                        }
                    }
                }
            }
        }
        guarded(generation) { trial(0) }
    }

    // ---- P0-7 誤タップ・長押し誤爆 ----

    private fun runP07() {
        if (!startProbe("P0-7")) return
        val swipe = plannedSwipe(baseRoi())
        val startedAt = System.currentTimeMillis()
        performSwipe(swipe, continued = true) { completed ->
            Phase0ProbeLogger.log(
                "P0-7", "swipe",
                mapOf(
                    "startX" to swipe.x,
                    "startY" to swipe.startY,
                    "endX" to swipe.x,
                    "endY" to swipe.endY,
                    "dragMs" to DRAG_MS,
                    "holdMs" to HOLD_MS,
                    "completed" to completed,
                    "startedAtMs" to startedAt,
                    "finishedAtMs" to System.currentTimeMillis(),
                ),
            )
            // 長押しメニュー等を目視できるよう、少し待ってからパネルを戻す
            later(SETTLE_MS) { finishProbe("done") }
        }
    }

    // ---- P0-8 静止時間 ----

    private fun runP08() {
        if (!startProbe("P0-8")) return
        val roi = baseRoi()
        performSwipe(plannedSwipe(roi), continued = true) { completed ->
            val scrolledAt = SystemClock.elapsedRealtime()
            var previous: IntArray? = null
            Phase0ProbeLogger.log("P0-8", "scrolled", mapOf("completed" to completed))

            fun sample(index: Int) {
                val targetMs = P08_TARGETS_MS[index]
                later((scrolledAt + targetMs - SystemClock.elapsedRealtime()).coerceAtLeast(0)) {
                    // OS の下限（333ms）より短い 300ms 刻みは撮れないため、実時刻を併記する
                    var actualMs = 0L
                    capture({ bitmap ->
                        actualMs = lastCaptureRequestMs - scrolledAt
                        pixelsOf(bitmap, roiRect(roi))
                    }, P08_MIN_INTERVAL_MS) { pixels, errorCode ->
                        val prev = previous
                        val comparable = prev != null && pixels != null && prev.size == pixels.size
                        Phase0ProbeLogger.log(
                            "P0-8", "frame",
                            mapOf(
                                "targetMs" to targetMs,
                                "actualMs" to if (pixels != null) actualMs else null,
                                "errorCode" to errorCode,
                                "meanAbsDiff" to if (comparable) Phase0Math.computeMeanAbsDiff(prev!!, pixels!!) else null,
                                "maxChannelDiff" to if (comparable) Phase0Math.computeMaxChannelDiff(prev!!, pixels!!) else null,
                            ),
                        )
                        previous = pixels
                        if (index + 1 < P08_TARGETS_MS.size) sample(index + 1) else finishProbe("done")
                    }
                }
            }
            sample(0)
        }
    }

    // ---- P0-9 WebP / PNG ----

    private fun runP09() {
        if (!startProbe("P0-9")) return
        val captureRoi = RoiPrefs.computeCaptureRoi(baseRoi(), screenBounds().height())
        setPanelVisible(false)
        later(INVISIBLE_CAPTURE_DELAY_MS.coerceAtLeast(lastCaptureRequestMs + MIN_CAPTURE_INTERVAL_MS - SystemClock.elapsedRealtime())) {
            val gen = generation
            armWatchdog()
            lastCaptureRequestMs = SystemClock.elapsedRealtime()
            service.captureScreenBitmap { bitmap, errorCode ->
                if (bitmap == null || gen != generation) {
                    bitmap?.recycle()
                    guarded(gen) {
                        Phase0ProbeLogger.log("P0-9", "captureFailed", mapOf("errorCode" to errorCode))
                        finishProbe("failed")
                    }
                } else {
                    guarded(gen) {
                        setPanelVisible(true)
                        status.text = "P0-9 エンコード中"
                        armWatchdog(ENCODE_WATCHDOG_MS)
                    }
                    encodeAndRecycle(bitmap, captureRoi, gen)
                }
            }
        }
    }

    /** エンコードは ANR を避けて別スレッドで行う。[bitmap] はここで解放する。 */
    private fun encodeAndRecycle(bitmap: Bitmap, captureRoi: RoiRect, gen: Int) {
        Thread {
            var error: Exception? = null
            try {
                encodeAllFormats(bitmap, "full")
                val r = roiRect(captureRoi)
                check(r.intersect(0, 0, bitmap.width, bitmap.height)) { "captureRoi out of bitmap" }
                val roiBitmap = Bitmap.createBitmap(bitmap, r.left, r.top, r.width(), r.height())
                try {
                    encodeAllFormats(roiBitmap, "captureRoi")
                } finally {
                    roiBitmap.recycle()
                }
            } catch (e: Exception) {
                error = e
            } finally {
                bitmap.recycle()
            }
            handler.post { guarded(gen) { error?.let { fail(it) } ?: finishProbe("done") } }
        }.start()
    }

    private fun encodeAllFormats(bitmap: Bitmap, region: String) {
        for (quality in P09_WEBP_QUALITIES) {
            encode(bitmap, region, Bitmap.CompressFormat.WEBP_LOSSLESS, quality)
        }
        encode(bitmap, region, Bitmap.CompressFormat.PNG, P09_PNG_QUALITY)
    }

    private fun encode(bitmap: Bitmap, region: String, format: Bitmap.CompressFormat, quality: Int) {
        val runsMs = mutableListOf<Double>()
        var totalBytes = 0L
        var ok = true
        repeat(P09_RUNS) {
            val out = ByteArrayOutputStream()
            val started = SystemClock.elapsedRealtimeNanos()
            ok = bitmap.compress(format, quality, out) && ok
            runsMs.add((SystemClock.elapsedRealtimeNanos() - started) / 1_000_000.0)
            totalBytes += out.size()
        }
        Phase0ProbeLogger.log(
            "P0-9", "encode",
            mapOf(
                "region" to region,
                "format" to format.name,
                "quality" to quality,
                "runs" to P09_RUNS,
                "ok" to ok,
                "avgMs" to runsMs.average(),
                "runsMs" to JSONArray(runsMs),
                "avgBytes" to totalBytes / P09_RUNS,
                "width" to bitmap.width,
                "height" to bitmap.height,
            ),
        )
    }

    // ---- P0-10 画面タイムアウト・自動ロック ----

    private fun toggleP10() {
        if (activeProbe == "P0-10") {
            finishProbe("stopped")
            return
        }
        if (!startProbe("P0-10", keepScreenOn = p10KeepScreenOn)) return
        val power = service.getSystemService(PowerManager::class.java)
        val keyguard = service.getSystemService(KeyguardManager::class.java)
        val startedAt = SystemClock.elapsedRealtime()
        var lastReportAt: Long? = null

        // ALWAYS は停止ボタンを押せないため時間で打ち切る
        fun expireAlways() {
            val elapsed = SystemClock.elapsedRealtime() - startedAt
            if (p10InvisMode == InvisMode.ALWAYS && elapsed >= P10_ALWAYS_LIMIT_MS) finishProbe("autoStopped")
        }

        fun state(): Map<String, Any?> = mapOf(
            "elapsedSec" to (SystemClock.elapsedRealtime() - startedAt) / 1000,
            "keepScreenOn" to p10KeepScreenOn,
            "invisMode" to p10InvisMode.name,
            "isInteractive" to power.isInteractive,
            "isKeyguardLocked" to keyguard.isKeyguardLocked,
        )

        // Handler はスリープ中に進まないため、消灯・復帰はブロードキャストでも記録する
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                Phase0ProbeLogger.log("P0-10", "broadcast", state() + ("action" to intent.action))
                // Handler のタイマーはスリープ中に遅れるので、復帰時にも期限を確認する
                expireAlways()
            }
        }
        restore = {
            try {
                service.unregisterReceiver(receiver)
            } catch (e: IllegalArgumentException) {
                // 登録前に失敗した場合
                Phase0ProbeLogger.log("P0-10", "unregisterSkipped", mapOf("message" to e.message))
            }
        }

        fun report() {
            // elapsedRealtime はスリープ時間を含むので、deltaMs で取りこぼしが分かる
            val now = SystemClock.elapsedRealtime()
            val delta = lastReportAt?.let { now - it }
            lastReportAt = now
            Phase0ProbeLogger.log("P0-10", "state", state() + ("deltaMs" to delta))
            later(P10_REPORT_MS) { report() }
        }

        // 停止ボタンを押せるよう、撮影周期ごとに 150ms だけ INVISIBLE にする
        fun blink() {
            later(P10_CYCLE_MS - P10_INVISIBLE_MS) {
                setPanelVisible(false)
                later(P10_INVISIBLE_MS) {
                    setPanelVisible(true)
                    blink()
                }
            }
        }

        guarded(generation) {
            val filter = IntentFilter().apply {
                addAction(Intent.ACTION_SCREEN_OFF)
                addAction(Intent.ACTION_SCREEN_ON)
                addAction(Intent.ACTION_USER_PRESENT)
            }
            service.registerReceiver(receiver, filter)
            report()
            when (p10InvisMode) {
                InvisMode.NONE -> Unit
                InvisMode.BLINK -> blink()
                InvisMode.ALWAYS -> {
                    setPanelVisible(false)
                    later(P10_ALWAYS_LIMIT_MS) { finishProbe("autoStopped") }
                }
            }
        }
    }

    private fun dp(value: Int): Int = (value * service.resources.displayMetrics.density).toInt()

    private companion object {
        const val WRAP = LinearLayout.LayoutParams.WRAP_CONTENT
        const val BASE_FLAGS =
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL
        const val PANEL_WIDTH_DP = 280
        val MARKER_COLOR = 0xFFFF00FF.toInt()

        const val MIN_CAPTURE_INTERVAL_MS = 400L
        const val HIDE_SETTLE_MS = 150L
        const val INVISIBLE_CAPTURE_DELAY_MS = 120L
        const val WATCHDOG_MS = 15_000L
        const val ENCODE_WATCHDOG_MS = 360_000L

        const val DRAG_MS = 400L
        const val HOLD_MS = 120L
        const val SETTLE_MS = 900L
        const val BETWEEN_TRIALS_MS = 500L

        val P01_DELAYS = longArrayOf(0L, 200L, 400L, 600L)
        const val P01_COUNT = 10
        const val P01_START_DELAY_MS = 1_000L

        const val MIN_BRIGHTNESS = OverlayController.DIM_BRIGHTNESS
        const val BRIGHTNESS_WAIT_MS = 400L

        const val P06_TRIALS_PER_METHOD = 5

        val P08_TARGETS_MS = longArrayOf(0L, 300L, 600L, 900L, 1200L, 1500L)
        const val P08_MIN_INTERVAL_MS = 350L

        const val P09_RUNS = 3
        // WEBP_LOSSLESS の quality は圧縮努力度（0=最速、100=最遅）。PNG では無視される
        val P09_WEBP_QUALITIES = intArrayOf(0, 50, 100)
        const val P09_PNG_QUALITY = 100

        const val P10_REPORT_MS = 5_000L
        const val P10_CYCLE_MS = 1_400L
        const val P10_INVISIBLE_MS = 150L
        const val P10_ALWAYS_LIMIT_MS = 60_000L
    }
}
