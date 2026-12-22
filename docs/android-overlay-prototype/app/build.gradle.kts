plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "org.valhall.monitor"
    compileSdk = 35

    defaultConfig {
        applicationId = "org.valhall.monitor"
        minSdk = 23
        targetSdk = 32
        versionCode = 4
        versionName = "0.4-diagonal-resize"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}
