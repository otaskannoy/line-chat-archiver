package io.github.otaskannoy.linechatarchiver.stitchprobe

import android.app.Activity
import android.os.Bundle
import android.util.Log
import android.view.WindowManager
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import kotlin.concurrent.thread

/**
 * 端末上で `stitcher` を実行する検証用画面（Issue #16 G1・G2）。
 *
 * 内部領域 `files/sessions/` にある合成セッションをすべて結合し、`files/out/` に結果を書く。
 * 入出力は `adb shell run-as` で受け渡す（adb が外部領域に作ったフォルダはアプリから読めないため）。
 * 起動 intent の extra `minutes`（整数）を指定すると、その分数だけ結合を繰り返す。
 * 実行中は画面を消灯させず、[ProbeMonitor] で `files/out/metrics.csv` を記録する。
 * 合成データ専用。
 */
class ProbeActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val view = TextView(this).apply {
            setPadding(48, 160, 48, 48)
            text = "実行中"
        }
        setContentView(view)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        // 実行中に開き直されても二重に実行しない（終わった後に開き直せば、もう一度実行する）
        if (started) return
        started = true
        val root = filesDir
        val context = applicationContext
        val minutes = intent.getIntExtra(EXTRA_MINUTES, 0).coerceAtLeast(0)
        thread(name = "stitch-probe") {
            var status = "実行 0 回"
            var monitor: ProbeMonitor? = null
            val message = try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(context))
                val probe = Python.getInstance().getModule("probe")
                val output = File(root, "out").apply { mkdirs() }
                monitor = ProbeMonitor(context, File(output, "metrics.csv")) { count, name, perFrame ->
                    status = "実行 $count 回\n直近 $perFrame 秒/枚（$name）"
                    val text = status
                    runOnUiThread { view.text = "実行中\n$text" }
                }
                monitor.start()
                val summary = probe.callAttr(
                    "run", File(root, "sessions").path, output.path, minutes, monitor,
                ).toString()
                "終了\n$status\n\n$summary"
            } catch (e: Exception) {
                Log.e(TAG, "failed", e)
                "失敗: $e\n$status"
            } finally {
                monitor?.stop()
            }
            Log.i(TAG, "done: $message")
            runOnUiThread {
                view.text = message
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                started = false
            }
        }
    }

    private companion object {
        const val TAG = "StitchProbe"
        const val EXTRA_MINUTES = "minutes"
        var started = false
    }
}
