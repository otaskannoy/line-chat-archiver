// Issue #16 の検証ゲート G1・G2 用の試作アプリ。stitcher/ を Chaquopy で端末上に組み込む。
// 撮影アプリ（:app）とは別のアプリとして導入され、:app の構成には影響しない。
import java.util.Properties

plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "io.github.otaskannoy.linechatarchiver.stitchprobe"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.otaskannoy.linechatarchiver.stitchprobe"
        minSdk = 30
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0-g1"
        ndk {
            abiFilters += "arm64-v8a"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        // ビルド用 Python（アプリと同じ 3.13）。指定がなければ py -3.13 等から自動検出される
        val local = Properties()
        rootProject.file("local.properties").takeIf { it.isFile }?.inputStream()?.use(local::load)
        local.getProperty("chaquopy.buildPython")?.let { buildPython(it) }
        pip {
            install("numpy==1.26.2")
            install("pillow==11.0.0")
        }
    }
    sourceSets {
        getByName("main") {
            // PC 版と同じソースをそのまま使う（複製しない）
            srcDir("../../stitcher/src")
            srcDir("../app/src/main/python") // android_webp.py を共用する
        }
    }
}
