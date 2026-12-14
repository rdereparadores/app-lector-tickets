---
title: Lector de tickets on-device
tags:
  - proyecto-aap
  - indice
date: 2026-12-10
---

# Lector de tickets on-device

Proyecto de la asignatura AAP (Aprendizaje Automático y Aprendizaje Profundo). Una app Android que convierte la foto de un ticket en JSON estructurado, con todo el procesamiento dentro del móvil.

> [!abstract] En una frase
> **VisionPsy2-850M** afinado con Unsloth (LoRA) sobre tickets etiquetados, exportado a GGUF y ejecutado en Android con llama.cpp, con el JSON forzado por una gramática.

```mermaid
graph LR
    A[Datos] --> B[Entrenamiento]
    B --> C[Evaluación]
    C --> D[Exportación]
    D --> E[App Android]
    E --> F[Tricount]
```

## Cómo se hizo

- [[Desarrollo]]: el proyecto de principio a fin. Fases, experimentos, resultados, decisiones, limitaciones y uso de IA. **Es el único documento con la historia.**

## Cómo es y cómo se usa

En el orden del flujo:

1. [[Datos]]: esquema, etiquetado, particiones y comandos.
2. [[Entrenamiento]]: configuración final, entorno y notebook.
3. [[Evaluación]]: métricas, arnés, baseline e inferencia.
4. [[Exportación]]: GGUF, cuantización y gramática.
5. [[App Android]]: qué hace, cómo se compila y su código.
6. [[Tricount]]: la integración y la API.

## Referencia

- [[Guía de anotación]]: reglas para etiquetar un ticket.
- [[Ficha del dataset]]: tamaños, distribución y límites.
- [[Fuentes]]: enlaces consultados.

## Cómo se mantiene

- Las notas describen el **estado actual**: cómo es y cómo se usa. Lo que deja de aplicar se borra.
- La historia, las decisiones y lo pendiente van solo en [[Desarrollo]].
- Las cifras del dataset van solo en [[Ficha del dataset]].
- Las gráficas de `figuras/` se regeneran con `uv run python scripts/make_figures.py`.
