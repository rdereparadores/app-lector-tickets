package com.proyectoaap.tickets.data.db

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.tricount.TricountSent
import kotlinx.coroutines.flow.Flow

/**
 * Un ticket guardado. El contenido va como JSON; comercio, fecha y total se repiten
 * en columnas propias para listar sin leer el JSON.
 *
 * `modelJson` es lo que leyó el modelo y `json` lo que guardó el usuario tras corregir.
 * Las diferencias entre los dos son ejemplos de entrenamiento futuros.
 */
@Entity(tableName = "receipts")
data class SavedReceipt(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val createdAt: Long,
    val merchant: String?,
    val date: String?,
    val total: Double?,
    val json: String,
    val modelJson: String?,
    val photoPath: String?,
    /** Reparto entre personas ([com.proyectoaap.tickets.data.Split]) como JSON, si se hizo. */
    val splitJson: String? = null,
    /** Gasto enviado a Tricount ([TricountSent]) como JSON, si se envió. */
    val tricountJson: String? = null,
) {
    fun receipt(): Receipt = Receipt.parse(json)

    val corrected: Boolean get() = modelJson != null && modelJson != json

    fun split(): Split? = splitJson?.let { runCatching { Split.parse(it) }.getOrNull() }

    fun tricount(): TricountSent? = tricountJson?.let { runCatching { TricountSent.parse(it) }.getOrNull() }
}

@Dao
interface ReceiptDao {
    @Query("SELECT * FROM receipts ORDER BY createdAt DESC")
    fun all(): Flow<List<SavedReceipt>>

    /** Apunta (o borra) el gasto de Tricount de un ticket sin tocar lo demás. */
    @Query("UPDATE receipts SET tricountJson = :json WHERE id = :id")
    suspend fun setTricount(id: Long, json: String?)

    @Query("SELECT * FROM receipts WHERE id = :id")
    suspend fun byId(id: Long): SavedReceipt?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun save(receipt: SavedReceipt): Long

    @Query("DELETE FROM receipts WHERE id = :id")
    suspend fun delete(id: Long)
}

@Database(entities = [SavedReceipt::class], version = 3, exportSchema = false)
abstract class TicketsDatabase : RoomDatabase() {
    abstract fun receipts(): ReceiptDao

    companion object {
        /**
         * De la versión 1 a la 2: columna nueva para el reparto. Una migración dice a Room cómo
         * pasar una base de datos ya instalada al esquema nuevo sin perder los tickets guardados.
         */
        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE receipts ADD COLUMN splitJson TEXT")
            }
        }

        /** De la 2 a la 3: columna para el gasto enviado a Tricount. */
        val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE receipts ADD COLUMN tricountJson TEXT")
            }
        }
    }
}
