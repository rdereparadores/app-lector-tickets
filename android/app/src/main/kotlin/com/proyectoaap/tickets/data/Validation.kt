package com.proyectoaap.tickets.data

import kotlin.math.abs

/** Un aviso sobre un ticket leído: algo que el usuario debería mirar antes de guardar. */
data class Warning(val kind: Kind, val detail: String) {
    enum class Kind {
        LINE, // en un producto, cantidad x precio no da su importe
        SUM, // la suma de los productos no explica el total
        UNCHECKED, // faltan importes y la suma no se puede comprobar
        TAX, // los impuestos no son menores que el total
        MISSING, // falta el comercio o la fecha
    }
}

/**
 * Comprobaciones aritméticas de un ticket. Son las mismas que hace `tickets.validate`
 * sobre las etiquetas del dataset.
 *
 * Un aviso no es un error: hay tickets que no cuadran en el papel. Solo dice «mira esto».
 * La gramática garantiza que la salida del modelo se puede leer; esto comprueba si tiene sentido.
 */
object Validation {
    /** Un céntimo: lo que puede desviar el redondeo de una línea. */
    private const val TOLERANCE_CENTS = 1L



    fun check(receipt: Receipt): List<Warning> = buildList {
        for (item in receipt.items) {
            val qty = item.qty ?: continue
            val unitPrice = item.unitPrice ?: continue
            val total = item.total ?: continue
            if (abs(Money.cents(qty * unitPrice) - Money.cents(total)) > TOLERANCE_CENTS) {
                add(Warning(Warning.Kind.LINE, item.name))
            }
        }
        addAll(checkSum(receipt))
        val tax = receipt.tax
        val total = receipt.total
        if (tax != null && total != null && total > 0 && tax >= total) {
            add(Warning(Warning.Kind.TAX, "${Money.text(Money.cents(tax))} / ${Money.text(Money.cents(total))}"))
        }
        if (receipt.merchant == null) add(Warning(Warning.Kind.MISSING, "merchant"))
        if (receipt.date == null) add(Warning(Warning.Kind.MISSING, "date"))
    }

    private fun checkSum(receipt: Receipt): List<Warning> {
        val total = receipt.total ?: return listOf(Warning(Warning.Kind.UNCHECKED, "total"))
        if (receipt.items.isEmpty()) return listOf(Warning(Warning.Kind.UNCHECKED, "items"))
        if (receipt.items.any { it.total == null }) return listOf(Warning(Warning.Kind.UNCHECKED, "items"))

        val items = receipt.items.sumOf { Money.cents(it.total!!) }
        val tip = Money.cents(receipt.tip ?: 0.0)
        // El descuento puede estar ya descontado del total o no, y los impuestos pueden ir
        // incluidos (España) o sumarse aparte (EE. UU.). Vale cualquier combinación que cuadre.
        val discounts = setOf(0L, Money.cents(receipt.discount ?: 0.0))
        val taxes = setOf(0L, Money.cents(receipt.tax ?: 0.0))
        for (discount in discounts) {
            for (tax in taxes) {
                if (abs(items - discount + tip + tax - Money.cents(total)) <= TOLERANCE_CENTS) return emptyList()
            }
        }
        return listOf(Warning(Warning.Kind.SUM, "${Money.text(items)} / ${Money.text(Money.cents(total))}"))
    }
}
