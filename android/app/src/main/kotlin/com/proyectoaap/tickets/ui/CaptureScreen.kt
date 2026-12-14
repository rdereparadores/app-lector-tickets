package com.proyectoaap.tickets.ui

import android.app.Activity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult
import com.proyectoaap.tickets.R
import com.proyectoaap.tickets.llm.Accelerator

/**
 * Foto del ticket y lectura.
 *
 * La foto la hace el escáner de documentos de ML Kit: abre la cámara, detecta los bordes
 * del papel, lo recorta y lo endereza. Corre en los servicios de Google Play del móvil,
 * sin enviar la imagen a ningún sitio, y la app no necesita el permiso de cámara.
 */
@Composable
fun CaptureScreen(model: TicketsViewModel, onBack: () -> Unit, onRead: () -> Unit) {
    val state by model.scan.collectAsStateWithLifecycle()
    val preview by model.preview.collectAsStateWithLifecycle()
    val settings by model.settings.collectAsStateWithLifecycle()
    val available by model.available.collectAsStateWithLifecycle()
    val activity = LocalContext.current as Activity
    var scannerError by remember { mutableStateOf<String?>(null) }

    val scannerLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { result ->
        val page = GmsDocumentScanningResult.fromActivityResultIntent(result.data)?.pages?.firstOrNull()
        page?.imageUri?.let(model::read)
    }
    val galleryLauncher = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        uri?.let(model::read)
    }

    // Cuando la lectura termina, se pasa a la revisión.
    LaunchedEffect(state) { if (state is ScanState.Done) onRead() }
    BackHandler(enabled = state is ScanState.Reading) { model.cancelRead() }

    Screen(title = stringResource(R.string.capture_title), onBack = { model.cancelRead(); onBack() }) { padding ->
        Centered(padding) {
            when (val current = state) {
                is ScanState.Reading -> {
                    preview?.let { photo ->
                        Image(
                            bitmap = photo.asImageBitmap(),
                            contentDescription = null,
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.heightIn(max = 320.dp).clip(RoundedCornerShape(16.dp)),
                        )
                    }
                    Text(stringResource(R.string.capture_reading), style = MaterialTheme.typography.titleLarge)
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth(0.7f))
                    Text(
                        if (current.tokens == 0) stringResource(R.string.capture_looking)
                        else stringResource(R.string.capture_tokens, current.tokens),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    AcceleratorLabel(settings.acceleratorFor(available))
                    OutlinedButton(onClick = model::cancelRead) { Text(stringResource(R.string.cancel)) }
                }
                else -> {
                    IconBadge(R.drawable.ic_receipt)
                    Text(stringResource(R.string.capture_headline), style = MaterialTheme.typography.headlineSmall)
                    Text(
                        stringResource(R.string.capture_hint),
                        textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (current is ScanState.Failed) {
                        ErrorText(stringResource(R.string.capture_failed, current.reason))
                    }
                    scannerError?.let { ErrorText(stringResource(R.string.capture_scanner_failed, it)) }
                    Spacer(Modifier.height(4.dp))
                    OptionCard(
                        icon = R.drawable.ic_camera,
                        title = stringResource(R.string.capture_camera),
                        text = stringResource(R.string.capture_camera_text),
                        highlighted = true,
                        onClick = {
                            scannerError = null
                            val options = GmsDocumentScannerOptions.Builder()
                                .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL)
                                .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
                                .setPageLimit(1)
                                .setGalleryImportAllowed(false)
                                .build()
                            GmsDocumentScanning.getClient(options).getStartScanIntent(activity)
                                .addOnSuccessListener { sender ->
                                    scannerLauncher.launch(IntentSenderRequest.Builder(sender).build())
                                }
                                .addOnFailureListener { error -> scannerError = error.message ?: "error" }
                        },
                    )
                    OptionCard(
                        icon = R.drawable.ic_image,
                        title = stringResource(R.string.capture_gallery),
                        text = stringResource(R.string.capture_gallery_text),
                        highlighted = false,
                        onClick = {
                            galleryLauncher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                        },
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        AppIcon(
                            R.drawable.ic_lock,
                            modifier = Modifier.size(16.dp),
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            stringResource(R.string.capture_privacy),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}

/** Botón grande con icono, título y una línea de explicación. */
@Composable
private fun OptionCard(@DrawableRes icon: Int, title: String, text: String, highlighted: Boolean, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Card(
        onClick = onClick,
        colors = CardDefaults.cardColors(
            containerColor = if (highlighted) colors.primaryContainer else colors.surfaceContainerHigh,
            contentColor = if (highlighted) colors.onPrimaryContainer else colors.onSurface,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(20.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            AppIcon(icon, modifier = Modifier.size(32.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleMedium)
                Text(text, style = MaterialTheme.typography.bodySmall)
            }
            AppIcon(R.drawable.ic_chevron)
        }
    }
}

/** «Con NPU»: el chip que está haciendo (o hizo) la lectura. */
@Composable
internal fun AcceleratorLabel(accelerator: Accelerator) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(50))
            .background(MaterialTheme.colorScheme.secondaryContainer)
            .padding(horizontal = 12.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val color = MaterialTheme.colorScheme.onSecondaryContainer
        AppIcon(R.drawable.ic_chip, modifier = Modifier.size(16.dp), tint = color)
        Text(stringResource(R.string.accelerator_with, accelerator.name), style = MaterialTheme.typography.labelMedium, color = color)
    }
}
