package com.proyectoaap.tickets.data

import org.junit.Assert.assertEquals
import org.junit.Test

class ExportTest {
    private val receipt = Receipt(
        merchant = "BAR \"PEPE\", S.L.", date = "2026-12-03", time = "10:51", currency = "EUR",
        items = listOf(Item("CAFE", 2.0, 1.3, 2.6), Item("PAN, BARRA", 1.0, null, 0.9)),
        discount = null, tip = null, tax = null, total = 3.5, paymentMethod = "cash",
    )

    @Test
    fun `el CSV tiene una fila por producto y escapa comas y comillas`() {
        assertEquals(
            "merchant,date,name,qty,unit_price,total\n" +
                "\"BAR \"\"PEPE\"\", S.L.\",2026-12-03,CAFE,2,1.3,2.60\n" +
                "\"BAR \"\"PEPE\"\", S.L.\",2026-12-03,\"PAN, BARRA\",1,,0.90\n",
            Export.csv(receipt),
        )
    }

    @Test
    fun `el resumen lista productos y total`() {
        assertEquals(
            "BAR \"PEPE\", S.L. · 2026-12-03 10:51\n- 2 x CAFE: 2.60\n- PAN, BARRA: 0.90\nTotal: 3.50 EUR\n",
            Export.summary(receipt),
        )
    }

    @Test
    fun `los numeros se escriben sin ceros sobrantes`() {
        assertEquals("2", Export.plain(2.0))
        assertEquals("0.154", Export.plain(0.154))
        assertEquals("1.3", Export.plain(1.30))
    }
}
