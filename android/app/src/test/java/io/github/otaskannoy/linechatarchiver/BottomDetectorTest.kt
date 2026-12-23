package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class BottomDetectorTest {

    private val baseRoi = RoiRect(0, 240, 1080, 2112)
    private val fullRect = RoiRect(0, 0, 1080, 2400)
    private val captureRect = RoiRect(0, 120, 1080, 2172)

    /** 元画面の内容 `screen(x, y)` を `crop` の範囲で切り出した画像。 */
    private class FakeSource(
        private val crop: RoiRect,
        private val screen: (Int, Int) -> Int,
    ) : PixelSource {
        override val width = crop.width
        override val height = crop.height
        override fun getPixel(x: Int, y: Int): Int = screen(x + crop.left, y + crop.top)
    }

    private fun gray(v: Int): Int = (0xFF shl 24) or (v shl 16) or (v shl 8) or v

    private val screenA: (Int, Int) -> Int = { x, y -> gray((x + y * 3) % 251) }
    private val screenB: (Int, Int) -> Int = { x, y -> gray((x + y * 3 + 97) % 251) }

    private fun full(screen: (Int, Int) -> Int) = FakeSource(fullRect, screen)

    private fun cropped(screen: (Int, Int) -> Int) = FakeSource(captureRect, screen)

    @Test
    fun computeCenterSubRect_isCentered70Percent() {
        assertEquals(RoiRect(162, 521, 918, 1831), BottomDetector().computeCenterSubRect(baseRoi))
    }

    @Test
    fun fullAndCroppedFramesOfSameScreen_reachBottomAfterTwo() {
        val detector = BottomDetector()

        val first = detector.feedAndCheckBottom(full(screenA), fullRect, baseRoi)
        assertNull(first.mad)
        assertFalse(first.bottomReached)

        val second = detector.feedAndCheckBottom(cropped(screenA), captureRect, baseRoi)
        assertEquals(0.0, second.mad!!, 0.0)
        assertEquals(1, second.consecutiveLowDiff)
        assertFalse(second.bottomReached)

        val third = detector.feedAndCheckBottom(cropped(screenA), captureRect, baseRoi)
        assertEquals(0.0, third.mad!!, 0.0)
        assertEquals(2, third.consecutiveLowDiff)
        assertTrue(third.bottomReached)
    }

    @Test
    fun recordAnchor_doesNotCount() {
        val detector = BottomDetector()
        detector.feedAndCheckBottom(full(screenA), fullRect, baseRoi)
        detector.feedAndCheckBottom(cropped(screenA), captureRect, baseRoi)

        detector.recordAnchor(full(screenA), fullRect, baseRoi)
        val afterAnchor = detector.feedAndCheckBottom(cropped(screenA), captureRect, baseRoi)

        assertEquals(1, afterAnchor.consecutiveLowDiff)
        assertFalse(afterAnchor.bottomReached)
    }

    @Test
    fun differentScreen_resetsCount() {
        val detector = BottomDetector()
        detector.feedAndCheckBottom(full(screenA), fullRect, baseRoi)
        detector.feedAndCheckBottom(cropped(screenA), captureRect, baseRoi)

        val changed = detector.feedAndCheckBottom(cropped(screenB), captureRect, baseRoi)

        assertTrue(changed.mad!! >= detector.madThreshold)
        assertEquals(0, changed.consecutiveLowDiff)
        assertFalse(changed.bottomReached)
    }

    @Test
    fun reset_discardsPreviousFrame() {
        val detector = BottomDetector()
        detector.feedAndCheckBottom(full(screenA), fullRect, baseRoi)

        detector.reset()

        assertNull(detector.feedAndCheckBottom(full(screenA), fullRect, baseRoi).mad)
    }

    @Test
    fun cropNotContainingCenter_throws() {
        val crop = RoiRect(0, 600, 1080, 2172)

        assertThrows(IllegalArgumentException::class.java) {
            BottomDetector().feedAndCheckBottom(FakeSource(crop, screenA), crop, baseRoi)
        }
    }

    // ---- ResourceMonitor ----

    private val config = ResourceConfig()

    private fun evaluate(
        frameCount: Int = 0,
        elapsedMs: Long = 0L,
        freeBytes: Long = config.minFreeBytes,
        thermalStatus: Int = 0,
    ) = ResourceMonitor.evaluate(frameCount, elapsedMs, freeBytes, thermalStatus, config)

    @Test
    fun resourceMonitor_withinLimits_returnsNull() {
        assertNull(
            evaluate(
                frameCount = config.maxFrames - 1,
                elapsedMs = config.maxDurationMs - 1,
                thermalStatus = 2,
            ),
        )
    }

    @Test
    fun resourceMonitor_eachStopReasonAtBoundary() {
        assertEquals("low_storage", evaluate(freeBytes = config.minFreeBytes - 1))
        assertEquals("thermal_severe", evaluate(thermalStatus = 3))
        assertEquals("max_frames", evaluate(frameCount = config.maxFrames))
        assertEquals("max_duration", evaluate(elapsedMs = config.maxDurationMs))
    }

    @Test
    fun resourceMonitor_priority() {
        val frames = config.maxFrames
        val duration = config.maxDurationMs
        assertEquals("low_storage", evaluate(frames, duration, freeBytes = 0L, thermalStatus = 3))
        assertEquals("thermal_severe", evaluate(frames, duration, thermalStatus = 3))
        assertEquals("max_frames", evaluate(frames, duration))
    }
}
