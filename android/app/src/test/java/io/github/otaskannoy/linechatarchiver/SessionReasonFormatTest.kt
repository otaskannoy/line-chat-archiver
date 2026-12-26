package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Test

class SessionReasonFormatTest {

    @Test
    fun formatSessionReason_formatsAllCases() {
        assertEquals("なし", formatSessionReason(null, null, "なし"))
        assertEquals("なし", formatSessionReason(null, "app_switched", "なし"))
        assertEquals("manual_stop", formatSessionReason("manual_stop", null, "なし"))
        assertEquals("other", formatSessionReason("other", "   ", "なし"))
        assertEquals("other (app_switched)", formatSessionReason("other", "app_switched", "なし"))
    }
}
