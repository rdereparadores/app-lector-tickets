---
title: App Android
tags:
  - proyecto-aap
  - android
---

# App Android

Cómo está hecha la app, cómo se compila y cómo se mide. Las medidas y su lectura están en [[Desarrollo]].

```mermaid
graph TD
    A[Escáner de ML Kit o galería] --> B[Imagen a 1024 px]
    B --> C[llama.cpp por JNI: modelo GGUF + proyector]
    C --> D[JSON restringido por gramática]
    D --> E[Avisos aritméticos]
    E --> F[Revisión editable]
    F --> G[Room: historial]
    F --> H[Reparto entre personas]
    H --> I[Compartir o enviar a Tricount]
```

| Captura | Revisión | Reparto |
|---|---|---|
| ![Pantalla de captura](figuras/app-captura.png) | ![Pantalla de revisión](figuras/app-revision.png) | ![Pantalla de reparto](figuras/app-reparto.png) |

## Qué hace

- **Captura**: escáner de documentos de ML Kit (detecta el papel, lo recorta y lo endereza) o una foto de la galería. Sin permiso de cámara.
- **Lectura**: toda dentro del móvil. Tres chips a elegir en ajustes: CPU, GPU (OpenCL, solo el proyector de imagen) y NPU (Hexagon). Por defecto, NPU si el móvil la tiene; si el chip elegido no arranca, sigue con la CPU.
- **Revisión**: todos los campos son editables. Los avisos (cantidad por precio, suma frente al total, impuestos, comercio y fecha) se recalculan con cada cambio y no impiden guardar. Un formato inválido sí desactiva «Guardar».
- **Historial**: tickets por mes. Se guardan la lectura del modelo y la corrección del usuario; si difieren, el ticket sale como «corregido». La foto va a la carpeta privada de la app y se borra con el ticket.
- **Compartir**: resumen, JSON o CSV, como texto a cualquier app.
- **Reparto**: ver abajo.
- **Red**: solo para descargar el modelo y, si se enlaza un grupo, para enviar el gasto a [[Tricount]].

Móvil de pruebas: Galaxy Z Fold7 (SM-F966B, Android 17, Snapdragon 8 Elite, 12 GB).

## Compilar

Todo en `tools/`, dentro del proyecto y fuera de git. No hace falta Android Studio.

| Carpeta | Qué es | Origen |
|---|---|---|
| `tools/jdk` | Temurin JDK 21.0.13 | adoptium.net |
| `tools/gradle` | Gradle 9.9.4 | services.gradle.org |
| `tools/android-sdk` | SDK de Android | dl.google.com |
| `tools/gradle-home` | Lo que descarga Gradle | Google Maven y Maven Central |
| `tools/llama-snapdragon` | llama.cpp b13121 ya compilado para Android con Snapdragon | Publicación oficial `b13121` de github.com/ggml-org/llama.cpp: `llama-b13121-bin-android-arm64-snapdragon.tar.gz` |

Paquetes del SDK, con `sdkmanager`: `platform-tools`, `platforms/android-37.2`, `build-tools/37.0.0`, `ndk/29.0.14206865` y `cmake/3.31.6`.

`scripts/android.ps1` apunta Gradle a esas carpetas:

```powershell
.\scripts\android.ps1 :app:assembleDebug
```

```powershell
.\scripts\android.ps1 :app:installDebug
```

Versiones en `android/gradle/libs.versions.toml`: plugin de Android 9.5.3, Kotlin 2.5.0, Compose BOM 2026.12.00.

## El modelo

Los dos GGUF de [[Exportación]] (651 MB) van fuera del APK, en `Android/data/com.proyectoaap.tickets/files/models/`. La app los descarga en su pantalla «Modelo».

- Se descarga a un fichero `.part`, que solo se renombra si coinciden el tamaño y la huella SHA-256 escritos en `ModelFiles`.
- Si se corta, la descarga sigue donde quedó (cabecera `Range`).
- El origen se fija al compilar con `-PmodelBaseUrl=https://…`. Por defecto es `http://127.0.0.1:8765`, que sirve el PC por USB:

```powershell
uv run python scripts/serve_model.py
```

No hay alojamiento público para el modelo.

## Código

Paquete `com.proyectoaap.tickets`, en `android/app/src/main/kotlin/`. Un módulo y una actividad; lo demás son funciones de Compose.

| Fichero | Qué hace |
|---|---|
| `TicketsApplication.kt` | Objetos que duran lo que la app: lector, base de datos, descarga |
| `cpp/tickets_jni.cpp` | Puente JNI: lista los chips, carga modelo y proyector, lee una imagen, genera con gramática |
| `llm/LlamaBridge.kt` | Declaración Kotlin de las funciones del puente |
| `llm/Settings.kt` | Chips posibles, ajustes del lector y su guardado |
| `llm/Prompt.kt` | La conversación exacta del entrenamiento |
| `llm/ReceiptReader.kt` | Abre y reduce la foto, llama al puente, devuelve texto y tiempos |
| `data/Receipt.kt` | El esquema del ticket, espejo de `tickets.schema` |
| `data/Validation.kt` | Avisos aritméticos, espejo de `tickets.validate` |
| `data/ReceiptDraft.kt` | El ticket como texto mientras se edita |
| `data/Export.kt` | Resumen, CSV y texto del reparto |
| `data/Money.kt` | Dinero en céntimos enteros |
| `data/Split.kt` | Reparto entre personas |
| `data/PeopleStore.kt` | Nombres de repartos anteriores |
| `data/db/TicketsDatabase.kt` | Room: tabla `receipts` y sus migraciones |
| `model/ModelDownloader.kt` | Descarga con reanudación y huella |
| `tricount/` | Integración con [[Tricount]] |
| `ui/TicketsApp.kt`, `ui/Routes.kt` | Tema, rutas y navegación |
| `ui/TicketsViewModel.kt`, `ui/State.kt` | Estado de las pantallas y trabajos largos |
| `ui/*Screen.kt` | Las seis pantallas, una por fichero |
| `ui/Theme.kt`, `ui/Components.kt` | Colores y piezas comunes |

Rutas: `history` (inicio), `capture`, `review`, `split`, `settings` y `model`. Si al escanear no hay modelo, se va a `model`.

### Inferencia

- La app no compila llama.cpp: enlaza con el paquete de `tools/llama-snapdragon`, solo para `arm64-v8a`. Gradle copia al APK el núcleo, `mtmd` y los tres motores de cálculo.
- `tickets_jni.cpp` solo usa la interfaz pública (`llama.h`, `mtmd.h`, `ggml-backend.h`) y elige siempre el token más probable que admita la gramática.
- La gramática se consulta primero solo para el token más probable; el vocabulario entero se recorre únicamente si lo rechaza.
- La gramática se empaqueta desde `schemas/receipt.gbnf`, sin copiarla.
- La mitad del código de la NPU (`libggml-htp-v*.so`) corre en el propio procesador neuronal: Android la deja en la carpeta de bibliotecas de la app (`useLegacyPackaging`).
- El manifiesto declara `libOpenCL.so` y `libcdsprpc.so`, las bibliotecas del fabricante para GPU y NPU.
- En modo GPU el puente arranca OpenCL a mano antes de cargar el proyector. El modelo de texto no va a la GPU: falla con los tokens de la imagen.

## Reparto de gastos

Desde la revisión, «Repartir entre varias personas».

- **Personas**: se escriben los nombres; la app recuerda los anteriores y los propone. Se borran en ajustes.
- **Pagador**: por defecto, la primera persona.
- **Productos**: cada producto es de todos hasta que se quita a alguien. No puede quedar sin nadie.
- **Resultado**: cuánto toca a cada uno y cuánto debe al pagador.

Cuentas (`data/Split.kt`), en céntimos enteros:

1. Cada producto se divide a partes iguales entre quienes lo comparten.
2. Lo que falta hasta el total impreso (descuento, propina, líneas sin importe) se reparte en proporción a lo que lleva cada uno.
3. Sin total impreso, se usa productos − descuento + propina.

El reparto se guarda con el ticket (columna `splitJson`).

> [!warning] Límites
> - Una deuda por ticket: no hay grupos ni saldo acumulado.
> - Un producto solo se divide a partes iguales. No se puede decir «2 de las 3 cervezas son de Ana».
> - El céntimo sobrante va al primero de la lista y se redondea producto a producto, así que puede acumularse.

## Tests y medidas

- Tests de JVM (52): esquema, validación, borrador, exportación, conversación, huella, dinero, reparto y Tricount.

```powershell
.\scripts\android.ps1 :app:testDebugUnitTest
```

- Medir en el móvil: lee 8 tickets sintéticos de `val` y compara con el PC. Usa el test instrumentado `ReceiptReaderDeviceTest`. Cifras en `results/device/`.

```powershell
.\scripts\android.ps1 :app:installDebug :app:installDebugAndroidTest
```

```powershell
uv run python scripts/device_bench.py --accelerator npu
```

`--accelerator` admite `cpu`, `gpu` y `npu`.

| Chip | Segundos por ticket | RAM pico (MB) |
|---|---:|---:|
| CPU, 6 hilos | 18,0 | 1823 |
| GPU | 13,6 | 1796 |
| NPU | 3,3 | 658 |
