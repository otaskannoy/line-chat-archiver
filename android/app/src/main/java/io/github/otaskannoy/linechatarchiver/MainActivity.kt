package io.github.otaskannoy.linechatarchiver

import android.Manifest
import android.accessibilityservice.AccessibilityServiceInfo
import android.app.Activity
import android.app.AlertDialog
import android.content.ContentResolver
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.DocumentsContract
import android.provider.Settings
import android.text.InputType
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowManager
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import io.github.otaskannoy.linechatarchiver.probe.Phase0ProbeLogger
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException

/** セッション一覧の停止理由表示を組み立てる。 */
internal fun formatSessionReason(reason: String?, detail: String?, noneLabel: String): String =
    when {
        reason == null -> noneLabel
        detail.isNullOrBlank() -> reason
        else -> "$reason ($detail)"
    }

/** 別アプリ切替で停止したセッションに補足案内を表示するかどうか。 */
internal fun shouldShowAppSwitchedHint(lastDetail: String?): Boolean = lastDetail == "app_switched"

/**
 * PDF 作成の開始直後は、サービス一覧にまだ現れないことがある。その間も作成中とみなすための記録。
 * 画面をまたいで使う。
 */
internal object StitchStartGrace {
    private const val GRACE_MS = 2_000L

    @Volatile
    private var untilMs = 0L

    val isStarting: Boolean
        get() = SystemClock.elapsedRealtime() < untilMs

    fun mark() {
        untilMs = SystemClock.elapsedRealtime() + GRACE_MS
    }

    fun clear() {
        untilMs = 0L
    }
}

/** 初期設定の案内、撮影の操作、保存済みセッションの再開・ZIP 保存・削除を行う画面。 */
class MainActivity : Activity() {

    private lateinit var serviceAlertCard: LinearLayout
    private lateinit var serviceAlertStatusView: TextView
    private lateinit var serviceStatusView: TextView
    private lateinit var probeGuideView: TextView
    private lateinit var probeButton: Button
    private lateinit var screenInfoView: TextView
    private lateinit var adbResultView: TextView
    private lateinit var logView: TextView
    private lateinit var captureStateView: TextView
    private lateinit var startButton: Button
    private lateinit var stopButton: Button
    private lateinit var maxFramesInput: EditText
    private lateinit var maxDurationInput: EditText
    private lateinit var sessionStatusView: TextView
    private lateinit var exportStatusView: TextView
    private lateinit var sessionList: LinearLayout
    private lateinit var stitchStatusView: TextView
    private lateinit var stitchCancelButton: Button
    private lateinit var stitchAdjustButton: Button
    private lateinit var lastPdfView: TextView
    private lateinit var stitchOpenButton: Button
    private lateinit var stitchShareButton: Button

    private class SessionRow(
        val summary: SessionSummary,
        val resumeButton: Button,
        val exportButton: Button,
        val pdfButton: Button,
        val deleteButton: Button,
        val resetButton: Button? = null,
    )

    /** 削除確認の表示に使う、バックグラウンドで調べた内容。 */
    private class DeleteCheck(
        val size: SessionSize,
        val lastPdf: StitchStatus?,
        val captureLastModifiedMs: Long,
        val lastPdfModifiedMs: Long,
        val pdfExists: Boolean,
    )

    private class PendingExport(
        val sessionDir: File,
        val plan: ExportPlan,
        /** 計画作成時の `capture.jsonl` の長さ。変化していたら計画は無効。 */
        val captureLength: Long,
        var partIndex: Int = 0,
    )

    private val sessionRows = mutableListOf<SessionRow>()
    private lateinit var ioExecutor: ExecutorService
    private var listGeneration = 0
    private var lastSeenState: CaptureState? = null
    private var pendingExport: PendingExport? = null
    private var exportPreparing = false
    /** このインスタンスが削除の容量計算中か、削除の完了を待っている。 */
    private var deletePreparing = false
    private var lastSeenDeleting = false
    private var stitching = false
    private var stitchedPdf: Uri? = null
    private var setupExpanded = false
    private var diagExpanded = false

    private val handler = Handler(Looper.getMainLooper())

    // サービスの接続は設定変更から遅れて届くため、表示中だけ定期的に状態を読み直す。
    private val statusTicker = object : Runnable {
        override fun run() {
            refreshServiceStatus()
            refreshStitchStatus()
            refreshCaptureControls()
            handler.postDelayed(this, STATUS_REFRESH_MS)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ioExecutor = Executors.newSingleThreadExecutor()
        setupExpanded = savedInstanceState?.getBoolean(STATE_SETUP_EXPANDED) ?: false
        diagExpanded = savedInstanceState?.getBoolean(STATE_DIAG_EXPANDED) ?: false
        setContentView(buildContentView())
        savedInstanceState?.let(::reportInterruptedExport)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putBoolean(STATE_SETUP_EXPANDED, setupExpanded)
        outState.putBoolean(STATE_DIAG_EXPANDED, diagExpanded)
        val export = pendingExport
        if (export != null || exportPreparing) {
            outState.putBoolean(STATE_EXPORT_IN_PROGRESS, true)
            outState.putInt(STATE_EXPORT_SAVED_PARTS, export?.partIndex ?: 0)
            outState.putInt(STATE_EXPORT_PART_COUNT, export?.plan?.partCount ?: 0)
        }
    }

    override fun onResume() {
        super.onResume()
        refreshScreenInfo()
        refreshLogs()
        statusTicker.run()
        refreshSessions()
    }

    override fun onPause() {
        handler.removeCallbacks(statusTicker)
        super.onPause()
    }

    override fun onDestroy() {
        ioExecutor.shutdownNow()
        super.onDestroy()
    }

    private fun buildContentView(): View {
        val padding = dp(16)
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
            // 起動直後に数値入力へフォーカスしてキーボードが開くのを防ぐ
            isFocusableInTouchMode = true
        }

        addServiceAlert(column)

        column.addHeading(R.string.section_capture)
        column.addText(getString(R.string.silent_short_guide))
        captureStateView = column.addText()
        startButton = column.addButton(R.string.start_new_capture) { startNewCapture() }
        stopButton = column.addButton(R.string.stop_capture) {
            CaptureAccessibilityService.instance?.requestPause("manual_stop")
            refreshCaptureControls()
        }

        column.addHeading(R.string.section_sessions)
        column.addText(getString(R.string.sessions_guide))
        column.addButton(R.string.refresh_sessions) { refreshSessions() }
        stitchStatusView = column.addText()
        stitchCancelButton = column.addButton(R.string.stitch_cancel) {
            if (StitchService.isRunning(this)) startService(StitchService.cancelIntent(this))
        }
        stitchAdjustButton = column.addButton(R.string.stitch_adjust) { openSeamAdjust() }
        stitchAdjustButton.visibility = View.GONE
        lastPdfView = column.addText()
        stitchOpenButton = column.addButton(R.string.stitch_open) {
            stitchedPdf?.let { openPdf(StitchService.openIntent(it)) }
        }
        stitchShareButton = column.addButton(R.string.stitch_share) {
            stitchedPdf?.let { openPdf(StitchService.shareIntent(this, it)) }
        }
        exportStatusView = column.addText()
        sessionStatusView = column.addText()
        sessionList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        column.addView(sessionList, rowParams(topMargin = 0))

        column.addHeading(R.string.section_settings)
        addSettings(column)

        addSetupSection(column)
        addDiagSection(column)

        return ScrollView(this).apply {
            clipToPadding = false
            addView(column)
            // targetSdk 35 は Android 15 以降で全画面描画になるため、システムバー分を空ける。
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
    }

    /** 未接続のときだけ、画面の一番上に案内を出す。 */
    private fun addServiceAlert(column: LinearLayout) {
        serviceAlertCard = newCard(ALERT_FILL_COLOR, ALERT_STROKE_COLOR)
        serviceAlertStatusView = serviceAlertCard.addText()
        serviceAlertCard.addText(getString(R.string.service_alert_restricted_hint))
        serviceAlertCard.addAccessibilitySettingsButton()
        column.addView(serviceAlertCard, rowParams(topMargin = 0))
    }

    private fun addSetupSection(column: LinearLayout) {
        val section = column.addCollapsible(
            R.string.setup_open,
            R.string.setup_close,
            setupExpanded,
        ) { setupExpanded = it }

        section.addHeading(R.string.section_service)
        serviceStatusView = section.addText()
        section.addAccessibilitySettingsButton()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            section.addHeading(R.string.section_restricted)
            section.addText(getString(R.string.restricted_guide))
            section.addButton(R.string.open_app_details) {
                openSettings(
                    Intent(
                        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.fromParts("package", packageName, null),
                    ),
                )
            }
        }

        section.addHeading(R.string.section_silent)
        section.addText(getString(R.string.silent_guide))
    }

    private fun addDiagSection(column: LinearLayout) {
        val section = column.addCollapsible(
            R.string.diag_open,
            R.string.diag_close,
            diagExpanded,
        ) { diagExpanded = it }

        section.addHeading(R.string.section_probe)
        probeGuideView = section.addText()
        probeButton = section.addButton(R.string.show_probe_overlay) { toggleProbeOverlay() }

        section.addHeading(R.string.section_screen)
        screenInfoView = section.addText()

        section.addHeading(R.string.section_adb)
        adbResultView = section.addText(describeAdbTestPath())
        adbResultView.setTextIsSelectable(true)
        section.addButton(R.string.write_adb_test_file) { writeAdbTestFile() }

        section.addHeading(R.string.section_logs)
        section.addButton(R.string.refresh_logs) { refreshLogs() }
        logView = section.addText().apply {
            typeface = Typeface.MONOSPACE
            textSize = LOG_TEXT_SP
            setLineSpacing(0f, LOG_LINE_SPACING_MULT)
            setTextIsSelectable(true)
        }
    }

    private fun LinearLayout.addAccessibilitySettingsButton() {
        addButton(R.string.open_accessibility_settings) {
            openSettings(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
    }

    /** 開閉ボタンと、その中身を入れるレイアウトを追加する。 */
    private fun LinearLayout.addCollapsible(
        openRes: Int,
        closeRes: Int,
        expanded: Boolean,
        onToggle: (Boolean) -> Unit,
    ): LinearLayout {
        val section = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            visibility = if (expanded) View.VISIBLE else View.GONE
        }
        lateinit var toggle: Button
        toggle = addButton(if (expanded) closeRes else openRes) {
            val open = section.visibility != View.VISIBLE
            section.visibility = if (open) View.VISIBLE else View.GONE
            toggle.setText(if (open) closeRes else openRes)
            onToggle(open)
        }
        (toggle.layoutParams as LinearLayout.LayoutParams).topMargin = dp(24)
        addView(section, rowParams(topMargin = 0))
        return section
    }

    private fun refreshServiceStatus() {
        val service = CaptureAccessibilityService.instance
        val status = getString(
            when {
                service != null -> R.string.service_status_connected
                isServiceEnabledInSettings() -> R.string.service_status_enabled_not_connected
                else -> R.string.service_status_disabled
            },
        )
        serviceStatusView.setTextIfChanged(status)
        serviceAlertStatusView.setTextIfChanged(status)
        serviceAlertCard.visibility = if (service == null) View.VISIBLE else View.GONE
        probeButton.isEnabled = service != null && service.captureState != CaptureState.CAPTURING
        probeButton.setTextIfChanged(
            getString(
                if (service?.isProbeOverlayShowing() == true) {
                    R.string.hide_probe_overlay
                } else {
                    R.string.show_probe_overlay
                },
            ),
        )
        probeGuideView.setTextIfChanged(
            getString(if (service != null) R.string.probe_ready else R.string.probe_requires_service),
        )
    }

    private fun isServiceEnabledInSettings(): Boolean =
        getSystemService(AccessibilityManager::class.java)
            .getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK)
            .any { info ->
                val serviceInfo = info.resolveInfo?.serviceInfo
                serviceInfo?.packageName == packageName &&
                    serviceInfo?.name == CaptureAccessibilityService::class.java.name
            }

    private fun toggleProbeOverlay() {
        val service = CaptureAccessibilityService.instance
        if (service == null) {
            Toast.makeText(this, R.string.probe_requires_service, Toast.LENGTH_LONG).show()
        } else if (service.isProbeOverlayShowing()) {
            service.hideProbeOverlay()
        } else {
            service.showProbeOverlay()
        }
        refreshServiceStatus()
    }

    // ---- 撮影設定・撮影操作 ----

    private fun addSettings(column: LinearLayout) {
        val prefs = RoiPrefs(this)
        column.addText(getString(R.string.max_frames_label))
        maxFramesInput = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.loadMaxFrames().toString())
            hint = getString(R.string.max_frames_label)
            styleInput()
        }
        column.addView(maxFramesInput, rowParams(topMargin = dp(4)))
        column.addText(getString(R.string.max_duration_label))
        maxDurationInput = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            setText(prefs.loadMaxDurationMinutes().toString())
            hint = getString(R.string.max_duration_label)
            styleInput()
        }
        column.addView(maxDurationInput, rowParams(topMargin = dp(4)))
        column.addText(getString(R.string.limits_guide))
        column.addButton(R.string.save_settings) { saveLimits() }

        val dimCheck = CheckBox(this).apply {
            setText(R.string.dim_screen_option)
            isChecked = prefs.loadDimScreenEnabled()
            setOnCheckedChangeListener { _, checked -> RoiPrefs(context).saveDimScreenEnabled(checked) }
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            setLineSpacing(0f, LINE_SPACING_MULT)
            minHeight = dp(MIN_CONTROL_HEIGHT_DP)
            setPadding(dp(8), dp(8), dp(8), dp(8))
        }
        column.addView(dimCheck, rowParams(topMargin = dp(4)))
    }

    private fun saveLimits() {
        val frames = RoiPrefs.parseLimit(maxFramesInput.text.toString())
        val minutes = RoiPrefs.parseLimit(maxDurationInput.text.toString(), RoiPrefs.MAX_DURATION_MINUTES_LIMIT)
        if (frames == null) maxFramesInput.error = getString(R.string.max_frames_invalid)
        if (minutes == null) {
            maxDurationInput.error =
                getString(R.string.max_duration_invalid, RoiPrefs.MAX_DURATION_MINUTES_LIMIT)
        }
        if (frames == null || minutes == null) return
        RoiPrefs(this).apply {
            saveMaxFrames(frames)
            saveMaxDurationMinutes(minutes)
        }
        toast(getString(R.string.settings_saved))
    }

    /** 撮影中か、開始・再開の操作を待っている状態。この間は別の操作を始めさせない。 */
    private fun isCaptureEngaged(): Boolean =
        when (CaptureAccessibilityService.instance?.captureState) {
            CaptureState.ADJUSTING_ROI,
            CaptureState.WAITING_RESUME,
            CaptureState.CAPTURING,
            -> true
            CaptureState.IDLE, CaptureState.PAUSED, null -> false
        }

    private fun isExportBusy(): Boolean =
        exportPreparing || pendingExport != null || exportWriting || stitching ||
            deletePreparing || deleting

    private fun refreshCaptureControls() {
        val service = CaptureAccessibilityService.instance
        val state = service?.captureState
        val capturing = state == CaptureState.CAPTURING
        captureStateView.setTextIfChanged(
            when (state) {
                null -> getString(R.string.capture_requires_service)
                CaptureState.IDLE -> getString(R.string.capture_state_idle)
                CaptureState.ADJUSTING_ROI -> getString(R.string.capture_state_adjusting)
                CaptureState.WAITING_RESUME -> getString(R.string.capture_state_waiting_resume)
                CaptureState.CAPTURING ->
                    getString(R.string.capture_state_capturing, service?.activeFrameCount ?: 0)
                CaptureState.PAUSED -> getString(R.string.capture_state_paused)
            },
        )
        val idle = !isCaptureEngaged() && !isExportBusy()
        startButton.isEnabled = service != null && idle
        stopButton.isEnabled = capturing
        stopButton.visibility = if (capturing) View.VISIBLE else View.GONE
        for (row in sessionRows) {
            row.resumeButton.isEnabled = service != null && idle
            row.exportButton.isEnabled = row.summary.isPaused && idle
            row.pdfButton.isEnabled = row.summary.isPaused && idle && StitchService.isSupported
            row.resetButton?.isEnabled = idle
            // 中断したままのセッションも削除できる
            row.deleteButton.isEnabled = SessionDeletePolicy.canDelete(
                state,
                stitching,
                exportPreparing || pendingExport != null || exportWriting || deletePreparing,
                deleting,
            )
        }
        // 作り直す前の画面が始めた削除が終わったら、一覧を読み直す
        val deleteFinished = lastSeenDeleting && !deleting
        lastSeenDeleting = deleting
        if (deleteFinished) refreshSessions()
        // 撮影の開始・停止で一覧の内容が変わるので読み直す
        if (lastSeenState != state) {
            val first = lastSeenState == null
            lastSeenState = state
            if (!first) refreshSessions()
        }
    }

    private fun startNewCapture() {
        val service = CaptureAccessibilityService.instance ?: return
        if (isCaptureEngaged() || isExportBusy()) return
        service.hideProbeOverlay()
        service.startNewSessionWithRoiOverlay()
        // 開始できなかったときは、この画面に残ってサービスの通知を見せる
        if (service.captureState != CaptureState.ADJUSTING_ROI) return
        // 撮影画像に写り込まないよう短く表示する
        toast(getString(R.string.switch_to_line), Toast.LENGTH_SHORT)
        moveTaskToBack(true)
    }

    private fun resumeCapture(sessionDir: File) {
        val service = CaptureAccessibilityService.instance ?: return
        if (isCaptureEngaged() || isExportBusy()) return
        service.resumeSession(sessionDir)
        if (service.captureState != CaptureState.WAITING_RESUME) return
        // 撮影はオーバーレイの「再開」を押すまで始まらない
        toast(getString(R.string.resume_switch_to_line), Toast.LENGTH_SHORT)
        moveTaskToBack(true)
    }

    // ---- 保存済みセッション ----

    private fun sessionsRootDir(): File =
        CaptureAccessibilityService.instance?.sessionsRootDir()
            ?: File(getExternalFilesDir(null) ?: filesDir, SESSIONS_DIR_NAME)

    private fun trashDir(): File =
        File(sessionsRootDir().parentFile ?: filesDir, SESSIONS_TRASH_DIR_NAME)

    private fun refreshSessions() {
        val generation = ++listGeneration
        val root = sessionsRootDir()
        sessionStatusView.setText(R.string.sessions_loading)
        runInBackground({ FramePersistence.listSessions(root) }) { result ->
            if (generation != listGeneration) return@runInBackground
            result.fold(
                onSuccess = { showSessions(it) },
                onFailure = {
                    sessionStatusView.text = getString(R.string.sessions_failed, it.javaClass.simpleName)
                },
            )
            purgeTrashIfIdle()
        }
    }

    /** 削除しきれなかった分を掃除する。一覧の表示を待たせないよう、表示の後に流す。 */
    private fun purgeTrashIfIdle() {
        val canPurge = SessionDeletePolicy.canDelete(
            CaptureAccessibilityService.instance?.captureState,
            stitching,
            exportPreparing || pendingExport != null || exportWriting,
            deleting,
        )
        if (!canPurge) return
        val trash = trashDir()
        // 失敗しても次の読み直しで再び試すため、結果は使わない
        runInBackground({ SessionDeleter.purgeTrash(trash) }) {}
    }

    private fun showSessions(sessions: List<SessionSummary>) {
        sessionRows.clear()
        sessionList.removeAllViews()
        sessionStatusView.text =
            if (sessions.isEmpty()) getString(R.string.sessions_empty) else ""
        for (summary in sessions) {
            val card = newCard(CARD_FILL_COLOR, CARD_STROKE_COLOR)
            sessionList.addView(card, rowParams(topMargin = dp(12)))
            card.addText(
                getString(
                    R.string.session_row,
                    summary.sessionId,
                    summary.createdAt,
                    summary.frameCount,
                    summary.lastEvent ?: getString(R.string.session_value_none),
                    formatSessionReason(
                        summary.lastReason,
                        summary.lastDetail,
                        getString(R.string.session_value_none),
                    ),
                ),
            ).setLineSpacing(0f, CARD_LINE_SPACING_MULT)
            if (shouldShowAppSwitchedHint(summary.lastDetail)) {
                card.addText(getString(R.string.session_app_switched_hint))
                    .setLineSpacing(0f, CARD_LINE_SPACING_MULT)
            }
            val resume = card.addButton(R.string.resume_session) { resumeCapture(summary.dir) }
            val pdf = card.addButton(R.string.make_pdf) { startStitch(summary.dir) }
            val hasAdjustments = try {
                File(
                    SeamAdjustmentStore.sessionWorkDir(filesDir, summary.sessionId),
                    SeamAdjustmentStore.ADJUSTMENTS_FILE,
                ).exists()
            } catch (_: IllegalArgumentException) {
                false
            }
            val reset = if (hasAdjustments) {
                card.addButton(R.string.seam_reset_adjustments) {
                    confirmResetAdjustments(summary.sessionId)
                }
            } else {
                null
            }
            val export = card.addButton(R.string.export_zip) { startExport(summary.dir) }
            val delete = card.addButton(R.string.delete_session) { confirmDelete(summary) }
            sessionRows.add(SessionRow(summary, resume, export, pdf, delete, reset))
        }
        refreshCaptureControls()
    }

    // ---- セッションの削除 ----

    /** ボタンの表示は古いことがあるため、操作のたびにいまの状態で確かめる。 */
    private fun canStartDelete(): Boolean =
        SessionDeletePolicy.canDelete(
            CaptureAccessibilityService.instance?.captureState,
            StitchService.isRunning(this) || StitchStartGrace.isStarting,
            exportPreparing || pendingExport != null || exportWriting,
            deleting,
        )

    private fun confirmDelete(summary: SessionSummary) {
        if (deletePreparing || !canStartDelete()) return
        deletePreparing = true
        val generation = listGeneration
        refreshCaptureControls()
        sessionStatusView.setText(R.string.delete_measuring)
        val root = sessionsRootDir()
        val lastPdfFile = StitchStatus.lastPdfFile(filesDir)
        val resolver = applicationContext.contentResolver
        runInBackground({
            val size = SessionDeleter.measure(root, summary.dir)
            val lastPdf = StitchStatus.read(lastPdfFile)
            // 記録があっても、利用者が PDF を削除・移動している場合がある
            val pdfExists = lastPdf?.pdfUri?.let { uriText ->
                runCatching {
                    resolver.openFileDescriptor(Uri.parse(uriText), "r")?.use { true } ?: false
                }.getOrDefault(false)
            } ?: false
            DeleteCheck(
                size = size,
                lastPdf = lastPdf,
                captureLastModifiedMs = File(summary.dir, CAPTURE_FILE_NAME).lastModified(),
                lastPdfModifiedMs = lastPdfFile.lastModified(),
                pdfExists = pdfExists,
            )
        }) { result ->
            deletePreparing = false
            sessionStatusView.text = ""
            refreshCaptureControls()
            // 一覧が読み直された場合は、古い内容で確認を出さない
            if (isFinishing || generation != listGeneration) return@runInBackground
            if (!canStartDelete()) {
                toast(getString(R.string.delete_unavailable))
                return@runInBackground
            }
            result.fold(
                onSuccess = { showDeleteDialog(summary, it) },
                onFailure = { toast(getString(R.string.delete_failed)) },
            )
        }
    }

    private fun showDeleteDialog(summary: SessionSummary, check: DeleteCheck) {
        val size = check.size
        val formatted = formatBytes(size.bytes)
        val sizeText = if (size.incomplete) {
            getString(R.string.delete_size_incomplete, formatted)
        } else {
            formatted
        }
        val pdfInfo = SessionDeletePolicy.pdfInfoFor(
            summary.dir.name,
            check.lastPdf,
            check.captureLastModifiedMs,
            check.lastPdfModifiedMs,
            check.pdfExists,
        )
        val pdfText = when (pdfInfo) {
            is SessionPdfInfo.Saved ->
                if (pdfInfo.failedSeams == 0) {
                    getString(R.string.delete_pdf_saved)
                } else {
                    getString(R.string.delete_pdf_unjoined, pdfInfo.failedSeams)
                }
            SessionPdfInfo.Outdated -> getString(R.string.delete_pdf_outdated)
            SessionPdfInfo.Unknown -> getString(R.string.delete_pdf_unknown)
        }
        val reasonText = if (summary.isPaused) {
            formatSessionReason(
                summary.lastReason,
                summary.lastDetail,
                getString(R.string.session_value_none),
            )
        } else {
            getString(R.string.delete_reason_interrupted)
        }
        val dialog = AlertDialog.Builder(this)
            .setTitle(R.string.delete_dialog_title)
            .setMessage(
                getString(
                    R.string.delete_dialog_message,
                    summary.sessionId,
                    summary.createdAt,
                    reasonText,
                    summary.frameCount,
                    sizeText,
                    pdfText,
                ),
            )
            .setPositiveButton(R.string.delete_session) { _, _ -> executeDelete(summary) }
            .setNegativeButton(R.string.delete_cancel, null)
            .show()
        styleDialogMessage(dialog)
    }

    private fun executeDelete(summary: SessionSummary) {
        if (deletePreparing || !canStartDelete()) {
            toast(getString(R.string.delete_unavailable))
            return
        }
        val root = sessionsRootDir()
        val trash = trashDir()
        val workDir = File(filesDir, StitchService.WORK_DIR_NAME)
        val appFilesDir = filesDir
        val stitchRunningAtStart = StitchService.isRunning(this)
        val appContext = applicationContext
        // タスクが始まって deleting が立つまでの間も、撮影などを始めさせない
        deletePreparing = true
        refreshCaptureControls()
        sessionStatusView.setText(R.string.delete_running)
        runInBackground<Pair<DeleteResult?, Boolean>>({
            // 未実行のまま破棄されてもフラグが残らないよう、タスク内で立てて下ろす
            deleting = true
            try {
                // タスクを待つ間に状態が変わりうるので、消す直前にもう一度確かめる
                val state = CaptureAccessibilityService.instance?.captureState
                val busy =
                    (state != null && state != CaptureState.IDLE && state != CaptureState.PAUSED) ||
                        StitchService.isRunning(appContext) ||
                        StitchStartGrace.isStarting ||
                        exportWriting
                if (busy) {
                    null to true
                } else {
                    val result = SessionDeleter.delete(root, summary.dir, trash)
                    val workCleaned =
                        if ((result == DeleteResult.DELETED || result == DeleteResult.PARTIAL) &&
                            !stitchRunningAtStart &&
                            !StitchService.isRunning(appContext)
                        ) {
                            // 片方が失敗しても、もう片方は掃除する
                            val cleanedWork = SessionDeleter.cleanDirectoryContents(workDir)
                            removeSeamData(appFilesDir, summary.dir.name) && cleanedWork
                        } else {
                            true
                        }
                    result to workCleaned
                }
            } finally {
                deleting = false
            }
        }) { outcome ->
            deletePreparing = false
            sessionStatusView.text = ""
            val message = outcome.fold(
                onSuccess = { (result, workCleaned) ->
                    when (result) {
                        DeleteResult.DELETED ->
                            if (workCleaned) R.string.delete_done else R.string.delete_done_work_left
                        DeleteResult.PARTIAL -> R.string.delete_partial
                        DeleteResult.REJECTED -> R.string.delete_rejected
                        DeleteResult.FAILED -> R.string.delete_failed
                        null -> R.string.delete_unavailable
                    }
                },
                onFailure = { R.string.delete_failed },
            )
            toast(getString(message))
            refreshCaptureControls()
            refreshSessions()
        }
    }

    /** 保存済みの継ぎ目調整（破損時も含む）だけを消し、照合キャッシュは残す。 */
    private fun confirmResetAdjustments(sessionId: String) {
        if (isCaptureEngaged() || isExportBusy() || StitchService.isRunning(this) || StitchStartGrace.isStarting) {
            toast(getString(R.string.seam_busy))
            return
        }
        val dialog = AlertDialog.Builder(this)
            .setMessage(R.string.seam_reset_confirm)
            .setPositiveButton(R.string.seam_reset_ok) { _, _ ->
                try {
                    val file = File(
                        SeamAdjustmentStore.sessionWorkDir(filesDir, sessionId),
                        SeamAdjustmentStore.ADJUSTMENTS_FILE,
                    )
                    if (!file.exists() || file.delete()) {
                        val statusFile = StitchStatus.file(filesDir)
                        val current = StitchStatus.read(statusFile)
                        if (current?.sessionId == sessionId || current?.state == StitchState.FAILED) {
                            statusFile.delete()
                            refreshStitchStatus()
                        }
                        toast(getString(R.string.seam_reset_done))
                        refreshSessions()
                    } else {
                        toast(getString(R.string.seam_reset_failed))
                    }
                } catch (_: IllegalArgumentException) {
                    toast(getString(R.string.seam_reset_failed))
                }
            }
            .setNegativeButton(R.string.seam_unjoined_cancel, null)
            .show()
        styleDialogMessage(dialog)
    }

    /** 削除したセッションの照合結果・確認画像・調整内容と、調整の案内を消す。 */
    private fun removeSeamData(appFilesDir: File, sessionId: String): Boolean {
        val statusFile = StitchStatus.file(appFilesDir)
        if (StitchStatus.read(statusFile)?.sessionId == sessionId) statusFile.delete()
        return try {
            val dir = SeamAdjustmentStore.sessionWorkDir(appFilesDir, sessionId)
            SessionDeleter.cleanDirectoryContents(dir) && (dir.delete() || !dir.exists())
        } catch (e: IllegalArgumentException) {
            false
        }
    }

    // ---- 端末内での PDF 作成 ----

    private fun startStitch(sessionDir: File) {
        if (isCaptureEngaged() || isExportBusy() || StitchService.isRunning(this)) return
        // 許可されなくても PDF は作れる（進み具合はこの画面で分かる）
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQUEST_NOTIFICATIONS)
        }
        // 前回の表示を、今回の結果と取り違えないように消す（最後に作った PDF の記録は残る）
        StitchStatus.file(filesDir).delete()
        try {
            StitchService.start(this, sessionDir)
            StitchStartGrace.mark()
        } catch (e: IllegalStateException) {
            StitchStartGrace.clear()
            toast(getString(R.string.stitch_failed, e.javaClass.simpleName))
        }
        refreshStitchStatus()
        refreshCaptureControls()
    }

    private fun openSeamAdjust() {
        if (isCaptureEngaged() || isExportBusy() || StitchService.isRunning(this)) return
        val status = StitchStatus.read(StitchStatus.file(filesDir)) ?: return
        val sessionDir = status.sessionDir ?: return
        val sessionId = status.sessionId ?: return
        SeamAdjustActivity.start(this, File(sessionDir), sessionId)
    }

    private fun refreshStitchStatus() {
        // 終了直後に古い状態を読まないよう、動作中かどうかを先に調べる
        val isRunning = StitchService.isRunning(this)
        // 排他には開始直後も含めるが、表示は実際の動作中だけにする
        stitching = isRunning || StitchStartGrace.isStarting
        val status = StitchStatus.read(StitchStatus.file(filesDir))
        val lastPdf = StitchStatus.read(StitchStatus.lastPdfFile(filesDir))
        stitchedPdf = lastPdf?.pdfUri?.let(Uri::parse)
        stitchStatusView.setTextIfChanged(
            when {
                !StitchService.isSupported -> getString(R.string.stitch_unsupported)
                isRunning -> getString(R.string.stitch_progress, status?.percent ?: 0)
                status == null -> ""
                status.state == StitchState.RUNNING -> getString(R.string.stitch_interrupted)
                else -> StitchService.describe(this, status)
            },
        )
        stitchCancelButton.visibility = if (isRunning) View.VISIBLE else View.GONE
        val needsAdjustment = !isRunning && status?.state == StitchState.NEEDS_ADJUSTMENT &&
            status.sessionDir != null && status.sessionId != null
        stitchAdjustButton.visibility = if (needsAdjustment) View.VISIBLE else View.GONE
        val resultVisibility = if (stitchedPdf != null) View.VISIBLE else View.GONE
        lastPdfView.setTextIfChanged(getString(R.string.stitch_last_pdf, lastPdf?.fileName.orEmpty()))
        lastPdfView.visibility = resultVisibility
        stitchOpenButton.visibility = resultVisibility
        stitchShareButton.visibility = resultVisibility
    }

    private fun openPdf(intent: Intent) {
        try {
            startActivity(intent)
        } catch (e: Exception) {
            toast(getString(R.string.stitch_open_failed))
        }
    }

    // ---- SAF への ZIP 保存 ----

    private fun startExport(sessionDir: File) {
        if (isCaptureEngaged()) {
            toast(getString(R.string.export_while_capturing))
            return
        }
        if (isExportBusy()) return
        exportPreparing = true
        refreshCaptureControls()
        runInBackground({
            // 未実行のまま破棄されてもフラグが残らないよう、タスク内で立てて下ろす
            exportWriting = true
            try {
                val captureLength = captureLength(sessionDir)
                check(isPausedOnDisk(sessionDir)) { "session is not paused" }
                PendingExport(sessionDir, ZipExporter.buildPlan(sessionDir), captureLength)
            } finally {
                exportWriting = false
            }
        }) { result ->
            exportPreparing = false
            result.fold(
                onSuccess = {
                    pendingExport = it
                    launchExportPicker()
                },
                onFailure = { finishExport(getString(R.string.export_prepare_failed)) },
            )
        }
    }

    private fun launchExportPicker() {
        val export = pendingExport ?: return
        if (isCaptureEngaged()) {
            finishExport(getString(R.string.export_while_capturing))
            return
        }
        val part = export.plan.parts[export.partIndex]
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/zip"
            putExtra(Intent.EXTRA_TITLE, part.zipFileName)
        }
        refreshCaptureControls()
        try {
            startActivityForResult(intent, REQUEST_EXPORT)
        } catch (e: Exception) {
            finishExport(getString(R.string.export_picker_failed))
        }
    }

    @Deprecated("AndroidX を使わないため、Activity の結果受け取りを使う")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_EXPORT) return
        val uri = if (resultCode == RESULT_OK) data?.data else null
        val export = pendingExport
        if (export == null) {
            // 画面の作り直しで途中状態が失われた。作られた空ファイルは残さない。
            if (uri != null) deleteDocumentAsync(uri)
            toast(getString(R.string.export_state_lost))
            return
        }
        if (uri == null) {
            finishExport(getString(R.string.export_cancelled, export.partIndex, export.plan.partCount))
            return
        }
        if (isCaptureEngaged()) {
            deleteDocumentAsync(uri)
            finishExport(getString(R.string.export_while_capturing))
            return
        }
        writeExportPart(export, uri)
    }

    private fun writeExportPart(export: PendingExport, uri: Uri) {
        val part = export.plan.parts[export.partIndex]
        val resolver = applicationContext.contentResolver
        exportStatusView.text =
            getString(R.string.export_writing, part.partNumber, export.plan.partCount)
        runInBackground({
            exportWriting = true
            var completed = false
            try {
                check(isUnchanged(export)) { "session changed" }
                val stream = openOutputStreamForWrite(resolver, uri)
                stream.use { ZipExporter.writePartToStream(export.sessionDir, part, export.plan, it) }
                check(isUnchanged(export)) { "session changed" }
                completed = true
            } finally {
                // Error を含むどの失敗でも、中途半端なファイルを完成品と取り違えないように消す
                try {
                    if (!completed) deleteDocument(uri)
                } finally {
                    exportWriting = false
                }
            }
            Unit
        }) { result ->
            result.fold(
                onSuccess = { onPartSaved(export) },
                onFailure = {
                    finishExport(getString(R.string.export_failed, it.javaClass.simpleName))
                },
            )
        }
    }

    private fun openOutputStreamForWrite(resolver: ContentResolver, uri: Uri): OutputStream {
        // Android 10+ の一部プロバイダは "w" で切り詰めないため "wt" を優先し、
        // 非対応プロバイダで例外になったときのみ "w" へフォールバックする。
        val stream = try {
            resolver.openOutputStream(uri, "wt")
        } catch (e: IllegalArgumentException) {
            resolver.openOutputStream(uri, "w")
        } catch (e: UnsupportedOperationException) {
            resolver.openOutputStream(uri, "w")
        }
        return stream ?: throw IOException("no output stream")
    }

    private fun onPartSaved(export: PendingExport) {
        val count = export.plan.partCount
        val saved = export.partIndex + 1
        val message = getString(R.string.export_saved, saved, count)
        if (saved >= count) {
            finishExport(message)
            return
        }
        toast(message)
        exportStatusView.text = message
        export.partIndex = saved
        if (isFinishing) return
        val dialog = AlertDialog.Builder(this)
            .setMessage(getString(R.string.export_next_part, saved + 1, count))
            .setCancelable(false)
            .setPositiveButton(R.string.export_next) { _, _ -> launchExportPicker() }
            .setNegativeButton(R.string.export_abort) { _, _ ->
                finishExport(getString(R.string.export_cancelled, saved, count))
            }
            .show()
        styleDialogMessage(dialog)
    }

    private fun finishExport(message: String) {
        pendingExport = null
        toast(message)
        exportStatusView.text = message
        refreshCaptureControls()
    }

    /** 画面の作り直しで分割保存の進行状態が失われたことを伝える。 */
    private fun reportInterruptedExport(state: Bundle) {
        if (!state.getBoolean(STATE_EXPORT_IN_PROGRESS)) return
        val total = state.getInt(STATE_EXPORT_PART_COUNT)
        var message = getString(R.string.export_interrupted)
        if (total > 0) {
            val saved = state.getInt(STATE_EXPORT_SAVED_PARTS)
            message += getString(R.string.export_interrupted_progress, saved, total)
        }
        exportStatusView.text = message
        toast(message)
    }

    private fun captureLength(sessionDir: File): Long = File(sessionDir, CAPTURE_FILE_NAME).length()

    private fun isPausedOnDisk(sessionDir: File): Boolean {
        val parent = sessionDir.parentFile ?: return false
        return FramePersistence.listSessions(parent).any { it.dir.name == sessionDir.name && it.isPaused }
    }

    /** 分割の途中で撮影が再開されると、パート間で内容が食い違うため検出する。 */
    private fun isUnchanged(export: PendingExport): Boolean =
        !isCaptureEngaged() &&
            isPausedOnDisk(export.sessionDir) &&
            captureLength(export.sessionDir) == export.captureLength

    private fun deleteDocumentAsync(uri: Uri) {
        try {
            ioExecutor.execute { deleteDocument(uri) }
        } catch (e: RejectedExecutionException) {
            // 画面破棄直後で実行できない場合は破棄完了とみなす。
        }
    }

    private fun deleteDocument(uri: Uri) {
        try {
            DocumentsContract.deleteDocument(applicationContext.contentResolver, uri)
        } catch (e: Exception) {
            // 保存先が削除に対応していない場合は、利用者に消してもらう
            handler.post { toast(getString(R.string.export_delete_failed)) }
        }
    }

    /** [work] を別スレッドで実行し、画面が残っていれば結果をメインスレッドで受け取る。 */
    private fun <T> runInBackground(work: () -> T, onDone: (Result<T>) -> Unit) {
        ioExecutor.execute {
            val result = runCatching(work)
            runOnUiThread {
                if (!isDestroyed) onDone(result)
            }
        }
    }

    private fun toast(message: String, duration: Int = Toast.LENGTH_LONG) {
        Toast.makeText(applicationContext, message, duration).show()
    }

    // ---- 画面情報・診断 ----

    private fun refreshScreenInfo() {
        // スクリーンショットと同じ画面全体の解像度を使う（ウィンドウ領域ではない）。
        val bounds = getSystemService(WindowManager::class.java).maximumWindowMetrics.bounds
        val baseRoi = RoiPrefs(this).computeCurrentBaseRoi(bounds.width(), bounds.height())
        val captureRoi = RoiPrefs.computeCaptureRoi(baseRoi, bounds.height())
        screenInfoView.text = getString(
            R.string.screen_info,
            bounds.width(),
            bounds.height(),
            resources.configuration.densityDpi,
            formatRoi(baseRoi),
            formatRoi(captureRoi),
            RoiPrefs.computePlannedDy(baseRoi),
        )
    }

    private fun formatRoi(roi: RoiRect): String =
        getString(
            R.string.roi_format,
            roi.left,
            roi.right,
            roi.top,
            roi.bottom,
            roi.width,
            roi.height,
        )

    private fun adbTestFile(): File? = getExternalFilesDir(null)?.let { File(it, ADB_TEST_FILE_NAME) }

    private fun describeAdbTestPath(): String =
        adbTestFile()?.let { getString(R.string.adb_test_path, it.absolutePath) }
            ?: getString(R.string.external_dir_unavailable)

    private fun writeAdbTestFile() {
        val file = adbTestFile()
        adbResultView.text = if (file == null) {
            getString(R.string.external_dir_unavailable)
        } else {
            try {
                file.writeText(ADB_TEST_CONTENT)
                getString(R.string.adb_test_written, file.length(), file.absolutePath)
            } catch (e: IOException) {
                getString(R.string.adb_test_failed, e.javaClass.simpleName)
            }
        }
    }

    private fun refreshLogs() {
        logView.text = Phase0ProbeLogger.recentLines()
            .joinToString("\n")
            .ifEmpty { getString(R.string.logs_empty) }
    }

    private fun openSettings(intent: Intent) {
        try {
            startActivity(intent)
        } catch (e: Exception) {
            // 画面がない場合のほか、端末側の制限で SecurityException になる場合もある。
            Toast.makeText(this, R.string.settings_open_failed, Toast.LENGTH_LONG).show()
        }
    }

    private fun LinearLayout.addHeading(textRes: Int) {
        val view = TextView(context).apply {
            setText(textRes)
            textSize = HEADING_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            typeface = Typeface.DEFAULT_BOLD
            isAccessibilityHeading = true
        }
        addView(view, rowParams(topMargin = dp(24)))
    }

    private fun LinearLayout.addText(content: CharSequence = ""): TextView {
        val view = TextView(context).apply {
            text = content
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            setLineSpacing(0f, LINE_SPACING_MULT)
        }
        addView(view, rowParams(topMargin = dp(6)))
        return view
    }

    private fun LinearLayout.addButton(textRes: Int, onClick: () -> Unit): Button {
        val view = Button(context).apply {
            setText(textRes)
            isAllCaps = false
            textSize = BODY_TEXT_SP
            minHeight = dp(MIN_CONTROL_HEIGHT_DP)
            setPadding(dp(16), dp(12), dp(16), dp(12))
            setOnClickListener { onClick() }
        }
        addView(view, rowParams(topMargin = dp(8)))
        return view
    }

    /** 枠と背景の付いた縦並びのレイアウト。 */
    private fun newCard(fillColor: Int, strokeColor: Int): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = GradientDrawable().apply {
                setColor(fillColor)
                setStroke(dp(1), strokeColor)
                cornerRadius = dp(8).toFloat()
            }
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }

    private fun EditText.styleInput() {
        textSize = BODY_TEXT_SP
        setTextColor(TEXT_COLOR_PRIMARY)
        minHeight = dp(MIN_CONTROL_HEIGHT_DP)
    }

    /** ダイアログの本文はビューが表示後に取れるため、`show()` の直後に呼ぶ。 */
    private fun styleDialogMessage(dialog: AlertDialog) {
        dialog.findViewById<TextView>(android.R.id.message)?.apply {
            textSize = BODY_TEXT_SP
            setTextColor(TEXT_COLOR_PRIMARY)
            setLineSpacing(0f, LINE_SPACING_MULT)
        }
    }

    private fun rowParams(topMargin: Int): LinearLayout.LayoutParams =
        LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
        ).also { it.topMargin = topMargin }

    private fun TextView.setTextIfChanged(value: String) {
        if (text.toString() != value) text = value
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private companion object {
        /** ZIP の準備・書き込み中。画面が作り直されても撮影を始めさせないよう、インスタンス外に持つ。 */
        @Volatile
        var exportWriting = false

        /** セッションの削除中。画面が作り直されても他の操作を始めさせないよう、インスタンス外に持つ。 */
        @Volatile
        var deleting = false

        const val TEXT_COLOR_PRIMARY = 0xFF111111.toInt()
        const val CARD_FILL_COLOR = 0xFFF6F6F6.toInt()
        const val CARD_STROKE_COLOR = 0xFFCCCCCC.toInt()
        const val ALERT_FILL_COLOR = 0xFFFFF3E0.toInt()
        const val ALERT_STROKE_COLOR = 0xFFE65100.toInt()
        const val HEADING_TEXT_SP = 22f
        const val BODY_TEXT_SP = 17f
        const val LOG_TEXT_SP = 14f
        const val LINE_SPACING_MULT = 1.3f
        const val CARD_LINE_SPACING_MULT = 1.35f
        const val LOG_LINE_SPACING_MULT = 1.25f
        const val MIN_CONTROL_HEIGHT_DP = 52
        const val STATE_SETUP_EXPANDED = "setupExpanded"
        const val STATE_DIAG_EXPANDED = "diagExpanded"

        const val STATUS_REFRESH_MS = 1_000L
        const val REQUEST_EXPORT = 1001
        const val REQUEST_NOTIFICATIONS = 1002
        const val STATE_EXPORT_IN_PROGRESS = "exportInProgress"
        const val STATE_EXPORT_SAVED_PARTS = "exportSavedParts"
        const val STATE_EXPORT_PART_COUNT = "exportPartCount"
        const val SESSIONS_DIR_NAME = "sessions"
        const val SESSIONS_TRASH_DIR_NAME = "sessions_trash"
        const val CAPTURE_FILE_NAME = "capture.jsonl"
        const val ADB_TEST_FILE_NAME = "probe_adb_test.txt"
        const val ADB_TEST_CONTENT =
            "line-chat-archiver P0-4 adb pull test\nThis file contains synthetic text only.\n"
    }
}
