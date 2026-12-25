package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class RoiPrefsTest {

    @Test
    fun roiRect_validValues_exposeWidthAndHeight() {
        val rect = RoiRect(10, 20, 110, 220)

        assertEquals(10, rect.left)
        assertEquals(20, rect.top)
        assertEquals(110, rect.right)
        assertEquals(220, rect.bottom)
        assertEquals(100, rect.width)
        assertEquals(200, rect.height)
    }

    @Test
    fun roiRect_negativeCoordinates_throw() {
        assertThrows(IllegalArgumentException::class.java) { RoiRect(-1, 0, 10, 10) }
        assertThrows(IllegalArgumentException::class.java) { RoiRect(0, -1, 10, 10) }
    }

    @Test
    fun roiRect_emptyArea_throws() {
        assertThrows(IllegalArgumentException::class.java) { RoiRect(5, 0, 5, 10) }
        assertThrows(IllegalArgumentException::class.java) { RoiRect(0, 5, 10, 5) }
    }

    @Test
    fun roiRect_invertedEdges_throw() {
        assertThrows(IllegalArgumentException::class.java) { RoiRect(10, 0, 5, 10) }
        assertThrows(IllegalArgumentException::class.java) { RoiRect(0, 10, 10, 5) }
    }

    @Test
    fun computeBaseRoi_defaultRatios() {
        val roi = RoiPrefs.computeBaseRoi(1080, 2400)

        assertEquals(0, roi.left)
        assertEquals(1080, roi.right)
        assertNear(240, roi.top)
        assertNear(2112, roi.bottom)
    }

    @Test
    fun computeBaseRoi_outOfRangeRatios_areClampedToScreen() {
        val roi = RoiPrefs.computeBaseRoi(1080, 2400, topRatio = -0.5f, bottomRatio = 1.5f)

        assertEquals(0, roi.top)
        assertEquals(2400, roi.bottom)
    }

    @Test
    fun computeCaptureRoi_addsMargins() {
        val capture = RoiPrefs.computeCaptureRoi(RoiRect(0, 240, 1080, 2112), 2400)

        assertEquals(RoiRect(0, 120, 1080, 2172), capture)
    }

    @Test
    fun computeCaptureRoi_nearScreenEdges_isClamped() {
        val capture = RoiPrefs.computeCaptureRoi(RoiRect(0, 50, 1080, 2380), 2400)

        assertEquals(RoiRect(0, 0, 1080, 2400), capture)
    }

    @Test
    fun computePlannedDy_usesDefaultRatio() {
        // (2112 - 240) * 0.38 = 711.36
        assertEquals(711, RoiPrefs.computePlannedDy(RoiRect(0, 240, 1080, 2112)))
    }

    @Test
    fun computePlannedDy_tinyHeight_isAtLeastOne() {
        assertEquals(1, RoiPrefs.computePlannedDy(RoiRect(0, 0, 1080, 1)))
    }

    private fun assertNear(expected: Int, actual: Int) {
        assertTrue("expected $expected±1 but was $actual", actual in (expected - 1)..(expected + 1))
    }

    @Test
    fun parseLimit_acceptsOnlyIntegersInRange() {
        assertEquals(480, RoiPrefs.parseLimit(" 480 ", RoiPrefs.MAX_DURATION_MINUTES_LIMIT))
        assertEquals(1440, RoiPrefs.parseLimit("1440", RoiPrefs.MAX_DURATION_MINUTES_LIMIT))
        for (text in listOf("", "0", "-1", "1.5", "1441", "99999999999")) {
            assertEquals(null, RoiPrefs.parseLimit(text, RoiPrefs.MAX_DURATION_MINUTES_LIMIT))
        }
    }

    @Test
    fun evaluate_usesConfiguredDurationAndKeepsThermalStop() {
        val overnight = ResourceConfig(maxFrames = 20_000, maxDurationMs = 480 * 60_000L)
        fun reason(elapsedMinutes: Long, thermal: Int) = ResourceMonitor.evaluate(
            frameCount = 100, elapsedMs = elapsedMinutes * 60_000L, freeBytes = Long.MAX_VALUE,
            thermalStatus = thermal, config = overnight,
        )
        assertEquals(null, reason(479, 0))
        assertEquals("max_duration", reason(480, 0))
        assertEquals("thermal_severe", reason(61, 3))
    }
}
