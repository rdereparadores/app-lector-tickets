package com.proyectoaap.tickets.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * Contenido de un ticket. Es el mismo esquema que `Receipt` en `src/tickets/schema.py`:
 * mismas claves, mismo orden y todo lo que no esté impreso, nulo.
 */
@Serializable
data class Receipt(
    val merchant: String?,
    val date: String?, // AAAA-MM-DD
    val time: String?, // HH:MM
    val currency: String?, // ISO 4217
    val items: List<Item>,
    val discount: Double?,
    val tip: Double?,
    val tax: Double?,
    val total: Double?,
    @SerialName("payment_method") val paymentMethod: String?, // cash, card u other
) {
    companion object {
        val EMPTY = Receipt(null, null, null, null, emptyList(), null, null, null, null, null)

        private val json = Json { explicitNulls = true }

        /** Lee el JSON que escribe el modelo. Lanza `SerializationException` si no cumple el esquema. */
        fun parse(text: String): Receipt = json.decodeFromString(serializer(), text.trim())
    }

    fun toJson(): String = json.encodeToString(serializer(), this)
}

/** Una línea de producto. */
@Serializable
data class Item(
    val name: String,
    val qty: Double?,
    @SerialName("unit_price") val unitPrice: Double?,
    val total: Double?,
)
