---
title: Plan de fases
tags:
  - proyecto-aap
  - plan
---

# Plan de fases

Seis fases en orden. Cada una tiene tareas, entregable y criterio de salida. No se pasa a la siguiente sin cumplir el criterio.

```mermaid
graph LR
    F1[1 Datos] --> F2[2 Evaluación y baselines]
    F2 --> F3[3 Fine-tune]
    F3 --> F4[4 Exportación]
    F4 --> F5[5 App Android]
    F5 --> F6[6 Tricount y memoria]
```

## Estructura del repositorio

```text
proyecto-aap/
├── docs/            bóveda de Obsidian
├── data/            raw/, labeled/, splits/ (fuera de git)
├── src/tickets/     schema.py, labeling/, eval/, train/, export/
├── notebooks/       exploración y entrenamiento en Colab
├── tests/
├── android/         app
└── pyproject.toml   entorno con uv
```

## Fase 1. Datos

Detalle en [[02 Datos y etiquetado]].

- [x] 1.1 Crear repositorio git, entorno con `uv` y estructura de carpetas.
- [x] 1.2 Inventario del dataset: número de tickets, reales frente a sintéticos, idiomas, comercios, duplicados, calidad de imagen. Resultado en [[Inventario del dataset]].
- [x] 1.3 Esquema en Pydantic (`schema.py`) y exportación a JSON Schema.
- [x] 1.4 Guía de anotación con casos límite: descuentos, varios tipos de IVA, productos por peso, propinas, tickets cortados. Resultado en [[Guía de anotación]].
- [ ] 1.5 Preetiquetado con el modelo profesor: un subagente de Claude por lote de imágenes.
- [ ] 1.6 Revisión humana en Label Studio.
- [ ] 1.7 Validación automática: esquema correcto y suma de líneas igual al total.
- [ ] 1.8 Particiones por comercio: train, validación y test. Test solo con tickets reales.
- [ ] 1.9 Mapear CORD al esquema propio como datos extra de train.

**Entregable:** dataset en JSONL versionado, más ficha del dataset (tamaños, distribución, criterios).

**Criterio de salida:** test real verificado a mano, y validación automática en verde para todo el conjunto.

## Fase 2. Evaluación y baselines

Detalle en [[04 Evaluación]].

- [ ] 2.1 Implementar métricas con tests: validez JSON, F1 por campo, ANLS*, F1 de líneas de producto, acierto exacto del total, CER.
- [ ] 2.2 Script único de evaluación: recibe predicciones en JSONL y saca tabla de resultados.
- [ ] 2.3 Baseline clásico: OCR + regex. En PC se usa un OCR de escritorio; ML Kit solo existe en Android.
- [ ] 2.4 Zero-shot de VisionPsy2-850M, Qwen3.5-0.8B y Qwen3.5-2B, con y sin gramática JSON.
- [ ] 2.5 Análisis de errores zero-shot: qué campos fallan y por qué.

**Entregable:** tabla de baselines y arnés de evaluación reutilizable.

**Criterio de salida:** los tres modelos cargan y generan sobre el test, y las métricas pasan sus tests.

> [!info] Primera comprobación de VisionPsy2
> La tarea 2.4 confirma que el modelo carga y genera. No hace falta una prueba aparte.

## Fase 3. Fine-tune

Detalle en [[03 Entrenamiento]].

- [ ] 3.1 Preparar el dataset en formato `messages` y el notebook de entrenamiento con Unsloth.
- [ ] 3.1b Aumento de datos al vuelo, solo en train: rotación leve, perspectiva, brillo, contraste, desenfoque, ruido, compresión JPEG y sombras. Sin volteos ni recortes que corten líneas.
- [ ] 3.2 Primer entrenamiento de VisionPsy2-850M con configuración por defecto.
- [ ] 3.3 Ajuste de hiperparámetros: rango de LoRA, tasa de aprendizaje, épocas, resolución de imagen.
- [ ] 3.4 Entrenar los modelos de control: Qwen3.5-0.8B y Qwen3.5-2B, con la misma receta.
- [ ] 3.5 Ablaciones: con y sin capas de visión, con y sin sintéticos, con y sin CORD, con y sin aumento al vuelo.
- [ ] 3.6 Análisis de errores del mejor modelo.
- [ ] 3.7 Opcional: GRPO con recompensa de F1 y coherencia aritmética.

**Entregable:** adaptadores LoRA, registro de experimentos y tabla comparativa.

**Criterio de salida:** el modelo afinado supera a todos los baselines en F1 por campo y en acierto del total.

> [!warning] Punto de decisión en 3.2
> Si Unsloth no carga o no afina VisionPsy2-850M, el modelo principal pasa a ser Qwen3.5-2B. Ver [[01 Modelo base]].

## Fase 4. Exportación

Detalle en [[05 Exportación]].

- [ ] 4.1 Fusionar LoRA y exportar a GGUF + mmproj.
- [ ] 4.2 Generar cuantizaciones Q8 y Q4_K_M.
- [ ] 4.3 Escribir la gramática GBNF a partir del JSON Schema.
- [ ] 4.4 Reevaluar cada cuantización con llama.cpp en PC, con el arnés de la fase 2.
- [ ] 4.5 Elegir cuantización: la más pequeña que no pierda calidad de forma apreciable.

**Entregable:** ficheros GGUF + mmproj + gramática, y tabla de calidad por cuantización.

**Criterio de salida:** el GGUF elegido mantiene las métricas del modelo afinado en PC.

## Fase 5. App Android

Detalle en [[06 App Android]].

- [ ] 5.1 Esqueleto Kotlin + Compose con navegación.
- [ ] 5.2 Captura con CameraX y ML Kit Document Scanner.
- [ ] 5.3 Integrar llama.cpp por JNI y cargar modelo + mmproj.
- [ ] 5.4 Inferencia con gramática y validación aritmética.
- [ ] 5.5 Pantalla de revisión editable.
- [ ] 5.6 Historial en Room, exportar y compartir.
- [ ] 5.7 Descarga del modelo en el primer arranque.
- [ ] 5.8 Medidas en dispositivo: latencia, RAM pico, CPU frente a GPU.

**Entregable:** APK funcional y tabla de rendimiento en el móvil de pruebas.

**Criterio de salida:** un ticket del test se procesa de principio a fin en el móvil, sin red, con el mismo JSON que en PC.

## Fase 6. Tricount y memoria

Detalle en [[07 Integración Tricount]].

- [ ] 6.1 Reparto de gastos dentro de la app y resumen para compartir.
- [ ] 6.2 Análisis de vías de integración con Tricount.
- [ ] 6.3 Opcional: prototipo experimental sobre la API privada, con cuenta propia.
- [ ] 6.4 Memoria: metodología, resultados, ablaciones, limitaciones.
- [ ] 6.5 Demo y presentación.

**Entregable:** memoria, demo y repositorio reproducible.

## Qué hace falta para empezar la fase 1

Ver [[Preguntas abiertas]]: ubicación y tamaño del dataset, GPU disponible, móvil de pruebas y fecha de entrega.
