package com.proyectoaap.tickets.model

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Test

class ModelDownloaderTest {
    @Test
    fun `la huella SHA-256 coincide con la conocida`() {
        val file = File.createTempFile("huella", ".bin")
        try {
            file.writeText("abc")
            assertEquals(
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
                ModelDownloader.sha256(file),
            )
        } finally {
            file.delete()
        }
    }
}
