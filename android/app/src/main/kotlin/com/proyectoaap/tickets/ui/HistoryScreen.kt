package com.proyectoaap.tickets.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.data.db.SavedReceipt
import java.time.Instant
import java.time.LocalDate
import java.time.YearMonth
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/** Lista de tickets guardados, agrupados por mes. Es la pantalla de inicio. */
@Composable
fun HistoryScreen(model: TicketsViewModel, onScan: () -> Unit, onOpen: (Long) -> Unit, onSettings: () -> Unit) {
    val receipts by model.history.collectAsStateWithLifecycle()
    var toDelete by remember { mutableStateOf<SavedReceipt?>(null) }

    Screen(
        title = stringResource(R.string.history_title),
        actions = {
            IconButton(onClick = onSettings) { AppIcon(R.drawable.ic_settings, stringResource(R.string.settings_title)) }
        },
        floatingButton = {
            if (receipts.isNotEmpty()) {
                ExtendedFloatingActionButton(
                    onClick = onScan,
                    icon = { AppIcon(R.drawable.ic_camera) },
                    text = { Text(stringResource(R.string.history_scan)) },
                )
            }
        },
    ) { padding ->
        if (receipts.isEmpty()) {
            Centered(padding) {
                IconBadge(R.drawable.ic_receipt, size = 96.dp)
                Text(stringResource(R.string.history_empty_title), style = MaterialTheme.typography.headlineSmall)
                Text(
                    stringResource(R.string.history_empty),
                    textAlign = TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Button(onClick = onScan) {
                    AppIcon(R.drawable.ic_camera, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.size(8.dp))
                    Text(stringResource(R.string.history_scan))
                }
            }
        } else {
            val months = remember(receipts) { receipts.groupBy(::monthOf) }
            Box(modifier = Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
                LazyColumn(
                    modifier = Modifier.widthIn(max = ContentWidth).fillMaxSize(),
                    // Hueco abajo para que el botón flotante no tape el último ticket.
                    contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 96.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    for ((month, saved) in months) {
                        item(key = "month-$month") { MonthHeader(month, saved) }
                        items(saved, key = { it.id }) { receipt ->
                            ReceiptRow(receipt, onOpen = { onOpen(receipt.id) }, onDelete = { toDelete = receipt })
                        }
                    }
                }
            }
        }
    }

    toDelete?.let { saved ->
        AlertDialog(
            onDismissRequest = { toDelete = null },
            icon = { AppIcon(R.drawable.ic_delete) },
            title = { Text(stringResource(R.string.history_delete_title)) },
            text = { Text(stringResource(R.string.history_delete_text)) },
            confirmButton = {
                TextButton(onClick = { model.delete(saved); toDelete = null }) { Text(stringResource(R.string.delete)) }
            },
            dismissButton = { TextButton(onClick = { toDelete = null }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/** Mes al que pertenece un ticket: el de su fecha o, si no la tiene, el del día en que se guardó. */
private fun monthOf(saved: SavedReceipt): YearMonth =
    saved.date?.let { runCatching { YearMonth.from(LocalDate.parse(it)) }.getOrNull() }
        ?: YearMonth.from(Instant.ofEpochMilli(saved.createdAt).atZone(ZoneId.systemDefault()))

@Composable
private fun MonthHeader(month: YearMonth, receipts: List<SavedReceipt>) {
    val name = remember(month) {
        month.format(DateTimeFormatter.ofPattern("LLLL yyyy", Locale.getDefault()))
            .replaceFirstChar { it.titlecase(Locale.getDefault()) }
    }
    Row(
        modifier = Modifier.fillMaxWidth().padding(start = 4.dp, end = 4.dp, top = 12.dp, bottom = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
        Text(
            pluralStringResource(R.plurals.history_count, receipts.size, receipts.size),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun ReceiptRow(saved: SavedReceipt, onOpen: () -> Unit, onDelete: () -> Unit) {
    // La moneda y el número de productos están dentro del JSON guardado.
    val receipt = remember(saved.json) { runCatching { saved.receipt() }.getOrNull() }
    val merchant = saved.merchant ?: stringResource(R.string.history_no_merchant)
    val date = remember(saved.date) {
        saved.date?.let { text ->
            runCatching { LocalDate.parse(text).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)) }
                .getOrDefault(text)
        }
    }

    Card(
        onClick = onOpen,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(start = 16.dp, top = 12.dp, bottom = 12.dp, end = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier.size(40.dp).clip(CircleShape).background(MaterialTheme.colorScheme.secondaryContainer),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    merchant.firstOrNull { it.isLetterOrDigit() }?.uppercase() ?: "?",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSecondaryContainer,
                )
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(merchant, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                val details = listOfNotNull(
                    date ?: stringResource(R.string.history_no_date),
                    receipt?.items?.size?.let { pluralStringResource(R.plurals.history_items, it, it) },
                    if (saved.corrected) stringResource(R.string.history_corrected) else null,
                    when {
                        saved.tricountJson != null -> stringResource(R.string.history_tricount)
                        saved.splitJson != null -> stringResource(R.string.history_split)
                        else -> null
                    },
                )
                Text(
                    details.joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            saved.total?.let {
                Text(
                    formatMoney(it, receipt?.currency),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
            }
            IconButton(onClick = onDelete) {
                AppIcon(
                    R.drawable.ic_delete,
                    stringResource(R.string.delete),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}
