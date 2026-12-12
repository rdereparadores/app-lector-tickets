---
title: Lector de tickets on-device
tags:
  - proyecto-aap
  - indice
date: 2026-12-10
---

# Lector de tickets on-device

Proyecto de la asignatura AAP (Aprendizaje Automático y Aprendizaje Profundo). Objetivo: una app Android que, con procesamiento local, convierte la foto de un ticket en JSON estructurado.

> [!abstract] Resumen de la propuesta
> Afinar **VisionPsy2-850M** con Unsloth (QLoRA) sobre tickets etiquetados, exportarlo a GGUF y ejecutarlo en Android con llama.cpp, forzando JSON válido mediante gramática.

## Flujo completo

```mermaid
graph LR
    A[Tickets reales y sintéticos] --> B[Etiquetado]
    B --> C[Fine-tune con Unsloth]
    C --> D[Evaluación]
    D --> E[Exportación GGUF]
    E --> F[App Android]
    F --> G[Reparto de gastos / Tricount]
```

## Notas

1. [[01 Modelo base]]
2. [[02 Datos y etiquetado]]
3. [[03 Entrenamiento]]
4. [[04 Evaluación]]
5. [[05 Exportación]]
6. [[06 App Android]]
7. [[07 Integración Tricount]]
8. [[08 Plan de fases]]

Apoyo: [[Guía de anotación]] · [[Inventario del dataset]] · [[Preguntas abiertas]] · [[Fuentes]]

## Estado

- [x] Investigación y propuesta
- [ ] Esquema JSON y pipeline de etiquetado
- [ ] Baselines
- [ ] Fine-tune y ablaciones
- [ ] Exportación y validación en PC
- [ ] App Android
- [ ] Memoria
