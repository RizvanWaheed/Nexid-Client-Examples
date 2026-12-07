plugins {
    id("com.android.application")
}

android {
    namespace = "com.nexid.examples.androidkotlin"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.nexid.examples.androidkotlin"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.5.0"
        // The private-use URI scheme of this app (registered by examples/seed/seed.py): AppAuth's redirect activity
        // receives com.nexid.examples.androidkotlin:/oauth2redirect and …:/logout.
        manifestPlaceholders["appAuthRedirectScheme"] = "com.nexid.examples.androidkotlin"
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    // AGP 9 compiles Kotlin itself (built-in Kotlin): no org.jetbrains.kotlin.android plugin.
}

dependencies {
    // AppAuth: authorization code + PKCE through a Custom Tab, token exchange, ID token checks, refresh.
    implementation("net.openid:appauth:0.11.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")
}
