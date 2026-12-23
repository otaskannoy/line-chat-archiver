package io.github.otaskannoy.linechatarchiver

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Bitmap
import android.util.Log
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import io.github.otaskannoy.linechatarchiver.probe.Phase0ProbeController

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

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // イベント内容は使用しない（本文テキストを読まない・記録しない）。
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
        try {
            hideProbeOverlay()
        } catch (e: RuntimeException) {
            Log.w(TAG, "Failed to hide probe overlay: ${e.javaClass.simpleName}")
        }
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

    fun showProbeOverlay() {
        probeController.show()
    }

    fun hideProbeOverlay() {
        if (probeControllerLazy.isInitialized()) probeController.hide()
    }

    fun isProbeOverlayShowing(): Boolean =
        probeControllerLazy.isInitialized() && probeController.isShowing()

    companion object {
        private const val TAG = "LcaCaptureService"

        /** 接続中のサービス。未接続時は `null`。 */
        @Volatile
        var instance: CaptureAccessibilityService? = null
    }
}
