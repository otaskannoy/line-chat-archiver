package io.github.otaskannoy.linechatarchiver.probe

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class Phase0ProbeLoggerTest {

    @Test
    fun tag_isPhase0Probe() {
        assertEquals("Phase0Probe", Phase0ProbeLogger.TAG)
    }

    @Test
    fun formatEntry_producesSingleLineJsonWithAllFields() {
        val before = System.currentTimeMillis()
        val line = Phase0ProbeLogger.formatEntry(
            "P0-1",
            "sample",
            mapOf("ok" to true, "elapsedMs" to 123, "err" to null),
        )
        val after = System.currentTimeMillis()

        assertFalse(line.contains('\n'))
        val json = JSONObject(line)
        assertEquals("P0-1", json.getString("probeId"))
        assertEquals("sample", json.getString("event"))
        assertTrue(json.getLong("tsMs") in before..after)
        assertTrue(json.getBoolean("ok"))
        assertEquals(123, json.getInt("elapsedMs"))
        assertTrue(json.has("err"))
        assertEquals(JSONObject.NULL, json.get("err"))
    }
}
