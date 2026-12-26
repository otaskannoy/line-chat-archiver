package io.github.otaskannoy.linechatarchiver

import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class StitchStatusNeedsAdjustmentTest {

    private val needsAdjustment = StitchStatus(
        StitchState.NEEDS_ADJUSTMENT,
        failedSeams = 2,
        sessionId = "20261221-synthetic-001",
        sessionDir = "/synthetic/sessions/20261221-synthetic-001",
    )

    @Test
    fun jsonRoundTrip_keepsSessionFields() {
        assertEquals(needsAdjustment, StitchStatus.fromJson(needsAdjustment.toJson()))
    }

    @Test
    fun fromJson_withoutSessionFields_readsAsNull() {
        val status = StitchStatus.fromJson("""{"state":"DONE","pages":3,"fileName":"a.pdf"}""")
        assertEquals(StitchState.DONE, status?.state)
        assertEquals(3, status?.pages)
        assertNull(status?.sessionId)
        assertNull(status?.sessionDir)
    }

    @Test
    fun save_needsAdjustment_keepsLastPdf() {
        val dir = Files.createTempDirectory("stitch").toFile()
        try {
            val done = StitchStatus(StitchState.DONE, pdfUri = "content://media/1", fileName = "a.pdf")
            StitchStatus.save(dir, done)
            StitchStatus.save(dir, needsAdjustment)
            assertEquals(needsAdjustment, StitchStatus.read(StitchStatus.file(dir)))
            assertEquals(done, StitchStatus.read(StitchStatus.lastPdfFile(dir)))
        } finally {
            dir.deleteRecursively()
        }
    }
}
