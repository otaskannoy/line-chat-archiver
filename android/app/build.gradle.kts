import java.util.Properties

plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "io.github.otaskannoy.linechatarchiver"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.otaskannoy.linechatarchiver"
        minSdk = 30
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0-probe"
        ndk {
            // NumPy・Pillow を同梱するため、対象の実機に合わせて arm64 だけにする
            abiFilters += "arm64-v8a"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

// 結合・PDF 出力は PC 版の stitcher/ をそのまま端末で動かす（Issue #16）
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
        }
    }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
