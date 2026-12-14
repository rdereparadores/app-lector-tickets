package com.proyectoaap.tickets.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.data.Receipt
import com.proyectoaap.tickets.data.Split
import com.proyectoaap.tickets.data.SplitResult
import com.proyectoaap.tickets.tricount.TricountExpense
import com.proyectoaap.tickets.tricount.TricountProblem

@Composable
private fun Working(state: TricountState) {
    when (state) {
        TricountState.Working -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
            Note(stringResource(R.string.tricount_working))
        }
        is TricountState.Failed -> ErrorText(stringResource(R.string.tricount_failed, state.reason))
        TricountState.Idle -> Unit
    }
}

/**
 * Bloque de ajustes de la integración con Tricount: enlazar un grupo con su enlace,
 * decir quién es el usuario dentro de él y desenlazarlo.
 */
@Composable
internal fun TricountSettings(model: TicketsViewModel) {
    val link by model.tricount.collectAsStateWithLifecycle()
    val state by model.tricountState.collectAsStateWithLifecycle()
    var text by rememberSaveable { mutableStateOf("") }
    var confirmUnlink by rememberSaveable { mutableStateOf(false) }
    val busy = state == TricountState.Working

    Section(stringResource(R.string.tricount_title)) {
        val current = link
        if (current == null) {
            Note(stringResource(R.string.tricount_intro))
            OutlinedTextField(
                value = text,
                onValueChange = { text = it; model.clearTricountError() },
                label = { Text(stringResource(R.string.tricount_link_field)) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { model.linkTricount(text) }),
                modifier = Modifier.fillMaxWidth().testTag("tricountLink"),
            )
            Working(state)
            Button(onClick = { model.linkTricount(text) }, enabled = text.isNotBlank() && !busy) {
                Text(stringResource(R.string.tricount_link))
            }
            Note(stringResource(R.string.tricount_warning))
        } else {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                AppIcon(R.drawable.ic_check)
                Column(modifier = Modifier.weight(1f)) {
                    Text(current.group.title, style = MaterialTheme.typography.bodyLarge)
                    Note(stringResource(R.string.tricount_linked, current.group.members.size, current.group.currency))
                }
            }
            Note(stringResource(R.string.tricount_me))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (member in current.group.members) {
                    FilterChip(
                        selected = current.me == member.uuid,
                        onClick = { model.setTricountMe(member.uuid.takeIf { current.me != it }) },
                        label = { Text(member.name) },
                    )
                }
            }
            Working(state)
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedButton(onClick = model::refreshTricount, enabled = !busy) { Text(stringResource(R.string.tricount_refresh)) }
                TextButton(onClick = { confirmUnlink = true }, enabled = !busy) { Text(stringResource(R.string.tricount_unlink)) }
            }
        }
    }

    if (confirmUnlink) {
        AlertDialog(
            onDismissRequest = { confirmUnlink = false },
            title = { Text(stringResource(R.string.tricount_unlink_title)) },
            text = { Text(stringResource(R.string.tricount_unlink_text)) },
            confirmButton = {
                TextButton(onClick = { model.unlinkTricount(); confirmUnlink = false }) { Text(stringResource(R.string.tricount_unlink)) }
            },
            dismissButton = { TextButton(onClick = { confirmUnlink = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/**
 * Bloque de la pantalla de reparto: enviar el reparto a Tricount o quitar el ya enviado.
 * Solo aparece con un grupo enlazado. Nada se envía sin pasar por la vista previa.
 */
@Composable
internal fun TricountSend(model: TicketsViewModel, receipt: Receipt, split: Split, result: SplitResult) {
    val link by model.tricount.collectAsStateWithLifecycle()
    val state by model.tricountState.collectAsStateWithLifecycle()
    val editing by model.editing.collectAsStateWithLifecycle()
    val group = link?.group ?: return
    var preview by rememberSaveable { mutableStateOf(false) }
    var withPhoto by rememberSaveable { mutableStateOf(false) }
    var confirmRemove by rememberSaveable { mutableStateOf(false) }
    val busy = state == TricountState.Working
    val sent = editing.tricount

    Section(stringResource(R.string.tricount_title)) {
        if (sent != null) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                AppIcon(R.drawable.ic_check)
                Text(stringResource(R.string.tricount_sent, sent.title), style = MaterialTheme.typography.bodyLarge)
            }
            Note(stringResource(R.string.tricount_sent_note))
            Working(state)
            TextButton(onClick = { confirmRemove = true }, enabled = !busy) { Text(stringResource(R.string.tricount_remove)) }
        } else {
            val expense = model.tricountExpense()
            val problem = (expense as? TricountExpense.Blocked)?.problem
            if (problem != null) {
                ErrorText(
                    when (problem) {
                        TricountProblem.NoPayer -> stringResource(R.string.tricount_problem_payer)
                        is TricountProblem.NotMembers ->
                            stringResource(R.string.tricount_problem_members, problem.names.joinToString(", "), group.title)
                        is TricountProblem.Currency ->
                            stringResource(R.string.tricount_problem_currency, problem.receipt, problem.group)
                        TricountProblem.Amount -> stringResource(R.string.tricount_problem_amount)
                    },
                )
            } else {
                Note(stringResource(R.string.tricount_send_note, group.title))
            }
            Working(state)
            Button(
                onClick = { model.clearTricountError(); preview = true },
                enabled = expense is TricountExpense.Ready && !busy,
                modifier = Modifier.fillMaxWidth(),
            ) {
                AppIcon(R.drawable.ic_share, modifier = Modifier.size(18.dp))
                Spacer(Modifier.size(8.dp))
                Text(stringResource(R.string.tricount_send))
            }
        }
    }

    if (preview) {
        AlertDialog(
            onDismissRequest = { preview = false },
            title = { Text(stringResource(R.string.tricount_preview_title, group.title)) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(receipt.merchant ?: "Ticket", style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(R.string.tricount_preview_total, formatMoney(result.totalCents / 100.0, group.currency)))
                    split.payer?.let { Text(stringResource(R.string.tricount_preview_payer, it)) }
                    for (share in result.shares.filter { it.cents > 0 }) {
                        Text("· ${share.person}: ${formatMoney(share.cents / 100.0, group.currency)}")
                    }
                    Note(stringResource(R.string.tricount_preview_note))
                    if (editing.photoPath != null) {
                        // Desmarcada al empezar: la foto puede llevar datos personales y la ve todo el grupo.
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .toggleable(value = withPhoto, role = Role.Checkbox, onValueChange = { withPhoto = it })
                                .testTag("tricountPhoto"),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Checkbox(checked = withPhoto, onCheckedChange = null)
                            Column {
                                Text(stringResource(R.string.tricount_photo))
                                Note(stringResource(R.string.tricount_photo_note))
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { preview = false; model.sendToTricount(withPhoto) }) { Text(stringResource(R.string.tricount_send_confirm)) }
            },
            dismissButton = { TextButton(onClick = { preview = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }

    if (confirmRemove) {
        AlertDialog(
            onDismissRequest = { confirmRemove = false },
            title = { Text(stringResource(R.string.tricount_remove_title)) },
            text = { Text(stringResource(R.string.tricount_remove_text)) },
            confirmButton = {
                TextButton(onClick = { confirmRemove = false; model.removeFromTricount() }) { Text(stringResource(R.string.tricount_remove)) }
            },
            dismissButton = { TextButton(onClick = { confirmRemove = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}
