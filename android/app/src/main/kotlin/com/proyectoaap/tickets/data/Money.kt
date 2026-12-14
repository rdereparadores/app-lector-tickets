package com.proyectoaap.tickets.data

import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToLong

/**
 * Dinero como céntimos enteros.
 *
 * Los importes del ticket son decimales (`Double`), y con decimales las sumas no
 * salen exactas: 0,1 + 0,2 no da 0,3. Las cuentas se hacen en céntimos y solo se
 * vuelve a decimales para escribir.
 */
object Money {
    fun cents(value: Double): Long = (value * 100).roundToLong()

    /** Céntimos como texto con punto decimal y sin moneda: `1565` → `15.65`, `-5` → `-0.05`. */
    fun text(cents: Long): String =
        String.format(Locale.ROOT, "%s%d.%02d", if (cents < 0) "-" else "", abs(cents) / 100, abs(cents) % 100)
}
