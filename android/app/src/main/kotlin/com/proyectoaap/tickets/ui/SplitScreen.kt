package com.proyectoaap.tickets.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalIconButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.InputChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.data.Export
import com.proyectoaap.tickets.data.Money
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.data.SplitResult
import com.proyectoaap.tickets.data.Splitter

/**
 * Reparto del ticket entre varias personas.
 *
 * Se dice quiénes participan, quién pagó y, producto a producto, quién lo comparte.
 * El resultado se recalcula con cada toque. Las cuentas están en `data/Split.kt`.
 */
@Composable
fun SplitScreen(model: TicketsViewModel, onBack: () -> Unit) {
    val editing by model.editing.collectAsStateWithLifecycle()
    val known by model.knownPeople.collectAsStateWithLifecycle()
    val link by model.tricount.collectAsStateWithLifecycle()
    val receipt = editing.draft.toReceipt()
    val split = editing.split ?: Split()
    val result = Splitter.compute(receipt, split)
    val context = LocalContext.current

    Screen(
        title = stringResource(R.string.split_title),
        onBack = onBack,
        bottomBar = {
            Surface(tonalElevation = 3.dp) {
                Box(modifier = Modifier.fillMaxWidth().navigationBarsPadding().imePadding(), contentAlignment = Alignment.Center) {
                    Row(
                        modifier = Modifier.widthIn(max = ContentWidth).fillMaxWidth().padding(16.dp),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        OutlinedButton(
                            onClick = { result?.let { share(context, Export.split(receipt, split, it)) } },
                            enabled = result != null,
                            modifier = Modifier.weight(1f),
                        ) {
                            AppIcon(R.drawable.ic_share, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.size(8.dp))
                            Text(stringResource(R.string.review_share))
                        }
                        Button(onClick = onBack, modifier = Modifier.weight(1f)) { Text(stringResource(R.string.split_done)) }
                    }
                }
            }
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                modifier = Modifier.widthIn(max = ContentWidth).verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                People(
                    split = split,
                    // Con un tricount enlazado se proponen sus miembros: son los únicos que se pueden enviar.
                    suggestions = (link?.group?.members?.map { it.name } ?: known)
                        .filter { name -> split.people.none { it.equals(name, ignoreCase = true) } },
                    suggestionsLabel = link?.group?.let { stringResource(R.string.split_from_tricount, it.title) }
                        ?: stringResource(R.string.split_known),
                    onAdd = model::addPerson,
                    onRemove = { name -> model.editSplit { it.withoutPerson(name) } },
                )

                if (split.people.size >= 2) {
                    Section(stringResource(R.string.split_payer)) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            for (person in split.people) {
                                FilterChip(
                                    selected = split.payer == person,
                                    onClick = { model.editSplit { it.copy(payer = person) } },
                                    label = { Text(person) },
                                )
                            }
                        }
                    }

                    Section(stringResource(R.string.split_items)) {
                        Note(stringResource(R.string.split_items_hint))
                        receipt.items.forEachIndexed { index, item ->
                            HorizontalDivider()
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(item.name, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                                Text(
                                    item.total?.let { formatMoney(it, receipt.currency) } ?: "—",
                                    style = MaterialTheme.typography.bodyLarge,
                                    fontWeight = FontWeight.SemiBold,
                                )
                            }
                            val sharers = split.sharersOf(index)
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                for (person in split.people) {
                                    FilterChip(
                                        selected = person in sharers,
                                        onClick = { model.editSplit { it.toggled(index, person) } },
                                        label = { Text(person) },
                                        modifier = Modifier.testTag("item$index.$person"),
                                    )
                                }
                            }
                        }
                    }
                }

                if (result != null) {
                    Result(receipt, split, result)
                    TricountSend(model, receipt, split, result)
                }
            }
        }
    }
}

@Composable
private fun People(
    split: Split,
    suggestions: List<String>,
    suggestionsLabel: String,
    onAdd: (String) -> Unit,
    onRemove: (String) -> Unit,
) {
    var name by rememberSaveable { mutableStateOf("") }
    val add = {
        onAdd(name)
        name = ""
    }
    Section(stringResource(R.string.split_people)) {
        if (split.people.isNotEmpty()) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (person in split.people) {
                    InputChip(
                        selected = false,
                        onClick = { onRemove(person) },
                        label = { Text(person) },
                        trailingIcon = {
                            AppIcon(R.drawable.ic_close, stringResource(R.string.split_remove, person), Modifier.size(18.dp))
                        },
                    )
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(
                value = name,
                onValueChange = { name = it },
                label = { Text(stringResource(R.string.split_name)) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { add() }),
                modifier = Modifier.weight(1f).testTag("person"),
            )
            FilledTonalIconButton(onClick = add, enabled = name.isNotBlank()) {
                AppIcon(R.drawable.ic_add, stringResource(R.string.split_add))
            }
        }
        if (suggestions.isNotEmpty()) {
            Note(suggestionsLabel)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (person in suggestions) {
                    AssistChip(onClick = { onAdd(person) }, label = { Text(person) })
                }
            }
        }
        if (split.people.size < 2) {
            Note(stringResource(R.string.split_need_two))
        }
    }
}

/** Lo que toca a cada persona y quién debe a quién. La comparten esta pantalla y la de revisión. */
@Composable
internal fun Result(receipt: Receipt, split: Split, result: SplitResult) {
    Section(stringResource(R.string.split_result)) {
        for (share in result.shares) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                val paid = if (share.person == split.payer) " · " + stringResource(R.string.split_paid) else ""
                Text(share.person + paid, style = MaterialTheme.typography.bodyLarge)
                Text(
                    formatMoney(share.cents / 100.0, receipt.currency),
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
        if (result.debts.isNotEmpty()) HorizontalDivider()
        for (debt in result.debts) {
            Text(
                stringResource(R.string.split_debt, debt.from, formatMoney(debt.cents / 100.0, receipt.currency), debt.to),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.primary,
            )
        }
        // Lo que no está en ninguna línea (descuento, propina, líneas sin importe) va en proporción.
        val extra = result.totalCents - receipt.items.sumOf { item -> item.total?.let(Money::cents) ?: 0L }
        if (extra != 0L) {
            Note(stringResource(R.string.split_extra, formatMoney(extra / 100.0, receipt.currency)))
        }
    }
}
