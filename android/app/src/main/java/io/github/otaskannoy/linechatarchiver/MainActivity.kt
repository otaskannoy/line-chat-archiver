package io.github.otaskannoy.linechatarchiver

import android.accessibilityservice.AccessibilityServiceInfo
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Typeface
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowManager
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import io.github.otaskannoy.linechatarchiver.probe.Phase0ProbeLogger
import java.io.File
import java.io.IOException

/** 初期設定の案内と Phase 0 計測の入口となる画面。 */
class MainActivity : Activity() {

    private lateinit var serviceStatusView: TextView
    private lateinit var probeGuideView: TextView
    private lateinit var probeButton: Button
    private lateinit var screenInfoView: TextView
    private lateinit var adbResultView: TextView
    private lateinit var logView: TextView

    private val handler = Handler(Looper.getMainLooper())

    // サービスの接続は設定変更から遅れて届くため、表示中だけ定期的に状態を読み直す。
    private val statusTicker = object : Runnable {
        override fun run() {
            refreshServiceStatus()
            handler.postDelayed(this, STATUS_REFRESH_MS)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(buildContentView())
    }

    override fun onResume() {
        super.onResume()
        refreshScreenInfo()
        refreshLogs()
        statusTicker.run()
    }

    override fun onPause() {
        handler.removeCallbacks(statusTicker)
        super.onPause()
    }

    private fun buildContentView(): View {
        val padding = dp(16)
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
        }

        column.addHeading(R.string.section_service)
        serviceStatusView = column.addText()
        column.addButton(R.string.open_accessibility_settings) {
            openSettings(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            column.addHeading(R.string.section_restricted)
            column.addText(getString(R.string.restricted_guide))
            column.addButton(R.string.open_app_details) {
                openSettings(
                    Intent(
                        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.fromParts("package", packageName, null),
                    ),
                )
            }
        }

        column.addHeading(R.string.section_silent)
        column.addText(getString(R.string.silent_guide))

        column.addHeading(R.string.section_probe)
        probeGuideView = column.addText()
        probeButton = column.addButton(R.string.show_probe_overlay) { toggleProbeOverlay() }

        column.addHeading(R.string.section_screen)
        screenInfoView = column.addText()

        column.addHeading(R.string.section_adb)
        adbResultView = column.addText(describeAdbTestPath())
        adbResultView.setTextIsSelectable(true)
        column.addButton(R.string.write_adb_test_file) { writeAdbTestFile() }

        column.addHeading(R.string.section_logs)
        column.addButton(R.string.refresh_logs) { refreshLogs() }
        logView = column.addText().apply {
            typeface = Typeface.MONOSPACE
            textSize = 11f
            setTextIsSelectable(true)
        }

        return ScrollView(this).apply {
            clipToPadding = false
            addView(column)
            // targetSdk 35 は Android 15 以降で全画面描画になるため、システムバー分を空ける。
            setOnApplyWindowInsetsListener { view, insets ->
                val bars = insets.getInsets(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout(),
                )
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
                insets
            }
        }
    }

    private fun refreshServiceStatus() {
        val service = CaptureAccessibilityService.instance
        serviceStatusView.setTextIfChanged(
            getString(
                when {
                    service != null -> R.string.service_status_connected
                    isServiceEnabledInSettings() -> R.string.service_status_enabled_not_connected
                    else -> R.string.service_status_disabled
                },
            ),
        )
        probeButton.isEnabled = service != null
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
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, R.string.settings_open_failed, Toast.LENGTH_LONG).show()
        }
    }

    private fun LinearLayout.addHeading(textRes: Int) {
        val view = TextView(context).apply {
            setText(textRes)
            textSize = 18f
            typeface = Typeface.DEFAULT_BOLD
            isAccessibilityHeading = true
        }
        addView(view, rowParams(topMargin = dp(20)))
    }

    private fun LinearLayout.addText(content: CharSequence = ""): TextView {
        val view = TextView(context).apply {
            text = content
            textSize = 14f
        }
        addView(view, rowParams(topMargin = dp(4)))
        return view
    }

    private fun LinearLayout.addButton(textRes: Int, onClick: () -> Unit): Button {
        val view = Button(context).apply {
            setText(textRes)
            isAllCaps = false
            setOnClickListener { onClick() }
        }
        addView(view, rowParams(topMargin = dp(4)))
        return view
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
        const val STATUS_REFRESH_MS = 1_000L
        const val ADB_TEST_FILE_NAME = "probe_adb_test.txt"
        const val ADB_TEST_CONTENT =
            "line-chat-archiver P0-4 adb pull test\nThis file contains synthetic text only.\n"
    }
}
