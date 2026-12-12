---
title: Exportación
tags:
  - proyecto-aap
  - despliegue
---

# Exportación a GGUF

## Pasos

1. Fusionar los adaptadores LoRA en el modelo base.
2. Exportar con `save_pretrained_gguf` y cuantización `q4_k_m`. Unsloth detecta los modelos de visión y genera dos ficheros: el GGUF del modelo y el mmproj (proyector multimodal).
3. Validar en PC con `llama-mtmd-cli --model ... --mmproj ...` sobre el conjunto de test.
4. Solo si las métricas se mantienen, pasar a [[06 App Android]].

> [!bug] Problema conocido
> El issue #3899 de Unsloth reporta salida corrupta en un Qwen3-VL-2B exportado a GGUF tras el fine-tune. Solución que funcionó al usuario: exportar primero en bf16 y cuantizar después con llama.cpp.

## Alternativa: LiteRT-LM

Solo para Gemma 4. Camino: fusionar LoRA y convertir con `litert-torch export_hf`. Costes en [[01 Modelo base]].

## Qué medir aquí

Pérdida de calidad entre precisión completa, Q8 y Q4_K_M, según [[04 Evaluación]].
