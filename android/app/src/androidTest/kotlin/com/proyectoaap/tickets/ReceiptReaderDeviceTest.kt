package com.proyectoaap.tickets

import android.graphics.ImageDecoder
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.proyectoaap.tickets.data.Validation
import com.proyectoaap.tickets.llm.Accelerator
import com.proyectoaap.tickets.llm.ReaderSettings
import com.proyectoaap.tickets.llm.Reading
import com.proyectoaap.tickets.llm.ReceiptReader
import java.io.File
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Lee en el móvil los tickets de `files/bench/` y deja el resultado en `files/bench/out.jsonl`.
 *
 * Necesita el modelo en `files/models/` y las imágenes copiadas con adb; sin ellos se salta.
 * La comparación con las salidas del PC la hace `scripts/device_bench.py`.
 */
@RunWith(AndroidJUnit4::class)
class ReceiptReaderDeviceTest {
    @Test
    fun leeLosTicketsDePrueba() = runBlocking {
        val arguments = InstrumentationRegistry.getArguments()
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val threads = arguments.getString("threads")?.toInt() ?: ReaderSettings.DEFAULT_THREADS
        val useGrammar = arguments.getString("grammar") != "false"
        val accelerator = Accelerator.named(arguments.getString("accelerator")?.uppercase()) ?: Accelerator.CPU
        val reader = ReceiptReader(context) { ReaderSettings(accelerator, threads) }
        val bench = File(context.getExternalFilesDir(null), "bench")
        val images = bench.listFiles { file -> file.extension in setOf("jpg", "jpeg", "png") }
            ?.sortedBy { it.name }.orEmpty()
        assumeTrue("falta el modelo en ${reader.files.folder} (${reader.files.folder.list()?.toList()})", reader.files.ready)
        assumeTrue("faltan imágenes en $bench", images.isNotEmpty())

        val loadStart = System.nanoTime()
        reader.load()
        val loadMillis = (System.nanoTime() - loadStart) / 1e6

        File(bench, "out.jsonl").bufferedWriter().use { out ->
            for (image in images) {
                // Si la lectura falla se apunta como salida vacía.
                val reading = runCatching {
                    reader.read(ReceiptReader.decode(ImageDecoder.createSource(image)), useGrammar)
                }.getOrElse { Reading("", 0.0, 0.0, 0, 0) }
                val valid = runCatching { reading.receipt() }
                val warnings = valid.getOrNull()?.let { Validation.check(it).map { w -> w.kind.name } }
                out.write(
                    buildString {
                        append("{\"image\":\"").append(image.name).append("\",")
                        append("\"threads\":").append(threads).append(',')
                        append("\"accelerator\":\"").append(reading.accelerator.name).append("\",")
                        append("\"grammar\":").append(useGrammar).append(',')
                        append("\"load_ms\":").append(loadMillis.toLong()).append(',')
                        append("\"prompt_ms\":").append(reading.promptMillis.toLong()).append(',')
                        append("\"generation_ms\":").append(reading.generationMillis.toLong()).append(',')
                        append("\"prompt_tokens\":").append(reading.promptTokens).append(',')
                        append("\"output_tokens\":").append(reading.outputTokens).append(',')
                        append("\"peak_rss_mb\":").append(peakRssMegabytes()).append(',')
                        append("\"valid\":").append(valid.isSuccess).append(',')
                        append("\"warnings\":\"").append(warnings?.joinToString(" ").orEmpty()).append("\",")
                        append("\"output\":").append(kotlinx.serialization.json.JsonPrimitive(reading.text))
                        append("}\n")
                    },
                )
            }
        }
        reader.close()
        assertTrue(File(bench, "out.jsonl").length() > 0)
    }

    /** Memoria física máxima que ha llegado a ocupar el proceso (VmHWM), en MB. */
    private fun peakRssMegabytes(): Long =
        File("/proc/self/status").readLines().first { it.startsWith("VmHWM") }
            .filter { it.isDigit() }.toLong() / 1024
}
