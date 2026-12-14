package com.proyectoaap.tickets.data


/** Formas de sacar un ticket de la app, todas como texto. */
object Export {
    private fun money(value: Double?): String = value?.let { Money.text(Money.cents(it)) }.orEmpty()

    private fun number(value: Double?): String = value?.let { plain(it) }.orEmpty()

    /** Un número sin ceros sobrantes: 2, 0.154, 1.3. */
    fun plain(value: Double): String =
        if (value == Math.rint(value) && kotlin.math.abs(value) < 1e9) value.toLong().toString()
        else value.toBigDecimal().stripTrailingZeros().toPlainString()

    /** Campo de CSV: entre comillas si lleva separador, comillas o salto de línea. */
    private fun csvField(text: String): String =
        if (text.any { it in ",\"\n\r" }) "\"" + text.replace("\"", "\"\"") + "\"" else text

    /** Una fila por producto, con cabecera. Separador coma y punto decimal. */
    fun csv(receipt: Receipt): String = buildString {
        append("merchant,date,name,qty,unit_price,total\n")
        for (item in receipt.items) {
            val fields = listOf(
                receipt.merchant.orEmpty(), receipt.date.orEmpty(), item.name,
                number(item.qty), number(item.unitPrice), money(item.total),
            )
            append(fields.joinToString(",") { csvField(it) }).append('\n')
        }
    }

    /** Resumen legible para mandar por mensajería. */
    fun summary(receipt: Receipt): String = buildString {
        append(receipt.merchant ?: "Ticket")
        receipt.date?.let { append(" · ").append(it) }
        receipt.time?.let { append(' ').append(it) }
        append('\n')
        for (item in receipt.items) {
            append("- ")
            item.qty?.takeIf { it != 1.0 }?.let { append(plain(it)).append(" x ") }
            append(item.name)
            item.total?.let { append(": ").append(money(it)) }
            append('\n')
        }
        receipt.discount?.let { append("Descuento: -").append(money(it)).append('\n') }
        receipt.tip?.let { append("Propina: ").append(money(it)).append('\n') }
        receipt.total?.let {
            append("Total: ").append(money(it))
            receipt.currency?.let { currency -> append(' ').append(currency) }
            append('\n')
        }
    }

    /** Reparto del ticket para mandar por mensajería: cuánto le toca a cada uno y quién debe a quién. */
    fun split(receipt: Receipt, split: Split, result: SplitResult): String = buildString {
        val currency = receipt.currency?.let { " $it" }.orEmpty()
        append(receipt.merchant ?: "Ticket")
        receipt.date?.let { append(" · ").append(it) }
        append('\n')
        append("Total: ").append(Money.text(result.totalCents)).append(currency).append('\n')
        split.payer?.let { append("Pagó ").append(it).append('\n') }
        for (share in result.shares) {
            append("- ").append(share.person).append(": ").append(Money.text(share.cents)).append('\n')
        }
        for (debt in result.debts) {
            append(debt.from).append(" debe ").append(Money.text(debt.cents)).append(currency)
            append(" a ").append(debt.to).append('\n')
        }
    }
}
