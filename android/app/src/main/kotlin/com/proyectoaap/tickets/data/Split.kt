package com.proyectoaap.tickets.data

import kotlin.math.abs
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * Cómo se reparte un ticket entre varias personas.
 *
 * - `people`: quiénes participan.
 * - `payer`: quién pagó en la tienda. Los demás le deben su parte.
 * - `shares`: para cada producto (misma posición que en el ticket), quiénes lo comparten.
 *   Una lista vacía significa «entre todos».
 */
@Serializable
data class Split(
    val people: List<String> = emptyList(),
    val payer: String? = null,
    val shares: List<List<String>> = emptyList(),
) {
    /** Quiénes comparten el producto `index`. Sin nadie marcado, todos. */
    fun sharersOf(index: Int): List<String> =
        shares.getOrNull(index).orEmpty().filter { it in people }.ifEmpty { people }

    /** Añade una persona. El primero en entrar queda como pagador. */
    fun withPerson(name: String): Split {
        val clean = name.trim()
        if (clean.isEmpty() || people.any { it.equals(clean, ignoreCase = true) }) return this
        return copy(people = people + clean, payer = payer ?: clean)
    }

    fun withoutPerson(name: String): Split {
        val rest = people - name
        return copy(
            people = rest,
            payer = if (payer == name) rest.firstOrNull() else payer,
            shares = shares.map { it - name },
        )
    }

    /** Marca o desmarca a una persona en un producto. */
    fun toggled(index: Int, person: String): Split {
        val current = sharersOf(index)
        // No se puede dejar un producto sin nadie: quitar al último no hace nada.
        val next = if (person in current) (current - person).ifEmpty { current } else current + person
        // Guardar «todos» como lista vacía hace que quien se añada después también entre.
        val stored = if (next.toSet() == people.toSet()) emptyList() else people.filter { it in next }
        val padded = shares + List(maxOf(0, index + 1 - shares.size)) { emptyList() }
        return copy(shares = padded.mapIndexed { i, list -> if (i == index) stored else list })
    }

    /** El ticket perdió el producto `index`: las posiciones siguientes se corren. */
    fun withItemRemoved(index: Int): Split = copy(shares = shares.filterIndexed { i, _ -> i != index })

    fun toJson(): String = Json.encodeToString(serializer(), this)

    companion object {
        fun parse(text: String): Split = Json.decodeFromString(serializer(), text)
    }
}

/** Lo que le toca a una persona, en céntimos. */
data class Share(val person: String, val cents: Long)

/** `from` debe `cents` a `to`. */
data class Debt(val from: String, val to: String, val cents: Long)

data class SplitResult(val totalCents: Long, val shares: List<Share>, val debts: List<Debt>)

/**
 * Calcula el reparto. Todo en céntimos enteros, para que las partes sumen el total
 * exacto: con decimales, 10 € entre 3 daría 3,33 × 3 = 9,99.
 */
object Splitter {
    /** `null` si no hay nadie entre quien repartir. */
    fun compute(receipt: Receipt, split: Split): SplitResult? {
        if (split.people.isEmpty()) return null
        val owed = LongArray(split.people.size)

        // 1. Cada producto, a partes iguales entre quienes lo comparten.
        var itemsCents = 0L
        receipt.items.forEachIndexed { index, item ->
            val amount = item.total?.let(Money::cents) ?: return@forEachIndexed
            itemsCents += amount
            val sharers = split.sharersOf(index)
            val parts = allocate(amount, List(sharers.size) { 1L })
            sharers.forEachIndexed { i, person -> owed[split.people.indexOf(person)] += parts[i] }
        }

        // 2. Lo que falta hasta el total (descuento, propina, líneas sin importe) se reparte
        //    en proporción a lo que lleva cada uno. Sin total impreso, se calcula.
        val total = receipt.total?.let(Money::cents)
            ?: (itemsCents - (receipt.discount?.let(Money::cents) ?: 0) + (receipt.tip?.let(Money::cents) ?: 0))
        val rest = allocate(total - itemsCents, owed.toList())
        for (i in owed.indices) owed[i] += rest[i]

        val shares = split.people.mapIndexed { i, person -> Share(person, owed[i]) }
        val debts = split.payer?.let { payer ->
            shares.filter { it.person != payer && it.cents > 0 }.map { Debt(it.person, payer, it.cents) }
        }.orEmpty()
        return SplitResult(total, shares, debts)
    }

    /**
     * Reparte `amount` céntimos en proporción a `weights`, sin perder ninguno.
     *
     * Cada parte se redondea hacia abajo y los céntimos sobrantes van a quienes más
     * se quedaron cortos (método del resto mayor). Con todos los pesos a cero, a partes iguales.
     */
    fun allocate(amount: Long, weights: List<Long>): List<Long> {
        if (weights.isEmpty()) return emptyList()
        val positive = weights.map { maxOf(it, 0L) }
        val used = if (positive.sum() == 0L) weights.map { 1L } else positive
        val sum = used.sum()
        val sign = if (amount < 0) -1 else 1
        val size = abs(amount)
        val parts = used.map { size * it / sum }.toMutableList()
        val left = (size - parts.sum()).toInt()
        // Los que tienen el resto más grande; a igualdad, el que va antes en la lista.
        val order = used.indices.sortedWith(compareByDescending<Int> { size * used[it] % sum }.thenBy { it })
        for (i in order.take(left)) parts[i] += 1
        return parts.map { it * sign }
    }
}
