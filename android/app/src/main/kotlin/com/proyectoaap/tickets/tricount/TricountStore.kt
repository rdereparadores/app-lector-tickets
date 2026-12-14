package com.proyectoaap.tickets.tricount

import android.content.Context
import java.security.KeyPairGenerator
import java.security.interfaces.RSAPublicKey
import java.util.UUID
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.serialization.json.Json

/** El grupo enlazado y quién es el usuario dentro de él. */
data class TricountLink(val group: TricountGroup, val me: String?) {
    /** Nombre del miembro que es el usuario, si lo ha dicho y sigue en el grupo. */
    val myName: String? get() = group.members.firstOrNull { it.uuid == me }?.name
}

/**
 * Lo que la integración guarda en el móvil: la identidad de la instalación, el token de
 * sesión y el grupo enlazado. Va en las preferencias privadas de la app, que no se
 * incluyen en copias de seguridad (`allowBackup="false"`).
 */
class TricountStore(context: Context) {
    private val preferences = context.getSharedPreferences("tricount", Context.MODE_PRIVATE)

    private val _link = MutableStateFlow(readLink())
    val link: StateFlow<TricountLink?> = _link

    /** La identidad se crea la primera vez que hace falta y se reutiliza siempre. */
    @Synchronized
    fun session(): TricountSession {
        preferences.getString(SESSION, null)?.let { text ->
            runCatching { Json.decodeFromString(TricountSession.serializer(), text) }.getOrNull()?.let { return it }
        }
        // La clave privada se descarta: el servidor solo quiere una pública distinta por instalación.
        val key = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair().public as RSAPublicKey
        return TricountSession(UUID.randomUUID().toString(), Tricount.publicKeyPem(key.modulus, key.publicExponent))
            .also(::saveSession)
    }

    @Synchronized
    fun saveSession(session: TricountSession) {
        preferences.edit().putString(SESSION, Json.encodeToString(TricountSession.serializer(), session)).apply()
    }

    /** Guarda el grupo. Se conserva «quién soy» si ese miembro sigue en él. */
    fun saveGroup(group: TricountGroup) {
        val me = _link.value?.me?.takeIf { uuid -> group.members.any { it.uuid == uuid } }
        preferences.edit()
            .putString(GROUP, Json.encodeToString(TricountGroup.serializer(), group))
            .apply { if (me == null) remove(ME) }
            .apply()
        _link.value = TricountLink(group, me)
    }

    fun setMe(uuid: String?) {
        preferences.edit().apply { if (uuid == null) remove(ME) else putString(ME, uuid) }.apply()
        _link.value = _link.value?.copy(me = uuid)
    }

    /** Olvida el grupo. La identidad de la instalación se queda, para volver a enlazar. */
    fun unlink() {
        preferences.edit().remove(GROUP).remove(ME).apply()
        _link.value = null
    }

    private fun readLink(): TricountLink? {
        val text = preferences.getString(GROUP, null) ?: return null
        val group = runCatching { Json.decodeFromString(TricountGroup.serializer(), text) }.getOrNull() ?: return null
        return TricountLink(group, preferences.getString(ME, null))
    }

    private companion object {
        const val SESSION = "session"
        const val GROUP = "group"
        const val ME = "me"
    }
}
