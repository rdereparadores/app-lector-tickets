package com.proyectoaap.tickets.llm

import android.content.Context
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import com.proyectoaap.tickets.data.Receipt
import java.io.ByteArrayOutputStream
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

/** Un fichero del modelo: nombre, tamaño y huella para comprobar la descarga. */
data class ModelFile(val name: String, val bytes: Long, val sha256: String)

/** Dónde están los ficheros del modelo en el móvil. */
class ModelFiles(context: Context) {
    /** Carpeta propia de la app en el almacenamiento compartido: no pide permisos. */
    val folder: File = File(context.getExternalFilesDir(null), "models")
    val weights = File(folder, WEIGHTS.name)
    val mmproj = File(folder, MMPROJ.name)

    /** Están los dos ficheros y con su tamaño exacto. */
    val ready: Boolean get() = weights.length() == WEIGHTS.bytes && mmproj.length() == MMPROJ.bytes

    companion object {
        /** Modelo de texto, Q4_K_M (tarea 4.5). */
        val WEIGHTS = ModelFile(
            "visionpsy2-850m-lr5e-4-Q4_K_M.gguf", 534_701_632,
            "a73ca980a79c2a97c435395ec99949eef1f4466dc2b349273710dd48a6df545d",
        )

        /** Proyector de imagen, 8 bits. */
        val MMPROJ = ModelFile(
            "mmproj-visionpsy2-850m-lr5e-4-q8_0.gguf", 115_923_136,
            "8acc77f380dc906091f09f4b6737c077dc1812d6395e70c0cf2ff32d4574f149",
        )
        val ALL = listOf(WEIGHTS, MMPROJ)
    }
}

/** Resultado de leer un ticket: lo que escribió el modelo y cuánto tardó. */
data class Reading(
    val text: String,
    val promptMillis: Double,
    val generationMillis: Double,
    val promptTokens: Int,
    val outputTokens: Int,
    /** Con qué chip se leyó de verdad (puede no ser el pedido si aquel falló). */
    val accelerator: Accelerator = Accelerator.CPU,
) {
    /** El ticket, si el texto cumple el esquema. */
    fun receipt(): Receipt = Receipt.parse(text)
}

/**
 * Lee tickets con el modelo local. Carga el modelo la primera vez que hace falta
 * y lo mantiene en memoria. Las llamadas van de una en una.
 *
 * `settings` se consulta antes de cada lectura: si han cambiado el chip o los hilos,
 * el modelo se descarga de memoria y se vuelve a cargar con lo nuevo.
 */
class ReceiptReader(
    private val context: Context,
    private val settings: () -> ReaderSettings = { ReaderSettings() },
) {
    private val mutex = Mutex()
    private var handle = 0L

    /** Con qué se cargó el modelo que está en memoria. */
    private var loaded: Loaded? = null

    /** Chip e hilos con los que se carga el modelo. */
    private data class Loaded(val accelerator: Accelerator, val threads: Int)

    val files = ModelFiles(context)

    /** Gramática estricta del ticket. Se empaqueta desde `schemas/receipt.gbnf`. */
    private val grammar: String by lazy {
        context.assets.open("receipt.gbnf").bufferedReader().use { it.readText() }
    }

    /** Chips que este móvil ofrece a llama.cpp. La CPU está siempre. */
    val available: Set<Accelerator> by lazy {
        LlamaBridge.start(context.applicationInfo.nativeLibraryDir)
        val names = LlamaBridge.nativeDevices().lines().map { it.substringBefore('\t') }
        Accelerator.entries.filter { kind -> kind.device == null || names.any { it.startsWith(kind.device) } }.toSet()
    }

    /** Carga el modelo si no lo está. Tarda unos segundos. */
    suspend fun load() {
        mutex.withLock { loadLocked() }
    }

    private suspend fun loadLocked(): Loaded = withContext(Dispatchers.Default) {
        val wanted = settings().let { Loaded(it.acceleratorFor(available), it.threads) }
        loaded?.let { current ->
            if (current == wanted || (failed == wanted && current == wanted.copy(accelerator = Accelerator.CPU))) {
                return@withContext current
            }
        }
        check(files.ready) { "faltan los ficheros del modelo en ${files.folder}" }
        free()
        val current = try {
            open(wanted)
        } catch (error: IllegalStateException) {
            // El acelerador no arrancó: se sigue con la CPU en vez de dejar al usuario sin leer.
            if (wanted.accelerator == Accelerator.CPU) throw error
            failed = wanted
            open(wanted.copy(accelerator = Accelerator.CPU))
        }
        loaded = current
        current
    }

    /** Última configuración cuyo acelerador falló al cargar: no se reintenta en cada lectura. */
    private var failed: Loaded? = null

    private fun open(with: Loaded): Loaded {
        handle = LlamaBridge.nativeLoad(
            files.weights.path, files.mmproj.path, with.threads, CONTEXT_SIZE, with.accelerator.id,
        )
        return with
    }

    private fun free() {
        if (handle != 0L) {
            LlamaBridge.nativeFree(handle)
            handle = 0L
            loaded = null
        }
    }

    /** Lee un ticket. `useGrammar = false` solo sirve para medir. */
    suspend fun read(
        photo: Bitmap,
        useGrammar: Boolean = true,
        onToken: ((Int) -> Unit)? = null,
    ): Reading = mutex.withLock {
        val current = loadLocked()
        withContext(Dispatchers.Default) {
            val image = encode(photo)
            val bytes = LlamaBridge.nativeExtract(
                handle, image, Prompt.CHAT, if (useGrammar) grammar else "", Prompt.MAX_TOKENS,
                onToken?.let { callback -> LlamaBridge.Progress { callback(it) } },
            )
            val timings = LlamaBridge.nativeTimings(handle)
            Reading(
                text = bytes.toString(Charsets.UTF_8).trim(),
                promptMillis = timings[0],
                generationMillis = timings[1],
                promptTokens = timings[2].toInt(),
                outputTokens = timings[3].toInt(),
                accelerator = current.accelerator,
            )
        }
    }

    /** Pide parar la lectura en curso. */
    fun cancel() = LlamaBridge.nativeCancel()

    /** Libera la memoria del modelo. */
    suspend fun close() = mutex.withLock { free() }

    companion object {
        /** Tokens que caben entre imagen, instrucción y respuesta. */
        const val CONTEXT_SIZE = 4096

        /**
         * Abre una imagen derecha (aplica el giro de sus metadatos), en memoria normal y ya
         * reducida: no hace falta más resolución de la que verá el modelo.
         */
        fun decode(source: ImageDecoder.Source): Bitmap =
            ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                val (width, height) = scaledSize(info.size.width, info.size.height)
                decoder.setTargetSize(width, height)
            }

        /** La foto como la vio el modelo al entrenar: lado largo acotado, sin pérdida al guardar. */
        fun encode(photo: Bitmap): ByteArray {
            val (width, height) = scaledSize(photo.width, photo.height)
            val scaled = if (width == photo.width) photo else Bitmap.createScaledBitmap(photo, width, height, true)
            return ByteArrayOutputStream().use { out ->
                scaled.compress(Bitmap.CompressFormat.PNG, 100, out)
                out.toByteArray()
            }
        }

        /** Tamaño con el lado largo reducido a [Prompt.MAX_SIDE], sin ampliar nunca. */
        fun scaledSize(width: Int, height: Int, maxSide: Int = Prompt.MAX_SIDE): Pair<Int, Int> {
            val longest = maxOf(width, height)
            if (longest <= maxSide) return width to height
            val scale = maxSide.toDouble() / longest
            return Math.round(width * scale).toInt() to Math.round(height * scale).toInt()
        }
    }
}
