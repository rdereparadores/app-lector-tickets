package com.proyectoaap.tickets.ui

import androidx.annotation.DrawableRes
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.proyectoaap.tickets.R
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

// Piezas que comparten todas las pantallas.

/** Ancho máximo del contenido. En una pantalla ancha (el Fold abierto) no se estira de lado a lado. */
internal val ContentWidth = 640.dp

/** Armazón común: barra superior con título y, si procede, flecha de volver. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun Screen(
    title: String,
    onBack: (() -> Unit)? = null,
    actions: @Composable RowScope.() -> Unit = {},
    floatingButton: @Composable () -> Unit = {},
    bottomBar: @Composable () -> Unit = {},
    content: @Composable (PaddingValues) -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title) },
                navigationIcon = {
                    if (onBack != null) {
                        IconButton(onClick = onBack) { AppIcon(R.drawable.ic_back, stringResource(R.string.back)) }
                    }
                },
                actions = actions,
            )
        },
        floatingActionButton = floatingButton,
        bottomBar = bottomBar,
        content = content,
    )
}

/** Icono de `res/drawable`. `description` lo lee el lector de pantalla; `null` si es decorativo. */
@Composable
internal fun AppIcon(
    @DrawableRes id: Int,
    description: String? = null,
    modifier: Modifier = Modifier,
    tint: Color = LocalContentColor.current,
) {
    Icon(painter = painterResource(id), contentDescription = description, modifier = modifier, tint = tint)
}

/** Icono dentro de un círculo de color: cabeceras y estados vacíos. */
@Composable
internal fun IconBadge(@DrawableRes id: Int, size: Dp = 72.dp) {
    Box(
        modifier = Modifier.size(size).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer),
        contentAlignment = Alignment.Center,
    ) {
        AppIcon(id, modifier = Modifier.size(size / 2), tint = MaterialTheme.colorScheme.onPrimaryContainer)
    }
}

/** Bloque con título: agrupa campos o ajustes relacionados dentro de una tarjeta. */
@Composable
internal fun Section(title: String, modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            title,
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.padding(horizontal = 4.dp),
        )
        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)) {
            Column(
                modifier = Modifier.fillMaxWidth().padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
                content = content,
            )
        }
    }
}

/** Contenido centrado en columna, con el ancho acotado. */
@Composable
internal fun Centered(padding: PaddingValues, content: @Composable ColumnScope.() -> Unit) {
    Box(modifier = Modifier.fillMaxSize().padding(padding).padding(24.dp), contentAlignment = Alignment.Center) {
        Column(
            modifier = Modifier.widthIn(max = ContentWidth),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            content = content,
        )
    }
}

@Composable
internal fun ErrorText(text: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        AppIcon(R.drawable.ic_warning, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(20.dp))
        Text(text, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Start)
    }
}

/** Importe como se escribe en el idioma del móvil: «15,65 €». Sin moneda conocida, solo el número. */
internal fun formatMoney(value: Double, currency: String?, locale: Locale = Locale.getDefault()): String {
    val code = runCatching { Currency.getInstance(currency ?: "EUR") }.getOrNull()
    val format = if (code != null) {
        NumberFormat.getCurrencyInstance(locale).apply { this.currency = code }
    } else {
        NumberFormat.getNumberInstance(locale).apply { minimumFractionDigits = 2; maximumFractionDigits = 2 }
    }
    return format.format(value)
}

/** Texto pequeño y atenuado: explicaciones y notas al pie de un bloque. */
@Composable
internal fun Note(text: String) {
    Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
