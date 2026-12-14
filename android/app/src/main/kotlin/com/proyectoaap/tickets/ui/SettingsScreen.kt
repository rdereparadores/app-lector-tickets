package com.proyectoaap.tickets.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.InputChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.proyectoaap.tickets.BuildConfig
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.llm.Accelerator
import com.proyectoaap.tickets.llm.ReaderSettings
import com.proyectoaap.tickets.model.ModelState

/**
 * Ajustes: con qué chip se lee, cuántos núcleos del procesador se usan, el modelo
 * descargado y datos de la app.
 */
@Composable
fun SettingsScreen(model: TicketsViewModel, onBack: () -> Unit, onModel: () -> Unit) {
    val settings by model.settings.collectAsStateWithLifecycle()
    val available by model.available.collectAsStateWithLifecycle()
    val modelState by model.modelState.collectAsStateWithLifecycle()
    val people by model.knownPeople.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { model.refreshModel() }

    Screen(title = stringResource(R.string.settings_title), onBack = onBack) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                modifier = Modifier.widthIn(max = ContentWidth).verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Section(stringResource(R.string.settings_processing)) {
                    // `selectableGroup` dice al lector de pantalla que son opciones excluyentes.
                    Column(modifier = Modifier.selectableGroup()) {
                        for (accelerator in Accelerator.entries) {
                            AcceleratorOption(
                                accelerator = accelerator,
                                selected = settings.acceleratorFor(available) == accelerator,
                                enabled = accelerator in available,
                                onSelect = { model.setAccelerator(accelerator) },
                            )
                        }
                    }
                    Note(stringResource(R.string.settings_processing_note))
                }

                Section(stringResource(R.string.settings_threads)) {
                    SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                        val choices = ReaderSettings.THREAD_CHOICES
                        choices.forEachIndexed { index, threads ->
                            SegmentedButton(
                                selected = settings.threads == threads,
                                onClick = { model.setThreads(threads) },
                                shape = SegmentedButtonDefaults.itemShape(index, choices.size),
                            ) { Text(threads.toString()) }
                        }
                    }
                    Note(stringResource(R.string.settings_threads_note))
                }

                Section(stringResource(R.string.settings_model)) {
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable(onClick = onModel),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        AppIcon(if (modelState is ModelState.Ready) R.drawable.ic_check else R.drawable.ic_download)
                        Column(modifier = Modifier.weight(1f)) {
                            Text(stringResource(R.string.about_model_value), style = MaterialTheme.typography.bodyLarge)
                            Note(
                                stringResource(
                                    when (modelState) {
                                        ModelState.Ready -> R.string.model_ready
                                        is ModelState.Downloading, ModelState.Verifying -> R.string.model_downloading_title
                                        else -> R.string.model_missing
                                    },
                                ),
                            )
                        }
                        AppIcon(R.drawable.ic_chevron)
                    }
                }

                if (people.isNotEmpty()) {
                    Section(stringResource(R.string.settings_people)) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            for (person in people) {
                                InputChip(
                                    selected = false,
                                    onClick = { model.forgetPerson(person) },
                                    label = { Text(person) },
                                    trailingIcon = {
                                        AppIcon(R.drawable.ic_close, stringResource(R.string.split_remove, person), Modifier.size(18.dp))
                                    },
                                )
                            }
                        }
                        Note(stringResource(R.string.settings_people_note))
                    }
                }

                TricountSettings(model)

                Section(stringResource(R.string.settings_about)) {
                    About(R.string.about_version, BuildConfig.VERSION_NAME)
                    HorizontalDivider()
                    About(R.string.about_engine, stringResource(R.string.about_engine_value))
                    HorizontalDivider()
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        AppIcon(R.drawable.ic_lock, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                        Note(stringResource(R.string.about_privacy))
                    }
                }
            }
        }
    }
}

@Composable
private fun AcceleratorOption(accelerator: Accelerator, selected: Boolean, enabled: Boolean, onSelect: () -> Unit) {
    val (title, text) = when (accelerator) {
        Accelerator.CPU -> R.string.accelerator_cpu to R.string.accelerator_cpu_text
        Accelerator.GPU -> R.string.accelerator_gpu to R.string.accelerator_gpu_text
        Accelerator.NPU -> R.string.accelerator_npu to R.string.accelerator_npu_text
    }
    val color = MaterialTheme.colorScheme.onSurface.copy(alpha = if (enabled) 1f else 0.38f)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onSelect)
            .padding(vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // `onClick = null`: el toque lo recoge la fila entera, no solo el círculo.
        RadioButton(selected = selected, onClick = null, enabled = enabled)
        Column(modifier = Modifier.weight(1f)) {
            Text(stringResource(title), style = MaterialTheme.typography.bodyLarge, color = color)
            Text(
                stringResource(if (enabled) text else R.string.accelerator_unavailable),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = if (enabled) 1f else 0.38f),
            )
        }
    }
}

@Composable
private fun About(label: Int, value: String) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(stringResource(label), style = MaterialTheme.typography.bodyLarge)
        Text(value, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
