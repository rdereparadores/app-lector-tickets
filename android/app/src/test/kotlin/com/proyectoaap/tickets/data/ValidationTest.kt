package com.proyectoaap.tickets.data

import com.proyectoaap.tickets.data.Warning.Kind
import org.junit.Assert.assertEquals
import org.junit.Test

class ValidationTest {
    private val base = Receipt(
        merchant = "BAR PEPE", date = "2026-12-03", time = null, currency = null,
        items = listOf(Item("CAFE", 2.0, 1.3, 2.6), Item("TOSTADA", 1.0, 2.0, 2.0)),
        discount = null, tip = null, tax = 0.42, total = 4.6, paymentMethod = null,
    )

    private fun kinds(receipt: Receipt) = Validation.check(receipt).map { it.kind }

    @Test
    fun `un ticket que cuadra no tiene avisos`() = assertEquals(emptyList<Kind>(), kinds(base))

    @Test
    fun `avisa si cantidad por precio no da el importe`() {
        val wrong = base.copy(items = listOf(Item("CAFE", 2.0, 1.3, 3.6), Item("TOSTADA", 1.0, 2.0, 1.0)))
        assertEquals(listOf(Kind.LINE, Kind.LINE), kinds(wrong))
    }

    @Test
    fun `avisa si los productos no suman el total`() = assertEquals(listOf(Kind.SUM), kinds(base.copy(total = 46.0)))

    @Test
    fun `acepta impuestos sumados aparte y descuento restado`() {
        assertEquals(emptyList<Kind>(), kinds(base.copy(total = 5.02)))
        assertEquals(emptyList<Kind>(), kinds(base.copy(discount = 0.6, total = 4.0)))
        assertEquals(emptyList<Kind>(), kinds(base.copy(tip = 0.4, total = 5.0)))
    }

    @Test
    fun `tolera un centimo de redondeo`() = assertEquals(emptyList<Kind>(), kinds(base.copy(total = 4.61)))

    @Test
    fun `sin total o sin importes no se puede comprobar`() {
        assertEquals(listOf(Kind.UNCHECKED), kinds(base.copy(total = null)))
        assertEquals(listOf(Kind.UNCHECKED), kinds(base.copy(items = emptyList())))
        assertEquals(listOf(Kind.UNCHECKED), kinds(base.copy(items = listOf(Item("CAFE", null, null, null)))))
    }

    @Test
    fun `avisa si los impuestos no son menores que el total`() {
        assertEquals(listOf(Kind.TAX), kinds(base.copy(tax = 4.6)))
    }

    @Test
    fun `avisa si falta comercio o fecha`() {
        assertEquals(listOf(Kind.MISSING, Kind.MISSING), kinds(base.copy(merchant = null, date = null)))
    }
}
