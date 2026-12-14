<div align="center">

# Lector de tickets on-device

**La foto de un ticket, convertida en datos sin que salga del móvil.**

Un modelo de visión y lenguaje de 850 M de parámetros, afinado con Unsloth y ejecutado en Android con llama.cpp.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Kotlin y Compose](https://img.shields.io/badge/Android-Kotlin%20%2B%20Compose-7F52FF?logo=kotlin&logoColor=white)
![llama.cpp](https://img.shields.io/badge/Inferencia-llama.cpp-444444)
![Licencia MIT](https://img.shields.io/badge/Licencia-MIT-1d4ed8)

<img src="docs/figuras/app-captura.png" alt="Pantalla de escaneo" width="24%">
<img src="docs/figuras/app-revision.png" alt="Revisión del ticket leído" width="24%">
<img src="docs/figuras/app-reparto.png" alt="Reparto del gasto" width="24%">

</div>

Trabajo de la asignatura Aprendizaje Automático y Aprendizaje Profundo, por Iván Ruiz y Alejandro Paniagua.

## Qué hace

1. Se fotografía un ticket con la app.
2. El modelo lo lee dentro del teléfono y devuelve un JSON: comercio, fecha, productos, impuestos y total.
3. La app deja revisar lo leído, repartir el gasto entre varias personas y, si se quiere, enviarlo a Tricount.

La foto no se sube a ningún servidor.

## Cómo se hizo

```mermaid
flowchart LR
    A[630 imágenes<br>38 reales, 592 sintéticas] --> B[Etiquetado<br>modelo profesor y revisión]
    B --> C[Fine-tune con LoRA<br>Unsloth, 6 min]
    C --> D[GGUF a 4 bits<br>651 MB]
    D --> E[App Android<br>llama.cpp y gramática]
```

| Etapa | Resultado |
|---|---|
| Dataset | 630 imágenes en 22 plantillas; particiones por grupo para no inflar las métricas |
| Fine-tune | LoRA sobre VisionPsy2-850M: se entrena el 1,5 % de los pesos |
| Exportación | GGUF a 4 bits con gramática: 651 MB, sin pérdida medible |
| Móvil | Un ticket en 3,3 s con la NPU de un Galaxy Z Fold7 |

## Resultados

Sobre diez tickets reales apartados desde el principio:

| Medida | Modelo afinado |
|---|---:|
| JSON válido | 100 % |
| F1 de campos | 85,0 |
| F1 de líneas de producto | 69,9 |
| Totales correctos | 9 de 10 |

El modelo afinado gana en campos a todos los comparados y pierde en líneas frente al mismo modelo sin afinar. El test es pequeño y hay pocos tickets reales en el entrenamiento: la lectura completa, con sus limitaciones y el uso de IA, está en [docs/Desarrollo.md](docs/Desarrollo.md).

<div align="center">
<img src="docs/figuras/test.svg" alt="Resultados en el test" width="80%">
</div>

## Puesta en marcha

### Entorno de Python

```powershell
uv sync
```

```powershell
uv run pytest
```

### Reconstruir el dataset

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

El detalle de cada paso está en [docs/Datos.md](docs/Datos.md).

### Compilar la app Android

Las herramientas van en `tools/`, fuera de git: `tools/jdk` (Temurin 21), `tools/gradle` (9.9.4) y `tools/android-sdk` (plataforma 37.2, build-tools 37.0.0, NDK 29 y CMake 3.31.6). La app enlaza con `tools/llama-snapdragon`, el paquete oficial de llama.cpp b13121 para Android con Snapdragon. Cómo instalarlo todo, en [docs/App Android.md](docs/App%20Android.md).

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

### Medir en el móvil

Lee 8 tickets sintéticos de `val` y compara con el PC:

```powershell
.\scripts\android.ps1 :app:installDebug :app:installDebugAndroidTest
```

```powershell
uv run python scripts/device_bench.py --accelerator npu
```

`--accelerator` admite `cpu`, `gpu` y `npu`.

### Gráficas de la documentación

Salen de `results/` y se escriben en `docs/figuras/`:

```powershell
uv run python scripts/make_figures.py
```

### Presentación

Las diapositivas son una web que se pasa con el teclado o con un pasadiapositivas:

```powershell
npm --prefix presentacion install
```

```powershell
npm --prefix presentacion run dev
```

Se abre en <http://localhost:5199>. `F` pone la pantalla completa. El guion, los tiempos y las teclas están en [presentacion/GUION.md](presentacion/GUION.md).

## Estructura

| Carpeta | Contenido |
|---|---|
| `src/tickets/` | Código Python: esquema, etiquetado, dataset, métricas, evaluación y baseline |
| `tests/` | Tests |
| `schemas/` | JSON Schema del ticket y gramática GBNF para llama.cpp |
| `splits/` | Partición de cada grupo |
| `scripts/` | Label Studio, notebook, exportación a GGUF, Gradle de la app, medidas en el móvil, gráficas y prueba de Tricount |
| `notebooks/` | Entrenamiento con Unsloth, sin salidas guardadas |
| `android/` | App Android: Kotlin y Compose |
| `results/` | Métricas de cada modelo, solo cifras |
| `docs/` | Bóveda de Obsidian con la documentación |
| `presentacion/` | Diapositivas de la defensa (Vite, React y Remotion) y su guion |

Fuera de git:

| Carpeta | Contenido | Motivo |
|---|---|---|
| `data/` | Imágenes, etiquetas, aumento y CORD | Datos personales |
| `dataset/` | Dataset final en JSONL | Se reconstruye |
| `predictions/` | Salidas de cada modelo | Nombres de comercios |
| `models/` | Modelos GGUF, adaptadores y exportaciones | Demasiado grandes |
| `tools/` | JDK, Gradle, SDK de Android y llama.cpp compilado | Se instalan en local |

## Documentación

| Documento | Contenido |
|---|---|
| [Desarrollo](docs/Desarrollo.md) | Cómo se hizo, resultados, limitaciones y uso de IA |
| [Datos](docs/Datos.md) | Origen, etiquetado, particiones y datos extra |
| [Ficha del dataset](docs/Ficha%20del%20dataset.md) | Composición del dataset |
| [Guía de anotación](docs/Gu%C3%ADa%20de%20anotaci%C3%B3n.md) | Reglas para etiquetar un ticket |
| [Entrenamiento](docs/Entrenamiento.md) | Fine-tune con Unsloth |
| [Evaluación](docs/Evaluaci%C3%B3n.md) | Métricas y comparación de modelos |
| [Exportación](docs/Exportaci%C3%B3n.md) | Fusión, GGUF y cuantización |
| [App Android](docs/App%20Android.md) | Arquitectura, herramientas y compilación |
| [Tricount](docs/Tricount.md) | Integración opcional |
| [Fuentes](docs/Fuentes.md) | Referencias |

## Autores

Iván Ruiz y Alejandro Paniagua.

## Licencia

Código bajo licencia [MIT](LICENSE). El logotipo de Unsloth de `presentacion/public/` pertenece a sus autores y no queda cubierto por ella.
