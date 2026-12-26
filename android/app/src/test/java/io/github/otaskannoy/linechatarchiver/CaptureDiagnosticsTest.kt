package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Test

class CaptureDiagnosticsTest {

    private val timing = FrameTiming(
        index = 12, isResumeAnchor = false, retryCount = 1, mad = 0.123, encodeMs = 101, writeMs = 9, bytes = 5000,
    )

    @Test
    fun formatFrame_containsNumbersOnly() {
        assertEquals(
            "frame index=12 anchor=false retry=1 mad=0.12 encodeMs=101 writeMs=9 bytes=5000",
            CaptureDiagnostics.formatFrame(timing),
        )
    }

    @Test
    fun formatFrame_withoutComparison_showsDash() {
        assertEquals(
            "frame index=12 anchor=true retry=1 mad=- encodeMs=101 writeMs=9 bytes=5000",
            CaptureDiagnostics.formatFrame(timing.copy(isResumeAnchor = true, mad = null)),
        )
    }

    @Test
    fun formatAppSwitched_containsNoIdentifiers() {
        assertEquals(
            "app_switched fullScreen=true kind=activity home=true elapsedSec=35 frames=55",
            CaptureDiagnostics.formatAppSwitched(
                isFullScreen = true, kind = "activity", isHome = true, elapsedSec = 35L, frameCount = 55,
            ),
        )
        assertEquals(
            "app_switched fullScreen=false kind=dialog home=false elapsedSec=35 frames=0",
            CaptureDiagnostics.formatAppSwitched(
                isFullScreen = false, kind = "dialog", isHome = false, elapsedSec = 35L, frameCount = 0,
            ),
        )
        assertEquals(
            "app_switched fullScreen=false kind=other home=unknown elapsedSec=-1 frames=0",
            CaptureDiagnostics.formatAppSwitched(
                isFullScreen = false, kind = "other", isHome = null, elapsedSec = null, frameCount = 0,
            ),
        )
    }
}
