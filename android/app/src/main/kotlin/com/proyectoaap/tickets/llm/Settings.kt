package com.proyectoaap.tickets.llm

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Chip del móvil que hace las cuentas del modelo.
 *
 * `id` es el número que entiende el puente nativo y `device` el principio del nombre
 * con el que llama.cpp anuncia ese motor (`null` para la CPU, que siempre está).
 */
enum class Accelerator(val id: Int, val device: String?) {
    /** Procesador. Funciona en cualquier móvil. */
    CPU(0, null),

    /** Gráfica, por OpenCL. Solo acelera la lectura de la imagen. */
    GPU(1, "GPUOpenCL"),

    /** Procesador neuronal de Qualcomm (Hexagon). Lleva la imagen y el texto. */
    NPU(2, "HTP"),
    ;

    companion object {
        fun named(name: String?): Accelerator? = entries.firstOrNull { it.name == name }

        /** El chip más rápido de los que hay: la NPU si existe (medidas de la tarea 5.9). */
        fun best(available: Set<Accelerator>): Accelerator = if (NPU in available) NPU else CPU
    }
}

/** Cómo se ejecuta el modelo. */
data class ReaderSettings(
    /** `null` = sin elegir: se usa el mejor chip disponible ([Accelerator.best]). */
    val accelerator: Accelerator? = null,
    val threads: Int = DEFAULT_THREADS,
) {
    /** El chip que toca usar en un móvil que ofrece `available`. */
    fun acceleratorFor(available: Set<Accelerator>): Accelerator =
        accelerator?.takeIf { it in available } ?: Accelerator.best(available)

    companion object {
        /** Núcleos rápidos que se usan. Sale de las medidas de la tarea 5.8. */
        const val DEFAULT_THREADS = 6
        val THREAD_CHOICES = listOf(2, 4, 6, 8)
    }
}

/** Ajustes guardados en el móvil (`SharedPreferences`: pares clave-valor en un fichero de la app). */
class SettingsStore(context: Context) {
    private val preferences = context.getSharedPreferences("settings", Context.MODE_PRIVATE)

    private val _settings = MutableStateFlow(
        ReaderSettings(
            accelerator = Accelerator.named(preferences.getString(KEY_ACCELERATOR, null)),
            threads = preferences.getInt(KEY_THREADS, ReaderSettings.DEFAULT_THREADS),
        ),
    )
    val settings: StateFlow<ReaderSettings> = _settings

    fun update(settings: ReaderSettings) {
        preferences.edit()
            .putString(KEY_ACCELERATOR, settings.accelerator?.name)
            .putInt(KEY_THREADS, settings.threads)
            .apply()
        _settings.value = settings
    }

    private companion object {
        const val KEY_ACCELERATOR = "accelerator"
        const val KEY_THREADS = "threads"
    }
}
