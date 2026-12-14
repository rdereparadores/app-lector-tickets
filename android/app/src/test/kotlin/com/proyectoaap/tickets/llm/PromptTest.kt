package com.proyectoaap.tickets.llm

import org.junit.Assert.assertEquals
import org.junit.Test

class PromptTest {
    @Test
    fun `la conversacion es la de la plantilla del modelo`() {
        // Lo que da apply_chat_template con el modelo exportado, con el marcador en vez de
        // <|vision_start|><|image_pad|><|vision_end|>, que los pone mtmd.
        assertEquals(
            "<|im_start|>user\n<__media__>Extract the data from this receipt as JSON.<|im_end|>\n" +
                "<|im_start|>assistant\n<think>\n\n</think>\n\n",
            Prompt.CHAT,
        )
    }

    @Test
    fun `la imagen se reduce como en el entrenamiento`() {
        assertEquals(768 to 1024, ReceiptReader.scaledSize(3000, 4000))
        assertEquals(1024 to 512, ReceiptReader.scaledSize(2048, 1024))
        assertEquals(800 to 600, ReceiptReader.scaledSize(800, 600)) // nunca se amplía
    }
}
