package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionDeletePolicyTest {

    private val session = "20000101-000000-abcdef"

    private fun canDelete(
        state: CaptureState?,
        stitching: Boolean = false,
        exportBusy: Boolean = false,
        deleting: Boolean = false,
    ) = SessionDeletePolicy.canDelete(state, stitching, exportBusy, deleting)

    private fun lastPdf(
        fileName: String? = StitchStatus.pdfFileName(session, 0),
        pdfUri: String? = "content://media/1",
        failedSeams: Int = 0,
    ) = StitchStatus(StitchState.DONE, pdfUri = pdfUri, fileName = fileName, failedSeams = failedSeams)

    private fun info(
        lastPdf: StitchStatus?,
        sessionDirName: String = session,
        captureLastModifiedMs: Long? = 1_000L,
        lastPdfModifiedMs: Long? = 2_000L,
        pdfExists: Boolean = true,
    ) = SessionDeletePolicy.pdfInfoFor(
        sessionDirName, lastPdf, captureLastModifiedMs, lastPdfModifiedMs, pdfExists,
    )

    @Test
    fun canDelete_idlePausedOrDisconnected_isTrue() {
        assertTrue(canDelete(CaptureState.IDLE))
        assertTrue(canDelete(CaptureState.PAUSED))
        assertTrue(canDelete(null))
    }

    @Test
    fun canDelete_waitingOrCapturing_isFalse() {
        assertFalse(canDelete(CaptureState.ADJUSTING_ROI))
        assertFalse(canDelete(CaptureState.WAITING_RESUME))
        assertFalse(canDelete(CaptureState.CAPTURING))
    }

    @Test
    fun canDelete_busy_isFalse() {
        listOf(CaptureState.IDLE, CaptureState.PAUSED, null).forEach {
            assertFalse(canDelete(it, stitching = true))
            assertFalse(canDelete(it, exportBusy = true))
            assertFalse(canDelete(it, deleting = true))
        }
    }

    @Test
    fun pdfInfo_normalPdf_isSaved() {
        assertEquals(SessionPdfInfo.Saved(0), info(lastPdf()))
    }

    @Test
    fun pdfInfo_unjoinedPdf_isSavedWithFailedSeams() {
        val status = lastPdf(fileName = StitchStatus.pdfFileName(session, 3), failedSeams = 3)
        assertEquals(SessionPdfInfo.Saved(3), info(status))
    }

    @Test
    fun pdfInfo_captureNewerThanPdf_isOutdated() {
        assertEquals(SessionPdfInfo.Outdated, info(lastPdf(), captureLastModifiedMs = 3_000L))
    }

    @Test
    fun pdfInfo_sameModifiedTime_isOutdated() {
        assertEquals(SessionPdfInfo.Outdated, info(lastPdf(), captureLastModifiedMs = 2_000L))
    }

    @Test
    fun pdfInfo_unknownModifiedTime_isOutdated() {
        listOf(null, 0L).forEach {
            assertEquals(SessionPdfInfo.Outdated, info(lastPdf(), captureLastModifiedMs = it))
            assertEquals(SessionPdfInfo.Outdated, info(lastPdf(), lastPdfModifiedMs = it))
        }
    }

    @Test
    fun pdfInfo_missingPdf_isUnknown() {
        assertEquals(SessionPdfInfo.Unknown, info(lastPdf(), pdfExists = false))
    }

    @Test
    fun pdfInfo_otherSession_isUnknown() {
        val status = lastPdf(fileName = StitchStatus.pdfFileName("20000101-000000-fedcba", 0))
        assertEquals(SessionPdfInfo.Unknown, info(status))
    }

    @Test
    fun pdfInfo_withoutLastPdf_isUnknown() {
        assertEquals(SessionPdfInfo.Unknown, info(null))
    }

    @Test
    fun pdfInfo_withoutPdfUri_isUnknown() {
        listOf(null, "", "   ").forEach {
            assertEquals(SessionPdfInfo.Unknown, info(lastPdf(pdfUri = it)))
        }
    }

    @Test
    fun pdfInfo_withoutFileName_isUnknown() {
        listOf(null, "", "   ").forEach {
            assertEquals(SessionPdfInfo.Unknown, info(lastPdf(fileName = it)))
        }
    }

    @Test
    fun pdfInfo_blankSessionDirName_isUnknown() {
        listOf("", "   ").forEach {
            val status = lastPdf(fileName = StitchStatus.pdfFileName(it, 0))
            assertEquals(SessionPdfInfo.Unknown, info(status, sessionDirName = it))
        }
    }
}
