---
title: Modelo base
tags:
  - proyecto-aap
  - modelo
---

# Modelo base

> [!success] Decisión (2026-12-10)
> Modelo principal: **VisionPsy2-850M**. Plan B: Qwen3.5-2B.

## Elección principal: VisionPsy2-850M

- Publicado por Tether AI Research el 2026-12-03. Apache 2.0.
- Construido sobre la arquitectura completa de Qwen3.5-0.8B.
- Iguala a Qwen3.5-2B en comprensión de documentos con menos de la mitad de RAM y el doble de velocidad.
- GGUF oficial en Q4 y Q8, ejecutable con llama.cpp (ver [[05 Exportación]]).

## Comparativa en dispositivo

Cifras del fabricante de VisionPsy2, con llama.cpp en un Galaxy S26+.

| | VisionPsy2-850M | Qwen3.5-2B | Gemma 4 E2B |
|---|---|---|---|
| Documentos y OCR (media de 8 benchmarks) | 77.8 | 77.3 | sin dato |
| DocVQA | 95.55 | 95.83 | sin dato |
| OmniDocBench | 70.80 | 66.20 | sin dato |
| RAM pico (512 px / 2048 px) | 1.2 / 1.4 GB | 2.7 / 3.0 GB | 4.8 / 5.2 GB |
| Tiempo al primer token | 2.08 s | 5.93 s | 4.04 s |
| Decodificación | 74.9 tok/s | 36.5 tok/s | 21.0 tok/s |

> [!warning] Riesgos de la elección
> - Todas las cifras son del fabricante; no hay benchmark independiente de tickets.
> - El modelo tiene una semana: sin evidencia de fine-tune por terceros.
> - Sin verificar que el notebook de Qwen3.5-0.8B de Unsloth lo cargue. Comparte arquitectura, así que es probable.
> - La página dice que los pesos se publican "for research and educational purposes" junto a Apache 2.0. Suficiente para la asignatura.

## Cuándo se confirma la elección

Sin prueba aparte: se comprueba dentro de las fases de [[08 Plan de fases]].

1. Fase 2, tarea 2.4: el modelo carga y genera en zero-shot.
2. Fase 3, tarea 3.2: Unsloth lo afina. Si falla, se pasa al plan B.
3. Fase 4: la exportación a GGUF conserva la calidad.

## Papeles en la comparativa de la memoria

Mismo dataset y mismas métricas ([[04 Evaluación]]) para todos.

| Modelo | Papel | Nota |
|---|---|---|
| VisionPsy2-850M | Principal | Mejor relación calidad/eficiencia |
| Qwen3.5-0.8B | Control | Misma arquitectura base; aísla lo que aporta VisionPsy2 |
| Qwen3.5-2B | Plan B y referencia | Soporte Unsloth confirmado, Apache 2.0 |
| Subagente de Claude | Profesor | Preetiqueta en [[02 Datos y etiquetado]]; no se despliega |
| NuExtract 3 (4B) | Opcional: techo de calidad local | Solo en PC |
| OCR ML Kit + regex | Baseline clásico | Sin deep learning propio |
| Gemma 4 E2B | Opcional | Más RAM y más lento en dispositivo |

## Descartados

- **Modelos de 7-8B**: no caben en un móvil de gama media-alta.
- **Donut**: tras el fine-tune sigue fallando el parseo estricto de JSON (estudio de ICDAR 2026).
- **VisionPsy2-490M**: conserva el 88 % del rendimiento; reserva si el 850M no cabe en el móvil de pruebas.
- **Familia Qwen posterior** (3.6, 3.8, 4): solo tamaños de 27B o más, o solo API.

## Otros candidatos sin datos comparables

LFM3-VL-2B, MiniCPM-V-4.7-1B, InternVL3.5-1B/2B, y los OCR especializados de menos de 1.2B (PaddleOCR-VL, OvisOCR2), orientados a transcripción y no a extracción con esquema propio.

> [!note] Dato comunitario
> Qwen3.5-0.8B sin afinar obtiene 0.0 % de F1 por campo en el esquema de CORD; el fine-tune lo hace utilizable. El ranking zero-shot no decide: decide el resultado tras [[03 Entrenamiento]].
