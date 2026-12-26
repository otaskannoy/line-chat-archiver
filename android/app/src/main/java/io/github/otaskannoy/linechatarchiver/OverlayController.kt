package io.github.otaskannoy.linechatarchiver

import android.accessibilityservice.AccessibilityService
import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.util.Log
import android.view.ContextThemeWrapper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.math.abs

/**
 * 撮影前の ROI 調整、再開確認、撮影中の停止ボタン、画面消灯防止のオーバーレイを管理する。
 *
 * 停止ボタンと消灯防止ビューは別ウィンドウにする。`INVISIBLE` のウィンドウでは
 * `FLAG_KEEP_SCREEN_ON` が効かないため（Phase 0 `P0-10`）、撮影直前に隠すのは停止ボタンだけとする。
 * 公開メソッドはすべてメインスレッドから呼ぶこと。
 */
class OverlayController(private val service: AccessibilityService) {

    private val windowManager = service.getSystemService(WindowManager::class.java)
    private val themedContext: Context =
        ContextThemeWrapper(service, android.R.style.Theme_DeviceDefault_Light)

    private var roiAdjuster: View? = null
    private var floatingPrompt: View? = null
    private var stopButton: TextView? = null
    private var keepScreenOnView: View? = null

    // ---- 開始前の ROI 調整 ----

    /**
     * 上下 2 本のガイド線を調整する全画面オーバーレイを表示する。
     * 表示できなかったときは `onCancel` を呼ぶ。調整結果の保存は呼び出し側が行う。
     */
    fun showRoiAdjuster(
        initialTopRatio: Float,
        initialBottomRatio: Float,
        onStart: (topRatio: Float, bottomRatio: Float) -> Unit,
        onCancel: () -> Unit,
    ) {
        hideRoiAdjuster()
        val view = RoiAdjusterView(
            context = themedContext,
            initialTopRatio = initialTopRatio,
            initialBottomRatio = initialBottomRatio,
            onStart = { top, bottom ->
                hideRoiAdjuster()
                onStart(top, bottom)
            },
            onCancel = {
                hideRoiAdjuster()
                onCancel()
            },
        )
        val params = overlayParams(
            width = WindowManager.LayoutParams.MATCH_PARENT,
            height = WindowManager.LayoutParams.MATCH_PARENT,
            flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
        )
        if (addViewSafely(view, params)) roiAdjuster = view else onCancel()
    }

    fun hideRoiAdjuster() {
        roiAdjuster?.let(::removeViewSafely)
        roiAdjuster = null
    }

    // ---- 開始前・再開確認のフローティングパネル ----

    /**
     * 撮影対象のトーク画面を開いてから ROI 調整に入れるよう、小さな操作パネルを表示する。
     * パネル以外の操作は背後のアプリへ通す。表示できなければ `false` を返し、`onCancel` は呼ばない。
     */
    fun showRoiStartPrompt(onOpenAdjuster: () -> Unit, onCancel: () -> Unit): Boolean =
        showFloatingPrompt(
            message = themedContext.getString(R.string.overlay_roi_start_message),
            positiveLabel = themedContext.getString(R.string.overlay_adjust_roi),
            onConfirm = onOpenAdjuster,
            onCancel = onCancel,
        )

    fun hideRoiStartPrompt() = hideFloatingPrompt()

    /**
     * 対象のトーク画面を開いてから再開できるよう、小さな操作パネルを表示する。
     * パネル以外の操作は背後のアプリへ通す。表示できなければ `false` を返し、`onCancel` は呼ばない。
     */
    fun showResumePrompt(onResume: () -> Unit, onCancel: () -> Unit): Boolean =
        showFloatingPrompt(
            message = themedContext.getString(R.string.overlay_resume_message),
            positiveLabel = themedContext.getString(R.string.overlay_resume),
            onConfirm = onResume,
            onCancel = onCancel,
        )

    fun hideResumePrompt() = hideFloatingPrompt()

    private fun showFloatingPrompt(
        message: String,
        positiveLabel: String,
        onConfirm: () -> Unit,
        onCancel: () -> Unit,
    ): Boolean {
        hideFloatingPrompt()
        val messageView = TextView(themedContext).apply {
            text = message
            setTextColor(TEXT_COLOR_PRIMARY)
            textSize = 17f
            setLineSpacing(0f, 1.3f)
            setPadding(0, 0, 0, dp(4))
            gravity = Gravity.CENTER
        }
        val buttons = LinearLayout(themedContext).apply {
            gravity = Gravity.CENTER
            addView(
                panelButton(themedContext, themedContext.getString(R.string.overlay_cancel)) {
                    hideFloatingPrompt()
                    onCancel()
                },
            )
            addView(
                panelButton(themedContext, positiveLabel) {
                    hideFloatingPrompt()
                    onConfirm()
                },
            )
        }
        val view = panelLayout(themedContext).apply {
            addView(messageView)
            addView(buttons)
        }
        val bars = windowManager.maximumWindowMetrics.windowInsets
            .getInsetsIgnoringVisibility(WindowInsets.Type.systemBars())
        val params = overlayParams(
            width = WindowManager.LayoutParams.WRAP_CONTENT,
            height = WindowManager.LayoutParams.WRAP_CONTENT,
            flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            // ナビゲーション操作と LINE の入力欄をふさがない高さまで上げる。
            y = bars.bottom + dp(RESUME_BOTTOM_MARGIN_DP)
        }
        return addViewSafely(view, params).also { added -> if (added) floatingPrompt = view }
    }

    private fun hideFloatingPrompt() {
        floatingPrompt?.let(::removeViewSafely)
        floatingPrompt = null
    }

    // ---- 撮影中の停止ボタン ----

    /** `baseRoi` の外側に停止ボタンを表示する。表示できたら `true` を返す。 */
    fun showStopButton(baseRoi: RoiRect, onStop: () -> Unit): Boolean {
        hideStopButton()
        val metrics = windowManager.maximumWindowMetrics
        val bars = metrics.windowInsets.getInsetsIgnoringVisibility(
            WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout(),
        )
        val band = computeStopButtonBand(
            baseRoi = baseRoi,
            screenHeight = metrics.bounds.height(),
            topInset = bars.top,
            bottomInset = bars.bottom,
            desiredHeight = dp(STOP_HEIGHT_DP),
            minHeight = dp(STOP_MIN_HEIGHT_DP),
        )
        if (band.top < baseRoi.bottom && band.bottom > baseRoi.top) {
            Log.w(TAG, "No room outside baseRoi; stop button overlaps it")
        }

        val view = TextView(themedContext).apply {
            text = stopLabel(themedContext.getString(R.string.overlay_stop_initial_status))
            textSize = 16f
            setTextColor(Color.WHITE)
            setBackgroundColor(STOP_COLOR)
            gravity = Gravity.CENTER
            maxLines = 1
            includeFontPadding = false
            setPadding(dp(12), 0, dp(12), 0)
            setOnClickListener { onStop() }
        }
        val params = overlayParams(
            width = WindowManager.LayoutParams.WRAP_CONTENT,
            height = band.bottom - band.top,
            flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
        ).apply {
            // スクロール操作は画面中央を通るため、右端に寄せて重なりを避ける。
            gravity = Gravity.TOP or Gravity.RIGHT
            x = bars.right + dp(8)
            y = band.top
        }
        return addViewSafely(view, params).also { added -> if (added) stopButton = view }
    }

    /** 撮影への写り込みを防ぐため一時的に隠す。消灯防止ビューには影響しない。 */
    fun setStopButtonVisible(visible: Boolean) {
        stopButton?.visibility = if (visible) View.VISIBLE else View.INVISIBLE
    }

    fun updateStopStatus(text: String) {
        stopButton?.text = stopLabel(text)
    }

    fun hideStopButton() {
        stopButton?.let(::removeViewSafely)
        stopButton = null
    }

    private fun stopLabel(status: String) =
        themedContext.getString(R.string.overlay_stop_label, status)

    // ---- 撮影中の消灯防止 ----

    /**
     * 画面消灯を防ぐ透明な 1×1 px ビューを常駐させる。表示できたら `true` を返す。
     * 消灯防止が切れるため `alpha` や `visibility` は変更しない。
     */
    fun showKeepScreenOn(dimScreen: Boolean): Boolean {
        hideKeepScreenOn()
        val view = View(service).apply { setBackgroundColor(Color.TRANSPARENT) }
        val params = overlayParams(
            width = 1,
            height = 1,
            flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON,
        ).apply {
            if (dimScreen) screenBrightness = DIM_BRIGHTNESS
        }
        return addViewSafely(view, params).also { added -> if (added) keepScreenOnView = view }
    }

    /** 自動ロックを再び許可する。輝度の指定もウィンドウの削除と同時に解除される。 */
    fun hideKeepScreenOn() {
        keepScreenOnView?.let(::removeViewSafely)
        keepScreenOnView = null
    }

    // ---- 共通 ----

    /** すべてのオーバーレイを閉じる。1 つの失敗で残りの後始末を止めない。 */
    fun hideAll() {
        listOf(
            ::hideRoiAdjuster,
            ::hideFloatingPrompt,
            ::hideStopButton,
            ::hideKeepScreenOn,
        ).forEach { hide ->
            try {
                hide()
            } catch (e: RuntimeException) {
                Log.w(TAG, "Failed to hide overlay: ${e.javaClass.simpleName}")
            }
        }
    }

    /** 座標をスクリーンショットと同じ「画面全体の左上基準」にそろえたウィンドウ設定。 */
    private fun overlayParams(width: Int, height: Int, flags: Int) =
        WindowManager.LayoutParams(
            width,
            height,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            flags or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 0
            y = 0
            // 既定ではシステムバーと切り欠きを避けて配置され、座標がずれる。
            fitInsetsTypes = 0
            layoutInDisplayCutoutMode =
                WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
        }

    private fun addViewSafely(view: View, params: WindowManager.LayoutParams): Boolean =
        try {
            windowManager.addView(view, params)
            true
        } catch (e: RuntimeException) {
            // BadTokenException のほか、切断直後などに別の実行時例外になる場合もある。
            Log.w(TAG, "Failed to add overlay: ${e.javaClass.simpleName}")
            false
        }

    private fun removeViewSafely(view: View) {
        try {
            windowManager.removeView(view)
        } catch (e: IllegalArgumentException) {
            // サービス切断などで、すでに削除されている。
            Log.w(TAG, "Overlay was already removed")
        }
    }

    private fun dp(value: Int): Int = (value * service.resources.displayMetrics.density).toInt()

    /** 縦方向の半開区間 `[top, bottom)`（px）。 */
    internal data class Band(val top: Int, val bottom: Int)

    internal companion object {
        private const val TAG = "LcaOverlay"
        private const val STOP_HEIGHT_DP = 44
        private const val STOP_MIN_HEIGHT_DP = 32
        private const val RESUME_BOTTOM_MARGIN_DP = 96
        /**
         * 輝度最小化時に指定する値。
         * `0.0f`（`BRIGHTNESS_OVERRIDE_OFF`）は端末によりバックライト完全消灯となる場合があるため避け、
         * 極小正値 `0.0001f` を指定して端末の最小輝度下限（Pixel 10 Pro では `~0.0004` /
         * スライダー 0.0% / 約 2 nit）へ安全にクランプさせる。
         */
        internal const val DIM_BRIGHTNESS = 0.0001f
        private const val STOP_COLOR = 0xFFC62828.toInt()
        const val TEXT_COLOR_PRIMARY = 0xFF111111.toInt()

        /** ガイド線どうしの最小間隔（画面高さ比）。 */
        const val MIN_ROI_RATIO = 0.20f

        /** 保存値が範囲外でも、画面内かつ最小間隔以上になるよう補正する。 */
        fun normalizeRatios(topRatio: Float, bottomRatio: Float): Pair<Float, Float> {
            val bottom = bottomRatio.coerceIn(MIN_ROI_RATIO, 1f)
            val top = topRatio.coerceIn(0f, bottom - MIN_ROI_RATIO)
            return top to bottom
        }

        /**
         * 停止ボタンの縦位置を決める。システムバーを除いた上下余白の広い方を使い、
         * 足りなければシステムバー部分も使う。それでも足りないときだけ `baseRoi` に重ねる
         * （操作できないより、停止できることを優先する）。
         */
        fun computeStopButtonBand(
            baseRoi: RoiRect,
            screenHeight: Int,
            topInset: Int,
            bottomInset: Int,
            desiredHeight: Int,
            minHeight: Int,
        ): Band {
            val outerTop = Band(0, baseRoi.top)
            val outerBottom = Band(baseRoi.bottom, screenHeight)
            val safe = widest(
                Band(topInset, baseRoi.top),
                Band(baseRoi.bottom, screenHeight - bottomInset),
            )
            val area = if (safe.size >= minHeight) safe else widest(outerTop, outerBottom)
            val height = area.size.coerceIn(minHeight, maxOf(desiredHeight, minHeight))
            val top = (area.top + (area.size - height) / 2)
                .coerceIn(0, (screenHeight - height).coerceAtLeast(0))
            return Band(top, top + height)
        }

        private val Band.size: Int get() = bottom - top

        private fun widest(a: Band, b: Band): Band = if (a.size > b.size) a else b
    }
}

private fun panelLayout(context: Context) = LinearLayout(context).apply {
    orientation = LinearLayout.VERTICAL
    val density = resources.displayMetrics.density
    background = GradientDrawable().apply {
        setColor(0xF2FFFFFF.toInt())
        setStroke(density.toInt(), 0xFF888888.toInt())
        cornerRadius = (10 * density).toInt().toFloat()
    }
    val padding = (12 * density).toInt()
    setPadding(padding, padding, padding, padding)
}

private fun panelButton(context: Context, label: String, onClick: () -> Unit) =
    Button(context).apply {
        text = label
        textSize = 17f
        isAllCaps = false
        val density = resources.displayMetrics.density
        minHeight = (52 * density).toInt()
        val horizontal = (16 * density).toInt()
        val vertical = (8 * density).toInt()
        setPadding(horizontal, vertical, horizontal, vertical)
        setOnClickListener { onClick() }
    }

/** ガイド線の描画とドラッグ、操作パネルをまとめた全画面ビュー。 */
@SuppressLint("ViewConstructor")
private class RoiAdjusterView(
    context: Context,
    initialTopRatio: Float,
    initialBottomRatio: Float,
    onStart: (topRatio: Float, bottomRatio: Float) -> Unit,
    onCancel: () -> Unit,
) : FrameLayout(context) {

    private enum class Guide { TOP, BOTTOM }

    private val density = resources.displayMetrics.density
    private val shadePaint = Paint().apply { color = Color.argb(120, 0, 0, 0) }
    private val linePaint = Paint().apply {
        color = GUIDE_COLOR
        strokeWidth = 3f * density
    }
    private val handlePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = GUIDE_COLOR }

    private var topRatio: Float
    private var bottomRatio: Float

    private var dragging = Guide.TOP
    private var dragStartY = 0f
    private var dragStartRatio = 0f

    private val infoView = TextView(context).apply {
        textSize = 16f
        setTextColor(OverlayController.TEXT_COLOR_PRIMARY)
        setLineSpacing(0f, 1.25f)
        gravity = Gravity.CENTER
    }
    private val panel = panelLayout(context)

    init {
        val (top, bottom) = OverlayController.normalizeRatios(initialTopRatio, initialBottomRatio)
        topRatio = top
        bottomRatio = bottom

        val buttons = LinearLayout(context).apply {
            gravity = Gravity.CENTER
            addView(panelButton(context, context.getString(R.string.overlay_cancel)) { onCancel() })
            addView(panelButton(context, context.getString(R.string.overlay_start)) { onStart(topRatio, bottomRatio) })
        }
        panel.addView(infoView)
        panel.addView(buttons)
        // パネル上のタッチがガイド線のドラッグにならないようにする。
        panel.isClickable = true
        addView(
            panel,
            LayoutParams(
                LayoutParams.WRAP_CONTENT,
                LayoutParams.WRAP_CONTENT,
                Gravity.TOP or Gravity.CENTER_HORIZONTAL,
            ),
        )
        setWillNotDraw(false)
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        // レイアウト処理中のテキスト変更は反映されないことがあるため、完了後に更新する。
        post(::refresh)
    }

    override fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {
        super.onLayout(changed, left, top, right, bottom)
        positionPanel()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val top = height * topRatio
        val bottom = height * bottomRatio
        canvas.drawRect(0f, 0f, w, top, shadePaint)
        canvas.drawRect(0f, bottom, w, height.toFloat(), shadePaint)
        for (y in floatArrayOf(top, bottom)) {
            canvas.drawLine(0f, y, w, y, linePaint)
            canvas.drawCircle(w * 0.12f, y, HANDLE_RADIUS_DP * density, handlePaint)
            canvas.drawCircle(w * 0.88f, y, HANDLE_RADIUS_DP * density, handlePaint)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (height == 0) return true
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val toTop = abs(event.y - height * topRatio)
                val toBottom = abs(event.y - height * bottomRatio)
                dragging = if (toTop <= toBottom) Guide.TOP else Guide.BOTTOM
                dragStartY = event.y
                dragStartRatio = if (dragging == Guide.TOP) topRatio else bottomRatio
            }
            MotionEvent.ACTION_MOVE -> {
                // 触れた位置へ飛ばさず、指の移動量だけ動かす。
                val ratio = dragStartRatio + (event.y - dragStartY) / height
                val minGap = OverlayController.MIN_ROI_RATIO
                when (dragging) {
                    Guide.TOP -> topRatio = ratio.coerceIn(0f, bottomRatio - minGap)
                    Guide.BOTTOM -> bottomRatio = ratio.coerceIn(topRatio + minGap, 1f)
                }
                refresh()
            }
        }
        return true
    }

    private fun refresh() {
        if (width == 0 || height == 0) return
        val roi = RoiPrefs.computeBaseRoi(width, height, topRatio, bottomRatio)
        infoView.text = context.getString(
            R.string.roi_adjust_info,
            roi.top,
            roi.bottom,
            roi.height,
            RoiPrefs.computePlannedDy(roi),
        )
        positionPanel()
        invalidate()
    }

    /** ガイド線をつかめるよう、パネルを常に 2 本の線の中間へ置く。 */
    private fun positionPanel() {
        val center = height * (topRatio + bottomRatio) / 2f
        val maxY = (height - panel.height).coerceAtLeast(0).toFloat()
        panel.translationY = (center - panel.height / 2f).coerceIn(0f, maxY)
    }

    private companion object {
        const val HANDLE_RADIUS_DP = 12f
        const val GUIDE_COLOR = 0xFFFF5722.toInt()
    }
}
