package io.github.otaskannoy.linechatarchiver

import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.OutputStream
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.StandardCopyOption
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale
import java.util.UUID
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** 1 回のエクスポートの分割計画。 */
data class ExportPlan(
    val sessionId: String,
    val exportId: String,
    val exportedAt: String,
    val partCount: Int,
    val parts: List<ExportPart>,
)

/** 1 パート分。担当するフレーム index は半開区間 `[rangeStart, rangeEnd)`。 */
data class ExportPart(
    val partNumber: Int,
    val zipFileName: String,
    val rangeStart: Int,
    val rangeEnd: Int,
    val frameFiles: List<File>,
)

/**
 * セッションフォルダを無圧縮（STORE）の単一／分割 ZIP へ書き出す（docs/session-format.md v0.2）。
 * セッションフォルダは読み取り専用として扱う。`adjustments.json` は含めない。
 */
object ZipExporter {

    const val FORMAT_VERSION = "0.2"
    const val DEFAULT_FRAMES_PER_PART = 500

    private const val MAX_PART_COUNT = 999

    // 同じ入力から同じバイト列になるよう、エントリの時刻は固定する（2000-01-01T00:00:00Z）
    private const val ENTRY_TIME_MS = 946_684_800_000L

    private val FRAME_PATH = Regex("""frames/[0-9]{5,}\.(webp|png)""")
    private val ENTRY_NAME = Regex(
        """session\.json|capture\.jsonl|export/part[0-9]{3}\.json|frames/[0-9]{5,}\.(webp|png)""",
    )

    /**
     * `capture.jsonl` のフレーム行から分割計画を作る。パート N は index が
     * `[framesPerPart×(N−1), framesPerPart×N)` のフレームを持ち、最終パートは最大 index + 1 で終わる。
     * 画像が欠損しているフレームは範囲に含めたまま、ファイル一覧からだけ外す。
     */
    fun buildPlan(
        sessionDir: File,
        framesPerPart: Int = DEFAULT_FRAMES_PER_PART,
        exportId: String = newExportId(),
        exportedAt: String = now(),
    ): ExportPlan {
        require(framesPerPart >= 1) { "framesPerPart must be >= 1: $framesPerPart" }
        checkPausedOnDisk(sessionDir)
        val sessionId = readSessionId(sessionDir)
        val frames = readFrames(sessionDir)

        val totalEnd = if (frames.isEmpty()) 0 else Math.addExact(frames.keys.maxOf { it }, 1)
        val partCountLong = maxOf(1L, (totalEnd.toLong() + framesPerPart - 1) / framesPerPart)
        check(partCountLong <= MAX_PART_COUNT) { "Too many parts: $partCountLong" }
        val partCount = partCountLong.toInt()

        val filesByPart = frames.entries
            .sortedBy { it.key }
            .map { (index, path) -> index to File(sessionDir, path) }
            .filter { (_, file) -> Files.isRegularFile(file.toPath(), LinkOption.NOFOLLOW_LINKS) }
            .groupBy({ (index, _) -> index / framesPerPart }, { (_, file) -> file })

        val parts = (0 until partCount).map { i ->
            ExportPart(
                partNumber = i + 1,
                zipFileName = if (partCount == 1) {
                    "$sessionId.zip"
                } else {
                    String.format(Locale.US, "%s.part%03d.zip", sessionId, i + 1)
                },
                rangeStart = (i.toLong() * framesPerPart).toInt(),
                rangeEnd = minOf((i + 1L) * framesPerPart, totalEnd.toLong()).toInt(),
                frameFiles = filesByPart[i].orEmpty(),
            )
        }
        return ExportPlan(sessionId, exportId, exportedAt, partCount, parts)
    }

    /**
     * 全パートを [outputDir] へ書き出し、パート番号順のファイルを返す。同名ファイルは置き換える。
     * 撮影中は `capture.jsonl` と画像がずれるため、一時停止中（[isPaused]）のみ実行できる。
     */
    fun exportSession(
        sessionDir: File,
        outputDir: File,
        isPaused: Boolean,
        framesPerPart: Int = DEFAULT_FRAMES_PER_PART,
        exportId: String = newExportId(),
        exportedAt: String = now(),
    ): List<File> {
        check(isPaused) { "Export is allowed only while the session is paused" }
        val plan = buildPlan(sessionDir, framesPerPart, exportId, exportedAt)
        if (!outputDir.isDirectory && !outputDir.mkdirs()) {
            throw IOException("Cannot create output directory")
        }

        return plan.parts.map { part ->
            val target = File(outputDir, part.zipFileName)
            val temp = File(outputDir, "${part.zipFileName}.tmp")
            try {
                FileOutputStream(temp).use { out ->
                    writePartToStream(sessionDir, part, plan, out)
                    out.fd.sync()
                }
                moveReplacing(temp, target)
            } finally {
                // 成功時は rename 済みで存在しない
                temp.delete()
            }
            target
        }
    }

    /**
     * 1 パート分の ZIP を [out] へ書き出す。SAF の出力ストリームにも使える。
     * [out] は flush するが close しない（呼び出し側が閉じる）。
     */
    fun writePartToStream(sessionDir: File, part: ExportPart, plan: ExportPlan, out: OutputStream) {
        checkPausedOnDisk(sessionDir)
        ZipOutputStream(NonClosingOutputStream(out)).use { zip ->
            if (part.partNumber == 1) {
                val captureFile = File(sessionDir, "capture.jsonl")
                check(captureFile.isFile) { "capture.jsonl not found" }
                putStored(zip, "session.json", File(sessionDir, "session.json").readBytes())
                putStored(zip, "capture.jsonl", captureFile.readBytes())
            }
            for (file in part.frameFiles) {
                putStored(zip, "frames/${file.name}", file.readBytes())
            }
            putStored(
                zip,
                String.format(Locale.US, "export/part%03d.json", part.partNumber),
                manifestJson(part, plan).toByteArray(Charsets.UTF_8),
            )
        }
        out.flush()
    }

    private fun manifestJson(part: ExportPart, plan: ExportPlan): String =
        JSONObject()
            .put("formatVersion", FORMAT_VERSION)
            .put("sessionId", plan.sessionId)
            .put("exportId", plan.exportId)
            .put("exportedAt", plan.exportedAt)
            .put("partNumber", part.partNumber)
            .put("partCount", plan.partCount)
            .put(
                "frameIndexRange",
                JSONObject().put("start", part.rangeStart).put("end", part.rangeEnd),
            )
            .toString()

    private fun putStored(zip: ZipOutputStream, name: String, data: ByteArray) {
        require(ENTRY_NAME.matches(name)) { "Invalid ZIP entry name: $name" }
        val entry = ZipEntry(name).apply {
            method = ZipEntry.STORED
            size = data.size.toLong()
            compressedSize = data.size.toLong()
            crc = CRC32().apply { update(data) }.value
            time = ENTRY_TIME_MS
        }
        zip.putNextEntry(entry)
        zip.write(data)
        zip.closeEntry()
    }

    private fun readSessionId(sessionDir: File): String {
        val text = File(sessionDir, "session.json").readText(Charsets.UTF_8)
        val sessionId = JSONObject(text).getString("sessionId")
        // 出力ファイル名に使うため、パス区切りや制御文字を拒否する
        check(
            sessionId.isNotBlank() &&
                sessionId != "." &&
                sessionId != ".." &&
                sessionId.none { it == '/' || it == '\\' || it.isISOControl() },
        ) { "Invalid sessionId" }
        return sessionId
    }

    /**
     * ディスク上の最後の有効な行が `pause` イベントであることを確かめる。
     * 呼び出し側の状態に頼らず、撮影中やクラッシュ直後のセッションの書き出しを拒否する。
     */
    private fun checkPausedOnDisk(sessionDir: File) {
        val lastRow = readRows(sessionDir).lastOrNull()
        check(lastRow?.optString("type") == "event" && lastRow.optString("event") == "pause") {
            "Session must be paused before exporting"
        }
    }

    /** `capture.jsonl` の行。書き込み中断による不完全な最終行は無視する。 */
    private fun readRows(sessionDir: File): List<JSONObject> {
        val captureFile = File(sessionDir, "capture.jsonl")
        check(captureFile.isFile) { "capture.jsonl not found" }
        val lines = captureFile
            .readText(Charsets.UTF_8)
            .split('\n')
            .filter { it.isNotBlank() }
        return lines.mapIndexedNotNull { position, line ->
            try {
                JSONObject(line)
            } catch (e: JSONException) {
                if (position != lines.lastIndex) {
                    throw IllegalStateException("Broken line in capture.jsonl: ${position + 1}", e)
                }
                null
            }
        }
    }

    /** フレーム行の `index` → `file`。 */
    private fun readFrames(sessionDir: File): Map<Int, String> {
        val frames = HashMap<Int, String>()
        for (row in readRows(sessionDir)) {
            if (row.optString("type") != "frame") continue

            val index = row.getInt("index")
            val path = row.getString("file")
            check(index >= 0 && FRAME_PATH.matches(path)) { "Invalid frame row: index=$index" }
            check(path.substring("frames/".length, path.lastIndexOf('.')) == String.format(Locale.US, "%05d", index)) {
                "Frame file does not match index: $index"
            }
            check(frames.put(index, path) == null) { "Duplicate frame index: $index" }
        }
        return frames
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

    private fun newExportId(): String {
        val time = OffsetDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss", Locale.US))
        return "$time-${UUID.randomUUID().toString().take(6)}"
    }

    private fun now(): String =
        OffsetDateTime.now().truncatedTo(ChronoUnit.SECONDS).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)

    private class NonClosingOutputStream(private val out: OutputStream) : OutputStream() {
        override fun write(b: Int) {
            out.write(b)
        }

        override fun write(b: ByteArray, off: Int, len: Int) {
            out.write(b, off, len)
        }

        override fun flush() {
            out.flush()
        }

        override fun close() {
            flush()
        }
    }
}
