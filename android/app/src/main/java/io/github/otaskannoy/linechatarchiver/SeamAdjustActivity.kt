package io.github.otaskannoy.linechatarchiver

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Typeface
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.File
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/** つながらなかった継ぎ目を 1 箇所ずつ確かめ、`dy` を指定して PDF を作り直す画面（Issue #35）。 */
class SeamAdjustActivity : Activity() {

    private class CandidateViews(val rank: Int, val dy: Int, val card: LinearLayout, val button: Button)

    private class Loaded(val seams: List<FailedSeam>, val overrides: Map<Pair<Int, Int>, Int>)

    private lateinit var sessionDir: File
    private lateinit var workDir: File
    private lateinit var ioExecutor: ExecutorService
    private lateinit var scrollView: ScrollView
    private lateinit var content: LinearLayout

    private var seams: List<FailedSeam> = emptyList()
    private val selected = HashMap<Pair<Int, Int>, Int>()
    private var currentIndex = 0
    private var saving = false

    /** 表示中の継ぎ目が変わったら、前の箇所向けの画像の読み込み結果を捨てる。 */
    private var seamGeneration = 0
    private var previewGeneration = 0

    private val candidateViews = mutableListOf<CandidateViews>()
    private var selectionView: TextView? = null
    private var saveButton: Button? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ioExecutor = Executors.newSingleThreadExecutor()
        savedInstanceState?.let(::restoreState)
        buildScreen()

        val path = intent.getStringExtra(EXTRA_SESSION_DIR)
        val sessionId = intent.getStringExtra(EXTRA_SESSION_ID)
        val dir = path?.let(::File)
        if (dir == null || sessionId == null || dir.name != sessionId || !dir.isDirectory) {
            finishWithMessage(R.string.seam_session_missing)
            return
        }
        sessionDir = dir
        load(sessionId)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putInt(STATE_INDEX, currentIndex)
        outState.putIntArray(
            STATE_SELECTED,
            selected.flatMap { (pair, dy) -> listOf(pair.first, pair.second, dy) }.toIntArray(),
        )
    }

    override fun onDestroy() {
        ioExecutor.shutdownNow()
        releaseImageViews(content)
        super.onDestroy()
    }

    private fun restoreState(state: Bundle) {
        currentIndex = state.getInt(STATE_INDEX)
        val values = state.getIntArray(STATE_SELECTED) ?: return
        for (i in 0 until values.size / 3) {
            selected[values[i * 3] to values[i * 3 + 1]] = values[i * 3 + 2]
        }
    }

    private fun load(sessionId: String) {
        try {
            workDir = SeamAdjustmentStore.sessionWorkDir(filesDir, sessionId)
        } catch (e: IllegalArgumentException) {
            finishWithMessage(R.string.seam_session_missing)
            return
        }
        val targetWorkDir = workDir
        val targetSessionDir = sessionDir
        content.addText(getString(R.string.seam_loading))
        runInBackground({
            val report = File(targetWorkDir, SeamAdjustmentStore.CHECK_REPORT_FILE)
            check(report.isFile) { "no check report" }
            Loaded(
                SeamAdjustmentStore.loadFailedSeams(
                    report,
                    targetSessionDir,
                    File(targetWorkDir, SeamAdjustmentStore.SEAMS_DIR_NAME),
                ),
                SeamAdjustmentStore.loadExistingOverrides(File(targetWorkDir, SeamAdjustmentStore.ADJUSTMENTS_FILE)),
            )
        }) { result ->
            val loaded = result.getOrNull()
            if (loaded == null) {
                finishWithMessage(R.string.seam_report_missing)
                return@runInBackground
            }
            if (loaded.seams.isEmpty()) {
                finishWithMessage(R.string.seam_none)
                return@runInBackground
            }
            seams = loaded.seams
            // 画面の作り直しで引き継いだ選択を、保存済みの値より優先する
            for (seam in seams) {
                val pair = seam.fromIndex to seam.toIndex
                val dy = loaded.overrides[pair] ?: continue
                if (dy >= 0 && dy < seam.roiHeight) selected.putIfAbsent(pair, dy)
            }
            currentIndex = currentIndex.coerceIn(0, seams.lastIndex)
            showSeam()
        }
    }

    private fun buildScreen() {
        val padding = dp(16)
        content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
            // 起動直後に数値入力へフォーカスしてキーボードが開くのを防ぐ
            isFocusableInTouchMode = true
        }
        column.addView(
            TextView(this).apply {
                setText(R.string.seam_title)
                textSize = HEADING_TEXT_SP
                setTextColor(TEXT_COLOR_PRIMARY)
                typeface = Typeface.DEFAULT_BOLD
                isAccessibilityHeading = true
            },
            rowParams(topMargin = 0),
        )
        column.addView(content, rowParams(topMargin = 0))
        scrollView = ScrollView(this).apply {
            clipToPadding = false
            addView(column)
            setOnApplyWindowInsetsListener { view, insets ->
                val bars = insets.getInsets(
                    WindowInsets.Type.systemBars() or
                        WindowInsets.Type.displayCutout() or
                        WindowInsets.Type.ime(),
                )
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
                insets
            }
        }
        setContentView(scrollView)
    }

    /** いまの継ぎ目の内容を作り直す。 */
    private fun showSeam() {
        val seam = seams[currentIndex]
        seamGeneration++
        previewGeneration++
        candidateViews.clear()
        releaseImageViews(content)
        content.removeAllViews()

        content.addText(
            getString(R.string.seam_position, currentIndex + 1, seams.size, seam.fromIndex, seam.toIndex),
        )
        selectionView = content.addText()
        addCandidates(seam)
        addManualSection(seam)
        if (seams.size > 1) {
            content.addButton(getString(R.string.seam_previous)) { move(-1) }.isEnabled = currentIndex > 0
            content.addButton(getString(R.string.seam_next)) { move(1) }.isEnabled = currentIndex < seams.lastIndex
        }
        saveButton = content.addButton(getString(R.string.seam_save_and_create)) { saveAndCreate() }.also {
            (it.layoutParams as LinearLayout.LayoutParams).topMargin = dp(24)
        }
        content.addButton(getString(R.string.seam_create_unjoined)) { confirmUnjoined() }
        updateSelectionViews()
        scrollView.scrollTo(0, 0)
    }

    private fun move(step: Int) {
        currentIndex = (currentIndex + step).coerceIn(0, seams.lastIndex)
        showSeam()
    }

    private fun addCandidates(seam: FailedSeam) {
        if (seam.candidates.isEmpty()) content.addText(getString(R.string.seam_no_candidates))
        for (candidate in seam.candidates) {
            val card = newCard()
            content.addView(card, rowParams(topMargin = dp(12)))
            card.addText(getString(R.string.seam_candidate, candidate.rank))
            if (candidate.dy == 0) {
                card.addText(getString(R.string.seam_duplicate_warning))
            }
            candidate.previewFile?.let { card.addPreviewFile(it) }
            val button = card.addButton("") { select(seam, candidate.dy) }
            candidateViews.add(CandidateViews(candidate.rank, candidate.dy, card, button))
        }
        // 候補ごとの画像がないとき、または dy=0 の候補があるときは、上下を並べた画像を参考に出す
        val compare = seam.comparePreviewFile
        if (compare != null && (seam.candidates.none { it.previewFile != null } || seam.candidates.any { it.dy == 0 })) {
            content.addText(getString(R.string.seam_compare))
            content.addPreviewFile(compare)
        }
    }

    private fun addManualSection(seam: FailedSeam) {
        val card = newCard()
        content.addView(card, rowParams(topMargin = dp(16)))
        val maxDy = seam.roiHeight - 1
        card.addText(getString(R.string.seam_manual, maxDy))
        val input = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            val initial = selected[seam.fromIndex to seam.toIndex]
                ?: seam.candidates.firstOrNull { it.dy > 0 }?.dy
                ?: (seam.roiHeight / 2)
            setText(initial.toString())
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            minHeight = dp(MIN_CONTROL_HEIGHT_DP)
        }
        card.addView(input, rowParams(topMargin = dp(4)))
        for (steps in STEP_ROWS) {
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            for (step in steps) {
                val label = if (step > 0) "+$step" else step.toString()
                val button = newButton(label) {
                    val current = input.text.toString().toIntOrNull() ?: 0
                    input.error = null
                    input.setText((current.toLong() + step).coerceIn(0L, maxDy.toLong()).toString())
                }
                row.addView(button, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            }
            card.addView(row, rowParams(topMargin = dp(8)))
        }

        fun enteredDy(): Int? {
            val dy = input.text.toString().toIntOrNull()?.takeIf { it in 0..maxDy }
            input.error = if (dy == null) getString(R.string.seam_dy_invalid, maxDy) else null
            return dy
        }

        lateinit var preview: ImageView
        lateinit var previewStatus: TextView
        card.addButton(getString(R.string.seam_preview)) {
            enteredDy()?.let { renderPreview(seam, it, preview, previewStatus) }
        }
        previewStatus = card.addText()
        preview = card.addImage()
        card.addButton(getString(R.string.seam_adopt)) { enteredDy()?.let { select(seam, it) } }
    }

    private fun renderPreview(seam: FailedSeam, dy: Int, image: ImageView, status: TextView) {
        val generation = ++previewGeneration
        releaseImageView(image)
        image.visibility = View.GONE
        status.setText(R.string.seam_preview_running)
        val dir = sessionDir
        runInBackground({
            SeamPreviewRenderer.renderPreview(dir, seam.fromIndex, seam.toIndex, dy)
        }) { result ->
            val bitmap = result.getOrNull()
            if (generation != previewGeneration) {
                bitmap?.takeUnless { it.isRecycled }?.recycle()
                return@runInBackground
            }
            if (bitmap == null) {
                status.setText(R.string.seam_preview_failed)
                return@runInBackground
            }
            status.text = if (dy == 0) {
                getString(R.string.seam_preview_shown_duplicate)
            } else {
                getString(R.string.seam_preview_shown, dy)
            }
            image.setImageBitmap(bitmap)
            image.visibility = View.VISIBLE
        }
    }

    private fun select(seam: FailedSeam, dy: Int) {
        selected[seam.fromIndex to seam.toIndex] = dy
        updateSelectionViews()
    }

    private fun updateSelectionViews() {
        val seam = seams[currentIndex]
        val dy = selected[seam.fromIndex to seam.toIndex]
        selectionView?.text =
            if (dy == null) getString(R.string.seam_unselected) else getString(R.string.seam_selected, dy)
        for (views in candidateViews) {
            val chosen = views.dy == dy
            views.button.text = getString(
                if (chosen) R.string.seam_candidate_selected else R.string.seam_use_candidate,
                views.dy,
            )
            views.card.background = cardBackground(chosen)
        }
        saveButton?.isEnabled = !saving && seams.all { (it.fromIndex to it.toIndex) in selected }
    }

    private fun saveAndCreate() {
        if (saving || !canStartStitch()) return
        val overrides = seams.map {
            val pair = it.fromIndex to it.toIndex
            SeamOverride(it.fromIndex, it.toIndex, selected[pair] ?: return, getString(R.string.seam_reason))
        }
        saveAndStart(overrides, StitchService.MODE_CHECK_THEN_PDF)
    }

    private fun confirmUnjoined() {
        if (saving || !canStartStitch()) return
        val selectedOverrides = seams.mapNotNull {
            val dy = selected[it.fromIndex to it.toIndex] ?: return@mapNotNull null
            SeamOverride(it.fromIndex, it.toIndex, dy, getString(R.string.seam_reason))
        }
        val remaining = seams.size - selectedOverrides.size
        val message = if (selectedOverrides.isNotEmpty()) {
            getString(R.string.seam_unjoined_confirm_partial, selectedOverrides.size, remaining)
        } else {
            getString(R.string.seam_unjoined_confirm)
        }
        val dialog = AlertDialog.Builder(this)
            .setMessage(message)
            .setPositiveButton(R.string.seam_unjoined_ok) { _, _ ->
                if (selectedOverrides.isEmpty()) {
                    startStitch(StitchService.MODE_PDF_ALLOW_UNJOINED)
                } else {
                    saveAndStart(selectedOverrides, StitchService.MODE_PDF_ALLOW_UNJOINED)
                }
            }
            .setNegativeButton(R.string.seam_unjoined_cancel, null)
            .show()
        dialog.findViewById<TextView>(android.R.id.message)?.apply {
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            setLineSpacing(0f, LINE_SPACING_MULT)
        }
    }

    private fun saveAndStart(overrides: List<SeamOverride>, mode: String) {
        if (saving || !canStartStitch()) return
        val roiHeights = seams.associate { (it.fromIndex to it.toIndex) to it.roiHeight }
        val file = File(workDir, SeamAdjustmentStore.ADJUSTMENTS_FILE)
        saving = true
        updateSelectionViews()
        runInBackground({
            SeamAdjustmentStore.writeAdjustments(file, overrides, roiHeightByPair = roiHeights)
        }) { result ->
            saving = false
            updateSelectionViews()
            result.fold(
                onSuccess = { startStitch(mode) },
                onFailure = { toast(getString(R.string.seam_save_failed, it.javaClass.simpleName)) },
            )
        }
    }

    /** 撮影中やほかの PDF 作成中、削除済みセッションでは始めない。 */
    private fun canStartStitch(): Boolean {
        if (!sessionDir.isDirectory) {
            toast(getString(R.string.seam_session_missing))
            return false
        }
        val state = CaptureAccessibilityService.instance?.captureState
        val capturing = state != null && state != CaptureState.IDLE && state != CaptureState.PAUSED
        if (!capturing && !StitchService.isRunning(this) && !StitchStartGrace.isStarting) return true
        toast(getString(R.string.seam_busy))
        return false
    }

    private fun startStitch(mode: String) {
        if (!canStartStitch()) return
        // 一覧画面に前の確認結果を残さない
        StitchStatus.file(filesDir).delete()
        try {
            StitchService.start(this, sessionDir, mode)
        } catch (e: IllegalStateException) {
            toast(getString(R.string.stitch_failed, e.javaClass.simpleName))
            return
        }
        StitchStartGrace.mark()
        finish()
    }

    private fun finishWithMessage(messageRes: Int) {
        toast(getString(messageRes))
        finish()
    }

    /** [work] を別スレッドで実行し、画面が残っていれば結果をメインスレッドで受け取る。 */
    private fun <T> runInBackground(work: () -> T, onDone: (Result<T>) -> Unit) {
        ioExecutor.execute {
            val result = runCatching(work)
            runOnUiThread {
                if (!isDestroyed && !isFinishing) {
                    onDone(result)
                } else {
                    (result.getOrNull() as? Bitmap)?.takeUnless { it.isRecycled }?.recycle()
                }
            }
        }
    }

    private fun releaseImageView(image: ImageView) {
        val drawable = image.drawable
        image.setImageDrawable(null)
        if (drawable is BitmapDrawable) {
            drawable.bitmap?.takeUnless { it.isRecycled }?.recycle()
        }
    }

    private fun releaseImageViews(view: View) {
        if (view is ImageView) {
            releaseImageView(view)
        } else if (view is ViewGroup) {
            for (i in 0 until view.childCount) {
                releaseImageViews(view.getChildAt(i))
            }
        }
    }

    private fun toast(message: String) {
        Toast.makeText(applicationContext, message, Toast.LENGTH_LONG).show()
    }

    private fun LinearLayout.addText(text: CharSequence = ""): TextView {
        val view = TextView(context).apply {
            this.text = text
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            setLineSpacing(0f, LINE_SPACING_MULT)
        }
        addView(view, rowParams(topMargin = dp(8)))
        return view
    }

    private fun newButton(label: CharSequence, onClick: () -> Unit): Button =
        Button(this).apply {
            text = label
            isAllCaps = false
            textSize = BODY_TEXT_SP
            minHeight = dp(MIN_CONTROL_HEIGHT_DP)
            setPadding(dp(8), dp(12), dp(8), dp(12))
            setOnClickListener { onClick() }
        }

    private fun LinearLayout.addButton(label: CharSequence, onClick: () -> Unit): Button {
        val view = newButton(label, onClick)
        addView(view, rowParams(topMargin = dp(8)))
        return view
    }

    private fun LinearLayout.addImage(): ImageView {
        val view = ImageView(context).apply {
            adjustViewBounds = true
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = getString(R.string.seam_image_description)
            visibility = View.GONE
        }
        addView(view, rowParams(topMargin = dp(8)))
        return view
    }

    private fun LinearLayout.addPreviewFile(file: File) {
        val image = addImage()
        val generation = seamGeneration
        runInBackground({ decodePreview(file) }) { result ->
            val bitmap = result.getOrNull()
            if (generation != seamGeneration) {
                bitmap?.takeUnless { it.isRecycled }?.recycle()
                return@runInBackground
            }
            if (bitmap == null) return@runInBackground
            image.setImageBitmap(bitmap)
            image.visibility = View.VISIBLE
        }
    }

    /** 候補が多くてもメモリが足りるよう、色数を減らし、大きすぎる画像は縮めて読む。 */
    private fun decodePreview(file: File): Bitmap? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(file.path, bounds)
        var sample = 1
        while (bounds.outWidth / sample > MAX_PREVIEW_WIDTH_PX) sample *= 2
        val options = BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.RGB_565
        }
        return BitmapFactory.decodeFile(file.path, options)
    }

    private fun newCard(): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = cardBackground(false)
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }

    private fun cardBackground(chosen: Boolean) = GradientDrawable().apply {
        setColor(CARD_FILL_COLOR)
        setStroke(dp(if (chosen) 4 else 1), if (chosen) SELECTED_STROKE_COLOR else CARD_STROKE_COLOR)
        cornerRadius = dp(8).toFloat()
    }

    private fun rowParams(topMargin: Int): LinearLayout.LayoutParams =
        LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
        ).also { it.topMargin = topMargin }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    companion object {
        private const val EXTRA_SESSION_DIR = "sessionDir"
        private const val EXTRA_SESSION_ID = "sessionId"
        private const val STATE_INDEX = "index"
        private const val STATE_SELECTED = "selected"

        private const val TEXT_COLOR_PRIMARY = 0xFF111111.toInt()
        private const val CARD_FILL_COLOR = 0xFFF6F6F6.toInt()
        private const val CARD_STROKE_COLOR = 0xFFCCCCCC.toInt()
        private const val SELECTED_STROKE_COLOR = 0xFF1565C0.toInt()
        private const val HEADING_TEXT_SP = 22f
        private const val BODY_TEXT_SP = 17f
        private const val LINE_SPACING_MULT = 1.3f
        private const val MIN_CONTROL_HEIGHT_DP = 52
        private const val MAX_PREVIEW_WIDTH_PX = 1440
        private val STEP_ROWS = listOf(listOf(-50, -10, -1), listOf(1, 10, 50))

        fun start(context: Context, sessionDir: File, sessionId: String) {
            context.startActivity(
                Intent(context, SeamAdjustActivity::class.java)
                    .putExtra(EXTRA_SESSION_DIR, sessionDir.path)
                    .putExtra(EXTRA_SESSION_ID, sessionId),
            )
        }
    }
}
