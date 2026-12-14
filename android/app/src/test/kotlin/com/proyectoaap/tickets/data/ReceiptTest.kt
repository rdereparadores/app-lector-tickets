package com.proyectoaap.tickets.data

import kotlinx.serialization.SerializationException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class ReceiptTest {
    private val canonical =
        """{"merchant":"BAR PEPE","date":"2026-12-03","time":"10:51","currency":"EUR",""" +
            """"items":[{"name":"CAFE","qty":2,"unit_price":1.30,"total":2.60}],""" +
            """"discount":null,"tip":null,"tax":0.24,"total":2.60,"payment_method":"cash"}"""

    @Test
    fun `lee el JSON canonico del modelo`() {
        val receipt = Receipt.parse(canonical)
        assertEquals("BAR PEPE", receipt.merchant)
        assertEquals(Item("CAFE", 2.0, 1.3, 2.6), receipt.items.single())
        assertNull(receipt.discount)
        assertEquals("cash", receipt.paymentMethod)
    }

    @Test
    fun `escribir y volver a leer da el mismo ticket`() {
        val receipt = Receipt.parse(canonical)
        assertEquals(receipt, Receipt.parse(receipt.toJson()))
        assertTrue(receipt.toJson().contains("\"discount\":null"))
    }

    @Test
    fun `rechaza claves de mas y claves que faltan`() {
        assertThrows(SerializationException::class.java) {
            Receipt.parse(canonical.replace("\"tip\":null,", "\"tip\":null,\"iva\":1,"))
        }
        assertThrows(SerializationException::class.java) {
            Receipt.parse(canonical.replace("\"tip\":null,", ""))
        }
    }
}
