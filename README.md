# Lector de tickets on-device

Proyecto de la asignatura AAP. Convierte la foto de un ticket en JSON estructurado con un modelo de visión-lenguaje que se ejecuta en un móvil Android.

Cómo se hizo, con resultados, limitaciones y uso de IA: [docs/Desarrollo.md](docs/Desarrollo.md).

## Estructura

| Carpeta | Contenido | En git |
|---|---|---|
| `presentacion/` | Diapositivas de la defensa (Vite, React y Remotion) y su guion, `presentacion/GUION.md` | Sí |
| `docs/` | Bóveda de Obsidian. `docs/Desarrollo.md` cuenta cómo se hizo; el resto documenta cómo es y cómo se usa. Índice en `docs/Inicio.md` | Sí |
| `src/tickets/` | Código Python: esquema, etiquetado, dataset, métricas, evaluación y baseline | Sí |
| `tests/` | Tests | Sí |
| `schemas/` | JSON Schema del ticket y gramática GBNF para llama.cpp | Sí |
| `splits/` | Partición de cada grupo | Sí |
| `scripts/` | Label Studio, notebook, exportación a GGUF, Gradle de la app, medidas en el móvil, gráficas y prueba de Tricount | Sí |
| `notebooks/` | Entrenamiento con Unsloth, sin salidas guardadas | Sí |
| `android/` | App Android: Kotlin y Compose | Sí |
| `tools/` | JDK, Gradle, SDK de Android y llama.cpp ya compilado para Snapdragon | No: se instalan en local |
| `data/` | Imágenes, etiquetas, aumento y CORD | No: datos personales |
| `dataset/` | Dataset final en JSONL | No: se reconstruye |
| `predictions/` | Salidas de cada modelo | No: nombres de comercios |
| `models/` | Modelos GGUF, adaptadores (`runs/`) y exportaciones (`export/`) | No: demasiado grandes |
| `results/` | Métricas de cada modelo, solo cifras | Sí |

## Entorno

```powershell
uv sync
```

```powershell
uv run pytest
```

## Reconstruir el dataset

Con las imágenes en `data/raw`, sus etiquetas en `data/labeled` y CORD en `data/external/cord`:

```powershell
uv run python -m tickets.splits
```

```powershell
uv run python -m tickets.augment
```

```powershell
uv run python -m tickets.cord
```

```powershell
uv run python -m tickets.generate
```

```powershell
uv run python -m tickets.dataset
```

El detalle de cada paso está en `docs/Datos.md`.

## Compilar la app Android

Las herramientas van en `tools/`, fuera de git: `tools/jdk` (Temurin 21), `tools/gradle` (9.9.4) y `tools/android-sdk` (plataforma 37.2, build-tools 37.0.0, NDK 29 y CMake 3.31.6). La app enlaza con `tools/llama-snapdragon`, el paquete oficial de llama.cpp b13121 para Android con Snapdragon. Cómo instalarlo todo, en `docs/App Android.md`.

```powershell
.\scripts\android.ps1 :app:assembleDebug
```

```powershell
.\scripts\android.ps1 :app:installDebug
```

La primera vez, la app necesita el modelo. Con el móvil conectado por USB, se le sirve desde el PC y se descarga desde la pantalla «Modelo» de la app:

```powershell
uv run python scripts/serve_model.py
```

Medir en el móvil (lee 8 tickets sintéticos de `val` y compara con el PC):

```powershell
.\scripts\android.ps1 :app:installDebug :app:installDebugAndroidTest
```

```powershell
uv run python scripts/device_bench.py --accelerator npu
```

`--accelerator` admite `cpu`, `gpu` y `npu`.

## Gráficas de la documentación

Salen de `results/` y se escriben en `docs/figuras/`:

```powershell
uv run python scripts/make_figures.py
```

## Presentación

Las diapositivas son una web que se pasa con el teclado o con un pasadiapositivas:

```powershell
npm --prefix presentacion install
```

```powershell
npm --prefix presentacion run dev
```

Se abre en <http://localhost:5199>. `F` pone la pantalla completa. El guion, los tiempos y las teclas están en `presentacion/GUION.md`.
