package io.github.otaskannoy.linechatarchiver

import java.io.File
import java.io.IOException
import org.json.JSONException
import org.json.JSONObject

enum class StitchState { RUNNING, DONE, CANCELLED, FAILED, NEEDS_ADJUSTMENT }

/**
 * 結合の状態。結合は別プロセス（`:stitch`）で動くため、ファイルで画面へ伝える。
 *
 * [failedSeams] は結合できなかった継ぎ目の数。[StitchState.DONE] で 1 以上なら PDF に区切り帯が入っている。
 * [sessionId] と [sessionDir] は、継ぎ目の調整が必要なとき（[StitchState.NEEDS_ADJUSTMENT]）の対象。
 */
data class StitchStatus(
    val state: StitchState,
    val phase: String = "",
    val done: Int = 0,
    val total: Int = 0,
    val pdfUri: String? = null,
    val fileName: String? = null,
    val pages: Int = 0,
    val failedSeams: Int = 0,
    val message: String = "",
    val sessionId: String? = null,
    val sessionDir: String? = null,
) {
    /** 全体の進み具合（%）。照合を 0〜80、PDF 作成を 80〜100 とみなす。 */
    val percent: Int
        get() {
            val ratio = if (total > 0) (done.toDouble() / total).coerceIn(0.0, 1.0) else 0.0
            return when (phase) {
                PHASE_MATCH -> (ratio * MATCH_SHARE).toInt()
                PHASE_PDF -> MATCH_SHARE + (ratio * (100 - MATCH_SHARE)).toInt()
                else -> 0
            }
        }

    fun toJson(): String = JSONObject()
        .put("state", state.name)
        .put("phase", phase)
        .put("done", done)
        .put("total", total)
        .putOpt("pdfUri", pdfUri)
        .putOpt("fileName", fileName)
        .put("pages", pages)
        .put("failedSeams", failedSeams)
        .put("message", message)
        .putOpt("sessionId", sessionId)
        .putOpt("sessionDir", sessionDir)
        .toString()

    companion object {
        const val PHASE_MATCH = "match"
        const val PHASE_PDF = "pdf"
        private const val MATCH_SHARE = 80

        fun fromJson(text: String): StitchStatus? =
            try {
                val json = JSONObject(text)
                StitchStatus(
                    state = StitchState.valueOf(json.getString("state")),
                    phase = json.optString("phase"),
                    done = json.optInt("done"),
                    total = json.optInt("total"),
                    pdfUri = json.optString("pdfUri").ifEmpty { null },
                    fileName = json.optString("fileName").ifEmpty { null },
                    pages = json.optInt("pages"),
                    failedSeams = json.optInt("failedSeams"),
                    message = json.optString("message"),
                    sessionId = json.optString("sessionId").ifEmpty { null },
                    sessionDir = json.optString("sessionDir").ifEmpty { null },
                )
            } catch (e: JSONException) {
                null
            } catch (e: IllegalArgumentException) {
                null
            }

        fun read(file: File): StitchStatus? =
            try {
                if (file.isFile) fromJson(file.readText()) else null
            } catch (e: IOException) {
                null
            }

        /** 読み手が書きかけを見ないよう、一時ファイルから置き換える。 */
        fun write(file: File, status: StitchStatus) {
            val temporary = File(file.path + ".tmp")
            temporary.writeText(status.toJson())
            if (!temporary.renameTo(file)) throw IOException("rename failed")
        }

        fun file(filesDir: File) = File(filesDir, "stitch_status.json")

        /** 最後に完成した PDF。後の作成が中止・失敗しても開けるよう、[file] とは別に残す。 */
        fun lastPdfFile(filesDir: File) = File(filesDir, "stitch_last_pdf.json")

        fun save(filesDir: File, status: StitchStatus) {
            if (status.state == StitchState.DONE) write(lastPdfFile(filesDir), status)
            write(file(filesDir), status)
        }

        fun pdfFileName(sessionId: String, failedSeams: Int): String =
            if (failedSeams == 0) "$sessionId.pdf" else "${sessionId}_未結合あり.pdf"
    }
}
