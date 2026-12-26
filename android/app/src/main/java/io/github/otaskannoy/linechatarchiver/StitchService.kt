package io.github.otaskannoy.linechatarchiver

import android.app.ActivityManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.ClipData
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.MediaStore
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.io.IOException
import kotlin.concurrent.thread
import org.json.JSONObject

/**
 * 一時停止中のセッションを端末内で結合し、PDF をダウンロードフォルダへ保存する（Issue #16）。
 *
 * メモリ不足や異常終了で撮影サービスを巻き込まないよう、別プロセス `:stitch` で動く。
 * セッションは読み取るだけで、途中の生成物はアプリ専用領域の `stitch_work/` に置いて最後に消す。
 * 照合結果と継ぎ目の調整内容は、再実行で使えるよう `stitch_sessions/<sessionId>/` に残す（Issue #35）。
 */
class StitchService : Service() {

    /** 中断の理由。null なら続ける。別スレッドから書かれる。 */
    @Volatile
    private var stopMessage: Int? = null
    /** 作成中のスレッド。[lastStartId] とともにメインスレッドだけで読み書きする。 */
    private var worker: Thread? = null
    private var lastStartId = 0
    private val mainHandler = Handler(Looper.getMainLooper())
    private lateinit var notifications: NotificationManager

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        notifications = getSystemService(NotificationManager::class.java)
        notifications.createNotificationChannel(
            NotificationChannel(CHANNEL_ID, getString(R.string.stitch_channel), NotificationManager.IMPORTANCE_LOW),
        )
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        lastStartId = startId
        if (intent?.action == ACTION_CANCEL) {
            if (worker == null) stopSelf(startId) else stopMessage = R.string.stitch_cancelled
            return START_NOT_STICKY
        }
        try {
            startForeground(
                NOTIFICATION_PROGRESS,
                progressNotification(StitchStatus(StitchState.RUNNING)),
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROCESSING,
            )
        } catch (e: IllegalStateException) {
            // 1 日あたりの実行時間を使い切っていると開始できない
            if (worker == null) {
                saveStatus(StitchStatus(StitchState.FAILED, message = getString(R.string.stitch_timeout)))
                stopSelf(startId)
            }
            return START_NOT_STICKY
        }
        val sessionDir = intent?.getStringExtra(EXTRA_SESSION_DIR)?.let(::File)
        if (worker != null) return START_NOT_STICKY
        if (sessionDir == null) {
            stopSelf(startId)
            return START_NOT_STICKY
        }
        val mode = intent?.getStringExtra(EXTRA_MODE)
            ?.takeIf { it == MODE_PDF_ALLOW_UNJOINED }
            ?: MODE_CHECK_THEN_PDF
        notifications.cancel(NOTIFICATION_RESULT)
        worker = thread(name = "stitch") { runJob(sessionDir, mode) }
        return START_NOT_STICKY
    }

    /** 1 日あたりの実行時間の上限に達した。すぐに止めないとシステムに強制終了される。 */
    override fun onTimeout(startId: Int, fgsType: Int) {
        stopMessage = R.string.stitch_timeout
        saveStatus(StitchStatus(StitchState.FAILED, message = getString(R.string.stitch_timeout)))
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        // 作成中にサービスだけが破棄されたら、残ったスレッドも止める
        if (worker != null && stopMessage == null) stopMessage = R.string.stitch_cancelled
        super.onDestroy()
    }

    private fun runJob(sessionDir: File, mode: String) {
        val workDir = File(filesDir, WORK_DIR_NAME)
        val wakeLock = getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "LineChatArchiver:stitch")
        wakeLock.acquire(WAKE_LOCK_LIMIT_MS)
        val status = try {
            saveStatus(StitchStatus(StitchState.RUNNING))
            workDir.deleteRecursively()
            if (!workDir.mkdirs()) throw IOException("cannot create work directory")
            stitch(sessionDir, workDir, mode)
        } catch (e: Exception) {
            // 例外の文面にはパスが入りうるため、種類だけを残す
            Log.e(TAG, "Stitching failed: ${e.javaClass.simpleName}")
            StitchStatus(StitchState.FAILED, message = getString(R.string.stitch_failed, e.javaClass.simpleName))
        } finally {
            workDir.deleteRecursively()
            wakeLock.release()
        }
        saveStatus(status)
        mainHandler.post {
            // 終了処理と次の開始が重なっても、次の作成を取りこぼしたり止めたりしないようにする
            worker = null
            stopMessage = null
            stopForeground(STOP_FOREGROUND_REMOVE)
            notifications.notify(NOTIFICATION_RESULT, resultNotification(status))
            stopSelf(lastStartId)
        }
    }

    private fun stitch(sessionDir: File, workDir: File, mode: String): StitchStatus {
        val parent = sessionDir.parentFile
        val paused = parent != null &&
            FramePersistence.listSessions(parent).any { it.dir.name == sessionDir.name && it.isPaused }
        check(paused) { "session is not paused" }

        if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
        val sessionWorkDir = SeamAdjustmentStore.sessionWorkDir(filesDir, sessionDir.name)
        val json = JSONObject(
            Python.getInstance().getModule("stitch_job")
                .callAttr(
                    "run_with_mode",
                    sessionDir.path,
                    File(workDir, "output.pdf").path,
                    sessionWorkDir.path,
                    mode,
                    Listener(),
                )
                .toString(),
        )
        return when (json.getString("result")) {
            "cancelled" -> stoppedStatus()
            "needs_adjustment" -> StitchStatus(
                StitchState.NEEDS_ADJUSTMENT,
                sessionId = sessionDir.name,
                sessionDir = sessionDir.path,
                failedSeams = json.getInt("failed"),
            )
            "ok" -> {
                val failed = json.getInt("failed")
                if (failed == 0) {
                    // 確認用の画像だけを消す。照合結果と調整内容は次の作成で使う
                    SessionDeleter.cleanDirectoryContents(
                        File(sessionWorkDir, SeamAdjustmentStore.SEAMS_DIR_NAME),
                    )
                }
                val name = StitchStatus.pdfFileName(sessionDir.name, failed)
                val uri = saveToDownloads(File(json.getString("pdf")), name)
                if (uri == null) {
                    stoppedStatus()
                } else {
                    StitchStatus(
                        StitchState.DONE,
                        pdfUri = uri.toString(),
                        fileName = name,
                        pages = json.getInt("pages"),
                        failedSeams = failed,
                    )
                }
            }
            else -> StitchStatus(
                StitchState.FAILED,
                message = getString(R.string.stitch_failed, json.optString("message")),
            )
        }
    }

    private fun stoppedStatus(): StitchStatus {
        val reason = stopMessage ?: R.string.stitch_cancelled
        val state = if (reason == R.string.stitch_cancelled) StitchState.CANCELLED else StitchState.FAILED
        return StitchStatus(state, message = getString(reason))
    }

    /** ダウンロードフォルダへ保存する。途中で止められたら null。書きかけのファイルは残さない。 */
    private fun saveToDownloads(pdf: File, name: String): Uri? {
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(MediaStore.MediaColumns.MIME_TYPE, PDF_MIME_TYPE)
            put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            ?: throw IOException("cannot create the file")
        var saved = false
        try {
            val output = contentResolver.openOutputStream(uri) ?: throw IOException("no output stream")
            output.use { out ->
                pdf.inputStream().use { input ->
                    val buffer = ByteArray(COPY_BUFFER_BYTES)
                    while (true) {
                        if (stopMessage != null) return null
                        val count = input.read(buffer)
                        if (count < 0) break
                        out.write(buffer, 0, count)
                    }
                }
            }
            val ready = ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }
            if (contentResolver.update(uri, ready, null, null) != 1) throw IOException("cannot publish the file")
            saved = true
            return uri
        } finally {
            if (!saved) contentResolver.delete(uri, null, null)
        }
    }

    /** Python から呼ばれる。false を返すと結合を中断する。 */
    inner class Listener {
        private val power = getSystemService(PowerManager::class.java)
        private var lastSavedAt = 0L

        fun onProgress(phase: String, done: Int, total: Int): Boolean {
            if (stopMessage != null) return false
            val now = SystemClock.elapsedRealtime()
            if (now - lastSavedAt >= PROGRESS_INTERVAL_MS) {
                lastSavedAt = now
                if (power.currentThermalStatus >= PowerManager.THERMAL_STATUS_SEVERE) {
                    stopMessage = R.string.stitch_too_hot
                    return false
                }
                val status = StitchStatus(StitchState.RUNNING, phase, done, total)
                saveStatus(status)
                notifications.notify(NOTIFICATION_PROGRESS, progressNotification(status))
            }
            return true
        }
    }

    private fun saveStatus(status: StitchStatus) {
        try {
            StitchStatus.save(filesDir, status)
        } catch (e: IOException) {
            Log.w(TAG, "Failed to save status")
        }
    }

    // ---- 通知 ----

    private fun progressNotification(status: StitchStatus): Notification =
        notification()
            .setContentTitle(getString(R.string.stitch_running))
            .setContentText(getString(R.string.stitch_percent, status.percent))
            .setProgress(100, status.percent, status.total == 0)
            .setOngoing(true)
            .addAction(
                action(
                    R.string.stitch_cancel,
                    PendingIntent.getService(
                        this, 0, cancelIntent(this), PendingIntent.FLAG_IMMUTABLE,
                    ),
                ),
            )
            .build()

    private fun resultNotification(status: StitchStatus): Notification {
        val builder = notification()
            .setContentTitle(describe(this, status))
            .setAutoCancel(true)
        if (status.pdfUri != null) {
            builder.setContentText(status.fileName).addAction(
                action(
                    R.string.stitch_share,
                    PendingIntent.getActivity(
                        this, 1, shareIntent(this, Uri.parse(status.pdfUri)),
                        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
                    ),
                ),
            )
        }
        return builder.build()
    }

    private fun notification() = Notification.Builder(this, CHANNEL_ID)
        .setSmallIcon(android.R.drawable.stat_sys_download_done)
        .setOnlyAlertOnce(true)
        .setContentIntent(
            PendingIntent.getActivity(
                this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
            ),
        )

    private fun action(textRes: Int, intent: PendingIntent) =
        Notification.Action.Builder(null as Icon?, getString(textRes), intent).build()

    companion object {
        private const val TAG = "LcaStitch"
        private const val CHANNEL_ID = "stitch"
        private const val NOTIFICATION_PROGRESS = 1
        private const val NOTIFICATION_RESULT = 2
        private const val ACTION_CANCEL = "cancel"
        private const val EXTRA_SESSION_DIR = "sessionDir"
        private const val EXTRA_MODE = "mode"
        /** 継ぎ目を先に確かめ、すべてつながるときだけ PDF を作る。 */
        const val MODE_CHECK_THEN_PDF = "check_then_pdf"
        /** つながらない箇所に区切り帯を入れて PDF を作る。 */
        const val MODE_PDF_ALLOW_UNJOINED = "pdf_allow_unjoined"
        internal const val WORK_DIR_NAME = "stitch_work"
        private const val PDF_MIME_TYPE = "application/pdf"
        private const val PROGRESS_INTERVAL_MS = 1_000L
        private const val COPY_BUFFER_BYTES = 1 shl 20
        private const val WAKE_LOCK_LIMIT_MS = 6 * 60 * 60 * 1_000L

        /** `mediaProcessing` 種別のサービスは Android 15 以降でしか使えない。 */
        val isSupported: Boolean
            get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.VANILLA_ICE_CREAM

        fun start(context: Context, sessionDir: File, mode: String = MODE_CHECK_THEN_PDF) {
            context.startForegroundService(
                Intent(context, StitchService::class.java)
                    .putExtra(EXTRA_SESSION_DIR, sessionDir.path)
                    .putExtra(EXTRA_MODE, mode),
            )
        }

        fun cancelIntent(context: Context): Intent =
            Intent(context, StitchService::class.java).setAction(ACTION_CANCEL)

        /** 別プロセスの異常終了も分かるよう、システムに問い合わせる（自アプリの分だけが返る）。 */
        @Suppress("DEPRECATION")
        fun isRunning(context: Context): Boolean =
            context.getSystemService(ActivityManager::class.java)
                .getRunningServices(Int.MAX_VALUE)
                .any { it.service.className == StitchService::class.java.name }

        fun shareIntent(context: Context, uri: Uri): Intent {
            val send = Intent(Intent.ACTION_SEND)
                .setType(PDF_MIME_TYPE)
                .putExtra(Intent.EXTRA_STREAM, uri)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            send.clipData = ClipData.newUri(context.contentResolver, "PDF", uri)
            return Intent.createChooser(send, context.getString(R.string.stitch_share))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }

        fun openIntent(uri: Uri): Intent =
            Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, PDF_MIME_TYPE)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

        fun describe(context: Context, status: StitchStatus): String = when (status.state) {
            StitchState.RUNNING -> context.getString(R.string.stitch_progress, status.percent)
            StitchState.DONE ->
                if (status.failedSeams == 0) {
                    context.getString(R.string.stitch_done, status.pages)
                } else {
                    context.getString(R.string.stitch_done_unjoined, status.pages, status.failedSeams)
                }
            StitchState.CANCELLED, StitchState.FAILED -> status.message
            StitchState.NEEDS_ADJUSTMENT ->
                context.getString(R.string.stitch_needs_adjustment, status.failedSeams)
        }
    }
}
