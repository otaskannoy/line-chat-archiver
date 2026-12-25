package io.github.otaskannoy.linechatarchiver.stitchprobe

import android.app.Activity
import android.os.Bundle
import android.util.Log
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
        // 回転などで画面が作り直されても二重に実行しない
        if (started) return
        started = true
        val root = filesDir
        thread(name = "stitch-probe") {
            val message = try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                Python.getInstance().getModule("probe")
                    .callAttr("run", File(root, "sessions").path, File(root, "out").path)
                    .toString()
            } catch (e: Exception) {
                Log.e(TAG, "failed", e)
                "失敗: $e"
            }
            Log.i(TAG, "done: $message")
            runOnUiThread { view.text = message }
        }
    }

    private companion object {
        const val TAG = "StitchProbe"
        var started = false
    }
}
