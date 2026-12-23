package io.github.otaskannoy.linechatarchiver.probe

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class Phase0MathTest {

    // 固定 seed の合成 1D 行信号
    private val signal: FloatArray = Random(1234).let { random ->
        FloatArray(400) { random.nextFloat() * 255f }
    }

    private fun window(start: Int): FloatArray = signal.copyOfRange(start, start + 200)

    // curr[y] == prev[y + dy] となる組を作る
    private fun estimate(dy: Int): Int =
        Phase0Math.estimateRowSadDy(window(100), window(100 + dy), -60, 60)

    @Test
    fun estimateRowSadDy_positiveDy() {
        assertEquals(37, estimate(37))
    }

    @Test
    fun estimateRowSadDy_negativeDy() {
        assertEquals(-23, estimate(-23))
    }

    @Test
    fun estimateRowSadDy_zeroDy() {
        assertEquals(0, estimate(0))
    }

    @Test
    fun estimateRowSadDy_emptyArrays_returnZero() {
        assertEquals(0, Phase0Math.estimateRowSadDy(FloatArray(0), FloatArray(0), -5, 5))
    }

    @Test
    fun estimateRowSadDy_flatArrays_preferZero() {
        // 全行同値ではどの dy も同点になるため、|dy| が最小の 0 になる
        val flat = FloatArray(200) { 128f }

        assertEquals(0, Phase0Math.estimateRowSadDy(flat, flat.copyOf(), -60, 60))
    }

    @Test
    fun estimateRowSadDy_sizeMismatch_throws() {
        assertThrows(IllegalArgumentException::class.java) {
            Phase0Math.estimateRowSadDy(FloatArray(10), FloatArray(11), -5, 5)
        }
    }

    @Test
    fun estimateRowSadDy_minGreaterThanMax_throws() {
        assertThrows(IllegalArgumentException::class.java) {
            Phase0Math.estimateRowSadDy(FloatArray(10), FloatArray(10), 5, -5)
        }
    }

    @Test
    fun diffs_identicalArrays_areZero() {
        val pixels = intArrayOf(argb(10, 20, 30), argb(200, 100, 0))

        assertEquals(0.0, Phase0Math.computeMeanAbsDiff(pixels, pixels.copyOf()), 0.0)
        assertEquals(0, Phase0Math.computeMaxChannelDiff(pixels, pixels.copyOf()))
    }

    @Test
    fun diffs_knownRgbDifferences() {
        val a = intArrayOf(argb(10, 20, 30), argb(100, 100, 100))
        val b = intArrayOf(argb(13, 14, 30), argb(100, 100, 110))

        // (3 + 6 + 0 + 0 + 0 + 10) / (2 画素 * 3 チャンネル)
        assertEquals(19.0 / 6.0, Phase0Math.computeMeanAbsDiff(a, b), 1e-9)
        assertEquals(10, Phase0Math.computeMaxChannelDiff(a, b))
    }

    @Test
    fun diffs_ignoreAlpha() {
        val a = intArrayOf(argb(1, 2, 3, alpha = 0xFF))
        val b = intArrayOf(argb(1, 2, 3, alpha = 0x00))

        assertEquals(0.0, Phase0Math.computeMeanAbsDiff(a, b), 0.0)
        assertEquals(0, Phase0Math.computeMaxChannelDiff(a, b))
    }

    @Test
    fun countColorHits_countsExactAndWithinTolerance() {
        val pixels = intArrayOf(
            argb(128, 128, 128), // 完全一致
            argb(140, 116, 128), // 許容誤差の境界 (±12)
            argb(141, 128, 128), // R が誤差外
            argb(128, 115, 128), // G が誤差外
            argb(128, 128, 141), // B が誤差外
        )

        assertEquals(2, Phase0Math.countColorHits(pixels, 0x808080))
        assertEquals(1, Phase0Math.countColorHits(pixels, 0x808080, tolerance = 0))
    }

    @Test
    fun isWithinDyWindow_boundaries() {
        assertTrue(Phase0Math.isWithinDyWindow(75, 100))
        assertTrue(Phase0Math.isWithinDyWindow(100, 100))
        assertTrue(Phase0Math.isWithinDyWindow(125, 100))
        assertFalse(Phase0Math.isWithinDyWindow(74, 100))
        assertFalse(Phase0Math.isWithinDyWindow(126, 100))
    }

    private fun argb(r: Int, g: Int, b: Int, alpha: Int = 0xFF): Int =
        (alpha shl 24) or (r shl 16) or (g shl 8) or b
}
