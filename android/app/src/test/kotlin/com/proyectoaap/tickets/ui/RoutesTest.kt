package com.proyectoaap.tickets.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class RoutesTest {
    @Test
    fun `cada pantalla tiene una ruta distinta`() {
        assertEquals(Routes.all.size, Routes.all.toSet().size)
    }
}
