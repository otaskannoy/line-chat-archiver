package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class OverlayControllerTest {

    @Test
    fun normalizeRatios_keepsValidRange() {
        val (top, bottom) = OverlayController.normalizeRatios(0.15f, 0.85f)
        assertEquals(0.15f, top, 1e-5f)
        assertEquals(0.85f, bottom, 1e-5f)
    }

    @Test
    fun normalizeRatios_enforcesMinGapAndClampsBounds() {
        val (top1, bottom1) = OverlayController.normalizeRatios(0.50f, 0.55f)
        assertEquals(0.35f, top1, 1e-5f)
        assertEquals(0.55f, bottom1, 1e-5f)

        val (top2, bottom2) = OverlayController.normalizeRatios(-0.2f, 1.5f)
        assertEquals(0.0f, top2, 1e-5f)
        assertEquals(1.0f, bottom2, 1e-5f)

        val (top3, bottom3) = OverlayController.normalizeRatios(0.9f, 0.1f)
        assertEquals(0.0f, top3, 1e-5f)
        assertEquals(OverlayController.MIN_ROI_RATIO, bottom3, 1e-5f)
    }

    @Test
    fun computeStopButtonBand_choosesWiderSafeMarginOutsideRoi() {
        val band = OverlayController.computeStopButtonBand(
            baseRoi = RoiRect(0, 200, 1080, 2000),
            screenHeight = 2400,
            topInset = 100,
            bottomInset = 100,
            desiredHeight = 120,
            minHeight = 80,
        )
        // 上余白 safe=100px、下余白 safe=300px なので下側に配置される。
        assertTrue(band.top >= 2000)
        assertTrue(band.bottom <= 2300)
        assertEquals(120, band.bottom - band.top)
    }

    @Test
    fun computeStopButtonBand_fallsBackToInsetAreaWhenSafeSpaceTooSmall() {
        val band = OverlayController.computeStopButtonBand(
            baseRoi = RoiRect(0, 120, 1080, 2280),
            screenHeight = 2400,
            topInset = 100,
            bottomInset = 100,
            desiredHeight = 120,
            minHeight = 80,
        )
        // safe 余白は各 20px (< minHeight 80) のため、インセット込み余白 (120px) を使う。
        // 上下同幅のときは widest() が下側を返す。
        assertEquals(2280, band.top)
        assertEquals(2400, band.bottom)
    }

    @Test
    fun computeStopButtonBand_fullScreenRoiStaysInsideScreenBounds() {
        val band = OverlayController.computeStopButtonBand(
            baseRoi = RoiRect(0, 0, 1080, 2400),
            screenHeight = 2400,
            topInset = 100,
            bottomInset = 100,
            desiredHeight = 120,
            minHeight = 80,
        )
        assertTrue(band.top >= 0)
        assertTrue(band.bottom <= 2400)
        assertEquals(80, band.bottom - band.top)
    }

    @Test
    fun dimBrightness_isPositiveSubPercentValue() {
        assertTrue(OverlayController.DIM_BRIGHTNESS > 0f)
        assertTrue(OverlayController.DIM_BRIGHTNESS <= 0.001f)
    }
}
