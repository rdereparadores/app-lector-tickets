package com.proyectoaap.tickets.llm

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SettingsTest {
    private val all = Accelerator.entries.toSet()
    private val onlyCpu = setOf(Accelerator.CPU)

    @Test
    fun `sin elegir se usa la NPU si el movil la tiene`() {
        assertEquals(Accelerator.NPU, ReaderSettings().acceleratorFor(all))
        assertEquals(Accelerator.CPU, ReaderSettings().acceleratorFor(onlyCpu))
    }

    @Test
    fun `lo elegido se respeta si esta disponible`() {
        assertEquals(Accelerator.GPU, ReaderSettings(Accelerator.GPU).acceleratorFor(all))
        assertEquals(Accelerator.CPU, ReaderSettings(Accelerator.CPU).acceleratorFor(all))
    }

    @Test
    fun `un chip que el movil no tiene se cambia por el mejor disponible`() {
        assertEquals(Accelerator.CPU, ReaderSettings(Accelerator.NPU).acceleratorFor(onlyCpu))
        assertEquals(Accelerator.NPU, ReaderSettings(Accelerator.GPU).acceleratorFor(setOf(Accelerator.CPU, Accelerator.NPU)))
    }

    @Test
    fun `los nombres guardados se leen y uno desconocido no rompe`() {
        assertEquals(Accelerator.NPU, Accelerator.named("NPU"))
        assertNull(Accelerator.named("TPU"))
        assertNull(Accelerator.named(null))
    }
}
