import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Same applicationId as the Capacitor build, so this installs as an UPGRADE
// rather than a second app. That requires the SAME signing key and a HIGHER
// versionCode than the shipped 50000.
val chatVersionName = "5.0.0"
val chatVersionCode = 50100

// Release signing. This app shares applicationId cloud.korenet.chat with the
// Capacitor build, so it MUST use the same key or Android rejects the upgrade.
// Prefer a local signing/ dir, else fall back to the Capacitor project's.
// Absent -> debug signing, so a developer build still works without the key.
val signingDir = listOf(
    rootProject.file("signing"),
    rootProject.file("../mobile/signing"),
).firstOrNull { File(it, "keystore.properties").exists() }

val signingProps = Properties().apply {
    signingDir?.let { File(it, "keystore.properties").inputStream().use { s -> load(s) } }
}

// storeFile in the shared keystore.properties is written relative to the
// Capacitor module dir, which does not resolve from here. Prefer that path when
// it happens to resolve, otherwise take the keystore sitting beside the
// properties file.
val resolvedKeystore: File? = signingDir?.let { dir ->
    val declared = signingProps.getProperty("storeFile")?.let { File(dir, it) }
    when {
        declared != null && declared.exists() -> declared.canonicalFile
        else -> dir.listFiles { f -> f.extension == "keystore" || f.extension == "jks" }
            ?.firstOrNull()?.canonicalFile
    }
}

android {
    namespace = "cloud.korenet.chat"
    compileSdk = 34

    defaultConfig {
        applicationId = "cloud.korenet.chat"
        minSdk = 26
        targetSdk = 34
        versionCode = chatVersionCode
        versionName = chatVersionName

        buildConfigField("String", "DEFAULT_GATEWAY", "\"https://chat.korenet.cloud\"")
    }

    signingConfigs {
        if (resolvedKeystore != null) {
            create("release") {
                storeFile = resolvedKeystore
                storePassword = signingProps.getProperty("storePassword")
                keyAlias = signingProps.getProperty("keyAlias")
                keyPassword = signingProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (resolvedKeystore != null) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.09.02")
    implementation(composeBom)

    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.6")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.6")

    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    // android.jar's org.json is a stub that throws "not mocked" in local unit
    // tests; this puts a real implementation on the test classpath.
    testImplementation("org.json:json:20240303")
}
