package com.proyectoaap.tickets

import android.app.Application
import androidx.room.Room
import com.proyectoaap.tickets.data.PeopleStore
import com.proyectoaap.tickets.data.db.TicketsDatabase
import com.proyectoaap.tickets.llm.ModelFiles
import com.proyectoaap.tickets.llm.ReceiptReader
import com.proyectoaap.tickets.llm.SettingsStore
import com.proyectoaap.tickets.model.ModelDownloader
import com.proyectoaap.tickets.tricount.TricountApi
import com.proyectoaap.tickets.tricount.TricountStore
import java.io.File
import kotlinx.coroutines.flow.MutableStateFlow

/**
 * Objetos que viven lo que vive la app y que comparten las pantallas:
 * el lector (con el modelo en memoria), la base de datos y la descarga del modelo.
 */
class TicketsApplication : Application() {
    val settings by lazy { SettingsStore(this) }
    val people by lazy { PeopleStore(this) }
    val tricountStore by lazy { TricountStore(this) }
    val tricount by lazy { TricountApi(tricountStore) }

    /** Texto que otra app ha compartido con esta (un enlace de Tricount), pendiente de atender. */
    val sharedText = MutableStateFlow<String?>(null)
    val reader by lazy { ReceiptReader(this) { settings.settings.value } }
    val database by lazy {
        Room.databaseBuilder(this, TicketsDatabase::class.java, "tickets.db")
            .addMigrations(TicketsDatabase.MIGRATION_1_2, TicketsDatabase.MIGRATION_2_3)
            .build()
    }
    val downloader by lazy { ModelDownloader(ModelFiles(this), BuildConfig.MODEL_BASE_URL) }

    /** Fotos de los tickets guardados. Carpeta privada de la app. */
    val photos: File by lazy { File(filesDir, "photos").apply { mkdirs() } }
}
