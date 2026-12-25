package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CaptureGuardTest {

    private val self = "io.github.otaskannoy.linechatarchiver"
    private val ime = "com.example.ime"
    private val target = "com.example.chat"
    private val other = "com.example.launcher"

    private fun ignored(pkg: String?, imePackage: String? = ime) =
        isIgnoredWindowPackage(pkg, self, imePackage)

    private fun pauses(expected: String?, incoming: String?, imePackage: String? = ime) =
        shouldPauseOnWindowPackage(expected, incoming, self, imePackage)

    @Test
    fun ignored_nullOrBlank() {
        assertTrue(ignored(null))
        assertTrue(ignored(""))
        assertTrue(ignored("   "))
    }

    @Test
    fun ignored_selfAndSystemPackages() {
        assertTrue(ignored(self))
        assertTrue(ignored("com.android.systemui"))
        assertTrue(ignored("android"))
    }

    @Test
    fun ignored_matchingImeOnly() {
        assertTrue(ignored(ime))
        assertFalse(ignored(ime, imePackage = null))
        assertFalse(ignored(ime, imePackage = ""))
        assertFalse(ignored(ime, imePackage = "com.example.otherime"))
        assertFalse(ignored(target))
    }

    @Test
    fun pause_withoutExpectedTarget_isFalse() {
        assertFalse(pauses(null, other))
        assertFalse(pauses("", other))
        assertFalse(pauses("   ", other))
    }

    @Test
    fun pause_ignoredIncoming_isFalse() {
        listOf(null, "", "   ", self, "com.android.systemui", "android", ime).forEach {
            assertFalse(pauses(target, it))
        }
    }

    @Test
    fun pause_sameAsTarget_isFalse() {
        assertFalse(pauses(target, target))
    }

    @Test
    fun pause_differentApp_isTrue() {
        assertTrue(pauses(target, other))
        assertTrue(pauses(target, ime, imePackage = null))
        assertTrue(pauses(target, ime, imePackage = "com.example.otherime"))
    }

    @Test
    fun transientToastEvent_matchesOnlyNonFullScreenToast() {
        assertTrue(isTransientToastEvent("android.widget.Toast", isFullScreen = false))
        assertTrue(isTransientToastEvent("android.widget.Toast\$TN", isFullScreen = false))
        assertFalse(isTransientToastEvent("android.widget.Toast", isFullScreen = true))
        assertFalse(isTransientToastEvent("android.widget.Toast\$TN", isFullScreen = true))
        assertFalse(isTransientToastEvent("android.app.AlertDialog", isFullScreen = false))
        assertFalse(isTransientToastEvent(null, isFullScreen = false))
    }
}
