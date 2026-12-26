package io.github.otaskannoy.linechatarchiver

/** 削除確認で表示する、セッションの PDF 保存状況。 */
sealed class SessionPdfInfo {
    data class Saved(val failedSeams: Int) : SessionPdfInfo()

    /** 保存済み PDF はあるが、その後の撮影が含まれていないおそれがある。 */
    object Outdated : SessionPdfInfo()
    object Unknown : SessionPdfInfo()
}

/** セッション削除の可否と、削除確認ダイアログで表示する PDF 保存状況を判定する。 */
object SessionDeletePolicy {
    /**
     * 撮影中・開始/再開待機中・結合処理中・ZIP 保存中・別セッション削除中のいずれでもなければ `true`。
     * サービス未接続（`state == null`）やクラッシュ中断セッションも削除可能とする。
     */
    fun canDelete(
        state: CaptureState?,
        stitching: Boolean,
        exportBusy: Boolean,
        deleting: Boolean,
    ): Boolean =
        (state == null || state == CaptureState.IDLE || state == CaptureState.PAUSED) &&
            !stitching && !exportBusy && !deleting

    /**
     * `stitch_last_pdf.json` が指定セッション由来の保存済み PDF を指していれば `Saved(failedSeams)`、
     * そのうち撮影より後に作られたと確認できないものは `Outdated` を返す。
     * それ以外と、PDF が存在しない（[pdfExists] が `false`）場合は `Unknown`。
     */
    fun pdfInfoFor(
        sessionDirName: String,
        lastPdf: StitchStatus?,
        captureLastModifiedMs: Long? = null,
        lastPdfModifiedMs: Long? = null,
        pdfExists: Boolean = true,
    ): SessionPdfInfo {
        if (!pdfExists || sessionDirName.isBlank() || lastPdf == null ||
            lastPdf.fileName.isNullOrBlank() || lastPdf.pdfUri.isNullOrBlank()
        ) {
            return SessionPdfInfo.Unknown
        }
        val normalName = StitchStatus.pdfFileName(sessionDirName, 0)
        val unjoinedName = StitchStatus.pdfFileName(sessionDirName, 1)
        if (lastPdf.fileName != normalName && lastPdf.fileName != unjoinedName) {
            return SessionPdfInfo.Unknown
        }
        // 作成時刻が不明・同時刻・撮影のほうが新しい場合は警告側へ倒す。
        val outdated = captureLastModifiedMs == null || lastPdfModifiedMs == null ||
            captureLastModifiedMs <= 0L || lastPdfModifiedMs <= 0L ||
            captureLastModifiedMs >= lastPdfModifiedMs
        return if (outdated) {
            SessionPdfInfo.Outdated
        } else {
            SessionPdfInfo.Saved(lastPdf.failedSeams)
        }
    }
}
