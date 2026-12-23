plugins {
    id("com.android.application")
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

dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
