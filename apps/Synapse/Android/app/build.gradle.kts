plugins { id("com.android.application") }
android {
 namespace = "com.hexane.synapse"
 compileSdk = 37
 defaultConfig { applicationId = "com.hexane.synapse"; minSdk = 31; targetSdk = 35; versionCode = 17; versionName = "0.9.3" }
 compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}

dependencies {
    implementation(files("libs/freeRDPCore-debug.aar"))
    implementation("androidx.appcompat:appcompat:1.7.1")
    implementation("androidx.core:core:1.19.0")
    implementation("androidx.preference:preference:1.2.1")
    implementation("androidx.recyclerview:recyclerview:1.4.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel:2.11.0")
    implementation("androidx.lifecycle:lifecycle-livedata:2.11.0")
    implementation("androidx.room:room-runtime:2.8.4")
    implementation("net.zetetic:sqlcipher-android:4.17.0@aar")
    implementation("androidx.sqlite:sqlite:2.7.0")
}

