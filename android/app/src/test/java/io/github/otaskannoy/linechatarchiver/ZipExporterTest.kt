package io.github.otaskannoy.linechatarchiver

import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipFile

class ZipExporterTest {

    @get:Rule
    val temp = TemporaryFolder()

    private val exportId = "20261221T204600-3f9a1c"
    private val exportedAt = "2026-12-21T20:46:00+09:00"

    @Test
    fun exportSession_notPaused_throwsAndWritesNothing() {
        val session = createSession(frameCount = 2)
        val output = File(temp.root, "out")

        assertThrows(IllegalStateException::class.java) {
            ZipExporter.exportSession(session, output, isPaused = false)
        }

        assertFalse(output.exists())
    }

    @Test
    fun exportSession_singlePart_storesAllEntriesAndManifest() {
        val session = createSession(frameCount = 3)
        File(session, "adjustments.json").writeText("{}")

        val files = export(session)

        assertEquals(listOf("$SESSION_ID.zip"), files.map { it.name })
        assertEquals(files, files[0].parentFile!!.listFiles()!!.toList())
        val entries = readZip(files[0])
        assertEquals(
            setOf(
                "session.json",
                "capture.jsonl",
                "frames/00000.webp",
                "frames/00001.webp",
                "frames/00002.webp",
                "export/part001.json",
            ),
            entries.keys,
        )
        for ((name, data) in entries) {
            if (name != "export/part001.json") {
                assertArrayEquals(name, File(session, name).readBytes(), data)
            }
        }
        assertManifest(entries.getValue("export/part001.json"), 1, 1, 0, 3)
    }

    @Test
    fun exportSession_splitParts_coverRangeAndKeepMetadataInFirstPart() {
        val session = createSession(frameCount = 5)

        val files = export(session, framesPerPart = 2)

        assertEquals(
            listOf("$SESSION_ID.part001.zip", "$SESSION_ID.part002.zip", "$SESSION_ID.part003.zip"),
            files.map { it.name },
        )
        val parts = files.map { readZip(it) }
        assertEquals(
            setOf("session.json", "capture.jsonl", "frames/00000.webp", "frames/00001.webp", "export/part001.json"),
            parts[0].keys,
        )
        assertEquals(setOf("frames/00002.webp", "frames/00003.webp", "export/part002.json"), parts[1].keys)
        assertEquals(setOf("frames/00004.webp", "export/part003.json"), parts[2].keys)
        assertManifest(parts[0].getValue("export/part001.json"), 1, 3, 0, 2)
        assertManifest(parts[1].getValue("export/part002.json"), 2, 3, 2, 4)
        assertManifest(parts[2].getValue("export/part003.json"), 3, 3, 4, 5)
    }

    @Test
    fun exportSession_missingFrame_keepsContinuousRange() {
        val session = createSession(frameCount = 3)
        assertTrue(File(session, "frames/00001.webp").delete())

        val entries = readZip(export(session).single())

        assertFalse(entries.containsKey("frames/00001.webp"))
        assertArrayEquals(File(session, "frames/00000.webp").readBytes(), entries["frames/00000.webp"])
        assertArrayEquals(File(session, "frames/00002.webp").readBytes(), entries["frames/00002.webp"])
        assertManifest(entries.getValue("export/part001.json"), 1, 1, 0, 3)
    }

    @Test
    fun buildPlan_ignoresOrphanImageAndIncompleteTail() {
        val session = createSession(frameCount = 2)
        File(session, "frames/00002.webp").writeBytes(frameBytes(2))
        File(session, "capture.jsonl").appendText("""{"type":"frame","index":2,"fi""")

        val plan = ZipExporter.buildPlan(session, exportId = exportId, exportedAt = exportedAt)

        assertEquals(2, plan.parts.single().rangeEnd)
        assertEquals(listOf("00000.webp", "00001.webp"), plan.parts.single().frameFiles.map { it.name })
    }

    @Test
    fun buildPlan_invalidFramesPerPart_throws() {
        val session = createSession(frameCount = 1)

        assertThrows(IllegalArgumentException::class.java) {
            ZipExporter.buildPlan(session, framesPerPart = 0)
        }
    }

    @Test
    fun writePartToStream_matchesExportedFiles() {
        val session = createSession(frameCount = 5)
        val files = export(session, framesPerPart = 2)
        val plan = ZipExporter.buildPlan(session, 2, exportId, exportedAt)

        for ((part, file) in plan.parts.zip(files)) {
            val out = ByteArrayOutputStream()
            ZipExporter.writePartToStream(session, part, plan, out)

            assertArrayEquals(part.zipFileName, file.readBytes(), out.toByteArray())
        }
    }

    @Test
    fun buildPlan_startOnly_throws() {
        assertNotPaused(createSession(frameCount = 0, trailingEvents = emptyList()))
    }

    @Test
    fun buildPlan_resumedAfterPause_throws() {
        assertNotPaused(createSession(frameCount = 2, trailingEvents = listOf("pause", "resume")))
    }

    @Test
    fun buildPlan_crashedAfterFrame_throws() {
        assertNotPaused(createSession(frameCount = 2, trailingEvents = emptyList()))
    }

    @Test
    fun writePartToStream_resumedAfterPlan_throwsAndWritesNothing() {
        val session = createSession(frameCount = 2)
        val plan = ZipExporter.buildPlan(session, exportId = exportId, exportedAt = exportedAt)
        File(session, "capture.jsonl").appendText("""{"type":"event","event":"resume"}""" + "\n")
        val out = ByteArrayOutputStream()

        assertThrows(IllegalStateException::class.java) {
            ZipExporter.writePartToStream(session, plan.parts.single(), plan, out)
        }

        assertEquals(0, out.size())
    }

    // 不完全な最終行は readFrames と同じく無視し、直前の有効な行で判定する
    @Test
    fun buildPlan_incompleteResumeTailAfterPause_isTreatedAsPaused() {
        val session = createSession(frameCount = 2)
        File(session, "capture.jsonl").appendText("""{"type":"event","event":"res""")

        val plan = ZipExporter.buildPlan(session, exportId = exportId, exportedAt = exportedAt)

        assertEquals(2, plan.parts.single().rangeEnd)
    }

    @Test
    fun buildPlan_brokenMiddleLine_isRejected() {
        val session = createSession(frameCount = 2, trailingEvents = emptyList())
        File(session, "capture.jsonl").appendText("{broken\n")
        File(session, "capture.jsonl").appendText("""{"type":"event","event":"pause"}""" + "\n")

        assertThrows(IllegalStateException::class.java) {
            ZipExporter.buildPlan(session, exportId = exportId, exportedAt = exportedAt)
        }
    }

    @Test
    fun buildPlan_truncatedPauseTail_isRejected() {
        val truncatedPause = createSession(frameCount = 1, trailingEvents = emptyList())
        File(truncatedPause, "capture.jsonl").appendText("""{"type":"event","event":"pau""")
        assertNotPaused(truncatedPause)
    }

    @Test
    fun buildPlan_frameAfterPause_isRejected() {
        val frameAfterPause = createSession(frameCount = 1)
        File(frameAfterPause, "capture.jsonl")
            .appendText("""{"type":"frame","index":1,"file":"frames/00001.webp"}""" + "\n")
        assertNotPaused(frameAfterPause)
    }

    private fun assertNotPaused(session: File) {
        val error = assertThrows(IllegalStateException::class.java) {
            ZipExporter.buildPlan(session, exportId = exportId, exportedAt = exportedAt)
        }
        assertEquals("Session must be paused before exporting", error.message)
    }

    private fun export(session: File, framesPerPart: Int = ZipExporter.DEFAULT_FRAMES_PER_PART): List<File> =
        ZipExporter.exportSession(
            session,
            temp.newFolder(),
            isPaused = true,
            framesPerPart = framesPerPart,
            exportId = exportId,
            exportedAt = exportedAt,
        )

    // FramePersistence に依存せず、合成データでセッションフォルダを作る
    private fun createSession(frameCount: Int, trailingEvents: List<String> = listOf("pause")): File {
        val session = temp.newFolder(SESSION_ID)
        File(session, "session.json").writeText("""{"formatVersion":"0.2","sessionId":"$SESSION_ID"}""")
        File(session, "frames").mkdirs()
        val capture = StringBuilder("""{"type":"event","event":"start"}""").append('\n')
        for (index in 0 until frameCount) {
            val name = "frames/%05d.webp".format(index)
            File(session, name).writeBytes(frameBytes(index))
            capture.append("""{"type":"frame","index":$index,"file":"$name"}""").append('\n')
        }
        for (event in trailingEvents) {
            capture.append("""{"type":"event","event":"$event"}""").append('\n')
        }
        File(session, "capture.jsonl").writeText(capture.toString())
        return session
    }

    private fun frameBytes(index: Int): ByteArray = ByteArray(64 + index) { (it * 31 + index).toByte() }

    /** 全エントリが STORE で CRC とサイズが正しいことを確かめながら展開する。 */
    private fun readZip(file: File): Map<String, ByteArray> =
        ZipFile(file).use { zip ->
            val result = LinkedHashMap<String, ByteArray>()
            for (entry in zip.entries()) {
                assertEquals(entry.name, ZipEntry.STORED, entry.method)
                val data = zip.getInputStream(entry).use { it.readBytes() }
                assertEquals(entry.name, data.size.toLong(), entry.size)
                assertEquals(entry.name, data.size.toLong(), entry.compressedSize)
                assertEquals(entry.name, CRC32().apply { update(data) }.value, entry.crc)
                assertEquals(entry.name, null, result.put(entry.name, data))
            }
            result
        }

    private fun assertManifest(data: ByteArray, partNumber: Int, partCount: Int, start: Int, end: Int) {
        val json = JSONObject(String(data, Charsets.UTF_8))
        assertEquals(
            setOf(
                "formatVersion",
                "sessionId",
                "exportId",
                "exportedAt",
                "partNumber",
                "partCount",
                "frameIndexRange",
            ),
            json.keys().asSequence().toSet(),
        )
        assertEquals("0.2", json.getString("formatVersion"))
        assertEquals(SESSION_ID, json.getString("sessionId"))
        assertEquals(exportId, json.getString("exportId"))
        assertEquals(exportedAt, json.getString("exportedAt"))
        assertEquals(partNumber, json.getInt("partNumber"))
        assertEquals(partCount, json.getInt("partCount"))
        assertEquals(start, json.getJSONObject("frameIndexRange").getInt("start"))
        assertEquals(end, json.getJSONObject("frameIndexRange").getInt("end"))
    }

    private companion object {
        const val SESSION_ID = "20261221-sample-001"
    }
}
