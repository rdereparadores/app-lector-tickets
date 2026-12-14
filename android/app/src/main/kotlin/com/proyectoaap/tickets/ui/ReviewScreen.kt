package com.proyectoaap.tickets.ui

import android.content.Context
import android.content.Intent
import android.graphics.BitmapFactory
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.data.Export
import com.proyectoaap.tickets.data.ItemDraft
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Splitter
import com.proyectoaap.tickets.data.Validation
import com.proyectoaap.tickets.data.Warning

/**
 * Revisión del ticket: todos los campos se pueden corregir antes de guardar.
 *
 * Los avisos aritméticos se recalculan con cada cambio, así se ve al momento si una
 * corrección hace cuadrar el ticket. Un aviso no impide guardar; un formato inválido, sí.
 */
@Composable
fun ReviewScreen(model: TicketsViewModel, onBack: () -> Unit, onSaved: () -> Unit, onSplit: () -> Unit) {
    val editing by model.editing.collectAsStateWithLifecycle()
    val draft = editing.draft
    val errors = draft.errors()
    val receipt = draft.toReceipt()
    val warnings = if (errors.isEmpty()) Validation.check(receipt) else emptyList()
    var showPhoto by rememberSaveable { mutableStateOf(false) }

    BackHandler(onBack = onBack)

    Screen(
        title = stringResource(R.string.review_title),
        onBack = onBack,
        actions = { if (errors.isEmpty()) ShareMenu(receipt) },
        bottomBar = {
            Surface(tonalElevation = 3.dp) {
                Box(modifier = Modifier.fillMaxWidth().navigationBarsPadding().imePadding(), contentAlignment = Alignment.Center) {
                    Button(
                        onClick = { model.save(onSaved) },
                        enabled = errors.isEmpty(),
                        modifier = Modifier.widthIn(max = ContentWidth).fillMaxWidth().padding(16.dp),
                    ) { Text(stringResource(R.string.review_save)) }
                }
            }
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                modifier = Modifier.widthIn(max = ContentWidth).verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                // Cabecera: cuánto tardó y con qué chip, y la foto para comparar.
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    editing.accelerator?.let { AcceleratorLabel(it) }
                    editing.seconds?.let {
                        Text(
                            stringResource(R.string.review_seconds, it),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.weight(1f))
                    if (editing.photoPath != null) {
                        TextButton(onClick = { showPhoto = !showPhoto }) {
                            AppIcon(R.drawable.ic_image, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.size(8.dp))
                            Text(stringResource(if (showPhoto) R.string.review_photo_hide else R.string.review_photo_show))
                        }
                    }
                }
                if (showPhoto) editing.photoPath?.let { Photo(it) }
                if (errors.isNotEmpty()) ErrorText(stringResource(R.string.review_fix_errors))
                if (warnings.isNotEmpty()) Warnings(warnings)

                Section(stringResource(R.string.section_general)) {
                    Field(R.string.field_merchant, draft.merchant, "merchant") { v -> model.edit { it.copy(merchant = v) } }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Field(R.string.field_date, draft.date, "date", Modifier.weight(3f), "date" in errors) { v ->
                            model.edit { it.copy(date = v) }
                        }
                        Field(R.string.field_time, draft.time, "time", Modifier.weight(2f), "time" in errors) { v ->
                            model.edit { it.copy(time = v) }
                        }
                    }
                }

                Section(stringResource(R.string.field_items_count, draft.items.size)) {
                    draft.items.forEachIndexed { index, item ->
                        if (index > 0) HorizontalDivider()
                        ItemCard(
                            index = index, item = item, errors = errors,
                            onChange = { change -> model.editItem(index, change) },
                            onRemove = { model.removeItem(index) },
                        )
                    }
                    OutlinedButton(onClick = model::addItem) {
                        AppIcon(R.drawable.ic_add, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.size(8.dp))
                        Text(stringResource(R.string.field_item_add))
                    }
                }

                Section(stringResource(R.string.section_totals)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        MoneyField(R.string.field_discount, draft.discount, "discount", Modifier.weight(1f), "discount" in errors) { v ->
                            model.edit { it.copy(discount = v) }
                        }
                        MoneyField(R.string.field_tip, draft.tip, "tip", Modifier.weight(1f), "tip" in errors) { v ->
                            model.edit { it.copy(tip = v) }
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        MoneyField(R.string.field_tax, draft.tax, "tax", Modifier.weight(1f), "tax" in errors) { v ->
                            model.edit { it.copy(tax = v) }
                        }
                        MoneyField(R.string.field_total, draft.total, "total", Modifier.weight(1f), "total" in errors) { v ->
                            model.edit { it.copy(total = v) }
                        }
                    }
                    Field(R.string.field_currency, draft.currency, "currency", isError = "currency" in errors) { v ->
                        model.edit { it.copy(currency = v.uppercase()) }
                    }
                }

                Section(stringResource(R.string.field_payment)) {
                    // `FlowRow` pasa a la línea siguiente lo que no cabe en una pantalla estrecha.
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        val options = listOf(
                            "cash" to R.string.payment_cash, "card" to R.string.payment_card,
                            "other" to R.string.payment_other, null to R.string.payment_none,
                        )
                        for ((value, label) in options) {
                            FilterChip(
                                selected = draft.paymentMethod == value,
                                onClick = { model.edit { it.copy(paymentMethod = value) } },
                                label = { Text(stringResource(label)) },
                            )
                        }
                    }
                }

                // Reparto entre personas: resumen si ya está hecho y acceso a su pantalla.
                val split = editing.split
                val result = if (split != null && errors.isEmpty()) Splitter.compute(receipt, split) else null
                if (split != null && result != null) Result(receipt, split, result)
                OutlinedButton(onClick = onSplit, enabled = errors.isEmpty(), modifier = Modifier.fillMaxWidth()) {
                    AppIcon(R.drawable.ic_people, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.size(8.dp))
                    Text(stringResource(if (split == null) R.string.split_start else R.string.split_edit))
                }
            }
        }
    }
}

@Composable
private fun ItemCard(
    index: Int,
    item: ItemDraft,
    errors: Set<String>,
    onChange: ((ItemDraft) -> ItemDraft) -> Unit,
    onRemove: () -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
            Field(
                R.string.field_item_name, item.name, "item$index.name", Modifier.weight(1f),
                isError = "items.$index.name" in errors,
            ) { v -> onChange { it.copy(name = v) } }
            IconButton(onClick = onRemove) {
                AppIcon(
                    R.drawable.ic_close,
                    stringResource(R.string.field_item_remove),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            MoneyField(R.string.field_item_qty, item.qty, "item$index.qty", Modifier.weight(1f), "items.$index.qty" in errors) { v ->
                onChange { it.copy(qty = v) }
            }
            MoneyField(
                R.string.field_item_unit, item.unitPrice, "item$index.unit", Modifier.weight(1f),
                "items.$index.unit_price" in errors,
            ) { v -> onChange { it.copy(unitPrice = v) } }
            MoneyField(
                R.string.field_item_total, item.total, "item$index.total", Modifier.weight(1f),
                "items.$index.total" in errors,
            ) { v -> onChange { it.copy(total = v) } }
        }
    }
}

@Composable
private fun Warnings(warnings: List<Warning>) {
    val colors = MaterialTheme.colorScheme
    Card(colors = CardDefaults.cardColors(containerColor = colors.tertiaryContainer, contentColor = colors.onTertiaryContainer)) {
        Row(modifier = Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            AppIcon(R.drawable.ic_warning)
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(stringResource(R.string.review_warnings), style = MaterialTheme.typography.titleSmall)
                for (warning in warnings) Text("• " + warningText(warning), style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

@Composable
private fun warningText(warning: Warning): String = when (warning.kind) {
    Warning.Kind.LINE -> stringResource(R.string.warning_line, warning.detail)
    Warning.Kind.SUM -> {
        val (items, total) = warning.detail.split(" / ")
        stringResource(R.string.warning_sum, items, total)
    }
    Warning.Kind.UNCHECKED -> stringResource(R.string.warning_unchecked)
    Warning.Kind.TAX -> stringResource(R.string.warning_tax)
    Warning.Kind.MISSING ->
        stringResource(if (warning.detail == "merchant") R.string.warning_missing_merchant else R.string.warning_missing_date)
}

@Composable
private fun Field(
    label: Int,
    value: String,
    tag: String,
    modifier: Modifier = Modifier.fillMaxWidth(),
    isError: Boolean = false,
    keyboard: KeyboardType = KeyboardType.Text,
    onChange: (String) -> Unit,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        label = { Text(stringResource(label)) },
        isError = isError,
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = keyboard),
        modifier = modifier.testTag(tag),
    )
}

@Composable
private fun MoneyField(label: Int, value: String, tag: String, modifier: Modifier, isError: Boolean, onChange: (String) -> Unit) =
    Field(label, value, tag, modifier, isError, KeyboardType.Decimal, onChange)

@Composable
private fun Photo(path: String) {
    val bitmap = remember(path) { BitmapFactory.decodeFile(path)?.asImageBitmap() }
    bitmap?.let {
        Image(
            bitmap = it, contentDescription = null, contentScale = ContentScale.Fit,
            modifier = Modifier.fillMaxWidth().heightIn(max = 480.dp).clip(RoundedCornerShape(16.dp)),
        )
    }
}

/** Compartir el ticket como texto con cualquier app (mensajería, notas, correo). */
@Composable
private fun ShareMenu(receipt: Receipt) {
    val context = LocalContext.current
    var open by remember { mutableStateOf(false) }
    IconButton(onClick = { open = true }) { AppIcon(R.drawable.ic_share, stringResource(R.string.review_share)) }
    DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
        val formats = listOf(
            R.string.review_share_summary to { Export.summary(receipt) },
            R.string.review_share_json to { receipt.toJson() },
            R.string.review_share_csv to { Export.csv(receipt) },
        )
        for ((label, text) in formats) {
            DropdownMenuItem(
                text = { Text(stringResource(label)) },
                onClick = { open = false; share(context, text()) },
            )
        }
    }
}

internal fun share(context: Context, text: String) {
    val intent = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
    context.startActivity(Intent.createChooser(intent, null))
}
