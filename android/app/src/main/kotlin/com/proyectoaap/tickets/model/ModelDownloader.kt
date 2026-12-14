package com.proyectoaap.tickets.model

import com.proyectoaap.tickets.llm.ModelFile
import com.proyectoaap.tickets.llm.ModelFiles
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlin.coroutines.coroutineContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.withContext

/** En qué punto está el modelo en este móvil. */
sealed interface ModelState {
    data object Missing : ModelState
    data class Downloading(val doneBytes: Long, val totalBytes: Long) : ModelState
    data object Verifying : ModelState
    data object Ready : ModelState
    data class Failed(val reason: String) : ModelState
}

/**
 * Descarga los ficheros del modelo a la carpeta de la app.
 *
 * - Escribe en `<nombre>.part` y solo renombra cuando el tamaño y la huella SHA-256 coinciden,
 *   así nunca queda un modelo a medias con el nombre bueno.
 * - Si se corta, la siguiente vez sigue donde se quedó (cabecera HTTP `Range`).
 */
class ModelDownloader(private val files: ModelFiles, private val baseUrl: String) {
    private val _state = MutableStateFlow(if (files.ready) ModelState.Ready else ModelState.Missing)
    val state: StateFlow<ModelState> = _state

    val totalBytes: Long = ModelFiles.ALL.sumOf { it.bytes }

    fun refresh() {
        if (_state.value !is ModelState.Downloading && _state.value !is ModelState.Verifying) {
            _state.value = if (files.ready) ModelState.Ready else ModelState.Missing
        }
    }

    suspend fun download() = withContext(Dispatchers.IO) {
        try {
            files.folder.mkdirs()
            var before = 0L
            for (file in ModelFiles.ALL) {
                val target = File(files.folder, file.name)
                if (target.length() != file.bytes) fetch(file, target, before)
                before += file.bytes
            }
            _state.value = if (files.ready) ModelState.Ready else ModelState.Failed("descarga incompleta")
        } catch (error: IOException) {
            _state.value = ModelState.Failed(error.message ?: error.javaClass.simpleName)
        }
    }

    private suspend fun fetch(file: ModelFile, target: File, before: Long) {
        val part = File(target.path + ".part")
        if (part.length() > file.bytes) part.delete()
        var done = part.length()
        if (done < file.bytes) {
            val connection = URL("${baseUrl.trimEnd('/')}/${file.name}").openConnection() as HttpURLConnection
            try {
                connection.connectTimeout = 15_000
                connection.readTimeout = 30_000
                if (done > 0) connection.setRequestProperty("Range", "bytes=$done-")
                val code = connection.responseCode
                if (code == HttpURLConnection.HTTP_OK) done = 0 // el servidor no sabe reanudar: se empieza de cero
                else if (code != HttpURLConnection.HTTP_PARTIAL) throw IOException("HTTP $code en ${file.name}")
                RandomAccessFile(part, "rw").use { out ->
                    out.setLength(done)
                    out.seek(done)
                    connection.inputStream.use { input ->
                        val buffer = ByteArray(1 shl 16)
                        while (true) {
                            coroutineContext.ensureActive() // permite cancelar
                            val read = input.read(buffer)
                            if (read < 0) break
                            out.write(buffer, 0, read)
                            done += read
                            _state.value = ModelState.Downloading(before + done, totalBytes)
                        }
                    }
                }
            } finally {
                connection.disconnect()
            }
        }
        _state.value = ModelState.Verifying
        if (part.length() != file.bytes || sha256(part) != file.sha256) {
            part.delete()
            throw IOException("${file.name} no coincide con el original")
        }
        if (!part.renameTo(target)) throw IOException("no se pudo guardar ${file.name}")
    }

    fun delete() {
        files.folder.listFiles()?.forEach { it.delete() }
        _state.value = ModelState.Missing
    }

    companion object {
        fun sha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { input ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    digest.update(buffer, 0, read)
                }
            }
            return digest.digest().joinToString("") { "%02x".format(it) }
        }
    }
}
