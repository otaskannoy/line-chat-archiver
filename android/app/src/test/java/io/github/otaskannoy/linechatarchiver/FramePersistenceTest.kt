package io.github.otaskannoy.linechatarchiver

import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException

class FramePersistenceTest {

    @get:Rule
    val temp = TemporaryFolder()

    private lateinit var dir: File

    private val captureFile get() = File(dir, "capture.jsonl")
    private val framesDir get() = File(dir, "frames")

    @Before
    fun setUp() {
        dir = File(temp.root, "session-a")
    }

    // --- CRC-32・拡張子 ---

    @Test
    fun crc32_matchesTestVectors() {
        assertEquals("cbf43926", FramePersistence.computeCrc32Hex("123456789".toByteArray()))
        assertEquals("00000000", FramePersistence.computeCrc32Hex(ByteArray(0)))
    }

    @Test
    fun extension_matchesImageFormat() {
        assertEquals(".webp", FramePersistence.extensionForFormat("WEBP_LOSSLESS"))
        assertEquals(".png", FramePersistence.extensionForFormat("PNG"))
        assertIllegalArgument { FramePersistence.extensionForFormat("JPEG") }
    }

    // --- createSession ---

    @Test
    fun createSession_writesSchemaAndStartEvent() {
        FramePersistence.createSession(dir, meta())

        val json = JSONObject(File(dir, "session.json").readText())
        assertEquals(
            setOf(
                "formatVersion", "sessionId", "createdAt", "direction", "device",
                "baseRoi", "captureRoi", "scroll", "imageFormat",
            ),
            json.keys().asSequence().toSet(),
        )
        assertEquals("0.2", json.getString("formatVersion"))
        assertEquals("session-a", json.getString("sessionId"))
        assertEquals(CREATED_AT, json.getString("createdAt"))
        assertEquals("down", json.getString("direction"))
        assertEquals("WEBP_LOSSLESS", json.getString("imageFormat"))
        assertJson("""{"widthPx":1080,"heightPx":2400,"densityDpi":420}""", json.getJSONObject("device"))
        assertJson("""{"left":0,"top":240,"right":1080,"bottom":2112}""", json.getJSONObject("baseRoi"))
        assertJson("""{"left":0,"top":120,"right":1080,"bottom":2172}""", json.getJSONObject("captureRoi"))
        assertJson(
            """{"startX":540,"startY":1600,"endX":540,"endY":889,"dragDurationMs":400,
                "holdDurationMs":120,"settleWaitMs":1300,"plannedDy":711}""",
            json.getJSONObject("scroll"),
        )

        assertJson(
            """{"type":"event","event":"start","occurredAt":"$CREATED_AT",
                "lastFrameIndex":null,"reason":null,"detail":null}""",
            rows().single(),
        )
        assertTrue(framesDir.isDirectory)
        assertNoTmpFiles()
    }

    @Test
    fun createSession_existingSession_isRejectedAndUnchanged() {
        FramePersistence.createSession(dir, meta())
        val sessionBefore = File(dir, "session.json").readBytes()
        val captureBefore = captureFile.readBytes()

        assertIllegalState { FramePersistence.createSession(dir, meta().copy(plannedDy = 500)) }

        assertArrayEquals(sessionBefore, File(dir, "session.json").readBytes())
        assertArrayEquals(captureBefore, captureFile.readBytes())
    }

    @Test
    fun createSession_valuesRejectedByStitcher_throwWithoutCreatingSession() {
        val valid = meta()
        val invalid = listOf(
            valid.copy(sessionId = " "),
            valid.copy(imageFormat = "JPEG"),
            valid.copy(captureRoi = RoiRect(0, 300, 1080, 2172)),
            valid.copy(captureRoi = RoiRect(0, 120, 1080, 2401)),
            valid.copy(startX = 1081),
            valid.copy(endY = -1),
            valid.copy(plannedDy = 0),
            valid.copy(plannedDy = valid.baseRoi.height + 1),
        )
        invalid.forEach { assertIllegalArgument { FramePersistence.createSession(dir, it) } }
        assertFalse(dir.exists())
    }

    @Test
    fun readSessionMeta_roundTrips() {
        val meta = meta().copy(imageFormat = "PNG", settleWaitMs = 900)
        FramePersistence.createSession(dir, meta)

        assertEquals(meta, FramePersistence.readSessionMeta(dir))
    }

    // --- writeFrame ---

    @Test
    fun writeFrame_savesImagesAndSchema() {
        FramePersistence.createSession(dir, meta())
        val full = RoiRect(0, 0, 1080, 2400)
        val bytes = "123456789".toByteArray()

        assertEquals("cbf43926", writeFrame(0, bytes, "full", full))
        writeFrame(12, byteArrayOf(1, 2), "captureRoi", meta().captureRoi, status = "retry_ok")
        writeFrame(100000, byteArrayOf(3), "captureRoi", meta().captureRoi)

        val frames = rows().drop(1)
        assertJson(
            """{"type":"frame","index":0,"file":"frames/00000.webp","byteSize":9,"crc32":"cbf43926",
                "capturedAt":"$CAPTURED_AT","status":"ok","imageType":"full",
                "cropRect":{"left":0,"top":0,"right":1080,"bottom":2400}}""",
            frames[0],
        )
        assertEquals("frames/00012.webp", frames[1].getString("file"))
        assertEquals("retry_ok", frames[1].getString("status"))
        assertEquals("captureRoi", frames[1].getString("imageType"))
        assertEquals("frames/100000.webp", frames[2].getString("file"))
        assertArrayEquals(bytes, File(framesDir, "00000.webp").readBytes())
        assertArrayEquals(byteArrayOf(1, 2), File(framesDir, "00012.webp").readBytes())
        assertArrayEquals(byteArrayOf(3), File(framesDir, "100000.webp").readBytes())
        assertNoTmpFiles()
    }

    @Test
    fun writeFrame_png_usesPngExtension() {
        FramePersistence.createSession(dir, meta().copy(imageFormat = "PNG"))
        writeFrame(0, imageFormat = "PNG")

        assertTrue(File(framesDir, "00000.png").isFile)
        assertEquals("frames/00000.png", rows().last().getString("file"))
    }

    @Test
    fun writeFrame_invalidArguments_leaveSessionUnchanged() {
        FramePersistence.createSession(dir, meta())
        val before = captureFile.readBytes()

        assertIllegalArgument { writeFrame(-1) }
        assertIllegalArgument { writeFrame(0, status = "error") }
        assertIllegalArgument { writeFrame(0, imageType = "partial") }
        assertIllegalArgument { writeFrame(0, imageFormat = "JPEG") }
        assertIllegalArgument { writeFrame(0, bytes = ByteArray(0)) }

        assertArrayEquals(before, captureFile.readBytes())
        assertEquals(0, framesDir.list()!!.size)
    }

    @Test
    fun writeFrame_recordedIndex_isRejectedButOrphanIsOverwritten() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0, byteArrayOf(1))
        File(framesDir, "00001.webp").writeBytes(byteArrayOf(9, 9))

        assertIllegalState { writeFrame(0, byteArrayOf(2)) }
        writeFrame(1, byteArrayOf(3))

        assertArrayEquals(byteArrayOf(1), File(framesDir, "00000.webp").readBytes())
        assertArrayEquals(byteArrayOf(3), File(framesDir, "00001.webp").readBytes())
        assertEquals(3, rows().size)
    }

    @Test
    fun writeFrame_recordedIndexWithMissingImage_isRejectedWithoutDuplicateRow() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0, byteArrayOf(1))
        assertTrue(File(framesDir, "00000.webp").delete())
        val before = captureFile.readBytes()

        assertIllegalState { writeFrame(0, byteArrayOf(2)) }
        assertArrayEquals(before, captureFile.readBytes())
        assertFalse(File(framesDir, "00000.webp").exists())
    }

    @Test
    fun writeFrame_mismatchedImageFormat_isRejected() {
        FramePersistence.createSession(dir, meta())
        val before = captureFile.readBytes()

        assertIllegalArgument { writeFrame(0, imageFormat = "PNG") }
        assertArrayEquals(before, captureFile.readBytes())
        assertEquals(0, framesDir.list()!!.size)
    }

    @Test
    fun writeFrame_invalidCropRect_isRejected() {
        FramePersistence.createSession(dir, meta())
        val before = captureFile.readBytes()

        assertIllegalArgument { writeFrame(0, cropRect = RoiRect(0, 300, 1080, 2112)) }
        assertIllegalArgument { writeFrame(0, cropRect = RoiRect(0, 240, 1080, 2401)) }
        assertIllegalArgument { writeFrame(0, cropRect = RoiRect(1080, 240, 1080, 2112)) }
        assertArrayEquals(before, captureFile.readBytes())
        assertEquals(0, framesDir.list()!!.size)
    }

    // --- writeFrame の記録済み index の保持 ---

    @Test
    fun writeFrame_consecutiveWrites_doNotRereadLogAndRejectDuplicates() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)

        assertReads(0) {
            (1..5).forEach { writeFrame(it) }
            assertIllegalState { writeFrame(0) }
            assertIllegalState { writeFrame(5) }
            writeFrame(6)
        }
        assertEquals((0..6).toList(), frameIndexes())
    }

    @Test
    fun writeFrame_externalAppend_isReread() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        captureFile.appendText("""{"type":"frame","index":5,"file":"frames/00005.webp"}""" + "\n")

        assertReads(1) { assertIllegalState { writeFrame(5) } }
    }

    @Test
    fun writeFrame_externalRewriteWithSameLength_isReread() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        val written = captureFile.lastModified()
        val rewritten = captureFile.readText().replace("\"index\":0", "\"index\":7")
        captureFile.writeText(rewritten)
        assertTrue(captureFile.setLastModified(written + 5_000))

        assertReads(1) { assertIllegalState { writeFrame(7) } }
        writeFrame(0)
    }

    @Test
    fun writeFrame_externalTruncation_allowsRemovedIndex() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        val before = captureFile.readBytes()
        writeFrame(1)
        captureFile.writeBytes(before)

        assertReads(1) { writeFrame(1) }
        assertEquals(listOf(0, 1), frameIndexes())
    }

    @Test
    fun writeFrame_alternatingSessions_keepIndexesSeparate() {
        val a = dir
        val b = File(temp.root, "session-b")
        FramePersistence.createSession(a, meta())
        FramePersistence.createSession(b, meta("session-b"))

        dir = a
        writeFrame(0)
        dir = b
        writeFrame(0)
        writeFrame(1)
        dir = a
        writeFrame(1)
        assertIllegalState { writeFrame(0) }
        assertEquals(listOf(0, 1), frameIndexes())
        dir = b
        assertIllegalState { writeFrame(1) }
        writeFrame(2)
        assertEquals(listOf(0, 1, 2), frameIndexes())
    }

    @Test
    fun writeFrame_afterEventRow_rereadsOnce() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        event("pause", "manual_stop", lastFrameIndex = 0)

        assertReads(1) {
            assertIllegalState { writeFrame(0) }
        }
        writeFrame(1)
        assertReads(0) { writeFrame(2) }
        assertEquals(listOf(0, 1, 2), frameIndexes())
    }

    @Test
    fun forgetSession_rereadsOnNextWrite() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)

        FramePersistence.forgetSession(dir)

        assertReads(1) { writeFrame(1) }
        assertReads(0) { writeFrame(2) }
    }

    @Test
    fun forgetSession_otherDirectory_keepsRecordedIndexes() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)

        FramePersistence.forgetSession(File(temp.root, "session-b"))

        assertReads(0) { writeFrame(1) }
    }

    @Test
    fun writeFrame_afterRecovery_continues() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        captureFile.appendText("""{"type":"frame","index":1,"fi""")

        assertEquals(1, FramePersistence.recoverForResume(dir).nextIndex)
        event("resume", "crash_recovery", lastFrameIndex = 0)
        writeFrame(1)
        assertIllegalState { writeFrame(0) }
        assertReads(0) { writeFrame(2) }
        assertEquals(listOf(0, 1, 2), frameIndexes())
    }

    @Test
    fun writeFrame_imageWriteFailure_discardsRecordedIndexes() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        // tmp の位置にディレクトリを置いて、画像の書き込みを失敗させる。
        assertTrue(File(framesDir, "00001.webp.tmp").mkdir())

        assertThrows(IOException::class.java) { writeFrame(1) }

        assertReads(1) { writeFrame(1) }
        assertEquals(listOf(0, 1), frameIndexes())
    }

    @Test
    fun writeFrame_appendFailure_discardsRecordedIndexes() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        assertTrue(captureFile.setWritable(false))
        try {
            assertThrows(IOException::class.java) { writeFrame(1) }
        } finally {
            captureFile.setWritable(true)
        }

        assertReads(1) { writeFrame(1) }
        assertEquals(listOf(0, 1), frameIndexes())
    }

    // --- appendEvent ---

    @Test
    fun appendEvent_acceptsAllValidReasons() {
        FramePersistence.createSession(dir, meta())
        FramePersistence.VALID_PAUSE_REASONS.forEach { event("pause", it, lastFrameIndex = 3) }
        FramePersistence.VALID_RESUME_REASONS.forEach { event("resume", it, lastFrameIndex = 3) }
        event("pause", "other", lastFrameIndex = 3, detail = "一行目\n二行目")

        val rows = rows()
        assertEquals(1 + 8 + 2 + 1, rows.size)
        assertJson(
            """{"type":"event","event":"pause","occurredAt":"$CAPTURED_AT",
                "lastFrameIndex":3,"reason":"manual_stop","detail":null}""",
            rows[1],
        )
        assertEquals("一行目\n二行目", rows.last().getString("detail"))
        assertTrue(captureFile.readText().endsWith("}\n"))
    }

    @Test
    fun appendEvent_invalidCombinations_areRejected() {
        FramePersistence.createSession(dir, meta())
        val before = captureFile.readBytes()

        assertIllegalArgument { event("start", "manual_stop") }
        assertIllegalArgument { event("pause", null) }
        assertIllegalArgument { event("pause", "user_resume") }
        assertIllegalArgument { event("resume", null) }
        assertIllegalArgument { event("resume", "manual_stop") }
        assertIllegalArgument { event("stop", null) }
        assertIllegalArgument { event("pause", "manual_stop", lastFrameIndex = -1) }

        assertArrayEquals(before, captureFile.readBytes())
    }

    @Test
    fun append_afterUnterminatedLine_requiresRecovery() {
        FramePersistence.createSession(dir, meta())
        captureFile.appendText("""{"type":"fra""")

        assertIllegalState { event("pause", "manual_stop") }
        FramePersistence.recoverForResume(dir)
        event("resume", "crash_recovery")

        assertEquals(listOf("start", "resume"), rows().map { it.getString("event") })
    }

    // --- recoverForResume ---

    @Test
    fun recover_afterPause_isUserResume() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        writeFrame(1)
        event("pause", "bottom_reached", lastFrameIndex = 1)
        val before = captureFile.readBytes()

        assertEquals(RecoveryInfo(2, 1, "user_resume", 0, false), FramePersistence.recoverForResume(dir))
        assertArrayEquals(before, captureFile.readBytes())
    }

    @Test
    fun recover_withoutPause_isCrashRecovery() {
        FramePersistence.createSession(dir, meta())
        assertEquals(RecoveryInfo(0, null, "crash_recovery", 0, false), FramePersistence.recoverForResume(dir))

        writeFrame(0)
        event("pause", "manual_stop", lastFrameIndex = 0)
        event("resume", "user_resume", lastFrameIndex = 0)
        writeFrame(1)
        assertEquals(RecoveryInfo(2, 1, "crash_recovery", 0, false), FramePersistence.recoverForResume(dir))
    }

    @Test
    fun recover_removesOnlyTmpFiles() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        File(dir, "session.json.tmp").writeText("x")
        File(framesDir, "00001.webp.tmp").writeText("x")
        File(framesDir, "00001.webp").writeText("orphan")

        assertEquals(2, FramePersistence.recoverForResume(dir).removedTmpFiles)
        assertNoTmpFiles()
        assertEquals(setOf("00000.webp", "00001.webp"), framesDir.list()!!.toSet())
        assertTrue(File(dir, "session.json").isFile)
    }

    @Test
    fun recover_truncatesIncompleteTail() {
        val tails = mapOf(
            "JSON 途中切れ" to """{"type":"frame","index":1,"fi""".toByteArray(),
            "UTF-8 途中切れ" to """{"type":"event","detail":"あ""".toByteArray().dropLast(1).toByteArray(),
            "不正 UTF-8" to
                """{"type":"event","detail":"""".toByteArray() + byteArrayOf(-1, -2) + "\"}\n".toByteArray(),
            "NUL 埋め" to ByteArray(16),
            "行の後ろが NUL 埋め" to """{"type":"event"}""".toByteArray() + ByteArray(4),
            "オブジェクト以外" to "123\n\n".toByteArray(),
        )
        tails.entries.forEachIndexed { i, (name, tail) ->
            dir = File(temp.root, "tail-$i")
            FramePersistence.createSession(dir, meta())
            writeFrame(0)
            val valid = captureFile.readBytes()
            captureFile.appendBytes(tail)

            assertEquals(
                name,
                RecoveryInfo(1, 0, "crash_recovery", 0, true),
                FramePersistence.recoverForResume(dir),
            )
            assertArrayEquals(name, valid, captureFile.readBytes())
        }
    }

    @Test
    fun recover_completeLineWithoutNewline_isKept() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        event("pause", "manual_stop", lastFrameIndex = 0)
        val complete = captureFile.readBytes()
        captureFile.writeBytes(complete.copyOf(complete.size - 1))

        assertEquals(RecoveryInfo(1, 0, "user_resume", 0, false), FramePersistence.recoverForResume(dir))
        assertArrayEquals(complete, captureFile.readBytes())
    }

    @Test
    fun recover_missingCaptureLog_startsFromZero() {
        FramePersistence.createSession(dir, meta())
        assertTrue(captureFile.delete())

        assertEquals(RecoveryInfo(0, null, "crash_recovery", 0, false), FramePersistence.recoverForResume(dir))
    }

    @Test
    fun recover_corruptMiddleLine_isRejectedAndUnchanged() {
        FramePersistence.createSession(dir, meta())
        captureFile.appendText("{broken\n")
        event("pause", "manual_stop")
        val before = captureFile.readBytes()

        assertIllegalState { FramePersistence.recoverForResume(dir) }
        assertArrayEquals(before, captureFile.readBytes())
    }

    @Test
    fun recover_semanticallyCorruptMiddleLine_isRejected() {
        val cases = listOf(
            """{"type":"frame","index":"3","file":"frames/00003.webp"}""",
            """{"type":"frame","index":3}""",
            """{"type":"event","event":123}""",
            """{"type":"event","event":"pause","reason":42}""",
            """{"type":"event","event":"pause","reason":"other","detail":123}""",
            """{"type":"unknown"}""",
        )
        cases.forEachIndexed { i, badLine ->
            dir = File(temp.root, "sem-corrupt-$i")
            FramePersistence.createSession(dir, meta())
            captureFile.appendText("$badLine\n")
            event("pause", "manual_stop")
            val before = captureFile.readBytes()

            assertIllegalState { FramePersistence.recoverForResume(dir) }
            assertArrayEquals(before, captureFile.readBytes())
        }
    }

    // --- listSessions ---

    @Test
    fun listSessions_sortsByTimeAndIgnoresUnreadableDirectories() {
        // 文字列順では "older" が先になるが、時刻としては "newer" の方が新しい。
        createIn("older", "2026-12-22T01:00:00+09:00")
        createIn("newer", "2026-12-21T20:00:00+00:00")
        dir = File(temp.root, "newer")
        writeFrame(0)
        writeFrame(1)
        event("pause", "max_frames", lastFrameIndex = 1)

        File(temp.root, "unrelated").mkdirs()
        File(temp.root, "file.txt").writeText("x")
        File(temp.root, "broken").mkdirs()
        File(temp.root, "broken/session.json").writeText("{")
        File(temp.root, "incomplete").mkdirs()
        File(temp.root, "incomplete/session.json").writeText("{}")

        val sessions = FramePersistence.listSessions(temp.root)

        assertEquals(listOf("newer", "older"), sessions.map { it.sessionId })
        assertEquals(
            SessionSummary(
                sessionId = "newer",
                createdAt = "2026-12-21T20:00:00+00:00",
                dir = dir,
                frameCount = 2,
                lastFrameIndex = 1,
                lastEvent = "pause",
                lastReason = "max_frames",
                imageFormat = "WEBP_LOSSLESS",
                isPaused = true,
            ),
            sessions[0],
        )
        assertEquals("start", sessions[1].lastEvent)
        assertNull(sessions[1].lastReason)
        assertNull(sessions[1].lastFrameIndex)
        assertFalse(sessions[1].isPaused)
    }

    @Test
    fun listSessions_missingBaseDir_isEmpty() {
        assertEquals(emptyList<SessionSummary>(), FramePersistence.listSessions(File(temp.root, "none")))
    }

    @Test
    fun listSessions_readsLastDetailAndNormalizesBlankOrNull() {
        createIn("with-detail", "2026-12-26T01:00:00+09:00")
        dir = File(temp.root, "with-detail")
        event("pause", "other", detail = "app_switched")

        createIn("blank-detail", "2026-12-26T00:30:00+09:00")
        dir = File(temp.root, "blank-detail")
        event("pause", "other", detail = "   ")

        createIn("null-detail", "2026-12-26T00:00:00+09:00")
        dir = File(temp.root, "null-detail")
        event("pause", "manual_stop", detail = null)

        val sessions = FramePersistence.listSessions(temp.root)

        assertEquals(listOf("with-detail", "blank-detail", "null-detail"), sessions.map { it.sessionId })
        assertEquals("app_switched", sessions[0].lastDetail)
        assertNull(sessions[1].lastDetail)
        assertNull(sessions[2].lastDetail)
    }

    @Test
    fun listSessions_eventWithoutDetailKey_hasNullDetail() {
        createIn("no-detail-key", CREATED_AT)
        dir = File(temp.root, "no-detail-key")
        captureFile.appendText("""{"type":"event","event":"pause","reason":"other"}""" + "\n")

        val session = FramePersistence.listSessions(temp.root).single()

        assertEquals("pause", session.lastEvent)
        assertEquals("other", session.lastReason)
        assertNull(session.lastDetail)
    }

    @Test
    fun listSessions_resumeAfterPauseWithDetail_clearsDetail() {
        createIn("resumed", CREATED_AT)
        dir = File(temp.root, "resumed")
        event("pause", "other", detail = "app_switched")
        event("resume", "user_resume", detail = null)

        val session = FramePersistence.listSessions(temp.root).single()

        assertEquals("resume", session.lastEvent)
        assertEquals("user_resume", session.lastReason)
        assertNull(session.lastDetail)
    }

    @Test
    fun recover_numericDetailOnLastLine_truncatesOnlyThatLine() {
        FramePersistence.createSession(dir, meta())
        writeFrame(0)
        val valid = captureFile.readBytes()
        captureFile.appendText("""{"type":"event","event":"pause","reason":"other","detail":123}""" + "\n")

        assertEquals(RecoveryInfo(1, 0, "crash_recovery", 0, true), FramePersistence.recoverForResume(dir))
        assertArrayEquals(valid, captureFile.readBytes())
        assertEquals(listOf(0), frameIndexes())
    }

    // --- ヘルパ ---

    private fun meta(sessionId: String = "session-a", createdAt: String = CREATED_AT) = SessionMetaInput(
        sessionId = sessionId,
        createdAt = createdAt,
        widthPx = 1080,
        heightPx = 2400,
        densityDpi = 420,
        baseRoi = RoiRect(0, 240, 1080, 2112),
        captureRoi = RoiRect(0, 120, 1080, 2172),
        startX = 540,
        startY = 1600,
        endX = 540,
        endY = 889,
        plannedDy = 711,
    )

    private fun createIn(name: String, createdAt: String) {
        FramePersistence.createSession(File(temp.root, name), meta(name, createdAt))
    }

    private fun writeFrame(
        index: Int,
        bytes: ByteArray = byteArrayOf(1),
        imageType: String = "full",
        cropRect: RoiRect = RoiRect(0, 0, 1080, 2400),
        status: String = "ok",
        imageFormat: String = "WEBP_LOSSLESS",
    ): String = FramePersistence.writeFrame(
        dir, index, imageFormat, bytes, imageType, cropRect, status, CAPTURED_AT,
    )

    private fun event(event: String, reason: String?, lastFrameIndex: Int? = null, detail: String? = null) =
        FramePersistence.appendEvent(dir, event, CAPTURED_AT, lastFrameIndex, reason, detail)

    private fun rows(): List<JSONObject> =
        captureFile.readText().split("\n").filter { it.isNotBlank() }.map { JSONObject(it) }

    private fun frameIndexes(): List<Int> =
        rows().filter { it.getString("type") == "frame" }.map { it.getInt("index") }

    private fun assertReads(expected: Int, block: () -> Unit) {
        val before = FramePersistence.captureLogReadCount
        block()
        assertEquals(expected, FramePersistence.captureLogReadCount - before)
    }

    private fun assertJson(expected: String, actual: JSONObject) {
        assertEquals(toMap(JSONObject(expected)), toMap(actual))
    }

    /** キー順に依存せず比較できるよう、入れ子も含めて Map へ変換する。 */
    private fun toMap(json: JSONObject): Map<String, Any> =
        json.keys().asSequence().associateWith { key ->
            val value = json.get(key)
            if (value is JSONObject) toMap(value) else value
        }

    private fun assertNoTmpFiles() {
        assertEquals(emptyList<File>(), dir.walk().filter { it.name.endsWith(".tmp") }.toList())
    }

    private fun assertIllegalArgument(block: () -> Unit) {
        assertThrows(IllegalArgumentException::class.java) { block() }
    }

    private fun assertIllegalState(block: () -> Unit) {
        assertThrows(IllegalStateException::class.java) { block() }
    }

    private companion object {
        const val CREATED_AT = "2026-12-21T20:30:00+09:00"
        const val CAPTURED_AT = "2026-12-21T20:30:02+09:00"
    }
}
