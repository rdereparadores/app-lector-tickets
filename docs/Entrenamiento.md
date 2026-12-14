---
title: Entrenamiento
tags:
  - proyecto-aap
  - entrenamiento
---

# Entrenamiento

Cómo se afina el modelo. Los experimentos y sus resultados están en [[Desarrollo]].

## Configuración final

| Parámetro | Valor |
|---|---|
| Modelo base | VisionPsy2-850M, cargado en 16 bits |
| Método | LoRA, rango 16, con capas de visión |
| Tasa de aprendizaje | 5e-4 |
| Épocas | 3 |
| Imagen | Lado largo a 1024 px |
| Datos | Solo `train` (476 tickets) |
| Coste | 6 minutos y 9,5 GB de VRAM en una RTX 4080 SUPER |

El modelo resultante es `visionpsy2-850m-lr5e-4`.

## Entorno

Entorno aparte, `.venv-train` (3,8 GB, fuera de git), para que torch con CUDA y Unsloth no entren en el entorno del proyecto.

```powershell
uv venv .venv-train --python 3.12
```

```powershell
uv pip install --python .venv-train "torch==2.13.0" torchvision --index-url https://download.pytorch.org/whl/cu130
```

```powershell
uv pip install --python .venv-train "unsloth==2026.12.6" "unsloth_zoo==2026.12.5" "transformers==5.5.4" notebook ipykernel
```

## Notebook

`notebooks/01_entrenamiento.ipynb`:

```powershell
.venv-train\Scripts\jupyter.exe notebook notebooks/01_entrenamiento.ipynb
```

| Paso | Qué hace |
|---|---|
| 1. Parámetros | Una sola celda con todo lo que cambia entre experimentos |
| 2. Datos | `dataset/*.jsonl` a conversaciones (`tickets.chat`) |
| 3. Modelo | Carga el modelo base y le añade los adaptadores |
| 4. Entrenamiento | `SFTTrainer` con error de validación por época |
| 5. Predicciones | `predictions/val/<RUN>.jsonl`, para `tickets.evaluate` |
| 6. Guardado | Adaptadores y ficha `run.json` en `models/runs/<RUN>` |

- `SMOKE_TEST = True` entrena 4 pasos con 16 tickets, para comprobar que todo funciona.
- El notebook se guarda **sin salidas**: una celda enseña la foto de un ticket. Se regenera con `uv run python scripts/make_notebook.py notebooks/01_entrenamiento.ipynb`.

## Lanzar un experimento

Sin abrir Jupyter. Los parámetros son los de la celda de parámetros:

```powershell
uv run python scripts/run_experiment.py visionpsy2-850m-r32 LORA_RANK=32
```

Deja en `models/runs/<RUN>` los adaptadores, la ficha `run.json` y el notebook ejecutado.

## Formato de cada muestra

`tickets.chat` convierte cada fila del dataset en una conversación de un turno:

```python
{"messages": [
    {"role": "user", "content": [
        {"type": "image", "image": image},
        {"type": "text", "text": "Extract the data from this receipt as JSON."},
    ]},
    {"role": "assistant", "content": [
        {"type": "text", "text": answer_json},
    ]},
]}
```

- **Instrucción corta**: el esquema se aprende de los ejemplos.
- **Imagen** girada según sus metadatos, en RGB y con el lado largo acotado a 1024 px.
- **Respuesta**: el JSON canónico de [[Datos]]. La más larga del dataset ocupa 509 tokens.
- `train_on_responses_only`: el error se calcula solo sobre la respuesta.

La app usa esta misma conversación ([[App Android]]).

Siguiente: [[Evaluación]].
