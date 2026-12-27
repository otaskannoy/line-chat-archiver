package io.github.otaskannoy.linechatarchiver

import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

/** 結合できない継ぎ目の候補。[previewFile] は実在する場合だけ設定する。 */
data class SeamCandidate(
    val rank: Int,
    val dy: Int,
    val score: Double,
    val previewFile: File?,
)

/** 事前チェックで `FAILED` になった継ぎ目。 */
data class FailedSeam(
    val fromIndex: Int,
    val toIndex: Int,
    val roiHeight: Int,
    val candidates: List<SeamCandidate>,
    val comparePreviewFile: File?,
)

/** `adjustments.json` に書く 1 件の手動指定。 */
data class SeamOverride(
    val fromIndex: Int,
    val toIndex: Int,
    val dy: Int,
    val reason: String,
)

/**
 * 継ぎ目の手動調整に使うファイルを読み書きする（Issue #35）。
 *
 * すべてアプリ内の作業フォルダに置き、撮影セッションには書き込まない。
 * `adjustments.json` の形式は `docs/session-format.md` v0.2。
 */
object SeamAdjustmentStore {
    const val STITCH_SESSIONS_DIR = "stitch_sessions"
    const val MATCH_CACHE_FILE = "match_cache.json"
    const val CHECK_REPORT_FILE = "check_report.json"
    const val SEAMS_DIR_NAME = "seams"
    const val ADJUSTMENTS_FILE = "adjustments.json"

    private const val FORMAT_VERSION = "0.2"
    private const val SESSION_FILE = "session.json"

    /** `/`・`\`・`..`・空・NUL を拒否して `filesDir/stitch_sessions/<sessionId>` を返す。 */
    fun sessionWorkDir(filesDir: File, sessionId: String): File {
        require(
            sessionId.isNotEmpty() && sessionId != "." && ".." !in sessionId &&
                sessionId.none { it == '/' || it == '\\' || it == '\u0000' },
        ) { "invalid sessionId" }
        return File(File(filesDir, STITCH_SESSIONS_DIR), sessionId)
    }

    /** `dy == 0` なら 0、それ以外は重なりの中央（stitcher の切り替え位置と同じ）。 */
    fun computeMidpointSeam(roiHeight: Int, dy: Int): Int =
        if (dy == 0) 0 else dy + (roiHeight - dy) / 2

    /**
     * `check_report.json` から `confidence == "FAILED"` の継ぎ目と候補一覧を読み込む。
     *
     * 候補は `0 <= dy < roiHeight` のものを `dy` の重複を除いて出現順に並べる（`rank` は 1 始まりで、
     * stitcher が書く確認用画像の番号と一致する）。
     * ファイルが読めなければ [IOException]、内容が不正なら [JSONException] を投げる。
     */
    fun loadFailedSeams(checkReportFile: File, sessionDir: File, seamsDir: File): List<FailedSeam> {
        val roi = JSONObject(File(sessionDir, SESSION_FILE).readText()).getJSONObject("baseRoi")
        val roiHeight = roi.getInt("bottom") - roi.getInt("top")
        val transitions = JSONObject(checkReportFile.readText()).getJSONArray("transitions")
        return (0 until transitions.length())
            .map { transitions.getJSONObject(it) }
            .filter { it.getString("confidence") == "FAILED" }
            .map { transition ->
                val fromIndex = transition.getInt("fromIndex")
                val toIndex = transition.getInt("toIndex")
                FailedSeam(
                    fromIndex = fromIndex,
                    toIndex = toIndex,
                    roiHeight = roiHeight,
                    candidates = readCandidates(
                        transition.getJSONArray("candidates"), fromIndex, toIndex, roiHeight, seamsDir,
                    ),
                    comparePreviewFile =
                        File(seamsDir, comparePreviewFileName(fromIndex, toIndex)).takeIf { it.isFile },
                )
            }
    }

    private fun readCandidates(
        array: JSONArray,
        fromIndex: Int,
        toIndex: Int,
        roiHeight: Int,
        seamsDir: File,
    ): List<SeamCandidate> =
        (0 until array.length())
            .map { array.getJSONObject(it) }
            .map { it.getInt("dy") to it.getDouble("score") }
            .filter { (dy, _) -> dy in 0 until roiHeight }
            .distinctBy { (dy, _) -> dy }
            .mapIndexed { position, (dy, score) ->
                val rank = position + 1
                val preview = File(seamsDir, candidatePreviewFileName(fromIndex, toIndex, rank, dy))
                SeamCandidate(rank, dy, score, preview.takeIf { it.isFile })
            }

    /** `adjustments.json` の `(fromIndex, toIndex) -> dy` を返す。破損・未存在時は空マップ。 */
    fun loadExistingOverrides(adjustmentsFile: File): Map<Pair<Int, Int>, Int> =
        try {
            readEntries(adjustmentsFile).mapValues { (_, entry) -> entry.getInt("dy") }
        } catch (_: IOException) {
            emptyMap()
        } catch (_: JSONException) {
            emptyMap()
        }

    /**
     * 既存 `adjustments.json` の別ペアの項目を残して [overrides] をマージし、原子的に保存する。
     * 同じペアの項目は置き換える。
     *
     * 次の場合は何も書かずに [IllegalArgumentException] を投げる: `fromIndex < toIndex` でない、
     * `dy` が負か [roiHeightByPair] の値以上、半開区間 `[from, to)` が重なる、
     * 既存ファイルが壊れている（手動指定を失わないよう上書きしない）。
     * シンボリックリンクは [SecurityException] で拒否する。
     */
    fun writeAdjustments(
        adjustmentsFile: File,
        overrides: List<SeamOverride>,
        nowIso: String = OffsetDateTime.now().truncatedTo(ChronoUnit.SECONDS)
            .format(DateTimeFormatter.ISO_OFFSET_DATE_TIME),
        roiHeightByPair: Map<Pair<Int, Int>, Int> = emptyMap(),
    ) {
        val target = adjustmentsFile.toPath()
        if (Files.isSymbolicLink(target)) throw SecurityException("adjustments file is a symbolic link")
        require(!adjustmentsFile.isDirectory) { "adjustments file is a directory" }

        val entries = try {
            LinkedHashMap(readEntries(adjustmentsFile))
        } catch (e: JSONException) {
            throw IllegalArgumentException("existing adjustments file is invalid", e)
        }
        val added = HashSet<Pair<Int, Int>>()
        for (override in overrides) {
            val pair = override.fromIndex to override.toIndex
            require(added.add(pair)) { "duplicate override: $pair" }
            val roiHeight = roiHeightByPair[pair]
            require(roiHeight == null || override.dy < roiHeight) {
                "dy must be less than roiHeight: $pair dy=${override.dy}"
            }
            entries[pair] = JSONObject()
                .put("fromIndex", override.fromIndex)
                .put("toIndex", override.toIndex)
                .put("dy", override.dy)
                .put("reason", override.reason)
                .put("updatedAt", nowIso)
        }

        val array = JSONArray()
        var previous: Pair<Int, Int>? = null
        for (pair in entries.keys.sortedWith(compareBy({ it.first }, { it.second }))) {
            val (from, to) = pair
            val entry = entries.getValue(pair)
            require(from >= 0 && from < to) { "invalid frame pair: $pair" }
            require(entry.getInt("dy") >= 0) { "dy must not be negative: $pair" }
            // 開始順に並べているので、直前の区間との比較だけで重なりを検出できる
            require(previous == null || previous.second <= from) {
                "override ranges overlap: $previous and $pair"
            }
            previous = pair
            array.put(entry)
        }

        val document = JSONObject()
            .put("formatVersion", FORMAT_VERSION)
            .put("updatedAt", nowIso)
            .put("overrides", array)
        // 文字列内の改行は JSON でエスケープされるため、置換するのは整形の改行だけ
        writeAtomically(adjustmentsFile, document.toString(2).replace("\n", "\r\n") + "\r\n")
    }

    /** ファイルがなければ空。形式が stitcher の受け付けないものなら [JSONException]。 */
    private fun readEntries(file: File): Map<Pair<Int, Int>, JSONObject> {
        if (!file.exists()) return emptyMap()
        val document = JSONObject(file.readText())
        if (document.opt("formatVersion") != FORMAT_VERSION || document.opt("updatedAt") !is String) {
            throw JSONException("unsupported adjustments document")
        }
        val array = document.getJSONArray("overrides")
        val entries = LinkedHashMap<Pair<Int, Int>, JSONObject>()
        for (i in 0 until array.length()) {
            val entry = array.getJSONObject(i)
            // getInt は文字列や小数も変換するため、型を直接確かめる
            val valid = listOf("fromIndex", "toIndex", "dy").all { entry.opt(it) is Int } &&
                listOf("reason", "updatedAt").all { entry.opt(it) is String }
            if (!valid) throw JSONException("invalid override at $i")
            val pair = entry.getInt("fromIndex") to entry.getInt("toIndex")
            if (entries.put(pair, entry) != null) throw JSONException("duplicate override at $i")
        }
        return entries
    }

    private fun writeAtomically(file: File, text: String) {
        file.absoluteFile.parentFile?.mkdirs()
        val target = file.toPath()
        val temporary = target.resolveSibling(".${file.name}.tmp")
        try {
            // 残っていた仮ファイルやリンクの先へは書かず、作り直す
            Files.deleteIfExists(temporary)
            FileOutputStream(temporary.toFile()).use { out ->
                out.write(text.toByteArray(Charsets.UTF_8))
                out.flush()
                out.fd.sync()
            }
            try {
                Files.move(
                    temporary,
                    target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING,
                )
            } catch (_: IOException) {
                Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING)
            } catch (_: UnsupportedOperationException) {
                Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING)
            }
        } finally {
            Files.deleteIfExists(temporary)
        }
    }

    /** 候補 dy でつないだ確認用画像の名前（stitcher の `candidate_preview_filename` と同じ）。 */
    fun candidatePreviewFileName(fromIndex: Int, toIndex: Int, rank: Int, dy: Int): String =
        String.format(Locale.ROOT, "seam_%05d_%05d_cand%02d_dy%d.png", fromIndex, toIndex, rank, dy)

    /** 継ぎ目の比較画像の名前（`seam_XXXXX_YYYYY.png`）。 */
    fun comparePreviewFileName(fromIndex: Int, toIndex: Int): String =
        String.format(Locale.ROOT, "seam_%05d_%05d.png", fromIndex, toIndex)
}
