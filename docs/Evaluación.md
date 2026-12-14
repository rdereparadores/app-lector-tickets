---
title: Evaluación
tags:
  - proyecto-aap
  - evaluacion
---

# Evaluación

Cómo se mide un modelo. Los resultados están en [[Desarrollo]] y las cifras completas en `results/`.

## Métricas

Implementadas en `src/tickets/metrics.py`. `evaluate(etiquetas, salidas)` recibe el texto crudo del modelo y devuelve todas.

| Métrica | Clave | Qué mide |
|---|---|---|
| Validez JSON | `json_valid` | Fracción de salidas con un JSON que cumple el esquema |
| Validez estricta | `json_strict` | Fracción de salidas que son solo ese JSON |
| F1 por campo | `field_f1`, `fields` | Acierto en los nueve campos de cabecera y pie |
| F1 de líneas | `items_f1`, `items` | Líneas de producto acertadas |
| Acierto del total | `total_exact` | El campo que más importa para repartir gastos |
| ANLS* | `anls` | Similitud estructurada, con puntuación parcial |
| CER | `cer` | Error de caracteres sobre el JSON canónico |

Definiciones:

- **Extracción.** Se toma el primer objeto JSON del texto. La validez estricta exige que no haya nada alrededor.
- **Salida inválida.** Sin objeto JSON, o con uno que no cumple el esquema. Cuenta como ticket vacío.
- **Texto.** Comparación exacta, salvo espacios sobrantes. Mayúsculas y acentos cuentan.
- **Nulos.** `null` frente a `null` no cuenta. Un valor donde la etiqueta dice `null` es falso positivo; `null` donde hay valor, falso negativo; un valor distinto, las dos cosas.
- **Líneas.** Una línea acierta si coincide en nombre e importe con una de la etiqueta, sin importar el orden. `qty` y `unit_price` se miden aparte, sobre las líneas emparejadas.
- **ANLS\*.** Librería oficial `anls_star`.
- **CER.** Distancia de edición entre los JSON canónicos, dividida por la longitud del de la etiqueta.
- **Agregación.** Micro: se suman los recuentos de todos los tickets antes de dividir.

## Arnés

Un solo punto de entrada para cualquier modelo. Cada uno escribe sus predicciones en un JSONL y `tickets.evaluate` las compara con las etiquetas.

```powershell
uv run python -m tickets.evaluate predictions/visionpsy2.jsonl predictions/qwen.jsonl
```

| Opción | Efecto |
|---|---|
| `--gold dataset/val.jsonl` | Cambia el conjunto. Por defecto, `dataset/test.jsonl` |
| `--detail` | Añade una tabla por campo con aciertos, inventados y omitidos |
| `--json results/test.json` | Guarda los resultados completos |

Formato de las predicciones, una línea por ticket:

```json
{"id": "data/raw/muestra-externa-04/original.jpg", "output": "{...}"}
```

- `output` es el texto del modelo, sin limpiar. Si el modelo no responde, `""`.
- El nombre del fichero es el nombre del modelo en la tabla.
- Las predicciones deben cubrir exactamente el conjunto; si falta o sobra un ticket, el script se para.
- `predictions/` queda fuera de git (lleva nombres de comercios). `results/` solo lleva cifras y se versiona.

## Baseline clásico: OCR más reglas

```powershell
uv run python -m tickets.ocr
```

```powershell
uv run python -m tickets.baseline test test_synth
```

1. **OCR** (`tickets.ocr`): RapidOCR en CPU lee cada foto una vez y guarda los trozos de texto con sus esquinas en `data/ocr`.
2. **Filas** (`to_lines`): endereza el ticket y junta los trozos que quedan a la misma altura.
3. **Reglas** (`tickets.baseline`): una por campo, casi todas una expresión regular.

## Inferencia con llama.cpp

`tickets.infer` arranca `llama-server` con un GGUF y su proyector de visión, le envía cada ticket y guarda las respuestas en `predictions/`.

Modelos sin afinar, con la instrucción larga y la gramática que el servidor saca del JSON Schema:

```powershell
uv run python -m tickets.infer visionpsy2-850m val test test_synth --grammar
```

Modelo exportado, con la instrucción del entrenamiento y la gramática estricta ([[Exportación]]):

```powershell
uv run python -m tickets.infer visionpsy2-850m-lr5e-4 test --quant Q4_K_M --mmproj q8_0 --grammar
```

- Repositorios y revisiones de los modelos sin afinar, en `MODELS` dentro de `infer.py`. Se descargan a `models/`.
- Temperatura 0 y razonamiento apagado.
- `llama-server` necesita las bibliotecas de CUDA en el `PATH`; sin ellas va en CPU, veinte veces más lento.

> [!bug] El conversor de gramática de llama.cpp ignora `\d`
> El esquema usa `[0-9]` en los patrones de fecha y hora. Con `\d`, la gramática no los restringe.

## Análisis de errores

```powershell
uv run python -m tickets.errors --gold dataset/val.jsonl predictions/val/visionpsy2-850m-lr5e-4.jsonl
```

Clasifica cada diferencia entre predicción y etiqueta: `omitido`, `inventado`, `formato` (solo mayúsculas, acentos o puntuación), `de más`, `de menos` y `distinto`. Enseña ejemplos de cada tipo; llevan nombres de comercios y no se versionan.

Siguiente: [[Exportación]].
