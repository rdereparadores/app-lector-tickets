package com.proyectoaap.tickets.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReceiptDraftTest {
    private val receipt = Receipt(
        merchant = "BAR PEPE", date = "2026-12-03", time = "10:51", currency = "EUR",
        items = listOf(Item("CAFE", 2.0, 1.3, 2.6), Item("FRUTA", 0.154, 12.9, 1.99)),
        discount = null, tip = null, tax = 0.42, total = 4.59, paymentMethod = "card",
    )

    @Test
    fun `pasar a borrador y volver no cambia el ticket`() {
        val draft = ReceiptDraft.from(receipt)
        assertEquals(emptySet<String>(), draft.errors())
        assertEquals(receipt, draft.toReceipt())
        assertEquals("0.154", draft.items[1].qty)
        assertEquals("2.60", draft.items[0].total)
    }

    @Test
    fun `un campo vacio es nulo y la coma decimal vale`() {
        val draft = ReceiptDraft.from(receipt).copy(merchant = "  ", total = "4,59", tax = "")
        val result = draft.toReceipt()
        assertNull(result.merchant)
        assertNull(result.tax)
        assertEquals(4.59, result.total!!, 0.0)
    }

    @Test
    fun `marca los campos con formato incorrecto`() {
        val draft = ReceiptDraft.from(receipt).copy(
            date = "03/12/2026", time = "25:00", currency = "euros", total = "abc",
            items = listOf(ItemDraft(name = "", qty = "x", unitPrice = "1", total = "1")),
        )
        assertEquals(setOf("date", "time", "currency", "total", "items.0.name", "items.0.qty"), draft.errors())
    }
}
