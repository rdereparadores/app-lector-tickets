package com.proyectoaap.tickets.ui

import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.proyectoaap.tickets.TicketsApplication
import com.proyectoaap.tickets.data.ItemDraft
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.ReceiptDraft
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.data.Splitter
import com.proyectoaap.tickets.data.db.SavedReceipt
import com.proyectoaap.tickets.llm.Accelerator
import com.proyectoaap.tickets.llm.ReaderSettings
import com.proyectoaap.tickets.llm.ReceiptReader
import com.proyectoaap.tickets.model.ModelState
import com.proyectoaap.tickets.tricount.Tricount
import com.proyectoaap.tickets.tricount.TricountException
import com.proyectoaap.tickets.tricount.TricountExpense
import com.proyectoaap.tickets.tricount.TricountLink
import com.proyectoaap.tickets.tricount.TricountSent
import java.io.File
import java.io.IOException
import java.time.LocalDate
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException

/**
 * Estado de las pantallas. Un `ViewModel` sobrevive a los giros de pantalla y es donde
 * se lanzan los trabajos largos (`viewModelScope`), fuera del hilo de la interfaz.
 */
class TicketsViewModel(private val app: TicketsApplication) : AndroidViewModel(app) {
    private val dao = app.database.receipts()

    val history: StateFlow<List<SavedReceipt>> =
        dao.all().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val modelState: StateFlow<ModelState> = app.downloader.state
    val modelBytes: Long = app.downloader.totalBytes

    private val _scan = MutableStateFlow<ScanState>(ScanState.Idle)
    val scan: StateFlow<ScanState> = _scan

    private val _editing = MutableStateFlow(Editing())
    val editing: StateFlow<Editing> = _editing

    /** La foto que se está leyendo, para enseñarla mientras tanto. */
    private val _preview = MutableStateFlow<Bitmap?>(null)
    val preview: StateFlow<Bitmap?> = _preview

    val settings: StateFlow<ReaderSettings> = app.settings.settings

    /** Chips que ofrece este móvil. Preguntarlo carga la biblioteca nativa: va fuera del hilo de la interfaz. */
    private val _available = MutableStateFlow(setOf(Accelerator.CPU))
    val available: StateFlow<Set<Accelerator>> = _available

    init {
        viewModelScope.launch(Dispatchers.Default) { _available.value = app.reader.available }
    }

    private var job: Job? = null

    // --- Lectura ---

    /** Lee el ticket de una imagen (del escáner o de la galería). */
    fun read(uri: Uri) {
        job?.cancel()
        job = viewModelScope.launch {
            _scan.value = ScanState.Reading(0)
            try {
                val photo = withContext(Dispatchers.IO) {
                    ReceiptReader.decode(ImageDecoder.createSource(app.contentResolver, uri))
                }
                _preview.value = photo
                val reading = app.reader.read(photo) { tokens -> _scan.value = ScanState.Reading(tokens) }
                val receipt = reading.receipt()
                val path = withContext(Dispatchers.IO) { savePhoto(photo) }
                _editing.value = Editing(
                    draft = ReceiptDraft.from(receipt),
                    modelJson = receipt.toJson(),
                    photoPath = path,
                    seconds = (reading.promptMillis + reading.generationMillis) / 1000,
                    accelerator = reading.accelerator,
                )
                _scan.value = ScanState.Done
            } catch (error: SerializationException) {
                _scan.value = ScanState.Failed("el modelo no devolvió un ticket válido")
            } catch (error: IllegalStateException) {
                _scan.value = ScanState.Failed(error.message ?: "error del modelo")
            } catch (error: IOException) {
                _scan.value = ScanState.Failed(error.message ?: "no se pudo abrir la imagen")
            }
        }
    }

    fun cancelRead() {
        app.reader.cancel()
        job?.cancel()
        _preview.value = null
        _scan.value = ScanState.Idle
    }

    private fun savePhoto(photo: Bitmap): String {
        val file = File(app.photos, "${UUID.randomUUID()}.jpg")
        file.outputStream().use { photo.compress(Bitmap.CompressFormat.JPEG, 85, it) }
        return file.path
    }

    // --- Edición ---

    fun edit(change: (ReceiptDraft) -> ReceiptDraft) = _editing.update { it.copy(draft = change(it.draft)) }

    fun editItem(index: Int, change: (ItemDraft) -> ItemDraft) = edit { draft ->
        draft.copy(items = draft.items.mapIndexed { i, item -> if (i == index) change(item) else item })
    }

    fun addItem() = edit { it.copy(items = it.items + ItemDraft()) }

    fun removeItem(index: Int) = _editing.update { current ->
        current.copy(
            draft = current.draft.copy(items = current.draft.items.filterIndexed { i, _ -> i != index }),
            // Las marcas de reparto van por posición: se corren con los productos.
            split = current.split?.withItemRemoved(index),
        )
    }

    // --- Reparto ---

    /** Nombres de repartos anteriores, para proponerlos. */
    val knownPeople: StateFlow<List<String>> = app.people.names

    /** Cambia el reparto del ticket en edición. Sin personas, el ticket queda sin repartir. */
    fun editSplit(change: (Split) -> Split) = _editing.update { current ->
        val next = change(current.split ?: Split())
        current.copy(split = next.takeIf { it.people.isNotEmpty() })
    }

    /** Añade una persona al reparto. Si es el propio usuario (según Tricount), queda como pagador. */
    fun addPerson(name: String) = editSplit { split ->
        val next = split.withPerson(name)
        val me = tricount.value?.myName
        val added = next.people.lastOrNull()?.takeIf { next.people.size > split.people.size }
        if (added != null && me != null && added.equals(me, ignoreCase = true)) next.copy(payer = added) else next
    }

    fun forgetPerson(name: String) = app.people.forget(name)

    /** Abre un ticket guardado para verlo o corregirlo. */
    fun open(id: Long, onLoaded: () -> Unit) = viewModelScope.launch {
        val saved = dao.byId(id) ?: return@launch
        _editing.value = Editing(
            id = saved.id, createdAt = saved.createdAt, draft = ReceiptDraft.from(saved.receipt()),
            modelJson = saved.modelJson, photoPath = saved.photoPath, split = saved.split(),
            tricount = saved.tricount(),
        )
        onLoaded()
    }

    fun save(onSaved: () -> Unit) = viewModelScope.launch {
        val current = _editing.value
        val receipt: Receipt = current.draft.toReceipt()
        dao.save(
            SavedReceipt(
                id = current.id,
                createdAt = if (current.id == 0L) System.currentTimeMillis() else current.createdAt,
                merchant = receipt.merchant, date = receipt.date, total = receipt.total,
                json = receipt.toJson(), modelJson = current.modelJson, photoPath = current.photoPath,
                splitJson = current.split?.toJson(),
                tricountJson = current.tricount?.toJson(),
            ),
        )
        current.split?.let { app.people.remember(it.people) }
        _preview.value = null
        _scan.value = ScanState.Idle
        onSaved()
    }

    /** Descarta un ticket recién leído sin guardarlo: su foto ya no hace falta. */
    fun discard() {
        val current = _editing.value
        if (current.id == 0L) current.photoPath?.let { File(it).delete() }
        _editing.value = Editing()
        _preview.value = null
        _scan.value = ScanState.Idle
    }

    fun delete(saved: SavedReceipt) = viewModelScope.launch {
        dao.delete(saved.id)
        saved.photoPath?.let { File(it).delete() }
    }

    // --- Tricount ---

    /** Grupo de Tricount enlazado. `null` = integración sin usar. */
    val tricount: StateFlow<TricountLink?> = app.tricountStore.link

    private val _tricountState = MutableStateFlow<TricountState>(TricountState.Idle)
    val tricountState: StateFlow<TricountState> = _tricountState

    /** Enlace que otra app ha compartido con esta, pendiente de atender. */
    val sharedText: StateFlow<String?> = app.sharedText

    fun clearTricountError() {
        if (_tricountState.value is TricountState.Failed) _tricountState.value = TricountState.Idle
    }

    private fun tricountCall(work: suspend () -> Unit) {
        if (_tricountState.value == TricountState.Working) return
        _tricountState.value = TricountState.Working
        viewModelScope.launch {
            _tricountState.value = try {
                work()
                TricountState.Idle
            } catch (error: TricountException) {
                TricountState.Failed(error.message ?: "error de Tricount")
            }
        }
    }

    /** Enlaza el grupo de un enlace pegado o compartido desde Tricount. */
    fun linkTricount(text: String) {
        app.sharedText.value = null
        val token = Tricount.linkToken(text)
        if (token == null) {
            _tricountState.value = TricountState.Failed("eso no es un enlace de Tricount")
            return
        }
        tricountCall { app.tricountStore.saveGroup(app.tricount.link(token)) }
    }

    /** Vuelve a pedir el grupo, por si han cambiado sus miembros. */
    fun refreshTricount() {
        val group = tricount.value?.group ?: return
        tricountCall { app.tricountStore.saveGroup(app.tricount.link(group.token)) }
    }

    fun unlinkTricount() = app.tricountStore.unlink()

    fun setTricountMe(uuid: String?) = app.tricountStore.setMe(uuid)

    /** El gasto que se enviaría con el ticket y el reparto actuales, o por qué no se puede. */
    fun tricountExpense(attachment: Long? = null): TricountExpense? {
        val current = _editing.value
        val group = tricount.value?.group ?: return null
        val split = current.split ?: return null
        if (current.draft.errors().isNotEmpty()) return null
        val receipt = current.draft.toReceipt()
        val result = Splitter.compute(receipt, split) ?: return null
        return Tricount.expense(
            receipt, split, result, group, UUID.randomUUID().toString(), LocalDate.now().toString(), attachment,
        )
    }

    /**
     * Envía el reparto a Tricount. Solo se llama tras confirmar la vista previa.
     * Con `withPhoto`, antes sube la foto del ticket y la adjunta al gasto.
     */
    fun sendToTricount(withPhoto: Boolean) {
        val group = tricount.value?.group ?: return
        if (tricountExpense() !is TricountExpense.Ready) return
        if (_editing.value.tricount != null) return
        val photo = _editing.value.photoPath?.let(::File)?.takeIf { withPhoto && it.exists() }
        tricountCall {
            val attachment = photo?.let { app.tricount.uploadAttachment(group.id, it) }
            val ready = tricountExpense(attachment) as? TricountExpense.Ready ?: return@tricountCall
            val entry = app.tricount.createEntry(group.id, ready.body)
            rememberSent(TricountSent(group.id, entry, group.title))
        }
    }

    /** Borra de Tricount el gasto enviado con este ticket. */
    fun removeFromTricount() {
        val sent = _editing.value.tricount ?: return
        tricountCall {
            app.tricount.deleteEntry(sent.registryId, sent.entryId)
            rememberSent(null)
        }
    }

    /** En un ticket ya guardado se apunta al momento: si no, cerrar sin guardar lo perdería. */
    private suspend fun rememberSent(sent: TricountSent?) {
        _editing.update { it.copy(tricount = sent) }
        val id = _editing.value.id
        if (id != 0L) dao.setTricount(id, sent?.toJson())
    }

    // --- Ajustes ---

    /** El cambio se aplica en la siguiente lectura: el lector recarga el modelo si hace falta. */
    fun setAccelerator(accelerator: Accelerator?) = app.settings.update(settings.value.copy(accelerator = accelerator))

    fun setThreads(threads: Int) = app.settings.update(settings.value.copy(threads = threads))

    // --- Modelo ---

    fun refreshModel() = app.downloader.refresh()

    fun downloadModel() {
        viewModelScope.launch { app.downloader.download() }
    }

    fun deleteModel() = viewModelScope.launch {
        app.reader.close()
        app.downloader.delete()
    }
}
