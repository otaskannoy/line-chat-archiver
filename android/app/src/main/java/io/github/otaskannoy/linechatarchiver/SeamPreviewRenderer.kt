package io.github.otaskannoy.linechatarchiver

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import java.io.File
import java.io.IOException
import java.nio.file.Files
import kotlin.math.roundToInt
import org.json.JSONException
import org.json.JSONObject

/**
 * 手動で指定した `dy` で 2 フレームをつないだ確認用画像を作る（Issue #35）。
 *
 * 切り替え位置は `stitcher/` と同じ重なりの中央。セッションは読み取るだけで書き換えない。
 */
object SeamPreviewRenderer {

    private const val TICK_WIDTH_PX = 16f
    private val TICK_COLOR = Color.rgb(220, 0, 0)

    /** 画像 1 枚と、その中の baseRoi の左上。 */
    private class Frame(val file: File, val left: Int, val top: Int)

    /**
     * 作れない場合（範囲外の [dy]、画像やメタデータの不備、メモリ不足）は null。
     * 時間がかかるため、メインスレッドでは呼ばない。
     */
    fun renderPreview(
        sessionDir: File,
        fromIndex: Int,
        toIndex: Int,
        dy: Int,
        maxWidthPx: Int = 960,
    ): Bitmap? =
        try {
            render(sessionDir, fromIndex, toIndex, dy, maxWidthPx)
        } catch (e: IOException) {
            null
        } catch (e: JSONException) {
            null
        } catch (e: IllegalArgumentException) {
            null
        } catch (e: SecurityException) {
            null
        } catch (e: OutOfMemoryError) {
            null
        }

    private fun render(sessionDir: File, fromIndex: Int, toIndex: Int, dy: Int, maxWidthPx: Int): Bitmap? {
        val roi = JSONObject(File(sessionDir, "session.json").readText()).getJSONObject("baseRoi")
        val width = roi.getInt("right") - roi.getInt("left")
        val height = roi.getInt("bottom") - roi.getInt("top")
        if (width <= 0 || height <= 0 || maxWidthPx <= 0 || dy < 0 || dy >= height) return null
        val (from, to) = findFrames(sessionDir, roi, fromIndex, toIndex) ?: return null

        val seam = SeamAdjustmentStore.computeMidpointSeam(height, dy)
        val outputHeight = height + dy
        val scale = minOf(1f, maxWidthPx.toFloat() / width)
        var upper: Bitmap? = null
        var lower: Bitmap? = null
        var output: Bitmap? = null
        var completed = false
        try {
            upper = decode(from, width, height) ?: return null
            if (dy != 0) lower = decode(to, width, height) ?: return null
            output = Bitmap.createBitmap(
                (width * scale).roundToInt().coerceAtLeast(1),
                (outputHeight * scale).roundToInt().coerceAtLeast(1),
                Bitmap.Config.RGB_565,
            )
            val canvas = Canvas(output)
            canvas.scale(scale, scale)
            val paint = Paint(Paint.FILTER_BITMAP_FLAG)
            val upperRows = if (dy == 0) height else seam
            canvas.drawBitmap(
                upper,
                Rect(from.left, from.top, from.left + width, from.top + upperRows),
                Rect(0, 0, width, upperRows),
                paint,
            )
            lower?.let {
                canvas.drawBitmap(
                    it,
                    Rect(to.left, to.top + seam - dy, to.left + width, to.top + height),
                    Rect(0, seam, width, outputHeight),
                    paint,
                )
                // 本文を隠さないよう、切り替え位置は左右の端だけに示す
                val tick = Paint().apply { color = TICK_COLOR }
                canvas.drawRect(0f, seam - 1f, TICK_WIDTH_PX, seam + 1f, tick)
                canvas.drawRect(width - TICK_WIDTH_PX, seam - 1f, width.toFloat(), seam + 1f, tick)
            }
            completed = true
            return output
        } finally {
            upper?.recycle()
            lower?.recycle()
            if (!completed) output?.recycle()
        }
    }

    /** `capture.jsonl` を 1 行ずつ読み、必要な 2 フレームだけを取り出す。 */
    private fun findFrames(
        sessionDir: File,
        roi: JSONObject,
        fromIndex: Int,
        toIndex: Int,
    ): Pair<Frame, Frame>? {
        var from: Frame? = null
        var to: Frame? = null
        File(sessionDir, "capture.jsonl").useLines { lines ->
            for (line in lines) {
                val row = try {
                    JSONObject(line)
                } catch (e: JSONException) {
                    continue // 書きかけの行は読み飛ばす
                }
                if (row.optString("type") != "frame") continue
                val index = row.optInt("index", -1)
                if (index != fromIndex && index != toIndex) continue
                val file = safeFile(sessionDir, row.getString("file")) ?: continue
                val crop = row.getJSONObject("cropRect")
                val frame = Frame(
                    file,
                    roi.getInt("left") - crop.getInt("left"),
                    roi.getInt("top") - crop.getInt("top"),
                )
                if (index == fromIndex) from = frame
                if (index == toIndex) to = frame
                if (from != null && to != null) break
            }
        }
        return Pair(from ?: return null, to ?: return null)
    }

    /** セッションフォルダの外を指すパスやシンボリックリンクは使わない。 */
    private fun safeFile(sessionDir: File, path: String): File? {
        val file = File(sessionDir, path)
        if (Files.isSymbolicLink(file.toPath())) return null
        val canonical = file.canonicalFile
        val inside = canonical.path.startsWith(sessionDir.canonicalFile.path + File.separator)
        return canonical.takeIf { inside && it.isFile }
    }

    private fun decode(frame: Frame, width: Int, height: Int): Bitmap? {
        val options = BitmapFactory.Options().apply {
            inPreferredConfig = Bitmap.Config.RGB_565
        }
        val bitmap = BitmapFactory.decodeFile(frame.file.path, options) ?: return null
        val fits = frame.left >= 0 && frame.top >= 0 &&
            frame.left + width <= bitmap.width && frame.top + height <= bitmap.height
        if (fits) return bitmap
        bitmap.recycle()
        return null
    }
}
