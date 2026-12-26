package io.github.otaskannoy.linechatarchiver

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/** シンボリックリンクは作成に権限が必要なため、判定を差し替えて確かめる。 */
class SessionDeleterTest {

    @get:Rule
    val temp = TemporaryFolder()

    private lateinit var root: File
    private lateinit var session: File
    private lateinit var trash: File

    @Before
    fun setUp() {
        root = temp.newFolder("sessions")
        trash = File(temp.root, "sessions_trash")
        session = makeSession(File(root, "session-a"))
    }

    // --- isValidSessionDir・delete ---

    @Test
    fun isValidSessionDir_acceptsDirectChildOnly() {
        assertTrue(SessionDeleter.isValidSessionDir(root, session))
        assertFalse(SessionDeleter.isValidSessionDir(root, File(session, "frames")))
    }

    @Test
    fun delete_removesSessionAndLeavesNothingInTrash() {
        val other = makeSession(File(root, "session-b"))

        assertEquals(DeleteResult.DELETED, SessionDeleter.delete(root, session, trash))

        assertFalse(session.exists())
        assertEquals(emptyList<String>(), trash.list()!!.toList())
        assertIntact(other)
    }

    @Test
    fun delete_rootItself_isRejected() {
        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, root, trash))
        assertIntact(session)
    }

    @Test
    fun delete_outsideRoot_isRejected() {
        val outside = makeSession(temp.newFolder("outside"))

        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, outside, trash))
        assertIntact(outside)
    }

    @Test
    fun delete_dotDot_isRejected() {
        val keep = temp.newFile("keep.txt")

        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, File(root, ".."), trash))
        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, File(session, ".."), trash))
        assertTrue(keep.isFile)
        assertIntact(session)
    }

    @Test
    fun delete_grandchild_isRejected() {
        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, File(session, "frames"), trash))
        assertIntact(session)
    }

    @Test
    fun delete_nonDirectory_isRejected() {
        val file = File(root, "file.txt").apply { writeText("x") }

        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, file, trash))
        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, File(root, "none"), trash))
        assertTrue(file.isFile)
    }

    @Test
    fun delete_symbolicLink_isRejected() {
        assertEquals(DeleteResult.REJECTED, SessionDeleter.delete(root, session, trash) { true })
        assertIntact(session)
    }

    @Test
    fun delete_symbolicLinkTrash_failsWithoutMoving() {
        val result = SessionDeleter.delete(root, session, trash) { it.toFile().name == trash.name }

        assertEquals(DeleteResult.FAILED, result)
        assertIntact(session)
    }

    @Test
    fun delete_trashCannotBeCreated_failsAndKeepsSession() {
        trash.writeText("x")

        assertEquals(DeleteResult.FAILED, SessionDeleter.delete(root, session, trash))
        assertIntact(session)
        assertTrue(trash.isFile)
    }

    @Test
    fun delete_forgetsRecordedFrames() {
        val dir = File(root, "session-c")
        FramePersistence.createSession(dir, meta("session-c"))
        writeFrame(dir, 0)
        val capture = File(dir, "capture.jsonl")
        val length = capture.length()
        val modified = capture.lastModified()
        val backup = temp.newFolder("backup")
        assertTrue(dir.copyRecursively(backup, overwrite = true))

        assertEquals(DeleteResult.DELETED, SessionDeleter.delete(root, dir, trash))

        // 同じパス・長さ・更新時刻で作り直し、破棄していなければ読み直さない状態にする
        assertTrue(backup.copyRecursively(dir))
        assertTrue(capture.setLastModified(modified))
        assertEquals(length, capture.length())
        assertEquals(modified, capture.lastModified())
        val reads = FramePersistence.captureLogReadCount

        writeFrame(dir, 1)

        assertEquals(1, FramePersistence.captureLogReadCount - reads)
    }

    // --- measure ---

    @Test
    fun measure_sumsRegularFiles() {
        assertEquals(SessionSize(5L, 2, incomplete = false), SessionDeleter.measure(root, session))
    }

    @Test
    fun measure_invalidDirectory_isIncomplete() {
        val invalid = SessionSize(0L, 0, incomplete = true)

        assertEquals(invalid, SessionDeleter.measure(root, root))
        assertEquals(invalid, SessionDeleter.measure(root, File(root, "none")))
        assertEquals(invalid, SessionDeleter.measure(root, session) { true })
    }

    // --- purgeTrash ---

    @Test
    fun purgeTrash_removesLeftoversAndTrashItself() {
        makeSession(File(trash, "old-1"))
        makeSession(File(trash, "old-2"))

        assertTrue(SessionDeleter.purgeTrash(trash))
        assertFalse(trash.exists())
        assertIntact(session)
    }

    @Test
    fun purgeTrash_missing_isTrue() {
        assertTrue(SessionDeleter.purgeTrash(trash))
    }

    @Test
    fun purgeTrash_symbolicLink_isUntouched() {
        val leftover = makeSession(File(trash, "old-1"))

        assertFalse(SessionDeleter.purgeTrash(trash) { true })
        assertIntact(leftover)
    }

    // --- cleanDirectoryContents ---

    @Test
    fun cleanDirectoryContents_keepsDirectoryItself() {
        val work = makeSession(temp.newFolder("stitch_work"))

        assertTrue(SessionDeleter.cleanDirectoryContents(work))
        assertTrue(work.isDirectory)
        assertEquals(emptyList<String>(), work.list()!!.toList())
    }

    @Test
    fun cleanDirectoryContents_missing_isTrue() {
        assertTrue(SessionDeleter.cleanDirectoryContents(File(temp.root, "none")))
    }

    @Test
    fun cleanDirectoryContents_linkOrFile_isUntouched() {
        val file = temp.newFile("file.txt")

        assertFalse(SessionDeleter.cleanDirectoryContents(session) { true })
        assertFalse(SessionDeleter.cleanDirectoryContents(file))
        assertIntact(session)
        assertTrue(file.isFile)
    }

    // --- formatBytes ---

    @Test
    fun formatBytes_formatsAndCarriesUpAtBoundaries() {
        val cases = listOf(
            -1L to "0 B",
            0L to "0 B",
            999L to "999 B",
            1_000L to "1.0 KB",
            1_049L to "1.0 KB",
            1_050L to "1.1 KB",
            999_949L to "999.9 KB",
            999_950L to "1.0 MB",
            1_000_000L to "1.0 MB",
            999_949_999L to "999.9 MB",
            999_950_000L to "1.0 GB",
            1_000_000_000L to "1.0 GB",
            1_000_000_000_000L to "1000.0 GB",
        )
        cases.forEach { (bytes, expected) -> assertEquals("$bytes", expected, formatBytes(bytes)) }
    }

    // --- ヘルパ ---

    /** 合成データ 2 ファイル（合計 5 バイト）を持つフォルダを作る。 */
    private fun makeSession(dir: File): File {
        File(dir, "frames").mkdirs()
        File(dir, "session.json").writeText("{}")
        File(dir, "frames/00000.webp").writeBytes(byteArrayOf(1, 2, 3))
        return dir
    }

    private fun meta(sessionId: String) = SessionMetaInput(
        sessionId = sessionId,
        createdAt = "2026-12-21T20:30:00+09:00",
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

    private fun writeFrame(dir: File, index: Int) {
        FramePersistence.writeFrame(
            dir, index, "WEBP_LOSSLESS", byteArrayOf(1), "full", RoiRect(0, 0, 1080, 2400),
            "ok", "2026-12-21T20:30:02+09:00",
        )
    }

    private fun assertIntact(dir: File) {
        assertEquals("{}", File(dir, "session.json").readText())
        assertArrayEquals(byteArrayOf(1, 2, 3), File(dir, "frames/00000.webp").readBytes())
    }
}
