package com.proyectoaap.tickets.data

import java.util.Locale

/**
 * Un ticket mientras se edita: todo es texto, como en los campos de la pantalla.
 * Un campo vacío es un valor nulo.
 */
data class ReceiptDraft(
    val merchant: String = "",
    val date: String = "",
    val time: String = "",
    val currency: String = "",
    val items: List<ItemDraft> = emptyList(),
    val discount: String = "",
    val tip: String = "",
    val tax: String = "",
    val total: String = "",
    val paymentMethod: String? = null,
) {
    /** Campos cuyo texto no se puede convertir: se marcan en rojo y no dejan guardar. */
    fun errors(): Set<String> = buildSet {
        if (date.isNotBlank() && !DATE.matches(date.trim())) add("date")
        if (time.isNotBlank() && !TIME.matches(time.trim())) add("time")
        if (currency.isNotBlank() && !CURRENCY.matches(currency.trim())) add("currency")
        for ((name, text) in listOf("discount" to discount, "tip" to tip, "tax" to tax, "total" to total)) {
            if (text.isNotBlank() && number(text) == null) add(name)
        }
        items.forEachIndexed { index, item ->
            if (item.name.isBlank()) add("items.$index.name")
            if (item.qty.isNotBlank() && number(item.qty) == null) add("items.$index.qty")
            if (item.unitPrice.isNotBlank() && number(item.unitPrice) == null) add("items.$index.unit_price")
            if (item.total.isNotBlank() && number(item.total) == null) add("items.$index.total")
        }
    }

    /** El ticket resultante. Solo tiene sentido si [errors] está vacío. */
    fun toReceipt() = Receipt(
        merchant = merchant.trim().ifEmpty { null },
        date = date.trim().ifEmpty { null },
        time = time.trim().ifEmpty { null },
        currency = currency.trim().ifEmpty { null },
        items = items.map { Item(it.name.trim(), number(it.qty), number(it.unitPrice), number(it.total)) },
        discount = number(discount),
        tip = number(tip),
        tax = number(tax),
        total = number(total),
        paymentMethod = paymentMethod,
    )

    companion object {
        private val DATE = Regex("""\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])""")
        private val TIME = Regex("""([01]\d|2[0-3]):[0-5]\d""")
        private val CURRENCY = Regex("""[A-Z]{3}""")

        /** Acepta coma o punto decimal. */
        fun number(text: String): Double? = text.trim().replace(',', '.').toDoubleOrNull()?.takeIf { it.isFinite() }

        private fun text(value: Double?, decimals: Int? = null): String = when {
            value == null -> ""
            decimals != null -> String.format(Locale.ROOT, "%.${decimals}f", value)
            else -> Export.plain(value)
        }

        fun from(receipt: Receipt) = ReceiptDraft(
            merchant = receipt.merchant.orEmpty(),
            date = receipt.date.orEmpty(),
            time = receipt.time.orEmpty(),
            currency = receipt.currency.orEmpty(),
            items = receipt.items.map {
                ItemDraft(it.name, text(it.qty), text(it.unitPrice), text(it.total, 2))
            },
            discount = text(receipt.discount, 2),
            tip = text(receipt.tip, 2),
            tax = text(receipt.tax, 2),
            total = text(receipt.total, 2),
            paymentMethod = receipt.paymentMethod,
        )
    }
}

data class ItemDraft(
    val name: String = "",
    val qty: String = "",
    val unitPrice: String = "",
    val total: String = "",
)
