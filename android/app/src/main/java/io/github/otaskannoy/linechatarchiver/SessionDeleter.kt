package io.github.otaskannoy.linechatarchiver

import java.io.File
import java.io.IOException
import java.nio.file.FileVisitResult
import java.nio.file.Files
import java.nio.file.InvalidPathException
import java.nio.file.LinkOption
import java.nio.file.Path
import java.nio.file.SimpleFileVisitor
import java.nio.file.StandardCopyOption
import java.nio.file.attribute.BasicFileAttributes
import java.util.UUID

/** フォルダ内の通常ファイルの合計。[incomplete] なら数えられなかったものがある。 */
data class SessionSize(val bytes: Long, val files: Int, val incomplete: Boolean)

/**
 * [REJECTED] は削除対象として不正、[FAILED] は何も削除していない、
 * [PARTIAL] はごみ箱へ移したが一部が残った状態。
 */
enum class DeleteResult { DELETED, PARTIAL, REJECTED, FAILED }

/**
 * セッションフォルダの容量測定・安全な削除・作業領域の掃除を担う。
 * `File.deleteRecursively()` はシンボリックリンクを辿るため使用しない。
 */
object SessionDeleter {

    /** [sessionsRoot] 直下の実フォルダだけを `true` にする。 */
    fun isValidSessionDir(
        sessionsRoot: File,
        sessionDir: File,
        isSymLink: (Path) -> Boolean = Files::isSymbolicLink,
    ): Boolean =
        try {
            val name = sessionDir.name
            val root = sessionsRoot.canonicalFile
            name.isNotEmpty() && name != "." && name != ".." &&
                '/' !in name && '\\' !in name &&
                sessionDir.parentFile?.canonicalFile == root &&
                sessionDir.canonicalFile != root &&
                !isSymLink(sessionDir.toPath()) &&
                sessionDir.isDirectory
        } catch (e: IOException) {
            false
        } catch (e: SecurityException) {
            false
        } catch (e: InvalidPathException) {
            false
        }

    fun measure(
        sessionsRoot: File,
        sessionDir: File,
        isSymLink: (Path) -> Boolean = Files::isSymbolicLink,
    ): SessionSize {
        if (!isValidSessionDir(sessionsRoot, sessionDir, isSymLink)) {
            return SessionSize(0L, 0, incomplete = true)
        }
        var bytes = 0L
        var files = 0
        var incomplete = false
        val visitor = object : SimpleFileVisitor<Path>() {
            override fun visitFile(file: Path, attrs: BasicFileAttributes): FileVisitResult {
                if (!attrs.isSymbolicLink && attrs.isRegularFile) {
                    bytes += attrs.size()
                    files++
                }
                return FileVisitResult.CONTINUE
            }

            override fun visitFileFailed(file: Path, exc: IOException): FileVisitResult {
                incomplete = true
                return FileVisitResult.CONTINUE
            }

            override fun postVisitDirectory(dir: Path, exc: IOException?): FileVisitResult {
                if (exc != null) incomplete = true
                return FileVisitResult.CONTINUE
            }
        }
        try {
            Files.walkFileTree(sessionDir.toPath(), emptySet(), Int.MAX_VALUE, visitor)
        } catch (e: IOException) {
            incomplete = true
        } catch (e: SecurityException) {
            incomplete = true
        }
        return SessionSize(bytes, files, incomplete)
    }

    /**
     * [sessionDir] を [trashRoot] へ移してから削除する。途中で失敗しても、
     * 中身の欠けたセッションが一覧に残らないようにする。
     */
    fun delete(
        sessionsRoot: File,
        sessionDir: File,
        trashRoot: File,
        isSymLink: (Path) -> Boolean = Files::isSymbolicLink,
    ): DeleteResult {
        if (!isValidSessionDir(sessionsRoot, sessionDir, isSymLink)) return DeleteResult.REJECTED
        val target = try {
            if (!trashRoot.isDirectory && !trashRoot.mkdirs() && !trashRoot.isDirectory) {
                return DeleteResult.FAILED
            }
            if (isSymLink(trashRoot.toPath())) return DeleteResult.FAILED
            File(trashRoot, "${sessionDir.name}-${UUID.randomUUID().toString().take(8)}")
                .takeIf { move(sessionDir, it) }
                ?: return DeleteResult.FAILED
        } catch (e: SecurityException) {
            return DeleteResult.FAILED
        }
        FramePersistence.forgetSession(sessionDir)
        return if (deleteTree(target.toPath())) DeleteResult.DELETED else DeleteResult.PARTIAL
    }

    /** 削除しきれなかったごみ箱を掃除する。何も残らなければ `true`。 */
    fun purgeTrash(
        trashRoot: File,
        isSymLink: (Path) -> Boolean = Files::isSymbolicLink,
    ): Boolean =
        try {
            when {
                !Files.exists(trashRoot.toPath(), LinkOption.NOFOLLOW_LINKS) -> true
                isSymLink(trashRoot.toPath()) -> false
                else -> deleteTree(trashRoot.toPath())
            }
        } catch (e: SecurityException) {
            false
        }

    /** [dir] を残して中身だけを削除する。空になれば `true`。 */
    fun cleanDirectoryContents(
        dir: File,
        isSymLink: (Path) -> Boolean = Files::isSymbolicLink,
    ): Boolean =
        try {
            when {
                !Files.exists(dir.toPath(), LinkOption.NOFOLLOW_LINKS) -> true
                isSymLink(dir.toPath()) || !dir.isDirectory -> false
                else -> {
                    val children = dir.listFiles()
                    // 1 件が失敗しても残りは削除する
                    children != null && children.count { !deleteTree(it.toPath()) } == 0
                }
            }
        } catch (e: SecurityException) {
            false
        }

    private fun move(source: File, target: File): Boolean =
        try {
            Files.move(source.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE)
            true
        } catch (e: IOException) {
            source.renameTo(target)
        }

    /** リンクを辿らずに [root] 以下を削除する。リンクは自体だけを消す。何も残らなければ `true`。 */
    private fun deleteTree(root: Path): Boolean {
        val visitor = object : SimpleFileVisitor<Path>() {
            override fun visitFile(file: Path, attrs: BasicFileAttributes): FileVisitResult {
                tryDelete(file)
                return FileVisitResult.CONTINUE
            }

            override fun visitFileFailed(file: Path, exc: IOException): FileVisitResult =
                FileVisitResult.CONTINUE

            override fun postVisitDirectory(dir: Path, exc: IOException?): FileVisitResult {
                tryDelete(dir)
                return FileVisitResult.CONTINUE
            }
        }
        try {
            Files.walkFileTree(root, emptySet(), Int.MAX_VALUE, visitor)
        } catch (e: IOException) {
            // 残ったかどうかは下で確かめる
        } catch (e: SecurityException) {
            // 同上
        }
        return !Files.exists(root, LinkOption.NOFOLLOW_LINKS)
    }

    private fun tryDelete(path: Path) {
        try {
            Files.delete(path)
        } catch (e: IOException) {
            // 残りの削除を続ける
        } catch (e: SecurityException) {
            // 同上
        }
    }
}

/** バイト数を 1000 区切りの B / KB / MB / GB で表す。KB 以上は小数 1 桁。 */
fun formatBytes(bytes: Long): String {
    if (bytes < 1_000) return "${bytes.coerceAtLeast(0)} B"
    var unit = 1_000L
    var index = 0
    while (true) {
        // 浮動小数の誤差を避けるため、0.1 単位の整数で四捨五入する
        val step = unit / 10
        val tenths = bytes / step + if (bytes % step >= step / 2) 1 else 0
        if (tenths < 10_000 || index == UNITS.lastIndex) {
            return "${tenths / 10}.${tenths % 10} ${UNITS[index]}"
        }
        unit *= 1_000
        index++
    }
}

private val UNITS = listOf("KB", "MB", "GB")
