package com.proyectoaap.tickets

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.proyectoaap.tickets.ui.TicketsApp

/** Única actividad de la app: todo lo demás son pantallas de Compose. */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (savedInstanceState == null) receive(intent)
        setContent { TicketsApp() }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        receive(intent)
    }

    /**
     * Otra app ha compartido un texto con esta. Tricount comparte así el enlace de un grupo:
     * se deja apuntado y la interfaz lo recoge para enlazarlo.
     */
    private fun receive(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        val text = intent.getStringExtra(Intent.EXTRA_TEXT) ?: return
        (application as TicketsApplication).sharedText.value = text
    }
}
