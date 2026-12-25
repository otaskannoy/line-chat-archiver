package io.github.otaskannoy.linechatarchiver

import android.content.Context
import android.content.SharedPreferences
import kotlin.math.roundToInt

/** 元画面左上を原点とする px 単位の半開区間矩形 `[left, right) × [top, bottom)`。 */
data class RoiRect(val left: Int, val top: Int, val right: Int, val bottom: Int) {
    val width: Int get() = right - left
    val height: Int get() = bottom - top

    init {
        require(left >= 0 && top >= 0 && left < right && top < bottom) {
            "Invalid ROI: [$left, $right) x [$top, $bottom)"
        }
    }
}

/** `baseRoi` の上下位置（画面高さ比率）と撮影設定を保持する。 */
class RoiPrefs(context: Context) {
    private val prefs: SharedPreferences =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun loadTopRatio(default: Float = DEFAULT_TOP_RATIO): Float =
        prefs.getFloat(KEY_TOP_RATIO, default)

    fun loadBottomRatio(default: Float = DEFAULT_BOTTOM_RATIO): Float =
        prefs.getFloat(KEY_BOTTOM_RATIO, default)

    fun saveRatios(topRatio: Float, bottomRatio: Float) {
        require(0f <= topRatio && topRatio < bottomRatio && bottomRatio <= 1f) {
            "Invalid ROI ratios: top=$topRatio, bottom=$bottomRatio"
        }
        prefs.edit()
            .putFloat(KEY_TOP_RATIO, topRatio)
            .putFloat(KEY_BOTTOM_RATIO, bottomRatio)
            .apply()
    }

    fun loadMaxFrames(default: Int = DEFAULT_MAX_FRAMES): Int =
        prefs.getInt(KEY_MAX_FRAMES, default)

    fun saveMaxFrames(maxFrames: Int) {
        require(maxFrames >= 1) { "maxFrames must be >= 1: $maxFrames" }
        prefs.edit().putInt(KEY_MAX_FRAMES, maxFrames).apply()
    }

    /** 連続して撮影する時間の上限（分）。開始・再開のたびに数え直す。 */
    fun loadMaxDurationMinutes(default: Int = DEFAULT_MAX_DURATION_MINUTES): Int =
        prefs.getInt(KEY_MAX_DURATION_MINUTES, default)

    fun saveMaxDurationMinutes(minutes: Int) {
        require(minutes in 1..MAX_DURATION_MINUTES_LIMIT) { "Invalid duration: $minutes" }
        prefs.edit().putInt(KEY_MAX_DURATION_MINUTES, minutes).apply()
    }

    /** 設定画面で変えられるのは枚数と時間だけ。空き容量と発熱の上限は固定。 */
    fun loadResourceConfig(): ResourceConfig =
        ResourceConfig(
            maxFrames = loadMaxFrames(),
            maxDurationMs = loadMaxDurationMinutes() * 60_000L,
        )

    /** 撮影中に画面を暗くするか（省電力オプション）。 */
    fun loadDimScreenEnabled(default: Boolean = false): Boolean =
        prefs.getBoolean(KEY_DIM_SCREEN, default)

    fun saveDimScreenEnabled(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_DIM_SCREEN, enabled).apply()
    }

    fun computeCurrentBaseRoi(screenWidth: Int, screenHeight: Int): RoiRect =
        computeBaseRoi(screenWidth, screenHeight, loadTopRatio(), loadBottomRatio())

    companion object {
        private const val PREFS_NAME = "lca_roi_prefs"
        private const val KEY_TOP_RATIO = "topRatio"
        private const val KEY_BOTTOM_RATIO = "bottomRatio"
        private const val KEY_MAX_FRAMES = "maxFrames"
        private const val KEY_DIM_SCREEN = "dimScreenEnabled"
        private const val KEY_MAX_DURATION_MINUTES = "maxDurationMinutes"
        private const val DEFAULT_MAX_FRAMES = 1000
        private const val DEFAULT_MAX_DURATION_MINUTES = 60

        /** 設定できる最大の撮影時間（24 時間）。 */
        const val MAX_DURATION_MINUTES_LIMIT = 24 * 60
        private const val DEFAULT_TOP_RATIO = 0.10f
        private const val DEFAULT_BOTTOM_RATIO = 0.88f

        /** 上限値の入力を読む。1 以上 [max] 以下の整数でなければ null。 */
        fun parseLimit(text: String, max: Int = Int.MAX_VALUE): Int? =
            text.trim().toIntOrNull()?.takeIf { it in 1..max }

        /** 比率から `baseRoi` を求める。範囲外の比率は画面内へ収め、高さは最低 1px を確保する。 */
        fun computeBaseRoi(
            screenWidth: Int,
            screenHeight: Int,
            topRatio: Float = 0.10f,
            bottomRatio: Float = 0.88f,
        ): RoiRect {
            require(screenWidth > 0 && screenHeight > 0) {
                "Invalid screen size: ${screenWidth}x$screenHeight"
            }
            val top = (screenHeight * topRatio).roundToInt().coerceIn(0, screenHeight - 1)
            val bottom = (screenHeight * bottomRatio).roundToInt().coerceIn(top + 1, screenHeight)
            return RoiRect(left = 0, top = top, right = screenWidth, bottom = bottom)
        }

        /** `baseRoi` に上下余白を加え、画面内へ収めた保存用 ROI を求める。 */
        fun computeCaptureRoi(
            baseRoi: RoiRect,
            screenHeight: Int,
            topMarginPx: Int = 120,
            bottomMarginPx: Int = 60,
        ): RoiRect = baseRoi.copy(
            top = (baseRoi.top - topMarginPx).coerceAtLeast(0),
            bottom = (baseRoi.bottom + bottomMarginPx).coerceAtMost(screenHeight),
        )

        /** 1 ステップの予定スクロール量（下向きが正、px）。 */
        fun computePlannedDy(baseRoi: RoiRect, ratio: Float = 0.38f): Int =
            (baseRoi.height * ratio).toInt().coerceAtLeast(1)
    }
}
