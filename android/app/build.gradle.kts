plugins {
    alias(libs.plugins.android.application)
    // Compilador de Compose. Kotlin ya viene integrado en el plugin de Android.
    alias(libs.plugins.kotlin.compose)
    // Convierte las clases marcadas con @Serializable de y a JSON.
    alias(libs.plugins.kotlin.serialization)
    // Genera el código de Room (la base de datos) al compilar.
    alias(libs.plugins.ksp)
}

// llama.cpp ya compilado para Android con Snapdragon: CPU, GPU (OpenCL) y NPU (Hexagon).
// Por defecto, el paquete oficial descargado en tools/. Se cambia con -PllamaPrebuiltDir=...
val llamaPrebuilt = file(
    providers.gradleProperty("llamaPrebuiltDir")
        .getOrElse(rootDir.resolve("../tools/llama-snapdragon/llama-b13121").path),
)
val llamaJniLibs = layout.buildDirectory.dir("llama-jniLibs")

// Del paquete solo hacen falta el núcleo, la parte multimodal y los motores de cálculo.
// Lo demás (servidor, utilidades de consola) se queda fuera del APK.
val copyLlamaLibs = tasks.register<Copy>("copyLlamaLibs") {
    from(llamaPrebuilt.resolve("lib")) {
        include("libllama.so", "libmtmd.so", "libggml.so", "libggml-*.so")
    }
    into(llamaJniLibs.map { it.dir("arm64-v8a") })
}
tasks.named("preBuild") { dependsOn(copyLlamaLibs) }

android {
    namespace = "com.proyectoaap.tickets"
    // API 37.2: la piden las bibliotecas de Compose de este catálogo.
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }
    buildToolsVersion = "37.0.0"
    ndkVersion = "29.0.14206865"

    defaultConfig {
        applicationId = "com.proyectoaap.tickets"
        minSdk = 28 // Android 9
        targetSdk = 36
        versionCode = 1
        versionName = "0.1"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        // De dónde descarga la app el modelo. Se cambia con -PmodelBaseUrl=https://...
        val modelBaseUrl = providers.gradleProperty("modelBaseUrl").getOrElse("http://127.0.0.1:8765")
        buildConfigField("String", "MODEL_BASE_URL", "\"$modelBaseUrl\"")

        ndk {
            abiFilters += "arm64-v8a" // solo móviles ARM de 64 bits
        }
        externalNativeBuild {
            cmake {
                arguments += "-DLLAMA_PREBUILT_DIR=${llamaPrebuilt.path.replace('\\', '/')}"
                arguments += "-DCMAKE_BUILD_TYPE=Release"
            }
        }
    }

    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = "3.31.6"
        }
    }

    // La gramática del ticket se empaqueta desde schemas/, su único origen.
    sourceSets["main"].assets.directories.add(rootDir.resolve("../schemas").path)

    // Bibliotecas de llama.cpp que viajan en el APK (las copia la tarea copyLlamaLibs).
    sourceSets["main"].jniLibs.directories.add(llamaJniLibs.get().asFile.path)

    packaging.jniLibs {
        // Las bibliotecas se extraen al instalar. La NPU carga su mitad del código
        // (libggml-htp-*.so) desde una carpeta, no desde dentro del APK.
        useLegacyPackaging = true
        // Esas son código para el procesador Hexagon, no ARM: se dejan como vienen.
        keepDebugSymbols += "**/libggml-htp-*.so"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    debugImplementation(libs.androidx.compose.ui.tooling)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.mlkit.document.scanner)
    implementation(libs.kotlinx.serialization.json)
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.ext.junit)
}
