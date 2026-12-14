package com.proyectoaap.tickets.data

import org.junit.Assert.assertEquals
import org.junit.Test

class MoneyTest {
    @Test
    fun `los decimales pasan a centimos redondeando`() {
        assertEquals(1565L, Money.cents(15.65))
        assertEquals(30L, Money.cents(0.1 + 0.2))
        assertEquals(-120L, Money.cents(-1.2))
    }

    @Test
    fun `los centimos se escriben con punto y dos decimales`() {
        assertEquals("15.65", Money.text(1565))
        assertEquals("-0.05", Money.text(-5))
        assertEquals("12.30", Money.text(1230))
        assertEquals("0.00", Money.text(0))
    }
}
