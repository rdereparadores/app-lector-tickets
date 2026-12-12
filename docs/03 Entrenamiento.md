---
title: Entrenamiento
tags:
  - proyecto-aap
  - entrenamiento
  - unsloth
---

# Entrenamiento

## Método: SFT con QLoRA, no RL

Hay etiquetas, así que el aprendizaje supervisado basta. El aprendizaje por refuerzo queda como extensión opcional.

## Configuración en Unsloth

```python
model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers     = True,
    finetune_language_layers   = True,
    finetune_attention_modules = True,
    finetune_mlp_modules       = True,
    r = 16,
    lora_alpha = 16,
    lora_dropout = 0,
    bias = "none",
    random_state = 3407,
)
```

- Carga en 4-bit.
- `UnslothVisionDataCollator(model, tokenizer)` con `train_on_responses_only = True`.
- Imágenes de tamaño uniforme, lado largo 768-1024 px. La documentación de Unsloth recomienda 300-1000 px.

## Formato de cada muestra

```python
{"messages": [
    {"role": "user", "content": [
        {"type": "text", "text": instruction},
        {"type": "image", "image": image},
    ]},
    {"role": "assistant", "content": [
        {"type": "text", "text": answer_json},
    ]},
]}
```

## Salida estructurada en dos capas

1. El fine-tune enseña el esquema de [[02 Datos y etiquetado]].
2. En inferencia, una gramática GBNF o JSON Schema de llama.cpp garantiza JSON válido.

## Aumento de datos

Dos tipos, con sitios distintos en el proyecto:

| Tipo | Ejemplos | Etiqueta | Cuándo |
|---|---|---|---|
| Conserva la etiqueta | Rotación leve, perspectiva, brillo, desenfoque, ruido, JPEG, sombras | La misma | Al vuelo, durante el entrenamiento |
| Cambia la etiqueta | Variantes generadas con ChatGPT y Gemini | Nueva | Antes de etiquetar (fase 1) |

Reglas del aumento al vuelo:

- Solo sobre train. Validación y test nunca se aumentan.
- Se aplica después de partir, para que copias del mismo ticket no crucen de train a test.
- Sin volteo horizontal: deja el texto en espejo.
- Sin recortes que corten líneas: cambiarían la etiqueta.
- Rotación máxima de unos 10° y desenfoque suave: lo que una persona no puede leer no debe aprenderse.

> [!note] Límite
> El aumento al vuelo no añade plantillas nuevas. La variedad de formatos viene de más tickets reales, de las variantes generadas y, si hiciera falta, de un generador propio que renderice tickets a partir de un JSON.

## Ablaciones para la memoria

- Con y sin aumento al vuelo.

- Con y sin capas de visión (`finetune_vision_layers`).
- Con y sin tickets sintéticos.
- VisionPsy2-850M contra Qwen3.5-0.8B contra Qwen3.5-2B ([[01 Modelo base]]).

## Lecciones del estudio de ICDAR 2026

- La búsqueda de hiperparámetros (Optuna) ayuda sobre todo en esquemas anidados.
- El preprocesado de imagen (CLAHE, denoising) no da mejora fiable y a veces empeora.
- Entrenar con varios datasets ayudó al modelo pequeño (Gemma-3-4B) y perjudicó al de 7B.

> [!note] Fiabilidad
> Estas lecciones vienen de un resumen del paper, no del texto literal. Verificar antes de citar.

## Extensión opcional: GRPO

Unsloth tiene notebooks de visión con GRPO. Recompensa propuesta: F1 por campo más coherencia aritmética (suma de líneas igual al total).

Siguiente: [[04 Evaluación]].
