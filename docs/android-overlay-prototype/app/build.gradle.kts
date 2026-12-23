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
        versionCode = 5
        versionName = "0.5-prototype"
    }


    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}
