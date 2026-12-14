package com.proyectoaap.tickets.data

import org.junit.Assert.assertEquals
import org.junit.Test

class PeopleStoreTest {
    @Test
    fun `los nombres recientes van delante y no se repiten`() {
        assertEquals(listOf("Eva", "ana", "Luis"), PeopleStore.merge(listOf("Ana", "Luis"), listOf("Eva", "ana")))
    }

    @Test
    fun `la lista tiene tope`() {
        assertEquals(30, PeopleStore.merge((1..40).map { "P$it" }, listOf("Nuevo")).size)
    }
}
