package io.github.otaskannoy.linechatarchiver.probe

import kotlin.math.abs

/** Phase 0 計測用の純粋関数群（Android 非依存）。 */
object Phase0Math {

    /**
     * 行平均輝度の 1D SAD で移動量を推定する。`curr[y] == prev[y + dy]`（下向きスクロールが正）。
     * 重なりが 1 行以上ある `dy` がなければ `0`。同値の場合は `|dy|` が小さいほうを返す。
     */
    fun estimateRowSadDy(prevRows: FloatArray, currRows: FloatArray, minDy: Int, maxDy: Int): Int {
        require(prevRows.size == currRows.size) { "row size mismatch" }
        require(minDy <= maxDy) { "minDy must be <= maxDy" }
        val h = prevRows.size
        if (h == 0) return 0

        var bestDy = 0
        var bestScore = Double.MAX_VALUE
        for (dy in maxOf(minDy, -(h - 1))..minOf(maxDy, h - 1)) {
            val from = maxOf(0, -dy)
            val until = minOf(h, h - dy)
            var sum = 0.0
            for (y in from until until) {
                sum += abs(currRows[y] - prevRows[y + dy]).toDouble()
            }
            val score = sum / (until - from)
            if (score < bestScore || (score == bestScore && abs(dy) < abs(bestDy))) {
                bestScore = score
                bestDy = dy
            }
        }
        return bestDy
    }

    /** RGB 3 チャンネル平均絶対差（0.0〜255.0）。空配列は `0.0`。 */
    fun computeMeanAbsDiff(a: IntArray, b: IntArray): Double {
        require(a.size == b.size) { "pixel size mismatch" }
        if (a.isEmpty()) return 0.0
        var sum = 0L
        for (i in a.indices) {
            val p = a[i]
            val q = b[i]
            sum += abs(((p shr 16) and 0xFF) - ((q shr 16) and 0xFF))
            sum += abs(((p shr 8) and 0xFF) - ((q shr 8) and 0xFF))
            sum += abs((p and 0xFF) - (q and 0xFF))
        }
        return sum.toDouble() / (a.size * 3.0)
    }

    /** RGB 3 チャンネル差の最大値（0〜255）。空配列は `0`。 */
    fun computeMaxChannelDiff(a: IntArray, b: IntArray): Int {
        require(a.size == b.size) { "pixel size mismatch" }
        var max = 0
        for (i in a.indices) {
            max = maxOf(max, channelDistance(a[i], b[i]))
        }
        return max
    }

    /** `targetRgb` に対して全チャンネル差が `tolerance` 以下の画素数。 */
    fun countColorHits(pixels: IntArray, targetRgb: Int, tolerance: Int = 12): Int =
        pixels.count { channelDistance(it, targetRgb) <= tolerance }

    fun isWithinDyWindow(
        measuredDy: Int,
        plannedDy: Int,
        minRatio: Double = 0.75,
        maxRatio: Double = 1.25,
    ): Boolean {
        if (plannedDy <= 0) return false
        return measuredDy >= plannedDy * minRatio && measuredDy <= plannedDy * maxRatio
    }

    private fun channelDistance(p: Int, q: Int): Int = maxOf(
        abs(((p shr 16) and 0xFF) - ((q shr 16) and 0xFF)),
        abs(((p shr 8) and 0xFF) - ((q shr 8) and 0xFF)),
        abs((p and 0xFF) - (q and 0xFF)),
    )
}
