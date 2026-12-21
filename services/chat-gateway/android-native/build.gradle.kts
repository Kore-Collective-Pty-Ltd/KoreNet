// Kotlin 1.9.x uses composeOptions + kotlinCompilerExtensionVersion in the app
// module; the standalone compose plugin only applies from Kotlin 2.0.
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}
