package com.proyectoaap.tickets.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SplitTest {
    private fun receipt(vararg totals: Double?, total: Double?, discount: Double? = null, tip: Double? = null) = Receipt(
        merchant = "BAR", date = "2026-12-03", time = null, currency = "EUR",
        items = totals.mapIndexed { i, value -> Item("P$i", 1.0, null, value) },
        discount = discount, tip = tip, tax = null, total = total, paymentMethod = null,
    )

    private fun amounts(result: SplitResult?) = result!!.shares.associate { it.person to it.cents }

    @Test
    fun `sin personas no hay reparto`() {
        assertNull(Splitter.compute(receipt(1.0, total = 1.0), Split()))
    }

    @Test
    fun `por defecto todo va a partes iguales y las partes suman el total`() {
        val split = Split().withPerson("Ana").withPerson("Luis").withPerson("Eva")
        val result = Splitter.compute(receipt(10.0, total = 10.0), split)
        assertEquals(mapOf("Ana" to 334L, "Luis" to 333L, "Eva" to 333L), amounts(result))
        assertEquals(1000L, result!!.shares.sumOf { it.cents })
    }

    @Test
    fun `un producto marcado solo lo pagan los marcados`() {
        val split = Split().withPerson("Ana").withPerson("Luis").toggled(0, "Luis")
        // Producto 0 (6,00) solo de Ana; producto 1 (4,00) entre los dos.
        val result = Splitter.compute(receipt(6.0, 4.0, total = 10.0), split)
        assertEquals(mapOf("Ana" to 800L, "Luis" to 200L), amounts(result))
    }

    @Test
    fun `el descuento se reparte en proporcion a lo que lleva cada uno`() {
        val split = Split().withPerson("Ana").withPerson("Luis").toggled(0, "Luis").toggled(1, "Ana")
        // Ana lleva 30,00 y Luis 10,00; el total impreso son 36,00: 4,00 de descuento.
        val result = Splitter.compute(receipt(30.0, 10.0, total = 36.0, discount = 4.0), split)
        assertEquals(mapOf("Ana" to 2700L, "Luis" to 900L), amounts(result))
    }

    @Test
    fun `sin total impreso se calcula con productos descuento y propina`() {
        val split = Split().withPerson("Ana").withPerson("Luis")
        val result = Splitter.compute(receipt(10.0, total = null, discount = 1.0, tip = 2.0), split)
        assertEquals(1100L, result!!.totalCents)
        assertEquals(mapOf("Ana" to 550L, "Luis" to 550L), amounts(result))
    }

    @Test
    fun `sin importes en las lineas el total va a partes iguales`() {
        val split = Split().withPerson("Ana").withPerson("Luis")
        assertEquals(mapOf("Ana" to 251L, "Luis" to 250L), amounts(Splitter.compute(receipt(null, total = 5.01), split)))
    }

    @Test
    fun `los demas deben su parte a quien pago`() {
        val split = Split().withPerson("Ana").withPerson("Luis").withPerson("Eva").copy(payer = "Luis")
        val result = Splitter.compute(receipt(9.0, total = 9.0), split)
        assertEquals(listOf(Debt("Ana", "Luis", 300), Debt("Eva", "Luis", 300)), result!!.debts)
    }

    @Test
    fun `el primero es el pagador y al quitarlo pasa al siguiente`() {
        val split = Split().withPerson("Ana").withPerson(" luis ").withPerson("ANA")
        assertEquals(listOf("Ana", "luis"), split.people)
        assertEquals("Ana", split.payer)
        assertEquals("luis", split.withoutPerson("Ana").payer)
    }

    @Test
    fun `no se puede dejar un producto sin nadie y marcar a todos vuelve a ser entre todos`() {
        val split = Split().withPerson("Ana").withPerson("Luis")
        val onlyAna = split.toggled(0, "Luis")
        assertEquals(listOf("Ana"), onlyAna.sharersOf(0))
        assertEquals(listOf("Ana"), onlyAna.toggled(0, "Ana").sharersOf(0))
        assertEquals(emptyList<String>(), onlyAna.toggled(0, "Luis").shares[0])
    }

    @Test
    fun `quitar un producto corre las marcas de los siguientes`() {
        val split = Split().withPerson("Ana").withPerson("Luis").toggled(1, "Luis")
        assertEquals(listOf("Ana"), split.withItemRemoved(0).sharersOf(0))
    }

    @Test
    fun `el reparto se guarda y se lee como JSON`() {
        val split = Split().withPerson("Ana").withPerson("Luis").toggled(0, "Luis")
        assertEquals(split, Split.parse(split.toJson()))
    }

    @Test
    fun `repartir en proporcion no pierde centimos ni con importes negativos`() {
        assertEquals(listOf(34L, 33L, 33L), Splitter.allocate(100, listOf(1, 1, 1)))
        assertEquals(listOf(-34L, -33L, -33L), Splitter.allocate(-100, listOf(1, 1, 1)))
        assertEquals(listOf(67L, 33L), Splitter.allocate(100, listOf(2, 1)))
        assertEquals(listOf(50L, 50L), Splitter.allocate(100, listOf(0, 0)))
    }

    @Test
    fun `el resumen dice cuanto toca a cada uno y quien debe a quien`() {
        val split = Split().withPerson("Ana").withPerson("Luis").copy(payer = "Luis")
        val ticket = receipt(10.01, total = 10.01)
        assertEquals(
            "BAR · 2026-12-03\nTotal: 10.01 EUR\nPagó Luis\n- Ana: 5.01\n- Luis: 5.00\nAna debe 5.01 EUR a Luis\n",
            Export.split(ticket, split, Splitter.compute(ticket, split)!!),
        )
    }
}
