package io.github.otaskannoy.linechatarchiver

import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.time.DateTimeException
import java.time.Instant
import java.time.OffsetDateTime
import java.util.Locale
import java.util.zip.CRC32

/** `session.json` の内容。`createdAt` はタイムゾーン付き ISO-8601。 */
data class SessionMetaInput(
    val sessionId: String,
    val createdAt: String,
    val widthPx: Int,
    val heightPx: Int,
    val densityDpi: Int,
    val baseRoi: RoiRect,
    val captureRoi: RoiRect,
    val startX: Int,
    val startY: Int,
    val endX: Int,
    val endY: Int,
    val dragDurationMs: Int = 400,
    val holdDurationMs: Int = 120,
    val settleWaitMs: Int = 1300,
    val plannedDy: Int,
    val imageFormat: String = "WEBP_LOSSLESS",
)

/** 再開前の復旧結果。`resumeReason` はそのまま `resume` イベントの `reason` に使える。 */
data class RecoveryInfo(
    val nextIndex: Int,
    val lastFrameIndex: Int?,
    val resumeReason: String,
    val removedTmpFiles: Int,
    val truncatedIncompleteTail: Boolean,
)

data class SessionSummary(
    val sessionId: String,
    val createdAt: String,
    val dir: File,
    val frameCount: Int,
    val lastFrameIndex: Int?,
    val lastEvent: String?,
    val lastReason: String?,
    val imageFormat: String,
    val isPaused: Boolean,
    val lastDetail: String? = null,
)

/**
 * セッションフォルダの読み書き（仕様: `docs/session-format.md` v0.2）。
 *
 * どの時点で停止しても再開できるよう、画像は
 * 「`*.tmp` へ書込 → sync → atomic rename → `capture.jsonl` へ追記 → sync」の順で保存する。
 * 画像ファイルの書き込みはセッションごとに単一ライタースレッドを前提とし、
 * `capture.jsonl` の読み書きは `captureLock` で直列化する。
 * I/O 失敗は [IOException]、引数の誤りは [IllegalArgumentException]、
 * セッションの状態が前提と異なる場合は [IllegalStateException] を投げる。
 */
object FramePersistence {
    const val FORMAT_VERSION = "0.2"

    val VALID_PAUSE_REASONS: Set<String> = setOf(
        "manual_stop",
        "bottom_reached",
        "max_frames",
        "max_duration",
        "low_storage",
        "thermal_severe",
        "screenshot_retry_exhausted",
        "other",
    )
    val VALID_RESUME_REASONS: Set<String> = setOf("user_resume", "crash_recovery")

    private const val SESSION_FILE = "session.json"
    private const val CAPTURE_FILE = "capture.jsonl"
    private const val FRAMES_DIR = "frames"
    private const val TMP_SUFFIX = ".tmp"
    private const val NEWLINE = '\n'.code.toByte()

    private val VALID_EVENT_NAMES = setOf("start", "pause", "resume")
    private val VALID_STATUSES = setOf("ok", "retry_ok")
    private val VALID_IMAGE_TYPES = setOf("full", "captureRoi")

    // 撮影スレッドのフレーム行と停止操作のイベント行が混ざらないよう、追記を直列化する。
    private val captureLock = Any()

    /** 最後にフレームを書いたセッションの記録済み index。`captureLock` 内でのみ使う。 */
    private class RecordedFrames(
        val path: String,
        val length: Long,
        val lastModified: Long,
        val indexes: MutableSet<Int>,
    )

    private var recordedFrames: RecordedFrames? = null

    /** `capture.jsonl` を全読み込みした回数（テスト用）。 */
    internal var captureLogReadCount = 0
        private set

    /** 削除・移動した [sessionDir] の記録済み index を破棄する。 */
    fun forgetSession(sessionDir: File) {
        synchronized(captureLock) {
            if (recordedFrames?.path == File(sessionDir, CAPTURE_FILE).absolutePath) {
                recordedFrames = null
            }
        }
    }

    fun computeCrc32Hex(data: ByteArray): String {
        val crc = CRC32()
        crc.update(data)
        return String.format(Locale.US, "%08x", crc.value)
    }

    fun extensionForFormat(imageFormat: String): String = when (imageFormat) {
        "WEBP_LOSSLESS" -> ".webp"
        "PNG" -> ".png"
        else -> throw IllegalArgumentException("Unknown imageFormat: $imageFormat")
    }

    /** セッションを新規作成し、`start` イベントまで記録する。既存セッションは上書きしない。 */
    fun createSession(sessionDir: File, meta: SessionMetaInput): File {
        validateMeta(meta)
        val sessionFile = File(sessionDir, SESSION_FILE)
        check(!sessionFile.exists()) { "$SESSION_FILE already exists" }
        check(!File(sessionDir, CAPTURE_FILE).exists()) { "$CAPTURE_FILE already exists" }
        ensureDirectory(File(sessionDir, FRAMES_DIR))

        writeAtomically(sessionFile, metaToJson(meta).toString(2).toByteArray(Charsets.UTF_8))
        appendEvent(sessionDir, "start", meta.createdAt, lastFrameIndex = null, reason = null)
        return sessionDir
    }

    /**
     * エンコード済み画像を保存して `frame` 行を追記し、画像の CRC-32 を返す。
     *
     * `capture.jsonl` に行がない孤立ファイルは上書きするが、記録済みの index は拒否する。
     */
    fun writeFrame(
        sessionDir: File,
        index: Int,
        imageFormat: String,
        encodedBytes: ByteArray,
        imageType: String,
        cropRect: RoiRect,
        status: String = "ok",
        capturedAt: String,
    ): String {
        require(index >= 0) { "index must be >= 0: $index" }
        require(encodedBytes.isNotEmpty()) { "encodedBytes is empty" }
        require(imageType in VALID_IMAGE_TYPES) { "Invalid imageType: $imageType" }
        require(status in VALID_STATUSES) { "Invalid status: $status" }
        val meta = readSessionMeta(sessionDir)
        require(imageFormat == meta.imageFormat) {
            "imageFormat mismatch: expected ${meta.imageFormat}, got $imageFormat"
        }
        require(cropRect.left < cropRect.right && cropRect.top < cropRect.bottom) {
            "Invalid cropRect: $cropRect"
        }
        require(
            cropRect.left >= 0 && cropRect.top >= 0 &&
                cropRect.right <= meta.widthPx && cropRect.bottom <= meta.heightPx,
        ) {
            "cropRect out of screen bounds: $cropRect"
        }
        require(
            cropRect.left <= meta.baseRoi.left && cropRect.top <= meta.baseRoi.top &&
                cropRect.right >= meta.baseRoi.right && cropRect.bottom >= meta.baseRoi.bottom,
        ) {
            "cropRect must contain baseRoi: cropRect=$cropRect baseRoi=${meta.baseRoi}"
        }
        val relativePath =
            "$FRAMES_DIR/${String.format(Locale.US, "%05d", index)}${extensionForFormat(imageFormat)}"
        val imageFile = File(sessionDir, relativePath)
        val crc32 = computeCrc32Hex(encodedBytes)
        val row = JSONObject()
            .put("type", "frame")
            .put("index", index)
            .put("file", relativePath)
            .put("byteSize", encodedBytes.size)
            .put("crc32", crc32)
            .put("capturedAt", capturedAt)
            .put("status", status)
            .put("imageType", imageType)
            .put("cropRect", rectToJson(cropRect))
        // 重複 index 検査・画像保存・JSONL 追記を 1 回のロック内で直列化し、二重読込を避ける。
        synchronized(captureLock) {
            val captureFile = File(sessionDir, CAPTURE_FILE)
            val indexes = frameIndexesUnlocked(sessionDir, captureFile)
            check(index !in indexes) {
                "Frame $index is already recorded"
            }
            // 途中で例外が出たら次回は読み直すよう、成功するまで破棄しておく。
            recordedFrames = null
            writeAtomically(imageFile, encodedBytes)
            appendLineUnlocked(sessionDir, row)
            indexes.add(index)
            recordedFrames = RecordedFrames(
                captureFile.absolutePath, captureFile.length(), captureFile.lastModified(), indexes,
            )
        }
        return crc32
    }

    fun appendEvent(
        sessionDir: File,
        event: String,
        occurredAt: String,
        lastFrameIndex: Int?,
        reason: String?,
        detail: String? = null,
    ) {
        val validReason = when (event) {
            "start" -> reason == null
            "pause" -> reason in VALID_PAUSE_REASONS
            "resume" -> reason in VALID_RESUME_REASONS
            else -> throw IllegalArgumentException("Invalid event: $event")
        }
        require(validReason) { "Invalid reason for $event: $reason" }
        require(lastFrameIndex == null || lastFrameIndex >= 0) {
            "lastFrameIndex must be >= 0: $lastFrameIndex"
        }
        appendLine(
            sessionDir,
            JSONObject()
                .put("type", "event")
                .put("event", event)
                .put("occurredAt", occurredAt)
                .put("lastFrameIndex", lastFrameIndex ?: JSONObject.NULL)
                .put("reason", reason ?: JSONObject.NULL)
                .put("detail", detail ?: JSONObject.NULL),
        )
    }

    /**
     * 中断したセッションを追記可能な状態へ戻す。`resume` イベントの記録は呼び出し側が行う。
     *
     * 切り詰めるのは書き込み途中で切れた最終行のみ。途中の行が壊れている場合は、
     * 続きを撮影しても PC 側で読み込めないため [IllegalStateException] を投げる。
     */
    fun recoverForResume(sessionDir: File): RecoveryInfo {
        check(File(sessionDir, SESSION_FILE).isFile) { "$SESSION_FILE not found" }
        val log = synchronized(captureLock) {
            recordedFrames = null
            readCaptureLog(sessionDir).also { log ->
                check(log.corruptLineNumber == null) {
                    "$CAPTURE_FILE is corrupt at line ${log.corruptLineNumber}"
                }
                repairTail(File(sessionDir, CAPTURE_FILE), log)
            }
        }
        val framesDir = File(sessionDir, FRAMES_DIR)
        val removed = removeTmpFiles(sessionDir) + removeTmpFiles(framesDir)
        ensureDirectory(framesDir)

        val lastFrameIndex = log.frameIndexes.maxOrNull()
        return RecoveryInfo(
            nextIndex = (lastFrameIndex ?: -1) + 1,
            lastFrameIndex = lastFrameIndex,
            resumeReason = if (log.lastEvent == "pause") "user_resume" else "crash_recovery",
            removedTmpFiles = removed,
            truncatedIncompleteTail = log.incompleteTailStart != null,
        )
    }

    /** `session.json` を読み込む。内容が不正なら [IllegalStateException] を投げる。 */
    fun readSessionMeta(sessionDir: File): SessionMetaInput {
        val bytes = File(sessionDir, SESSION_FILE).readBytes()
        val json = checkNotNull(parseObject(bytes)) { "$SESSION_FILE is not a valid JSON object" }
        return try {
            require(json.getString("formatVersion") == FORMAT_VERSION) { "Unsupported formatVersion" }
            require(json.getString("direction") == "down") { "Unsupported direction" }
            val device = json.getJSONObject("device")
            val scroll = json.getJSONObject("scroll")
            SessionMetaInput(
                sessionId = json.getString("sessionId"),
                createdAt = json.getString("createdAt"),
                widthPx = device.getInt("widthPx"),
                heightPx = device.getInt("heightPx"),
                densityDpi = device.getInt("densityDpi"),
                baseRoi = rectFromJson(json.getJSONObject("baseRoi")),
                captureRoi = rectFromJson(json.getJSONObject("captureRoi")),
                startX = scroll.getInt("startX"),
                startY = scroll.getInt("startY"),
                endX = scroll.getInt("endX"),
                endY = scroll.getInt("endY"),
                dragDurationMs = scroll.getInt("dragDurationMs"),
                holdDurationMs = scroll.getInt("holdDurationMs"),
                settleWaitMs = scroll.getInt("settleWaitMs"),
                plannedDy = scroll.getInt("plannedDy"),
                imageFormat = json.getString("imageFormat"),
            ).also(::validateMeta)
        } catch (e: JSONException) {
            throw IllegalStateException("$SESSION_FILE has missing or invalid values", e)
        } catch (e: IllegalArgumentException) {
            throw IllegalStateException("$SESSION_FILE has missing or invalid values", e)
        }
    }

    /** `baseDir` 直下のセッションを新しい順に返す。読み込めないフォルダは無視する。 */
    fun listSessions(baseDir: File): List<SessionSummary> =
        baseDir.listFiles().orEmpty()
            .filter { File(it, SESSION_FILE).isFile }
            .mapNotNull { dir ->
                try {
                    summarize(dir)
                } catch (e: IOException) {
                    null
                } catch (e: IllegalStateException) {
                    null
                }
            }
            .sortedWith(
                // UTC オフセットが混在しうるため、文字列ではなく時刻として比較する。
                compareByDescending<SessionSummary> { parseInstant(it.createdAt) }
                    .thenByDescending { it.sessionId },
            )

    private fun summarize(dir: File): SessionSummary {
        val meta = readSessionMeta(dir)
        val log = readCaptureLog(dir)
        return SessionSummary(
            sessionId = meta.sessionId,
            createdAt = meta.createdAt,
            dir = dir,
            frameCount = log.frameIndexes.size,
            lastFrameIndex = log.frameIndexes.maxOrNull(),
            lastEvent = log.lastEvent,
            lastReason = log.lastReason,
            imageFormat = meta.imageFormat,
            isPaused = log.lastEvent == "pause",
            lastDetail = log.lastDetail,
        )
    }

    private fun parseInstant(value: String): Instant =
        try {
            OffsetDateTime.parse(value).toInstant()
        } catch (e: DateTimeException) {
            Instant.MIN
        }

    // --- capture.jsonl ---

    private class CaptureLog(
        val frameIndexes: Set<Int>,
        val lastEvent: String?,
        val lastReason: String?,
        val lastDetail: String?,
        /** 不完全な最終行の開始位置（バイト）。なければ `null`。 */
        val incompleteTailStart: Long?,
        /** 最終行以外で最初に見つかった不正な行の番号（1 始まり）。なければ `null`。 */
        val corruptLineNumber: Int?,
        val endsWithNewline: Boolean,
    )

    private class RawLine(val number: Int, val start: Int, val bytes: ByteArray)

    /**
     * 記録済みの index。前回書いた直後から長さと更新時刻が変わっていなければ、読み直さない。
     * `captureLock` 内で呼ぶこと。
     */
    private fun frameIndexesUnlocked(sessionDir: File, captureFile: File): MutableSet<Int> {
        val recorded = recordedFrames
        if (recorded != null &&
            recorded.path == captureFile.absolutePath &&
            recorded.length == captureFile.length() &&
            recorded.lastModified == captureFile.lastModified()
        ) {
            return recorded.indexes
        }
        return HashSet(readCaptureLog(sessionDir).frameIndexes)
    }

    private fun readCaptureLog(sessionDir: File): CaptureLog = synchronized(captureLock) {
        captureLogReadCount++
        val file = File(sessionDir, CAPTURE_FILE)
        // session.json の作成直後に停止した場合、ファイル自体がないことがある。
        val data = if (file.exists()) file.readBytes() else ByteArray(0)
        val lines = splitNonBlankLines(data)

        val frameIndexes = LinkedHashSet<Int>()
        var lastEvent: String? = null
        var lastReason: String? = null
        var lastDetail: String? = null
        var incompleteTailStart: Long? = null
        var corruptLineNumber: Int? = null
        fun markCorrupt(position: Int, line: RawLine) {
            if (position == lines.lastIndex) {
                incompleteTailStart = line.start.toLong()
            } else if (corruptLineNumber == null) {
                corruptLineNumber = line.number
            }
        }
        lines.forEachIndexed { position, line ->
            val row = parseObject(line.bytes)
            if (row == null) {
                markCorrupt(position, line)
                return@forEachIndexed
            }
            when (row.opt("type")) {
                "frame" -> {
                    val idx = row.opt("index") as? Int
                    val filePath = row.opt("file") as? String
                    if (idx == null || idx < 0 || filePath.isNullOrBlank()) {
                        markCorrupt(position, line)
                        return@forEachIndexed
                    }
                    frameIndexes.add(idx)
                }
                "event" -> {
                    val eventName = row.opt("event") as? String
                    val rawReason = row.opt("reason")
                    val rawDetail = row.opt("detail")
                    val validReasonType = rawReason == null || rawReason === JSONObject.NULL || rawReason is String
                    val validDetailType = rawDetail == null || rawDetail === JSONObject.NULL || rawDetail is String
                    if (eventName !in VALID_EVENT_NAMES || !validReasonType || !validDetailType) {
                        markCorrupt(position, line)
                        return@forEachIndexed
                    }
                    lastEvent = eventName
                    lastReason = rawReason as? String
                    lastDetail = (rawDetail as? String)?.takeIf { it.isNotBlank() }
                }
                else -> {
                    markCorrupt(position, line)
                    return@forEachIndexed
                }
            }
        }
        CaptureLog(
            frameIndexes = frameIndexes,
            lastEvent = lastEvent,
            lastReason = lastReason,
            lastDetail = lastDetail,
            incompleteTailStart = incompleteTailStart,
            corruptLineNumber = corruptLineNumber,
            endsWithNewline = data.isEmpty() || data.last() == NEWLINE,
        )
    }

    /** 文字の途中で切れた行も扱えるよう、文字列へ変換せずバイト単位で分割する。 */
    private fun splitNonBlankLines(data: ByteArray): List<RawLine> {
        val lines = mutableListOf<RawLine>()
        var start = 0
        var number = 1
        while (start < data.size) {
            var end = start
            while (end < data.size && data[end] != NEWLINE) end++
            val bytes = data.copyOfRange(start, end)
            if (bytes.any { it != ' '.code.toByte() && it != '\t'.code.toByte() && it != '\r'.code.toByte() }) {
                lines += RawLine(number, start, bytes)
            }
            start = end + 1
            number++
        }
        return lines
    }

    private fun repairTail(file: File, log: CaptureLog) {
        val truncateTo = log.incompleteTailStart
        if (truncateTo == null && log.endsWithNewline) return
        RandomAccessFile(file, "rw").use { raf ->
            if (truncateTo != null) {
                raf.setLength(truncateTo)
            } else {
                // 行は完全だが改行の前で切れている。補わないと次の行とつながってしまう。
                raf.seek(raf.length())
                raf.write(NEWLINE.toInt())
            }
            raf.fd.sync()
        }
    }

    private fun appendLine(sessionDir: File, row: JSONObject) {
        synchronized(captureLock) {
            recordedFrames = null
            appendLineUnlocked(sessionDir, row)
        }
    }

    private fun appendLineUnlocked(sessionDir: File, row: JSONObject) {
        val bytes = (row.toString() + "\n").toByteArray(Charsets.UTF_8)
        RandomAccessFile(File(sessionDir, CAPTURE_FILE), "rw").use { raf ->
            val originalLength = raf.length()
            if (originalLength > 0) {
                raf.seek(originalLength - 1)
                check(raf.readByte() == NEWLINE) {
                    "$CAPTURE_FILE has an unterminated line; call recoverForResume() first"
                }
            }
            try {
                raf.write(bytes)
                raf.fd.sync()
            } catch (e: IOException) {
                // 容量不足などで途中まで書けた行を残すと、次の追記で行が壊れるため元に戻す。
                try {
                    raf.setLength(originalLength)
                } catch (rollback: IOException) {
                    e.addSuppressed(rollback)
                }
                throw e
            }
        }
    }

    // --- ファイル操作 ---

    private fun ensureDirectory(dir: File) {
        if (!dir.isDirectory && !dir.mkdirs() && !dir.isDirectory) {
            throw IOException("Failed to create directory: ${dir.name}")
        }
    }

    private fun writeAtomically(target: File, bytes: ByteArray) {
        val tmp = File(target.path + TMP_SUFFIX)
        try {
            FileOutputStream(tmp).use { out ->
                out.write(bytes)
                out.fd.sync()
            }
            moveReplacing(tmp, target)
        } catch (e: IOException) {
            tmp.delete()
            throw e
        }
    }

    private fun moveReplacing(source: File, target: File) {
        try {
            Files.move(
                source.toPath(),
                target.toPath(),
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING,
            )
        } catch (e: IOException) {
            if (!source.renameTo(target)) throw e
        }
    }

    private fun removeTmpFiles(dir: File): Int =
        dir.listFiles().orEmpty().count { file ->
            file.isFile && file.name.endsWith(TMP_SUFFIX) && file.delete()
        }

    // --- JSON ---

    /** UTF-8 の JSON オブジェクトとして読めなければ `null` を返す。 */
    private fun parseObject(bytes: ByteArray): JSONObject? {
        val text = try {
            Charsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString()
        } catch (e: CharacterCodingException) {
            return null
        }
        // org.json は末尾の余分なデータ（停電後の NUL 埋めなど）を無視するため、先に確認する。
        if (!text.trimEnd(' ', '\t', '\r', '\n').endsWith('}')) return null
        return try {
            JSONObject(text)
        } catch (e: JSONException) {
            null
        }
    }

    private fun metaToJson(meta: SessionMetaInput): JSONObject =
        JSONObject()
            .put("formatVersion", FORMAT_VERSION)
            .put("sessionId", meta.sessionId)
            .put("createdAt", meta.createdAt)
            .put("direction", "down")
            .put(
                "device",
                JSONObject()
                    .put("widthPx", meta.widthPx)
                    .put("heightPx", meta.heightPx)
                    .put("densityDpi", meta.densityDpi),
            )
            .put("baseRoi", rectToJson(meta.baseRoi))
            .put("captureRoi", rectToJson(meta.captureRoi))
            .put(
                "scroll",
                JSONObject()
                    .put("startX", meta.startX)
                    .put("startY", meta.startY)
                    .put("endX", meta.endX)
                    .put("endY", meta.endY)
                    .put("dragDurationMs", meta.dragDurationMs)
                    .put("holdDurationMs", meta.holdDurationMs)
                    .put("settleWaitMs", meta.settleWaitMs)
                    .put("plannedDy", meta.plannedDy),
            )
            .put("imageFormat", meta.imageFormat)

    private fun rectToJson(rect: RoiRect): JSONObject =
        JSONObject()
            .put("left", rect.left)
            .put("top", rect.top)
            .put("right", rect.right)
            .put("bottom", rect.bottom)

    private fun rectFromJson(json: JSONObject): RoiRect =
        RoiRect(
            left = json.getInt("left"),
            top = json.getInt("top"),
            right = json.getInt("right"),
            bottom = json.getInt("bottom"),
        )

    /** `session.json` は後から直せないため、PC 側が拒否する値を作成時に弾く。 */
    private fun validateMeta(meta: SessionMetaInput) {
        extensionForFormat(meta.imageFormat)
        require(meta.sessionId.isNotBlank()) { "sessionId is blank" }
        require(meta.widthPx > 0 && meta.heightPx > 0 && meta.densityDpi > 0) { "Invalid device size" }
        val base = meta.baseRoi
        val capture = meta.captureRoi
        require(capture.right <= meta.widthPx && capture.bottom <= meta.heightPx) {
            "captureRoi is outside the screen"
        }
        require(
            capture.left <= base.left && capture.top <= base.top &&
                base.right <= capture.right && base.bottom <= capture.bottom,
        ) { "captureRoi must contain baseRoi" }
        require(meta.startX in 0..meta.widthPx && meta.endX in 0..meta.widthPx) {
            "Scroll X is outside the screen"
        }
        require(meta.startY in 0..meta.heightPx && meta.endY in 0..meta.heightPx) {
            "Scroll Y is outside the screen"
        }
        require(meta.dragDurationMs >= 0 && meta.holdDurationMs >= 0 && meta.settleWaitMs >= 0) {
            "Durations must be >= 0"
        }
        require(meta.plannedDy in 1..base.height) { "plannedDy must be within 1..baseRoi height" }
    }
}
