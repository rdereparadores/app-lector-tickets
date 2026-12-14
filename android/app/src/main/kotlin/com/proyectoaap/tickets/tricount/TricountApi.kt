package com.proyectoaap.tickets.tricount

import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long

/** Fallo al hablar con Tricount. `code` es el código HTTP, o 0 si no hubo respuesta. */
class TricountException(message: String, val code: Int = 0) : IOException(message)

/**
 * Cliente de la API de Tricount.
 *
 * La API no es pública: está sacada de clientes no oficiales (ver docs/Tricount.md). El servidor
 * solo responde a quien se identifica como la app oficial de Android, de ahí el `User-Agent`.
 * No hay usuario ni contraseña: cada instalación se registra con un UUID y una clave pública,
 * y accede a un tricount con el código de su enlace.
 */
class TricountApi(private val store: TricountStore, private val baseUrl: String = BASE_URL) {

    /** Enlaza el tricount de un enlace y devuelve sus datos y miembros. */
    suspend fun link(token: String): TricountGroup = withContext(Dispatchers.IO) {
        val response = authorized { user ->
            request("POST", "/v1/user/$user/registry-synchronization", Tricount.synchronization(token))
        }
        val registries = Tricount.find(response, "RegistrySynchronization")?.get("all_registry_active")?.jsonArray
        val registry = registries.orEmpty().map { it.jsonObject }
            .firstOrNull { (it["public_identifier_token"]?.jsonPrimitive?.content) == token }
            ?: throw TricountException("El servidor no devolvió ese tricount")
        Tricount.group(registry)
    }

    /** Crea un gasto y devuelve su identificador. */
    suspend fun createEntry(registryId: Long, body: JsonObject): Long = withContext(Dispatchers.IO) {
        val response = authorized { user -> request("POST", "/v1/user/$user/registry/$registryId/registry-entry", body) }
        Tricount.find(response, "Id")?.get("id")?.jsonPrimitive?.long
            ?: throw TricountException("El servidor no devolvió el identificador del gasto")
    }

    /**
     * Sube una foto para adjuntarla a un gasto y devuelve su identificador.
     * Las fotos no van en JSON: el cuerpo de la petición son los bytes de la imagen.
     */
    suspend fun uploadAttachment(registryId: Long, photo: File): Long = withContext(Dispatchers.IO) {
        val bytes = try {
            photo.readBytes()
        } catch (error: IOException) {
            throw TricountException("No se pudo leer la foto")
        }
        val response = authorized { user ->
            request("POST", "/v1/user/$user/registry/$registryId/attachment", null, bytes)
        }
        Tricount.find(response, "Id")?.get("id")?.jsonPrimitive?.long
            ?: throw TricountException("El servidor no devolvió el identificador de la foto")
    }

    suspend fun deleteEntry(registryId: Long, entryId: Long): Unit = withContext(Dispatchers.IO) {
        authorized { user -> request("DELETE", "/v1/user/$user/registry/$registryId/registry-entry/$entryId", null) }
    }

    /**
     * Ejecuta una llamada con sesión. Si no hay sesión, registra la instalación antes;
     * si el servidor dice que ha caducado (401 o 403), se registra de nuevo y repite una vez.
     */
    private fun authorized(call: (user: Long) -> JsonObject): JsonObject {
        val session = store.session().let { if (it.token == null || it.userId == null) register(it) else it }
        return try {
            call(session.userId!!)
        } catch (error: TricountException) {
            if (error.code != 401 && error.code != 403) throw error
            call(register(session).userId!!)
        }
    }

    private fun register(session: TricountSession): TricountSession {
        store.saveSession(session.copy(token = null, userId = null))
        val response = request("POST", "/v1/session-registry-installation", Tricount.installation(session))
        val token = Tricount.find(response, "Token")?.get("token")?.jsonPrimitive?.content
        val user = Tricount.find(response, "UserPerson")?.get("id")?.jsonPrimitive?.long
        if (token == null || user == null) throw TricountException("Registro sin token")
        return session.copy(token = token, userId = user).also(store::saveSession)
    }

    private fun request(method: String, path: String, body: JsonObject?, photo: ByteArray? = null): JsonObject {
        val session = store.session()
        val connection = URL(baseUrl + path).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = method
            connection.connectTimeout = TIMEOUT_MS
            connection.readTimeout = TIMEOUT_MS
            connection.setRequestProperty("User-Agent", USER_AGENT)
            connection.setRequestProperty("app-id", session.appId)
            connection.setRequestProperty("X-Bunq-Client-Request-Id", UUID.randomUUID().toString())
            connection.setRequestProperty("Accept", "application/json")
            session.token?.let { connection.setRequestProperty("X-Bunq-Client-Authentication", it) }
            if (body != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toString().toByteArray()) }
            } else if (photo != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "image/jpeg")
                connection.setRequestProperty("X-Bunq-Attachment-Description", "")
                connection.setFixedLengthStreamingMode(photo.size)
                connection.outputStream.use { it.write(photo) }
            }
            val code = connection.responseCode
            val text = (if (code in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use { it.readText() }.orEmpty()
            val json = try {
                if (text.isBlank()) JsonObject(emptyMap()) else Json.parseToJsonElement(text).jsonObject
            } catch (error: SerializationException) {
                throw TricountException("Respuesta ilegible (HTTP $code)", code)
            } catch (error: IllegalArgumentException) {
                throw TricountException("Respuesta ilegible (HTTP $code)", code)
            }
            if (code !in 200..299) throw TricountException(Tricount.error(json) ?: "HTTP $code", code)
            return json
        } catch (error: TricountException) {
            throw error
        } catch (error: IOException) {
            throw TricountException("Sin conexión con Tricount")
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        const val BASE_URL = "https://api.tricount.bunq.com"

        /** Identidad de la app oficial. Con otra, el servidor rechaza la petición. */
        const val USER_AGENT = "com.bunq.tricount.android:RELEASE:14.10.1:500004160:ANDROID:13:C"
        private const val TIMEOUT_MS = 20_000
    }
}
