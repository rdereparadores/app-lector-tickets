package com.proyectoaap.tickets.llm

/**
 * Puerta a llama.cpp. Cada `external fun` está escrita en C++, en `cpp/tickets_jni.cpp`.
 *
 * No es segura entre hilos: quien la use debe llamar de uno en uno (lo hace [ReceiptReader]).
 */
internal object LlamaBridge {
    private var started = false

    /**
     * Carga la biblioteca nativa y prepara los motores de cálculo. `libraryDir` es la carpeta
     * donde Android deja las bibliotecas de la app. Se puede llamar varias veces.
     */
    @Synchronized
    fun start(libraryDir: String) {
        if (started) return
        System.loadLibrary("tickets-jni")
        nativeInit(libraryDir)
        started = true
    }

    private external fun nativeInit(libraryDir: String)

    /** Motores de cálculo que ve llama.cpp, uno por línea: nombre, tabulador, descripción. */
    external fun nativeDevices(): String

    /** Avisa de cada token generado, para mostrar progreso. */
    fun interface Progress {
        fun onToken(count: Int)
    }

    /** Carga modelo y proyector. `accelerator` es [Accelerator.id]. Devuelve un identificador. */
    external fun nativeLoad(
        modelPath: String,
        mmprojPath: String,
        threads: Int,
        contextSize: Int,
        accelerator: Int,
    ): Long

    /** Texto que genera el modelo para una imagen, en UTF-8. `grammar` vacía = sin restricción. */
    external fun nativeExtract(
        handle: Long,
        image: ByteArray,
        prompt: String,
        grammar: String,
        maxTokens: Int,
        progress: Progress?,
    ): ByteArray

    /** Medidas de la última lectura: ms de entrada, ms de generación, tokens de entrada y de salida. */
    external fun nativeTimings(handle: Long): DoubleArray

    /** Pide parar la generación en curso. */
    external fun nativeCancel()

    external fun nativeFree(handle: Long)
}
