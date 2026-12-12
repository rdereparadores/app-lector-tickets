---
title: Evaluación
tags:
  - proyecto-aap
  - evaluacion
---

# Evaluación

## Métricas de calidad

| Métrica | Qué mide |
|---|---|
| Validez JSON | Porcentaje de salidas que cumplen el esquema |
| F1 por campo | Acierto en `merchant`, `date`, `total`, etc. |
| ANLS* | Similitud estructurada, tolera errores pequeños de OCR |
| F1 de líneas de producto | Emparejamiento de `items` predichos y reales |
| Acierto exacto del total | El campo que más importa para repartir gastos |
| CER | Error de caracteres sobre el JSON canónico |

## Comparaciones

1. Baseline OCR ML Kit + regex.
2. Zero-shot de cada modelo.
3. Afinado en precisión completa.
4. Afinado y cuantizado: Q8 contra Q4_K_M.
5. Con y sin gramática de JSON en inferencia.

## Métricas en dispositivo

- Latencia por ticket (codificación de imagen y generación por separado).
- RAM pico.
- Tamaño en disco del modelo y del mmproj.

> [!important] Conjunto de test
> Solo tickets reales verificados a mano y de comercios no vistos en train. Ver [[02 Datos y etiquetado]].

Siguiente: [[05 Exportación]].
