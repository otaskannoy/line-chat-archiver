package io.github.otaskannoy.linechatarchiver

import android.content.Context
import android.os.PowerManager
import java.io.File

/** 撮影を一時停止する上限値。 */
data class ResourceConfig(
    val maxFrames: Int = 1000,
    val maxDurationMs: Long = 3_600_000L,
    val minFreeBytes: Long = 1L shl 30,
    /** `PowerManager.THERMAL_STATUS_SEVERE`（JVM テストのため定数で持つ）。 */
    val severeThermalStatus: Int = 3,
)

object ResourceMonitor {

    /** 停止が必要なら `pause` の `reason`、継続できるなら `null`。 */
    fun evaluate(
        frameCount: Int,
        elapsedMs: Long,
        freeBytes: Long,
        thermalStatus: Int,
        config: ResourceConfig = ResourceConfig(),
    ): String? = when {
        freeBytes < config.minFreeBytes -> "low_storage"
        thermalStatus >= config.severeThermalStatus -> "thermal_severe"
        frameCount >= config.maxFrames -> "max_frames"
        elapsedMs >= config.maxDurationMs -> "max_duration"
        else -> null
    }

    /** `dir` のあるボリュームで使える容量。`dir` が存在しない場合は `0`。 */
    fun queryFreeBytes(dir: File): Long = dir.usableSpace

    fun queryThermalStatus(context: Context): Int =
        context.getSystemService(PowerManager::class.java).currentThermalStatus
}
