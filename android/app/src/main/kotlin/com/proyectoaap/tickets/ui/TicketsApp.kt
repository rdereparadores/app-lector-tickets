package com.proyectoaap.tickets.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.proyectoaap.tickets.TicketsApplication
import com.proyectoaap.tickets.model.ModelState

/**
 * Raíz de la interfaz: el tema y el grafo de navegación.
 *
 * `NavHost` muestra una pantalla cada vez. El `navController` guarda la pila de
 * pantallas visitadas: `navigate` apila una y `popBackStack` vuelve a la anterior.
 * El `ViewModel` se crea aquí, por encima del grafo, para que lo compartan todas.
 */
@Composable
fun TicketsApp() {
    TicketsTheme {
        val app = LocalContext.current.applicationContext as TicketsApplication
        val model: TicketsViewModel = viewModel(factory = viewModelFactory { initializer { TicketsViewModel(app) } })
        val navController = rememberNavController()

        // Un enlace compartido desde Tricount lleva a ajustes, donde se ve cómo se enlaza.
        val shared by model.sharedText.collectAsStateWithLifecycle()
        LaunchedEffect(shared) {
            shared?.let { text ->
                model.linkTricount(text)
                navController.navigate(Routes.SETTINGS) { launchSingleTop = true }
            }
        }

        NavHost(navController = navController, startDestination = Routes.HISTORY) {
            composable(Routes.HISTORY) {
                HistoryScreen(
                    model = model,
                    onScan = {
                        model.refreshModel()
                        // Sin modelo no se puede leer: primero a descargarlo.
                        val ready = model.modelState.value is ModelState.Ready
                        navController.navigate(if (ready) Routes.CAPTURE else Routes.MODEL)
                    },
                    onOpen = { id -> model.open(id) { navController.navigate(Routes.REVIEW) } },
                    onSettings = { navController.navigate(Routes.SETTINGS) },
                )
            }
            composable(Routes.CAPTURE) {
                CaptureScreen(
                    model = model,
                    onBack = { navController.popBackStack() },
                    onRead = { navController.navigate(Routes.REVIEW) },
                )
            }
            composable(Routes.REVIEW) {
                ReviewScreen(
                    model = model,
                    onBack = {
                        model.discard()
                        navController.popBackStack(Routes.HISTORY, inclusive = false)
                    },
                    // Al guardar se vuelve al historial y se quitan captura y revisión de la pila.
                    onSaved = { navController.popBackStack(Routes.HISTORY, inclusive = false) },
                    onSplit = { navController.navigate(Routes.SPLIT) },
                )
            }
            composable(Routes.SPLIT) {
                SplitScreen(model = model, onBack = { navController.popBackStack() })
            }
            composable(Routes.SETTINGS) {
                SettingsScreen(
                    model = model,
                    onBack = { navController.popBackStack() },
                    onModel = { navController.navigate(Routes.MODEL) },
                )
            }
            composable(Routes.MODEL) {
                ModelScreen(model = model, onBack = { navController.popBackStack() })
            }
        }
    }
}
