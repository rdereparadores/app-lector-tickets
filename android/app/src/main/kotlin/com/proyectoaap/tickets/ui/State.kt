package com.proyectoaap.tickets.ui

import com.proyectoaap.tickets.data.ReceiptDraft
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.llm.Accelerator
import com.proyectoaap.tickets.tricount.TricountSent

/** Fases de leer un ticket. */
sealed interface ScanState {
    data object Idle : ScanState
    data class Reading(val tokens: Int) : ScanState
    data object Done : ScanState
    data class Failed(val reason: String) : ScanState
}

/** Lo que se está editando en la pantalla de revisión. */
data class Editing(
    val id: Long = 0, // 0 = ticket nuevo
    val createdAt: Long = 0,
    val draft: ReceiptDraft = ReceiptDraft(),
    val modelJson: String? = null,
    val photoPath: String? = null,
    val seconds: Double? = null,
    /** Chip con el que se leyó. `null` en un ticket abierto del historial. */
    val accelerator: Accelerator? = null,
    /** Reparto entre personas. `null` = sin repartir. */
    val split: Split? = null,
    /** Gasto ya enviado a Tricount, si lo hay. */
    val tricount: TricountSent? = null,
)

/** Estado de una operación con Tricount (enlazar, enviar o quitar). */
sealed interface TricountState {
    data object Idle : TricountState
    data object Working : TricountState
    data class Failed(val reason: String) : TricountState
}
