package io.github.otaskannoy.linechatarchiver

import java.io.File
import java.nio.file.Files
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** [SeamAdjustmentStore] の単体テスト。入力はすべて合成データ。 */
class SeamAdjustmentStoreTest {
    @get:Rule
    val folder = TemporaryFolder()

    private val now = "2026-12-26T10:00:00+09:00"

    private fun adjustments(): File = File(folder.root, "adjustments.json")

    private fun write(vararg overrides: SeamOverride, roiHeights: Map<Pair<Int, Int>, Int> = emptyMap()) {
        SeamAdjustmentStore.writeAdjustments(adjustments(), overrides.toList(), now, roiHeights)
    }

    private fun override(from: Int, to: Int, dy: Int) = SeamOverride(from, to, dy, "manual")

    @Test
    fun sessionWorkDirIsUnderStitchSessions() {
        assertEquals(
            File(File(folder.root, "stitch_sessions"), "20261226-synthetic-001"),
            SeamAdjustmentStore.sessionWorkDir(folder.root, "20261226-synthetic-001"),
        )
    }

    @Test
    fun sessionWorkDirRejectsUnsafeIds() {
        for (id in listOf("", ".", "..", "a/b", "a\\b", "a\u0000b")) {
            assertThrows(IllegalArgumentException::class.java) {
                SeamAdjustmentStore.sessionWorkDir(folder.root, id)
            }
        }
    }

    @Test
    fun midpointSeamMatchesStitcher() {
        assertEquals(0, SeamAdjustmentStore.computeMidpointSeam(480, 0))
        assertEquals(330, SeamAdjustmentStore.computeMidpointSeam(480, 180))
        assertEquals(330, SeamAdjustmentStore.computeMidpointSeam(480, 181))
    }

    @Test
    fun previewFileNames() {
        assertEquals("seam_00012_00013.png", SeamAdjustmentStore.comparePreviewFileName(12, 13))
        assertEquals(
            "seam_00012_00013_cand01_dy182.png",
            SeamAdjustmentStore.candidatePreviewFileName(12, 13, 1, 182),
        )
    }

    @Test
    fun loadFailedSeamsRanksStitchableCandidatesOfFailedTransitions() {
        val session = folder.newFolder("session")
        File(session, "session.json").writeText("""{"baseRoi":{"left":0,"top":60,"right":270,"bottom":540}}""")
        val seams = folder.newFolder("seams")
        File(seams, "seam_00001_00002.png").writeBytes(byteArrayOf(1))
        File(seams, "seam_00001_00002_cand02_dy0.png").writeBytes(byteArrayOf(1))
        val report = folder.newFile("check_report.json")
        report.writeText(
            """
            {"transitions":[
              {"fromIndex":0,"toIndex":1,"confidence":"HIGH","candidates":[{"dy":10,"score":1.0}]},
              {"fromIndex":1,"toIndex":2,"confidence":"FAILED","candidates":[
                {"dy":-3,"score":0.5},{"dy":200,"score":1.5},{"dy":200,"score":2.0},
                {"dy":480,"score":2.5},{"dy":0,"score":3.0},{"dy":479,"score":4.0}]},
              {"fromIndex":2,"toIndex":3,"confidence":"LOW","candidates":[{"dy":10,"score":1.0}]},
              {"fromIndex":3,"toIndex":4,"confidence":"FAILED","candidates":[]}
            ]}
            """.trimIndent(),
        )

        val failed = SeamAdjustmentStore.loadFailedSeams(report, session, seams)

        assertEquals(
            listOf(
                FailedSeam(
                    1,
                    2,
                    480,
                    listOf(
                        SeamCandidate(1, 200, 1.5, null),
                        SeamCandidate(2, 0, 3.0, File(seams, "seam_00001_00002_cand02_dy0.png")),
                        SeamCandidate(3, 479, 4.0, null),
                    ),
                    File(seams, "seam_00001_00002.png"),
                ),
                FailedSeam(3, 4, 480, emptyList(), null),
            ),
            failed,
        )
    }

    @Test
    fun loadExistingOverridesReturnsEmptyForMissingOrBrokenFile() {
        assertEquals(emptyMap<Pair<Int, Int>, Int>(), SeamAdjustmentStore.loadExistingOverrides(adjustments()))
        val broken = listOf(
            "{",
            "[]",
            """{"formatVersion":"0.1","updatedAt":"x","overrides":[]}""",
            """{"formatVersion":"0.2","updatedAt":"x","overrides":[{"fromIndex":0,"toIndex":1,"dy":"5","reason":"r","updatedAt":"x"}]}""",
        )
        for (text in broken) {
            adjustments().writeText(text)
            assertEquals(emptyMap<Pair<Int, Int>, Int>(), SeamAdjustmentStore.loadExistingOverrides(adjustments()))
        }
    }

    @Test
    fun writeAdjustmentsUsesSessionFormatWithCrlf() {
        write(override(12, 13, 742))

        val text = adjustments().readText()
        assertEquals(text.count { it == '\n' }, Regex("\r\n").findAll(text).count())
        val document = JSONObject(text)
        assertEquals("0.2", document.getString("formatVersion"))
        assertEquals(now, document.getString("updatedAt"))
        val entry = document.getJSONArray("overrides").getJSONObject(0)
        assertEquals(12, entry.getInt("fromIndex"))
        assertEquals(13, entry.getInt("toIndex"))
        assertEquals(742, entry.getInt("dy"))
        assertEquals("manual", entry.getString("reason"))
        assertEquals(now, entry.getString("updatedAt"))
        assertEquals(mapOf((12 to 13) to 742), SeamAdjustmentStore.loadExistingOverrides(adjustments()))
        assertEquals(listOf("adjustments.json"), folder.root.list()?.toList())
    }

    @Test
    fun writeAdjustmentsKeepsOtherPairsAndReplacesSamePair() {
        write(override(0, 1, 10), override(5, 7, 20))
        write(override(5, 7, 30), override(1, 2, 0))

        assertEquals(
            mapOf((0 to 1) to 10, (1 to 2) to 0, (5 to 7) to 30),
            SeamAdjustmentStore.loadExistingOverrides(adjustments()),
        )
    }

    @Test
    fun writeAdjustmentsRejectsInvalidInputWithoutChangingFile() {
        write(override(20, 22, 100))
        val before = adjustments().readBytes()
        val invalid = listOf(
            listOf(override(3, 3, 1)),
            listOf(override(4, 3, 1)),
            listOf(override(-1, 0, 1)),
            listOf(override(3, 4, -1)),
            listOf(override(21, 22, 1)),
            listOf(override(19, 21, 1)),
            listOf(override(3, 4, 1), override(3, 4, 2)),
        )
        for (overrides in invalid) {
            assertThrows(IllegalArgumentException::class.java) {
                SeamAdjustmentStore.writeAdjustments(adjustments(), overrides, now)
            }
        }
        for (dy in listOf(480, 481)) {
            assertThrows(IllegalArgumentException::class.java) {
                write(override(3, 4, dy), roiHeights = mapOf((3 to 4) to 480))
            }
        }
        assertArrayEquals(before, adjustments().readBytes())
    }

    @Test
    fun writeAdjustmentsDoesNotOverwriteBrokenFile() {
        adjustments().writeText("{")

        assertThrows(IllegalArgumentException::class.java) { write(override(0, 1, 1)) }

        assertEquals("{", adjustments().readText())
    }

    @Test
    fun writeAdjustmentsRejectsSymbolicLink() {
        val target = File(folder.root, "target.json")
        val created = runCatching {
            Files.createSymbolicLink(adjustments().toPath(), target.toPath())
        }.isSuccess
        assumeTrue("symbolic links are not available", created)

        assertThrows(SecurityException::class.java) { write(override(0, 1, 1)) }

        assertNull(target.takeIf { it.exists() })
    }
}
