package com.proyectoaap.tickets.tricount

import com.proyectoaap.tickets.data.Money
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.data.SplitResult
import java.math.BigInteger
import java.util.Base64
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

/** Una persona de un tricount. Tricount la identifica por `uuid`, no por el nombre. */
@Serializable
data class TricountMember(val uuid: String, val name: String)

/** El grupo de Tricount enlazado con la app. */
@Serializable
data class TricountGroup(
    val id: Long,
    /** Código del enlace: `tricount.com/<token>`. Quien lo tiene puede leer y escribir el grupo. */
    val token: String,
    val title: String,
    val currency: String,
    val members: List<TricountMember>,
) {
    fun member(name: String): TricountMember? = members.firstOrNull { it.name.equals(name.trim(), ignoreCase = true) }
}

/** Identidad de esta instalación ante el servidor. `token` y `userId` llegan al registrarse. */
@Serializable
data class TricountSession(
    val appId: String,
    val publicKeyPem: String,
    val token: String? = null,
    val userId: Long? = null,
)

/** Un gasto ya enviado: dónde está, para no repetirlo y poder quitarlo. */
@Serializable
data class TricountSent(val registryId: Long, val entryId: Long, val title: String) {
    fun toJson(): String = Json.encodeToString(serializer(), this)

    companion object {
        fun parse(text: String): TricountSent = Json.decodeFromString(serializer(), text)
    }
}

/** Por qué un reparto no se puede enviar todavía. */
sealed interface TricountProblem {
    data object NoPayer : TricountProblem
    data class NotMembers(val names: List<String>) : TricountProblem
    data class Currency(val receipt: String, val group: String) : TricountProblem
    data object Amount : TricountProblem
}

/** El gasto listo para enviar, o el motivo por el que no se puede. */
sealed interface TricountExpense {
    data class Ready(val body: JsonObject) : TricountExpense
    data class Blocked(val problem: TricountProblem) : TricountExpense
}

/**
 * Parte de la integración que no toca la red: entender un enlace, escribir la clave
 * pública como la pide el servidor, montar el gasto y leer las respuestas.
 * Al no depender de Android ni de internet, se prueba con tests normales.
 */
object Tricount {
    private val TOKEN = Regex("""(?:^|/)(t[A-Za-z0-9]{8,})(?:[/?#]|$)""")

    /** Saca el código de un enlace `https://tricount.com/tXXXX` (o del código suelto). */
    fun linkToken(text: String): String? = TOKEN.find(text.trim())?.groupValues?.get(1)

    /**
     * Clave pública RSA en PEM con formato PKCS#1 («BEGIN RSA PUBLIC KEY»).
     *
     * Android da la clave envuelta en otro formato (X.509), así que se escribe a mano.
     * PKCS#1 es DER: cada dato va como etiqueta, longitud y contenido. Aquí, una
     * secuencia (0x30) con dos enteros (0x02): el módulo y el exponente.
     */
    fun publicKeyPem(modulus: BigInteger, exponent: BigInteger): String {
        val body = der(0x02, modulus.toByteArray()) + der(0x02, exponent.toByteArray())
        val text = Base64.getMimeEncoder(64, "\n".toByteArray()).encodeToString(der(0x30, body))
        return "-----BEGIN RSA PUBLIC KEY-----\n$text\n-----END RSA PUBLIC KEY-----\n"
    }

    internal fun der(tag: Int, content: ByteArray): ByteArray {
        val size = content.size
        val length = when {
            size < 0x80 -> byteArrayOf(size.toByte())
            size < 0x100 -> byteArrayOf(0x81.toByte(), size.toByte())
            else -> byteArrayOf(0x82.toByte(), (size shr 8).toByte(), size.toByte())
        }
        return byteArrayOf(tag.toByte()) + length + content
    }

    /**
     * Convierte el reparto de un ticket en un gasto de Tricount.
     *
     * Tricount no guarda productos: solo el total, quién pagó y cuánto toca a cada uno.
     * Los gastos van en negativo. `today` se usa si el ticket no tiene fecha.
     * `attachment` es el identificador de una foto ya subida, si se quiere adjuntar.
     */
    fun expense(
        receipt: Receipt,
        split: Split,
        result: SplitResult,
        group: TricountGroup,
        uuid: String,
        today: String,
        attachment: Long? = null,
    ): TricountExpense {
        val payer = split.payer ?: return TricountExpense.Blocked(TricountProblem.NoPayer)
        val strangers = split.people.filter { group.member(it) == null }
        if (strangers.isNotEmpty()) return TricountExpense.Blocked(TricountProblem.NotMembers(strangers))
        receipt.currency?.let {
            if (!it.equals(group.currency, ignoreCase = true)) {
                return TricountExpense.Blocked(TricountProblem.Currency(it, group.currency))
            }
        }
        if (result.totalCents <= 0 || result.shares.any { it.cents < 0 }) {
            return TricountExpense.Blocked(TricountProblem.Amount)
        }

        fun amount(cents: Long) = buildJsonObject {
            // El servidor quiere texto decimal con punto, y los gastos en negativo: `-15.65`.
            put("value", Money.text(-cents))
            put("currency", group.currency)
        }
        val body = buildJsonObject {
            put("uuid", uuid)
            put("description", (receipt.merchant ?: "Ticket").take(100))
            put("amount", amount(result.totalCents))
            put("membership_uuid_owner", group.member(payer)!!.uuid)
            putJsonArray("allocations") {
                for (share in result.shares.filter { it.cents > 0 }) {
                    add(
                        buildJsonObject {
                            put("membership_uuid", group.member(share.person)!!.uuid)
                            put("amount", amount(share.cents))
                            put("type", "AMOUNT")
                        },
                    )
                }
            }
            put("type_transaction", "NORMAL")
            put("status", "ACTIVE")
            put("date", "${receipt.date ?: today} ${receipt.time ?: "12:00"}:00.000000")
            if (attachment != null) putJsonArray("attachment") { add(buildJsonObject { put("id", attachment) }) }
        }
        return TricountExpense.Ready(body)
    }

    // --- Respuestas ---
    // Todas tienen la forma {"Response": [{"Clave": {...}}, ...]}.

    fun find(response: JsonObject, key: String): JsonObject? =
        response["Response"]?.jsonArray?.firstNotNullOfOrNull { (it as? JsonObject)?.get(key) as? JsonObject }

    /** Algunos elementos vienen envueltos en un objeto con una sola clave que dice su tipo. */
    private fun unwrap(element: JsonElement): JsonObject {
        val item = element.jsonObject
        return (item.values.singleOrNull() as? JsonObject)?.takeIf { item.size == 1 } ?: item
    }

    private fun JsonObject.text(key: String): String? =
        (this[key] as? JsonPrimitive)?.takeIf { it.isString }?.content

    /** Lee un tricount de la respuesta de enlazar. Solo cuenta a los miembros activos. */
    fun group(registry: JsonObject): TricountGroup {
        val members = registry["memberships"]?.jsonArray.orEmpty().mapNotNull { element ->
            val member = unwrap(element)
            val alias = member["alias"] as? JsonObject
            val name = alias?.text("display_name") ?: alias?.text("name")
            val uuid = member.text("uuid")
            if (uuid == null || name == null || member.text("status") != "ACTIVE") null else TricountMember(uuid, name)
        }
        return TricountGroup(
            id = registry.getValue("id").jsonPrimitive.long,
            token = registry.text("public_identifier_token").orEmpty(),
            title = registry.text("title").orEmpty(),
            currency = registry.text("currency") ?: "EUR",
            members = members,
        )
    }

    /** Mensaje de error del servidor, si lo trae: {"Error": [{"error_description": "..."}]}. */
    fun error(response: JsonObject): String? =
        (response["Error"] as? JsonArray)
            ?.firstNotNullOfOrNull { (it as? JsonObject)?.text("error_description") }

    internal fun installation(session: TricountSession) = buildJsonObject {
        put("app_installation_uuid", session.appId)
        put("client_public_key", session.publicKeyPem)
        put("device_description", "Android")
    }

    internal fun synchronization(token: String) = buildJsonObject {
        put("all_registry_active", buildJsonArray { add(buildJsonObject { put("public_identifier_token", token) }) })
        putJsonArray("all_registry_archived") {}
        putJsonArray("all_registry_deleted") {}
    }
}
