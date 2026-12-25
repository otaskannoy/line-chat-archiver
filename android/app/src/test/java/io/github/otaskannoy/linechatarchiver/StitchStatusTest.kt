package io.github.otaskannoy.linechatarchiver

import java.nio.file.Files
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class StitchStatusTest {

    @Test
    fun writeThenRead_returnsSameStatus() {
        val dir = Files.createTempDirectory("stitch").toFile()
        try {
            val file = StitchStatus.file(dir)
            val done = StitchStatus(
                StitchState.DONE, pdfUri = "content://media/1", fileName = "a.pdf", pages = 3, failedSeams = 1,
            )
            StitchStatus.write(file, StitchStatus(StitchState.RUNNING, "match", 1, 4))
            StitchStatus.write(file, done)
            assertEquals(done, StitchStatus.read(file))
            assertEquals(listOf(file.name), dir.list()?.toList())
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun save_cancelledAfterDone_keepsLastPdf() {
        val dir = Files.createTempDirectory("stitch").toFile()
        try {
            val done = StitchStatus(StitchState.DONE, pdfUri = "content://media/1", fileName = "a.pdf")
            val cancelled = StitchStatus(StitchState.CANCELLED, message = "x")
            StitchStatus.save(dir, done)
            StitchStatus.save(dir, cancelled)
            assertEquals(cancelled, StitchStatus.read(StitchStatus.file(dir)))
            assertEquals(done, StitchStatus.read(StitchStatus.lastPdfFile(dir)))
        } finally {
            dir.deleteRecursively()
        }
    }

    @Test
    fun read_missingOrBrokenFile_returnsNull() {
        assertNull(StitchStatus.read(File("does-not-exist.json")))
        assertNull(StitchStatus.fromJson("{"))
        assertNull(StitchStatus.fromJson("""{"state":"UNKNOWN"}"""))
    }

    @Test
    fun percent_increasesAcrossPhases() {
        fun percent(phase: String, done: Int, total: Int) =
            StitchStatus(StitchState.RUNNING, phase, done, total).percent
        assertEquals(0, percent("", 0, 0))
        assertEquals(40, percent("match", 50, 100))
        assertEquals(80, percent("match", 100, 100))
        assertEquals(80, percent("pdf", 0, 100))
        assertEquals(100, percent("pdf", 100, 100))
    }

    @Test
    fun pdfFileName_marksUnjoinedPdf() {
        assertEquals("s1.pdf", StitchStatus.pdfFileName("s1", 0))
        assertEquals("s1_未結合あり.pdf", StitchStatus.pdfFileName("s1", 2))
    }
}
