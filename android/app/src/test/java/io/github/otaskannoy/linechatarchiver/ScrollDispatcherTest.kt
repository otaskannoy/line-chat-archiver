package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class ScrollDispatcherTest {

    private fun assertInside(roi: RoiRect, spec: ScrollSpec) {
        assertTrue(spec.startY >= roi.top && spec.startY < roi.bottom)
        assertTrue(spec.endY >= roi.top && spec.endY < roi.bottom)
        assertTrue(spec.endY < spec.startY)
    }

    @Test
    fun buildSpec_typicalScreen() {
        val roi = RoiRect(0, 240, 1080, 2112)

        val spec = ScrollDispatcher.buildSpec(roi, 1080)

        assertEquals(540, spec.startX)
        assertEquals(540, spec.endX)
        assertEquals(711, spec.plannedDy)
        assertEquals(1531, spec.startY)
        assertEquals(820, spec.endY)
        assertEquals(400L, spec.dragDurationMs)
        assertEquals(120L, spec.holdDurationMs)
        assertInside(roi, spec)
    }

    @Test
    fun buildSpec_largeRatio_isClampedInsideRoi() {
        val roi = RoiRect(0, 100, 1080, 300)

        val spec = ScrollDispatcher.buildSpec(roi, 1080, ratio = 2.0f)

        assertEquals(400, spec.plannedDy)
        assertEquals(299, spec.startY)
        assertEquals(100, spec.endY)
        assertInside(roi, spec)
    }

    @Test
    fun buildSpec_tinyRoi() {
        for (height in 2..5) {
            val roi = RoiRect(0, 0, 10, height)
            assertInside(roi, ScrollDispatcher.buildSpec(roi, 10))
        }
    }

    @Test
    fun buildSpec_onePixelRoi_throws() {
        assertThrows(IllegalArgumentException::class.java) {
            ScrollDispatcher.buildSpec(RoiRect(0, 0, 10, 1), 10)
        }
    }
}
