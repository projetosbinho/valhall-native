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
        versionCode = 2
        versionName = "0.2-diagnostic"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}
