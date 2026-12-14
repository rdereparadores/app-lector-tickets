package com.proyectoaap.tickets.data

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.json.Json

/**
 * Nombres usados en repartos anteriores, para proponerlos en el siguiente.
 * Se guardan solo en el móvil, en las preferencias de la app.
 */
class PeopleStore(context: Context) {
    private val preferences = context.getSharedPreferences("people", Context.MODE_PRIVATE)
    private val format = ListSerializer(String.serializer())

    private val _names = MutableStateFlow(
        preferences.getString(KEY, null)
            ?.let { runCatching { Json.decodeFromString(format, it) }.getOrNull() }
            .orEmpty(),
    )
    val names: StateFlow<List<String>> = _names

    /** Apunta los nombres de un reparto. Los más recientes quedan delante. */
    fun remember(people: List<String>) = save(merge(_names.value, people))

    fun forget(name: String) = save(_names.value - name)

    private fun save(names: List<String>) {
        preferences.edit().putString(KEY, Json.encodeToString(format, names)).apply()
        _names.value = names
    }

    companion object {
        private const val KEY = "names"
        private const val LIMIT = 30

        /** Los nuevos delante, sin repetir (sin distinguir mayúsculas) y con tope. */
        fun merge(known: List<String>, used: List<String>): List<String> =
            (used + known).distinctBy { it.lowercase() }.take(LIMIT)
    }
}
