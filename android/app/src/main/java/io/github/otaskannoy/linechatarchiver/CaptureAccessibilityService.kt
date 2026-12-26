package io.github.otaskannoy.linechatarchiver

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Rect
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.util.Log
import android.view.Display
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.widget.Toast
import io.github.otaskannoy.linechatarchiver.probe.Phase0ProbeController
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale
import java.util.UUID
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException

/** 撮影の状態。 */
enum class CaptureState { IDLE, ADJUSTING_ROI, WAITING_RESUME, CAPTURING, PAUSED }

/** 前面アプリの判定に使わないウィンドウ（自アプリ・システム UI・入力方式など）なら `true`。 */
internal fun isIgnoredWindowPackage(pkg: String?, selfPackage: String, imePackage: String?): Boolean =
    pkg.isNullOrBlank() ||
        pkg == selfPackage ||
        pkg == "com.android.systemui" ||
        pkg == "android" ||
        (!imePackage.isNullOrBlank() && pkg == imePackage)

/** 撮影対象 [expected] と別のアプリが前面に来て、一時停止すべきなら `true`。 */
internal fun shouldPauseOnWindowPackage(
    expected: String?,
    incoming: String?,
    selfPackage: String,
    imePackage: String?,
): Boolean =
    !expected.isNullOrBlank() &&
        !isIgnoredWindowPackage(incoming, selfPackage, imePackage) &&
        incoming != expected

/**
 * ウィンドウのクラス名を診断用の固定値（`activity` / `dialog` / `popup` / `other`）に分類する。
 * `className` は端末内の分類にのみ使い、ログやファイルへ記録しない。
 */
internal fun classifyWindowKind(className: String?): String {
    val simpleName = className?.substringAfterLast('.')
    return when {
        simpleName.isNullOrBlank() -> "other"
        simpleName.contains("dialog", ignoreCase = true) -> "dialog"
        simpleName.contains("popup", ignoreCase = true) -> "popup"
        simpleName.contains("activity", ignoreCase = true) -> "activity"
        else -> "other"
    }
}

/**
 * 撮影とジェスチャ送出を担うサービス。
 *
 * 画面のテキスト（トーク本文）は読み取らず、ログにも出力しない。
 * 公開メソッドはメインスレッドから呼び出し、コールバックもメインスレッドで返る。
 */
class CaptureAccessibilityService : AccessibilityService() {

    // 未使用のまま終了するときに、解除処理で生成してしまわないよう Lazy 自体も保持する。
    private val probeControllerLazy = lazy { Phase0ProbeController(this) }
    private val probeController by probeControllerLazy

    private val overlayLazy = lazy { OverlayController(this) }
    private val overlay by overlayLazy
    private val roiPrefs by lazy { RoiPrefs(this) }

    private val mainHandler = Handler(Looper.getMainLooper())

    /** ファイル I/O・エンコード・最下部判定を直列に実行する。 */
    private var ioExecutor: ExecutorService = Executors.newSingleThreadExecutor()

    /** [ioExecutor] 上でのみ使う。 */
    private val bottomDetector = BottomDetector()

    @Volatile
    var captureState: CaptureState = CaptureState.IDLE
        private set

    @Volatile
    var activeSessionId: String? = null
        private set

    @Volatile
    var activeFrameCount: Int = 0
        private set

    /** 停止・解放のたびに進め、遅れて届くコールバックを無効化する。 */
    @Volatile
    private var captureGeneration = 0

    private var pauseRequested = false
    private var pauseReason = REASON_MANUAL
    private var pauseDetail: String? = null

    /** ROI 調整・再開確認を始める前の状態。取り消しや準備の失敗で戻す。 */
    private var stateBeforeSetup = CaptureState.IDLE

    /** 撮影中に画面が消えたら `true`。以後に届いた画像（ロック画面など）は保存しない。 */
    @Volatile
    private var screenTurnedOff = false
    private var isScreenReceiverRegistered = false

    /** 直近に前面に来た、無視対象でないアプリ。端末内の判定にのみ使い、記録しない。 */
    private var lastUserPackage: String? = null

    /** 撮影対象のアプリ。まだ分からなければ `null`。 */
    private var expectedTargetPackage: String? = null

    /** 撮影中に別アプリへ切り替わったら `true`。以後に届いた画像は保存しない。 */
    @Volatile
    private var appSwitchedAway = false

    private val screenOffReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action != Intent.ACTION_SCREEN_OFF) return
            screenTurnedOff = true
            requestPause("other", "screen_off")
        }
    }

    /** 撮影の準備が終わるまでと、停止後は `null`。 */
    private var run: CaptureRun? = null

    /** 待機中のタイマー。撮影・保存・ジェスチャの実行中は `null`。 */
    private var pendingStep: Runnable? = null

    /**
     * 開始から一時停止までの 1 回分。`var` はメインスレッドと [ioExecutor] が交互に触る
     * （受け渡しは executor と handler を経由し、同時には触らない）。
     */
    private class CaptureRun(
        val dir: File,
        val meta: SessionMetaInput,
        val spec: ScrollSpec,
        val config: ResourceConfig,
        var nextIndex: Int,
        var isResumeAnchorPending: Boolean,
    ) {
        val startedAtMs = SystemClock.elapsedRealtime()
        var runFrameCount = 0
        var lastGestureCompleted = true
        var consecutiveGestureFailures = 0
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        if (ioExecutor.isShutdown) {
            ioExecutor = Executors.newSingleThreadExecutor()
        }
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // パッケージ名・クラス名は端末内の判定と固定分類にのみ使う。本文テキストや識別子は取得・記録しない。
        if (event?.eventType != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) return
        val incoming = event.packageName?.toString()
        val imePackage = currentImePackage()
        if (isIgnoredWindowPackage(incoming, packageName, imePackage)) return
        lastUserPackage = incoming

        if (captureState != CaptureState.CAPTURING) return
        if (expectedTargetPackage == null) {
            expectedTargetPackage = incoming
        } else if (shouldPauseOnWindowPackage(expectedTargetPackage, incoming, packageName, imePackage)) {
            // 画像保存の遮断を最優先で立て、停止要求の後に診断ログを 1 行だけ残す
            val firstSwitch = !appSwitchedAway
            // 手動停止などの処理中でも、届いた画像は破棄する
            appSwitchedAway = true
            val elapsedSec = run?.let { (SystemClock.elapsedRealtime() - it.startedAtMs) / 1000L }
            val frames = activeFrameCount
            requestPause("other", "app_switched")
            if (firstSwitch) {
                CaptureDiagnostics.appSwitched(
                    isFullScreen = event.isFullScreen,
                    kind = classifyWindowKind(event.className?.toString()),
                    isHome = isDefaultHomePackage(incoming),
                    elapsedSec = elapsedSec,
                    frameCount = frames,
                )
            }
        }
    }

    /** [pkg] が既定のホームアプリかどうか。判定できなければ `null`。パッケージ名は記録しない。 */
    private fun isDefaultHomePackage(pkg: String?): Boolean? {
        if (pkg.isNullOrBlank()) return null
        return try {
            val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
            val resolved = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                packageManager.resolveActivity(
                    intent,
                    PackageManager.ResolveInfoFlags.of(PackageManager.MATCH_DEFAULT_ONLY.toLong()),
                )
            } else {
                @Suppress("DEPRECATION")
                packageManager.resolveActivity(intent, PackageManager.MATCH_DEFAULT_ONLY)
            }
            resolved?.activityInfo?.packageName?.takeUnless { it == "android" }?.let { it == pkg }
        } catch (e: RuntimeException) {
            null
        }
    }

    private fun currentImePackage(): String? =
        try {
            Settings.Secure.getString(contentResolver, Settings.Secure.DEFAULT_INPUT_METHOD)?.substringBefore('/')
        } catch (e: RuntimeException) {
            null
        }

    override fun onInterrupt() {
        // 中断対象となる音声等のフィードバックはない。
    }

    override fun onUnbind(intent: Intent?): Boolean {
        release()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        release()
        super.onDestroy()
    }

    private fun release() {
        if (instance === this) instance = null
        pauseRequested = true
        captureGeneration++
        mainHandler.removeCallbacksAndMessages(null)
        pendingStep = null
        run = null
        captureState = CaptureState.IDLE
        unregisterScreenReceiver()
        try {
            if (overlayLazy.isInitialized()) overlay.hideAll()
        } catch (e: RuntimeException) {
            Log.w(TAG, "Failed to hide capture overlays: ${e.javaClass.simpleName}")
        }
        try {
            hideProbeOverlay()
        } catch (e: RuntimeException) {
            Log.w(TAG, "Failed to hide probe overlay: ${e.javaClass.simpleName}")
        }
        ioExecutor.shutdownNow()
    }

    // ---- 撮影の開始・停止 ----

    fun sessionsRootDir(): File = File(getExternalFilesDir(null) ?: filesDir, "sessions")

    /**
     * 撮影開始前の案内パネルを出し、利用者が対象の画面を開いて「範囲を調整」を押したら
     * ROI 調整オーバーレイを表示する。
     */
    fun startNewSessionWithRoiOverlay() {
        if (instance !== this || !isStartable()) return
        hideProbeOverlay()
        stateBeforeSetup = captureState
        captureState = CaptureState.ADJUSTING_ROI
        val shown = overlay.showRoiStartPrompt(
            onOpenAdjuster = {
                if (instance !== this || captureState != CaptureState.ADJUSTING_ROI) return@showRoiStartPrompt
                hideProbeOverlay()
                overlay.showRoiAdjuster(
                    roiPrefs.loadTopRatio(),
                    roiPrefs.loadBottomRatio(),
                    onStart = { top, bottom ->
                        roiPrefs.saveRatios(top, bottom)
                        beginNewSession()
                    },
                    // 表示に失敗した場合もここへ来る
                    onCancel = { captureState = stateBeforeSetup },
                )
            },
            onCancel = {
                if (captureState == CaptureState.ADJUSTING_ROI) {
                    captureState = stateBeforeSetup
                }
            },
        )
        if (!shown) {
            captureState = stateBeforeSetup
            toast(START_FAILED)
        }
    }

    /**
     * 一時停止・中断したセッションの再開を準備する。撮影は、利用者が対象の画面を開いて
     * オーバーレイの「再開」を押すまで始めない。
     */
    fun resumeSession(sessionDir: File) {
        if (instance !== this || !isStartable()) return
        hideProbeOverlay()
        try {
            checkScreenSize(FramePersistence.readSessionMeta(sessionDir), screenBounds())
        } catch (e: IOException) {
            resumeRejected(e)
            return
        } catch (e: RuntimeException) {
            resumeRejected(e)
            return
        }

        stateBeforeSetup = captureState
        captureState = CaptureState.WAITING_RESUME
        val shown = overlay.showResumePrompt(
            onResume = { beginResume(sessionDir) },
            onCancel = {
                if (captureState == CaptureState.WAITING_RESUME) {
                    overlay.hideResumePrompt()
                    captureState = stateBeforeSetup
                }
            },
        )
        if (!shown) {
            captureState = stateBeforeSetup
            toast(RESUME_FAILED)
        }
    }

    private fun beginResume(sessionDir: File) {
        if (instance !== this || captureState != CaptureState.WAITING_RESUME) return
        overlay.hideResumePrompt()
        hideProbeOverlay()

        val bounds = screenBounds()
        val config = roiPrefs.loadResourceConfig()
        prepareRun(RESUME_FAILED) {
            val meta = FramePersistence.readSessionMeta(sessionDir)
            checkScreenSize(meta, bounds)
            val recovery = FramePersistence.recoverForResume(sessionDir)
            FramePersistence.appendEvent(
                sessionDir, "resume", nowIso(), recovery.lastFrameIndex, recovery.resumeReason, null,
            )
            bottomDetector.reset()
            val spec = ScrollSpec(
                meta.startX, meta.startY, meta.endX, meta.endY,
                meta.dragDurationMs.toLong(), meta.holdDurationMs.toLong(), meta.plannedDy,
            )
            CaptureRun(sessionDir, meta, spec, config, recovery.nextIndex, isResumeAnchorPending = true)
        }
    }

    private fun isStartable(): Boolean =
        captureState == CaptureState.IDLE || captureState == CaptureState.PAUSED

    private fun checkScreenSize(meta: SessionMetaInput, bounds: Rect) {
        check(meta.widthPx == bounds.width() && meta.heightPx == bounds.height()) {
            "Screen size differs from the session"
        }
    }

    private fun resumeRejected(e: Exception) {
        Log.w(TAG, "Cannot resume session: ${e.javaClass.simpleName}")
        toast(RESUME_FAILED)
    }

    /** 撮影中のみ有効。進行中の書き込みを終えてから `pause` を記録する。 */
    fun requestPause(reason: String = REASON_MANUAL, detail: String? = null) {
        if (captureState != CaptureState.CAPTURING || pauseRequested) return
        pauseRequested = true
        pauseReason = if (reason in FramePersistence.VALID_PAUSE_REASONS) reason else "other"
        pauseDetail = detail
        when {
            // 準備中は、準備の完了時に停止する
            run == null -> Unit
            pendingStep != null -> finishRequestedPause()
            else -> {
                // 撮影やジェスチャのコールバックが返らない場合の保険
                val generation = captureGeneration
                mainHandler.postDelayed(
                    { if (generation == captureGeneration) finishRequestedPause() },
                    PAUSE_FALLBACK_MS,
                )
            }
        }
    }

    private fun finishRequestedPause() {
        finishPause(pauseReason, pauseDetail)
    }

    private fun beginNewSession() {
        if (instance !== this || captureState != CaptureState.ADJUSTING_ROI) return
        hideProbeOverlay()

        val bounds = screenBounds()
        val baseRoi = roiPrefs.computeCurrentBaseRoi(bounds.width(), bounds.height())
        val captureRoi = RoiPrefs.computeCaptureRoi(baseRoi, bounds.height())
        val densityDpi = resources.configuration.densityDpi
        val config = roiPrefs.loadResourceConfig()
        val sessionId = newSessionId()
        val dir = File(sessionsRootDir(), sessionId)

        prepareRun("撮影を開始できませんでした") {
            val spec = ScrollDispatcher.buildSpec(baseRoi, bounds.width())
            val meta = SessionMetaInput(
                sessionId = sessionId,
                createdAt = nowIso(),
                widthPx = bounds.width(),
                heightPx = bounds.height(),
                densityDpi = densityDpi,
                baseRoi = baseRoi,
                captureRoi = captureRoi,
                startX = spec.startX,
                startY = spec.startY,
                endX = spec.endX,
                endY = spec.endY,
                dragDurationMs = spec.dragDurationMs.toInt(),
                holdDurationMs = spec.holdDurationMs.toInt(),
                settleWaitMs = ScrollDispatcher.DEFAULT_SETTLE_MS.toInt(),
                plannedDy = spec.plannedDy,
                imageFormat = IMAGE_FORMAT,
            )
            FramePersistence.createSession(dir, meta)
            bottomDetector.reset()
            CaptureRun(dir, meta, spec, config, nextIndex = 0, isResumeAnchorPending = false)
        }
    }

    /** [prepare] を [ioExecutor] で実行し、成功したらオーバーレイを出して撮影ループを始める。 */
    private fun prepareRun(failureMessage: String, prepare: () -> CaptureRun) {
        captureState = CaptureState.CAPTURING
        pauseRequested = false
        pauseReason = REASON_MANUAL
        pauseDetail = null
        screenTurnedOff = false
        val imePackage = currentImePackage()
        expectedTargetPackage = lastUserPackage?.takeUnless { isIgnoredWindowPackage(it, packageName, imePackage) }
        appSwitchedAway = false
        run = null
        activeSessionId = null
        activeFrameCount = 0
        val generation = ++captureGeneration
        registerScreenReceiver()

        fun abort(e: Exception) {
            Log.w(TAG, "Failed to prepare capture: ${e.javaClass.simpleName}")
            mainHandler.post {
                if (generation != captureGeneration) return@post
                run = null
                unregisterScreenReceiver()
                overlay.hideAll()
                captureState = stateBeforeSetup
                toast(failureMessage)
            }
        }

        submitIo {
            try {
                val prepared = prepare()
                mainHandler.post {
                    if (generation != captureGeneration) return@post
                    run = prepared
                    activeSessionId = prepared.meta.sessionId
                    activeFrameCount = prepared.nextIndex
                    try {
                        val keepingOn = overlay.showKeepScreenOn(roiPrefs.loadDimScreenEnabled())
                        val stoppable =
                            overlay.showStopButton(prepared.meta.baseRoi) { requestPause(REASON_MANUAL) }
                        if (!keepingOn || !stoppable) {
                            // 停止手段や消灯防止がないまま撮影しない
                            finishPause("other", "overlay_unavailable")
                        } else if (pauseRequested) {
                            finishRequestedPause()
                        } else {
                            CaptureDiagnostics.started(
                                prepared.nextIndex, prepared.isResumeAnchorPending,
                                prepared.spec, prepared.meta.settleWaitMs,
                            )
                            // 調整・確認オーバーレイやタップの波紋が消えるのを待つ
                            schedule(INITIAL_START_DELAY_MS) { startCycle(prepared) }
                        }
                    } catch (e: RuntimeException) {
                        Log.w(TAG, "Failed to start capture loop: ${e.javaClass.simpleName}")
                        finishPause("other", e.javaClass.simpleName)
                    }
                }
            } catch (e: IOException) {
                abort(e)
            } catch (e: RuntimeException) {
                abort(e)
            }
        }
    }

    // ---- 撮影ループ ----

    private fun startCycle(current: CaptureRun) {
        if (pauseRequested) {
            finishRequestedPause()
            return
        }
        attemptCapture(current, retryCount = 0)
    }

    private fun attemptCapture(current: CaptureRun, retryCount: Int) {
        // 停止ボタンだけを隠す（画面点灯維持用の 1×1 ビューは表示したまま）
        overlay.setStopButtonVisible(false)
        schedule(HIDE_OVERLAY_WAIT_MS) {
            val generation = captureGeneration
            captureScreenBitmap { bitmap, errorCode ->
                if (generation != captureGeneration) {
                    bitmap?.recycle()
                    return@captureScreenBitmap
                }
                try {
                    overlay.setStopButtonVisible(true)
                } finally {
                    onCaptured(current, bitmap, errorCode, retryCount)
                }
            }
        }
    }

    private fun onCaptured(current: CaptureRun, bitmap: Bitmap?, errorCode: Int?, retryCount: Int) {
        if (screenTurnedOff || appSwitchedAway) {
            bitmap?.recycle()
            finishRequestedPause()
        } else if (bitmap != null) {
            persistFrame(current, bitmap, retryCount)
        } else if (pauseRequested) {
            finishRequestedPause()
        } else if (errorCode != AccessibilityService.ERROR_TAKE_SCREENSHOT_INTERVAL_TIME_SHORT) {
            finishPause("other", "screenshot_error_$errorCode")
        } else if (retryCount < RETRY_DELAYS_MS.size) {
            schedule(RETRY_DELAYS_MS[retryCount]) { attemptCapture(current, retryCount + 1) }
        } else {
            finishPause("screenshot_retry_exhausted")
        }
    }

    /** [bitmap] の所有権を受け取り、保存と停止判定の後に必ず `recycle()` する。 */
    private fun persistFrame(current: CaptureRun, bitmap: Bitmap, retryCount: Int) {
        val generation = captureGeneration
        val accepted = submitIo {
            var stopReason: String? = null
            var detail: String? = null
            try {
                if (generation != captureGeneration) return@submitIo
                stopReason = saveFrame(current, bitmap, retryCount)
            } catch (e: IOException) {
                detail = e.javaClass.simpleName
                stopReason = writeFailureReason(current.dir)
            } catch (e: RuntimeException) {
                detail = e.javaClass.simpleName
                stopReason = "other"
            } catch (e: OutOfMemoryError) {
                detail = e.javaClass.simpleName
                stopReason = "other"
            } finally {
                bitmap.recycle()
            }
            val reason = stopReason
            val failure = detail
            mainHandler.post {
                if (generation != captureGeneration) return@post
                activeFrameCount = current.nextIndex
                overlay.updateStopStatus("撮影中 #${current.nextIndex}")
                when {
                    failure != null -> {
                        Log.w(TAG, "Failed to save frame: $failure")
                        finishPause(reason ?: "other", failure)
                    }
                    pauseRequested -> finishRequestedPause()
                    reason != null -> finishPause(reason)
                    else -> scrollToNext(current)
                }
            }
        }
        if (!accepted) bitmap.recycle()
    }

    /** 1 枚を保存し、停止すべきならその理由を返す。[ioExecutor] 上で呼ぶ。 */
    private fun saveFrame(current: CaptureRun, bitmap: Bitmap, retryCount: Int): String? {
        if (screenTurnedOff || appSwitchedAway) return null
        val meta = current.meta
        check(bitmap.width == meta.widthPx && bitmap.height == meta.heightPx) {
            "Screenshot size differs from the session"
        }
        val index = current.nextIndex
        val isFull = index < FULL_FRAME_COUNT || current.isResumeAnchorPending
        val fullRect = RoiRect(0, 0, meta.widthPx, meta.heightPx)
        val cropRect = if (isFull) fullRect else meta.captureRoi
        // PC 側は画面外や baseRoi を含まない cropRect があるとセッション全体を読めない
        val crop = Rect(cropRect.left, cropRect.top, cropRect.right, cropRect.bottom)
        val base = meta.baseRoi
        check(
            Rect(0, 0, meta.widthPx, meta.heightPx).contains(crop) &&
                crop.contains(base.left, base.top, base.right, base.bottom),
        ) { "Invalid cropRect" }

        var bottomReached = false
        var mad: Double? = null
        val isResumeAnchor = current.isResumeAnchorPending
        if (isResumeAnchor) {
            bottomDetector.recordAnchor(BitmapPixelSource(bitmap), fullRect, base)
        } else if (current.lastGestureCompleted) {
            val result = bottomDetector.feedAndCheckBottom(BitmapPixelSource(bitmap), fullRect, base)
            bottomReached = result.bottomReached
            mad = result.mad
        }

        val encodeStartedAt = SystemClock.elapsedRealtime()
        val encoded = encode(bitmap, cropRect, isFull, meta.imageFormat)
        val encodedAt = SystemClock.elapsedRealtime()
        // エンコード中に画面消灯・別アプリ切替が起きた場合、保存せず破棄する。
        if (screenTurnedOff || appSwitchedAway) return null
        FramePersistence.writeFrame(
            current.dir,
            index,
            meta.imageFormat,
            encoded,
            if (isFull) "full" else "captureRoi",
            cropRect,
            if (retryCount > 0) "retry_ok" else "ok",
            nowIso(),
        )
        CaptureDiagnostics.frame(
            FrameTiming(
                index, isResumeAnchor, retryCount, mad,
                encodeMs = encodedAt - encodeStartedAt,
                writeMs = SystemClock.elapsedRealtime() - encodedAt,
                bytes = encoded.size,
            ),
        )
        current.nextIndex = index + 1
        current.runFrameCount++
        current.isResumeAnchorPending = false

        if (bottomReached) return "bottom_reached"
        // 上限は開始・再開ごとに数える（上限で止まった後も再開できるようにする）
        return ResourceMonitor.evaluate(
            current.runFrameCount,
            SystemClock.elapsedRealtime() - current.startedAtMs,
            ResourceMonitor.queryFreeBytes(current.dir),
            ResourceMonitor.queryThermalStatus(this),
            current.config,
        )
    }

    private fun encode(bitmap: Bitmap, cropRect: RoiRect, isFull: Boolean, imageFormat: String): ByteArray {
        val target = if (isFull) {
            bitmap
        } else {
            Bitmap.createBitmap(bitmap, cropRect.left, cropRect.top, cropRect.width, cropRect.height)
        }
        try {
            val format = if (imageFormat == "PNG") {
                Bitmap.CompressFormat.PNG
            } else {
                Bitmap.CompressFormat.WEBP_LOSSLESS
            }
            val out = ByteArrayOutputStream()
            if (!target.compress(format, ENCODE_QUALITY, out)) throw IOException("Failed to encode frame")
            return out.toByteArray()
        } finally {
            // 元の bitmap は呼び出し側が解放する
            if (target !== bitmap) target.recycle()
        }
    }

    private fun writeFailureReason(dir: File): String =
        if (ResourceMonitor.queryFreeBytes(dir) < ResourceConfig().minFreeBytes) "low_storage" else "other"

    private fun scrollToNext(current: CaptureRun) {
        val generation = captureGeneration
        val dispatchedAt = SystemClock.elapsedRealtime()
        try {
            ScrollDispatcher.dispatchStep(this, current.spec) { outcome ->
                CaptureDiagnostics.gesture(
                    current.nextIndex - 1, outcome, SystemClock.elapsedRealtime() - dispatchedAt,
                )
                val completed = outcome == ScrollOutcome.COMPLETED
                // dispatchGesture が同期的に失敗した場合も、呼び出し元を抜けてから進める
                mainHandler.post {
                    if (generation != captureGeneration) return@post
                    current.lastGestureCompleted = completed
                    current.consecutiveGestureFailures =
                        if (completed) 0 else current.consecutiveGestureFailures + 1
                    if (pauseRequested) {
                        finishRequestedPause()
                    } else if (current.consecutiveGestureFailures >= MAX_GESTURE_FAILURES) {
                        finishPause("other", "gesture_failed")
                    } else {
                        schedule(current.meta.settleWaitMs.toLong()) { startCycle(current) }
                    }
                }
            }
        } catch (e: RuntimeException) {
            Log.w(TAG, "Failed to dispatch gesture: ${e.javaClass.simpleName}")
            finishPause("other", e.javaClass.simpleName)
        }
    }

    private fun schedule(delayMs: Long, block: () -> Unit) {
        val generation = captureGeneration
        val step = Runnable {
            if (generation != captureGeneration) return@Runnable
            pendingStep = null
            block()
        }
        pendingStep = step
        mainHandler.postDelayed(step, delayMs)
    }

    /** ループを止めてオーバーレイを外し、`pause` の記録後に [CaptureState.PAUSED] にする。 */
    private fun finishPause(reason: String, detail: String? = null) {
        val current = run ?: return
        run = null
        CaptureDiagnostics.paused(reason, detail, current.nextIndex)
        val generation = ++captureGeneration
        pendingStep?.let(mainHandler::removeCallbacks)
        pendingStep = null
        unregisterScreenReceiver()
        overlay.hideStopButton()
        overlay.hideKeepScreenOn()

        submitIo {
            try {
                FramePersistence.appendEvent(
                    current.dir,
                    "pause",
                    nowIso(),
                    (current.nextIndex - 1).takeIf { it >= 0 },
                    reason,
                    detail,
                )
            } catch (e: IOException) {
                // 記録できなくても、次の再開時に crash_recovery として扱える
                Log.w(TAG, "Failed to record pause: ${e.javaClass.simpleName}")
            } catch (e: RuntimeException) {
                Log.w(TAG, "Failed to record pause: ${e.javaClass.simpleName}")
            }
            mainHandler.post {
                if (generation != captureGeneration) return@post
                activeFrameCount = current.nextIndex
                captureState = CaptureState.PAUSED
                val duration = if (reason == REASON_MANUAL) Toast.LENGTH_SHORT else Toast.LENGTH_LONG
                Toast.makeText(
                    this,
                    pauseMessage(reason, detail),
                    duration,
                ).show()
            }
        }
    }

    private fun pauseMessage(reason: String, detail: String?): String =
        when (reason) {
            REASON_MANUAL -> "撮影を一時停止しました"
            "bottom_reached" -> "最下部に到達したため一時停止しました"
            "max_frames" -> "最大フレーム数に達したため一時停止しました"
            "max_duration" -> "最大時間に達したため一時停止しました"
            "low_storage" -> "空き容量不足のため一時停止しました"
            "thermal_severe" -> "端末温度上昇のため一時停止しました"
            "screenshot_retry_exhausted" -> "撮影エラーが続いたため一時停止しました"
            else -> when (detail) {
                "screen_off" -> "画面が消灯したため一時停止しました"
                "app_switched" -> "別アプリへ切り替わったため一時停止しました"
                "gesture_failed" -> "スクロール失敗が続いたため一時停止しました"
                else -> "エラーのため一時停止しました"
            }
        }

    private fun registerScreenReceiver() {
        if (isScreenReceiverRegistered) return
        registerReceiver(screenOffReceiver, IntentFilter(Intent.ACTION_SCREEN_OFF))
        isScreenReceiverRegistered = true
    }

    private fun unregisterScreenReceiver() {
        if (!isScreenReceiverRegistered) return
        isScreenReceiverRegistered = false
        try {
            unregisterReceiver(screenOffReceiver)
        } catch (e: IllegalArgumentException) {
            Log.w(TAG, "Screen receiver was not registered")
        }
    }

    private fun submitIo(task: () -> Unit): Boolean =
        try {
            ioExecutor.execute(task)
            true
        } catch (e: RejectedExecutionException) {
            Log.w(TAG, "Service is shutting down")
            false
        }

    private fun screenBounds(): Rect = getSystemService(WindowManager::class.java).maximumWindowMetrics.bounds

    private fun toast(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }

    private fun nowIso(): String =
        OffsetDateTime.now().truncatedTo(ChronoUnit.SECONDS).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)

    private fun newSessionId(): String {
        val time = OffsetDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss", Locale.US))
        return "$time-${UUID.randomUUID().toString().take(6)}"
    }

    /**
     * 画面全体を撮影し、`ARGB_8888` の software [Bitmap] として返す。
     *
     * 成功時は `(bitmap, null)`、失敗時は `(null, errorCode)` を 1 回だけ返す。
     * **受け取った `bitmap` の [Bitmap.recycle] は呼び出し側の責任**で必ず行うこと。
     * サービス未接続時は即座に `ERROR_TAKE_SCREENSHOT_INTERNAL_ERROR` を返す。
     */
    fun captureScreenBitmap(onResult: (bitmap: Bitmap?, errorCode: Int?) -> Unit) {
        // 未接続のまま takeScreenshot() を呼ぶと、コールバックが返らない場合がある。
        if (instance !== this) {
            onResult(null, AccessibilityService.ERROR_TAKE_SCREENSHOT_INTERNAL_ERROR)
            return
        }
        try {
            takeScreenshot(
                Display.DEFAULT_DISPLAY,
                mainExecutor,
                object : AccessibilityService.TakeScreenshotCallback {
                    override fun onSuccess(screenshot: AccessibilityService.ScreenshotResult) {
                        // onResult は変換処理の外で呼び、呼び出し側の例外による二重通知を防ぐ。
                        val copy = copyToSoftwareBitmap(screenshot)
                        if (copy != null) {
                            onResult(copy, null)
                        } else {
                            onResult(null, AccessibilityService.ERROR_TAKE_SCREENSHOT_INTERNAL_ERROR)
                        }
                    }

                    override fun onFailure(errorCode: Int) {
                        onResult(null, errorCode)
                    }
                },
            )
        } catch (e: IllegalStateException) {
            // 接続確認の直後に切断された場合。結果は mainExecutor 経由で後から届くため、二重通知にはならない。
            Log.w(TAG, "takeScreenshot failed: ${e.javaClass.simpleName}")
            onResult(null, AccessibilityService.ERROR_TAKE_SCREENSHOT_INTERNAL_ERROR)
        }
    }

    /** 変換の成否にかかわらず `hardwareBuffer` とラップ用 Bitmap を解放する。 */
    private fun copyToSoftwareBitmap(screenshot: AccessibilityService.ScreenshotResult): Bitmap? =
        try {
            screenshot.hardwareBuffer.use { buffer ->
                val wrapped: Bitmap? = Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace)
                if (wrapped == null) {
                    null
                } else {
                    try {
                        wrapped.copy(Bitmap.Config.ARGB_8888, false)
                    } finally {
                        wrapped.recycle()
                    }
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Failed to convert screenshot: ${e.javaClass.simpleName}")
            null
        } catch (e: OutOfMemoryError) {
            Log.w(TAG, "Out of memory while converting screenshot")
            null
        }

    /**
     * ジェスチャを送出し、完了なら `true`、キャンセルまたは送出不可なら `false` を返す。
     * 送出を受け付けられなかったときは、この呼び出しの中で即座に `onFinished(false)` となる。
     */
    fun runGesture(gesture: GestureDescription, onFinished: (completed: Boolean) -> Unit) {
        val callback = object : AccessibilityService.GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                onFinished(true)
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                onFinished(false)
            }
        }
        if (!dispatchGesture(gesture, callback, null)) onFinished(false)
    }

    /** 撮影中は表示しない（画像への写り込みと操作の干渉を防ぐ）。 */
    fun showProbeOverlay() {
        if (captureState == CaptureState.CAPTURING) return
        probeController.show()
    }

    fun hideProbeOverlay() {
        if (probeControllerLazy.isInitialized()) probeController.hide()
    }

    fun isProbeOverlayShowing(): Boolean =
        probeControllerLazy.isInitialized() && probeController.isShowing()

    companion object {
        private const val TAG = "LcaCaptureService"

        private const val REASON_MANUAL = "manual_stop"
        private const val IMAGE_FORMAT = "WEBP_LOSSLESS"
        private const val ENCODE_QUALITY = 50
        private const val FULL_FRAME_COUNT = 3
        private const val HIDE_OVERLAY_WAIT_MS = 120L
        private const val INITIAL_START_DELAY_MS = ScrollDispatcher.DEFAULT_SETTLE_MS
        private const val MAX_GESTURE_FAILURES = 3
        private const val START_FAILED = "撮影を開始できませんでした"
        private const val RESUME_FAILED = "撮影を再開できませんでした"
        private const val PAUSE_FALLBACK_MS = 5_000L
        private val RETRY_DELAYS_MS = longArrayOf(300L, 600L, 1_200L)

        /** 接続中のサービス。未接続時は `null`。 */
        @Volatile
        var instance: CaptureAccessibilityService? = null
    }
}
