plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "com.example.iqbot"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.example.iqbot"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            options("--no-deps")
            install("iqoptionapi")
            install("websocket-client==0.56.0")
            install("requests")
            install("urllib3<2")
            install("certifi")
            install("idna")
            install("charset-normalizer")
            install("simplejson")
            install("python-dateutil")
            install("six")
            install("pytz")
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
}
