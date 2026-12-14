package com.proyectoaap.tickets.ui

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.BuildConfig
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.model.ModelState

/** Estado y descarga del modelo. */
@Composable
fun ModelScreen(model: TicketsViewModel, onBack: () -> Unit) {
    val state by model.modelState.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { model.refreshModel() }
    val megabytes = { bytes: Long -> (bytes / 1_000_000).toInt() }
    var confirmDelete by remember { mutableStateOf(false) }

    Screen(title = stringResource(R.string.model_title), onBack = onBack) { padding ->
        Centered(padding) {
            IconBadge(if (state is ModelState.Ready) R.drawable.ic_check else R.drawable.ic_download)
            when (val current = state) {
                ModelState.Missing -> {
                    Text(stringResource(R.string.model_missing), style = MaterialTheme.typography.headlineSmall)
                    About(megabytes(model.modelBytes))
                    Button(onClick = model::downloadModel) {
                        AppIcon(R.drawable.ic_download, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.size(8.dp))
                        Text(stringResource(R.string.model_download))
                    }
                }
                is ModelState.Downloading -> {
                    Text(stringResource(R.string.model_downloading_title), style = MaterialTheme.typography.headlineSmall)
                    LinearProgressIndicator(
                        progress = { current.doneBytes.toFloat() / current.totalBytes },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Text(
                        stringResource(R.string.model_downloading, megabytes(current.doneBytes), megabytes(current.totalBytes)),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                ModelState.Verifying -> {
                    Text(stringResource(R.string.model_verifying), style = MaterialTheme.typography.headlineSmall)
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                }
                ModelState.Ready -> {
                    Text(stringResource(R.string.model_ready), style = MaterialTheme.typography.headlineSmall)
                    About(megabytes(model.modelBytes))
                    OutlinedButton(onClick = { confirmDelete = true }) {
                        AppIcon(R.drawable.ic_delete, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.size(8.dp))
                        Text(stringResource(R.string.model_delete))
                    }
                }
                is ModelState.Failed -> {
                    Text(stringResource(R.string.model_failed_title), style = MaterialTheme.typography.headlineSmall)
                    ErrorText(current.reason)
                    Button(onClick = model::downloadModel) { Text(stringResource(R.string.model_retry)) }
                }
            }
            Text(
                stringResource(R.string.model_source, BuildConfig.MODEL_BASE_URL),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text(stringResource(R.string.model_delete_title)) },
            text = { Text(stringResource(R.string.model_delete_text)) },
            confirmButton = {
                TextButton(onClick = { model.deleteModel(); confirmDelete = false }) { Text(stringResource(R.string.delete)) }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

@Composable
private fun About(megabytes: Int) {
    Text(
        stringResource(R.string.model_about, megabytes),
        textAlign = TextAlign.Center,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}
