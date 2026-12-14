package com.proyectoaap.tickets.tricount

import com.proyectoaap.tickets.data.Item
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.data.Splitter
import java.math.BigInteger
import java.security.KeyPairGenerator
import java.security.interfaces.RSAPublicKey
import java.util.Base64
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TricountTest {
    private val group = TricountGroup(
        id = 7, token = "tAbCdEfGh123", title = "Piso", currency = "EUR",
        members = listOf(TricountMember("u-ana", "Ana"), TricountMember("u-eva", "Eva"), TricountMember("u-luis", "Luis")),
    )

    private fun receipt(currency: String? = "EUR", date: String? = "2026-11-07", time: String? = "18:42") = Receipt(
        merchant = "HIPER", date = date, time = time, currency = currency,
        items = listOf(Item("HUEVOS", 1.0, null, 3.05), Item("RESTO", 1.0, null, 12.6)),
        discount = null, tip = null, tax = null, total = 15.65, paymentMethod = null,
    )

    private val split = Split().withPerson("ana").withPerson("Eva").withPerson("Luis")
        .toggled(0, "Eva").toggled(0, "Luis").copy(payer = "Luis")

    private fun expense(receipt: Receipt = receipt(), split: Split = this.split, group: TricountGroup = this.group) =
        Tricount.expense(receipt, split, Splitter.compute(receipt, split)!!, group, "id-1", "2026-12-14")

    @Test
    fun `el codigo sale del enlace o del codigo suelto`() {
        assertEquals("tAbCdEfGh123", Tricount.linkToken(" https://tricount.com/tAbCdEfGh123 "))
        assertEquals("tAbCdEfGh123", Tricount.linkToken("https://www.tricount.com/en/tAbCdEfGh123?x=1"))
        assertEquals("tAbCdEfGh123", Tricount.linkToken("tAbCdEfGh123"))
        assertNull(Tricount.linkToken("https://tricount.com/en/terms"))
        assertNull(Tricount.linkToken(""))
    }

    @Test
    fun `el gasto va en negativo con la parte exacta de cada miembro`() {
        val body = (expense() as TricountExpense.Ready).body
        assertEquals("-15.65", body["amount"]!!.jsonObject["value"]!!.jsonPrimitive.content)
        assertEquals("u-luis", body["membership_uuid_owner"]!!.jsonPrimitive.content)
        assertEquals("2026-11-07 18:42:00.000000", body["date"]!!.jsonPrimitive.content)
        assertEquals("HIPER", body["description"]!!.jsonPrimitive.content)
        val parts = body["allocations"]!!.jsonArray.associate {
            it.jsonObject["membership_uuid"]!!.jsonPrimitive.content to
                it.jsonObject["amount"]!!.jsonObject["value"]!!.jsonPrimitive.content
        }
        assertEquals(mapOf("u-ana" to "-7.25", "u-eva" to "-4.20", "u-luis" to "-4.20"), parts)
    }

    @Test
    fun `la foto subida se adjunta por su identificador y sin ella no hay adjunto`() {
        val receipt = receipt()
        val result = Splitter.compute(receipt, split)!!
        val with = Tricount.expense(receipt, split, result, group, "id-1", "2026-12-14", attachment = 99) as TricountExpense.Ready
        assertEquals("99", with.body["attachment"]!!.jsonArray.single().jsonObject["id"]!!.jsonPrimitive.content)
        assertNull((expense() as TricountExpense.Ready).body["attachment"])
    }

    @Test
    fun `sin fecha se usa la de hoy a mediodia`() {
        val body = (expense(receipt(date = null, time = null)) as TricountExpense.Ready).body
        assertEquals("2026-12-14 12:00:00.000000", body["date"]!!.jsonPrimitive.content)
    }

    @Test
    fun `no se envia si alguien no es del tricount`() {
        val other = split.withPerson("Marta")
        assertEquals(TricountExpense.Blocked(TricountProblem.NotMembers(listOf("Marta"))), expense(split = other))
    }

    @Test
    fun `no se envia con otra moneda ni con importes raros`() {
        assertEquals(TricountExpense.Blocked(TricountProblem.Currency("USD", "EUR")), expense(receipt(currency = "USD")))
        val free = receipt().copy(total = 0.0)
        assertEquals(TricountExpense.Blocked(TricountProblem.Amount), expense(free))
    }

    @Test
    fun `la clave publica se escribe en PKCS1`() {
        val der = Tricount.der(0x30, Tricount.der(0x02, byteArrayOf(0, 0xFF.toByte())) + Tricount.der(0x02, byteArrayOf(1, 0, 1)))
        assertArrayEquals(byteArrayOf(0x30, 9, 2, 2, 0, 0xFF.toByte(), 2, 3, 1, 0, 1), der)
        val pem = Tricount.publicKeyPem(BigInteger.valueOf(255), BigInteger.valueOf(65537))
        assertEquals("-----BEGIN RSA PUBLIC KEY-----\n${Base64.getEncoder().encodeToString(der)}\n-----END RSA PUBLIC KEY-----\n", pem)
    }

    @Test
    fun `la clave de 2048 bits coincide con la que lleva dentro el formato de Java`() {
        val key = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair().public as RSAPublicKey
        val pem = Tricount.publicKeyPem(key.modulus, key.publicExponent)
        val der = Base64.getMimeDecoder().decode(pem.lines().filter { !it.startsWith("-----") }.joinToString(""))
        // El formato X.509 de Java termina con la clave PKCS#1 tal cual.
        assertArrayEquals(key.encoded.takeLast(der.size).toByteArray(), der)
        assertEquals(true, pem.lines().all { it.length <= 64 })
    }

    @Test
    fun `se lee el tricount de la respuesta y solo los miembros activos`() {
        val response = Json.parseToJsonElement(
            """{"Response":[{"RegistrySynchronization":{"all_registry_active":[{"id":12,"title":"Piso","currency":"EUR",
            "public_identifier_token":"tAbCdEfGh123","memberships":[
            {"RegistryMembershipNonUser":{"uuid":"u1","status":"ACTIVE","alias":{"display_name":"Ana"}}},
            {"uuid":"u2","status":"ACTIVE","alias":{"display_name":"Eva"}},
            {"uuid":"u3","status":"DELETED","alias":{"display_name":"Luis"}}]}]}}]}""",
        ).jsonObject
        val registry = Tricount.find(response, "RegistrySynchronization")!!["all_registry_active"]!!.jsonArray[0].jsonObject
        assertEquals(
            TricountGroup(12, "tAbCdEfGh123", "Piso", "EUR", listOf(TricountMember("u1", "Ana"), TricountMember("u2", "Eva"))),
            Tricount.group(registry),
        )
    }

    @Test
    fun `se lee el mensaje de error del servidor`() {
        val response = Json.parseToJsonElement("""{"Error":[{"error_description":"Registry not found."}]}""").jsonObject
        assertEquals("Registry not found.", Tricount.error(response))
    }
}
