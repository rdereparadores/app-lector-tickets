package com.proyectoaap.tickets.llm

/** Cómo se le pregunta al modelo. Tiene que ser idéntico a como se entrenó. */
object Prompt {
    /** Instrucción del entrenamiento (`tickets.chat.INSTRUCTION`). */
    const val INSTRUCTION = "Extract the data from this receipt as JSON."

    /** Marcador que mtmd sustituye por la imagen, con sus tokens de inicio y fin de visión. */
    const val IMAGE_MARKER = "<__media__>"

    /** Lado largo máximo de la imagen, en píxeles (`tickets.chat.MAX_SIDE`). */
    const val MAX_SIDE = 1024

    /** Tope de tokens de la respuesta. La etiqueta más larga del dataset ronda los 1000. */
    const val MAX_TOKENS = 2048

    /**
     * La conversación en el formato de plantilla del modelo (ChatML): turno del usuario con
     * imagen e instrucción, y arranque del turno del asistente con el bloque de razonamiento
     * vacío, como hace la plantilla de VisionPsy2.
     */
    val CHAT: String =
        "<|im_start|>user\n" + IMAGE_MARKER + INSTRUCTION + "<|im_end|>\n" +
            "<|im_start|>assistant\n<think>\n\n</think>\n\n"
}
