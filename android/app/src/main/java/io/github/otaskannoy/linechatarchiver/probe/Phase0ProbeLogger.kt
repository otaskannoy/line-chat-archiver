package io.github.otaskannoy.linechatarchiver.probe

import android.util.Log
import org.json.JSONObject

/** Phase 0 の構造化ログ。トーク本文・個人情報・端末識別子を渡さないこと。 */
object Phase0ProbeLogger {

    const val TAG = "Phase0Probe"

    private const val MAX_LINES = 200
    private val buffer = ArrayDeque<String>()

    fun formatEntry(probeId: String, event: String, fields: Map<String, Any?> = emptyMap()): String {
        val json = JSONObject()
        for ((key, value) in fields) {
            // JSONObject は NaN / Infinity を受け付けないため null にする
            val nonFinite = (value is Double && !value.isFinite()) || (value is Float && !value.isFinite())
            json.put(key, if (nonFinite) JSONObject.NULL else value ?: JSONObject.NULL)
        }
        json.put("probeId", probeId)
        json.put("event", event)
        json.put("tsMs", System.currentTimeMillis())
        return json.toString()
    }

    fun log(probeId: String, event: String, fields: Map<String, Any?> = emptyMap()): String {
        val line = formatEntry(probeId, event, fields)
        Log.i(TAG, line)
        synchronized(buffer) {
            buffer.addLast(line)
            while (buffer.size > MAX_LINES) buffer.removeFirst()
        }
        return line
    }

    fun recentLines(limit: Int = 30): List<String> =
        synchronized(buffer) { buffer.toList().takeLast(limit.coerceAtLeast(0)) }

    fun clearBuffer() {
        synchronized(buffer) { buffer.clear() }
    }
}
