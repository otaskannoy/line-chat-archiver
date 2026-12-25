package io.github.otaskannoy.linechatarchiver.stitchprobe

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Debug
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import org.json.JSONObject
import java.io.File
import java.io.FileWriter
import java.util.Locale
import kotlin.concurrent.thread

/**
 * 結合中の発熱・メモリ・電池を 2 秒ごとに CSV へ書く（Issue #16 G2）。
 *
 * [stopReason]・[metrics]・[onRun] は `probe.py` から呼ぶ。
 */
class ProbeMonitor(
    private val context: Context,
    private val csv: File,
    private val listener: (count: Int, session: String, secondsPerFrame: String) -> Unit,
) {
    private val power = context.getSystemService(PowerManager::class.java)
    private val startedAt = SystemClock.elapsedRealtime()
    private var writer: FileWriter? = null
    private var sampler: Thread? = null

    @Volatile
    private var running = false

    private var maxThermalStatus = 0
    private var maxPssKb = 0L
    private var maxBatteryTempC: Double? = null

    fun start() {
        writer = FileWriter(csv).apply {
            write("elapsedSeconds,thermalStatus,pssKb,batteryTempC,charging\r\n")
            flush()
        }
        running = true
        sampler = thread(name = "stitch-probe-monitor") {
            while (running) {
                try {
                    sample(write = true)
                    Thread.sleep(INTERVAL_MS)
                } catch (e: InterruptedException) {
                    break
                } catch (e: Exception) {
                    Log.w(TAG, "sampling failed", e)
                    SystemClock.sleep(INTERVAL_MS)
                }
            }
        }
    }

    fun stop() {
        running = false
        sampler?.interrupt()
        sampler?.join()
        synchronized(this) {
            writer?.close()
            writer = null
        }
    }

    /** 次の実行を始めてはいけない理由。続けてよければ `null`。一度 SEVERE になったら戻さない。 */
    fun stopReason(): String? {
        sample(write = false)
        return synchronized(this) {
            if (maxThermalStatus >= PowerManager.THERMAL_STATUS_SEVERE) "thermal_severe" else null
        }
    }

    /** ここまでの最大値と VmHWM を JSON で返す。 */
    fun metrics(): String {
        sample(write = false)
        val vmHwmKb = File("/proc/self/status").readLines()
            .firstOrNull { it.startsWith("VmHWM:") }
            ?.filter(Char::isDigit)?.toLongOrNull()
        return synchronized(this) {
            JSONObject()
                .put("maxThermalStatus", maxThermalStatus)
                .put("maxPssKb", maxPssKb)
                .put("maxBatteryTempC", maxBatteryTempC ?: JSONObject.NULL)
                .put("vmHwmKb", vmHwmKb ?: JSONObject.NULL)
                .toString()
        }
    }

    fun onRun(count: Int, session: String, secondsPerFrame: Double) {
        listener(count, session, if (secondsPerFrame < 0) "-" else secondsPerFrame.toString())
    }

    private fun sample(write: Boolean) {
        val thermal = power.currentThermalStatus
        val pss = Debug.getPss()
        val battery = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        // 値は 0.1 ℃ 単位
        val temperature = battery?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Int.MIN_VALUE)
            ?.takeIf { it != Int.MIN_VALUE }?.let { it / 10.0 }
        val status = battery?.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
        val charging = status == BatteryManager.BATTERY_STATUS_CHARGING ||
            status == BatteryManager.BATTERY_STATUS_FULL
        synchronized(this) {
            maxThermalStatus = maxOf(maxThermalStatus, thermal)
            maxPssKb = maxOf(maxPssKb, pss)
            if (temperature != null) {
                maxBatteryTempC = maxOf(maxBatteryTempC ?: temperature, temperature)
            }
            if (!write) return
            val elapsed = (SystemClock.elapsedRealtime() - startedAt) / 1000.0
            writer?.apply {
                write(
                    String.format(
                        Locale.US, "%.1f,%d,%d,%s,%b\r\n",
                        elapsed, thermal, pss, temperature?.toString() ?: "", charging,
                    ),
                )
                flush()
            }
        }
    }

    private companion object {
        const val TAG = "StitchProbe"
        const val INTERVAL_MS = 2_000L
    }
}
