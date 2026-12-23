package io.github.otaskannoy.linechatarchiver

import android.graphics.Bitmap
import kotlin.math.abs
import kotlin.math.roundToInt

/** 画素の読み出し元。JVM テストで [Bitmap] を使わないための抽象。 */
interface PixelSource {
    val width: Int
    val height: Int
    fun getPixel(x: Int, y: Int): Int
}

/** [Bitmap] の [PixelSource]。`recycle()` は呼び出し側が行う。 */
class BitmapPixelSource(private val bitmap: Bitmap) : PixelSource {
    override val width: Int get() = bitmap.width
    override val height: Int get() = bitmap.height
    override fun getPixel(x: Int, y: Int): Int = bitmap.getPixel(x, y)
}

/**
 * `baseRoi` 中央領域の縮小グレースケール差分が続けて小さいとき、最下部と判定する。
 * `cropRect` は渡した画像が元画面のどの範囲かを表し、画像の (0, 0) が `cropRect` の左上に対応する。
 * スレッドセーフではない。
 */
class BottomDetector(
    val sampleWidth: Int = 64,
    val sampleHeight: Int = 128,
    val madThreshold: Double = 2.0,
    val requiredConsecutive: Int = 2,
    val centerRatio: Float = 0.70f,
) {
    data class Result(val mad: Double?, val consecutiveLowDiff: Int, val bottomReached: Boolean)

    // フレームごとの確保を避け、参照を入れ替えて使い回す
    private var prevBuf = IntArray(sampleWidth * sampleHeight)
    private var currBuf = IntArray(sampleWidth * sampleHeight)
    private var hasPrev = false
    private var consecutiveLowDiff = 0

    fun reset() {
        hasPrev = false
        consecutiveLowDiff = 0
    }

    /** `baseRoi` の中央 `centerRatio` の幅・高さを持つ矩形（元画面座標）。 */
    fun computeCenterSubRect(baseRoi: RoiRect): RoiRect {
        val width = (baseRoi.width * centerRatio).roundToInt().coerceIn(1, baseRoi.width)
        val height = (baseRoi.height * centerRatio).roundToInt().coerceIn(1, baseRoi.height)
        val left = baseRoi.left + (baseRoi.width - width) / 2
        val top = baseRoi.top + (baseRoi.height - height) / 2
        return RoiRect(left, top, left + width, top + height)
    }

    /** 比較の基準だけを取り込み、判定の連続回数には数えない（再開直後の 1 枚目用）。 */
    fun recordAnchor(source: PixelSource, cropRect: RoiRect, baseRoi: RoiRect) {
        sample(source, cropRect, baseRoi, prevBuf)
        hasPrev = true
        consecutiveLowDiff = 0
    }

    fun feedAndCheckBottom(source: PixelSource, cropRect: RoiRect, baseRoi: RoiRect): Result {
        if (!hasPrev) {
            recordAnchor(source, cropRect, baseRoi)
            return Result(null, 0, false)
        }
        sample(source, cropRect, baseRoi, currBuf)

        var sum = 0L
        for (i in currBuf.indices) {
            sum += abs(currBuf[i] - prevBuf[i])
        }
        val mad = sum.toDouble() / currBuf.size
        consecutiveLowDiff = if (mad < madThreshold) consecutiveLowDiff + 1 else 0

        val swap = prevBuf
        prevBuf = currBuf
        currBuf = swap
        return Result(mad, consecutiveLowDiff, consecutiveLowDiff >= requiredConsecutive)
    }

    private fun sample(source: PixelSource, cropRect: RoiRect, baseRoi: RoiRect, out: IntArray) {
        val center = computeCenterSubRect(baseRoi)
        val offsetX = center.left - cropRect.left
        val offsetY = center.top - cropRect.top
        require(
            offsetX >= 0 && offsetY >= 0 &&
                center.right <= cropRect.right && center.bottom <= cropRect.bottom &&
                offsetX + center.width <= source.width && offsetY + center.height <= source.height,
        ) { "cropRect $cropRect (${source.width}x${source.height}) does not contain $center" }

        var i = 0
        for (row in 0 until sampleHeight) {
            // 各マスの中心の画素を採る
            val y = offsetY + ((2 * row + 1) * center.height) / (2 * sampleHeight)
            for (col in 0 until sampleWidth) {
                val x = offsetX + ((2 * col + 1) * center.width) / (2 * sampleWidth)
                out[i++] = luma(source.getPixel(x, y))
            }
        }
    }

    private fun luma(argb: Int): Int {
        val r = (argb shr 16) and 0xFF
        val g = (argb shr 8) and 0xFF
        val b = argb and 0xFF
        return (0.299 * r + 0.587 * g + 0.114 * b).toInt().coerceIn(0, 255)
    }
}
