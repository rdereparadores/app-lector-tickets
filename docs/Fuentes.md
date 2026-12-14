---
title: Fuentes
tags:
  - proyecto-aap
  - referencias
---

# Fuentes

Consultadas el 2026-12-10, salvo indicación.

## Unsloth

- [Vision fine-tuning](https://unsloth.ai/docs/basics/vision-fine-tuning.md)
- [Notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks.md)
- [Issue #3899: GGUF corrupto en Qwen3-VL-2B](https://github.com/unslothai/unsloth/issues/3899)
- [PR #3356: exportación GGUF con mmproj](https://github.com/unslothai/unsloth/pull/3356)
- [Guía Qwen3-VL](https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune/qwen3-vl-how-to-run-and-fine-tune)

## Modelos y benchmarks

- [VisionPsy2: sub-1B para on-device](https://huggingface.co/blog/qvac/visionpsy2-blog)
- [Qwen/Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B)
- GGUF usados: [qvac/VisionPsy2-850M-GGUF](https://huggingface.co/qvac/VisionPsy2-850M-GGUF), [unsloth/Qwen3.5-0.8B-GGUF](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF), [unsloth/Qwen3.5-2B-GGUF](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF)
- [NuExtract 3](https://7minai.com/news/nuextract-3-4b-vlm-release/)
- [numind/NuExtract3-GGUF](https://huggingface.co/numind/NuExtract3-GGUF)
- [Fine-tune de Qwen3.5-0.8B para tickets](https://dev.to/kai-wen-the-parrot/fine-tuning-qwen35-08b-with-lora-for-local-receipt-to-json-extraction-1lnp)
- [Roboflow: VLM locales](https://roboflow.com/blog/local-vision-language-models)
- [arXiv 2610.11818: VLM ligeros para OCR y JSON (ICDAR 2026)](https://arxiv.org/abs/2610.11818)
- [LFM2 Technical Report](https://arxiv.org/pdf/2511.23404)
- [Docsumo: modelos OCR 2026](https://www.docsumo.com/blog/best-ocr-models)
- [WildReceipt](https://arxiv.org/pdf/2103.14470)

## Datos y etiquetado

- [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2), consultado el 2026-12-13
- [Label Studio](https://labelstud.io/)
- [RapidOCR](https://github.com/RapidAI/RapidOCR)
- [ANLS*: librería oficial](https://github.com/deepopinion/anls_star_metric)

## Android y despliegue

- [Gemma 4 E4B LiteRT-LM](https://huggingface.co/litert-community/gemma-4-E4B-it-litert-lm)
- [litert-torch issue #998](https://github.com/google-ai-edge/litert-torch/issues/998)
- [Gemma 4 E2B vs E4B en Android](https://www.itechguides.com/gemma-4-on-mobile-which-model-to-load-e2b-vs-e4b-and-how-to-integrate-it-on-android/)
- [VLM en móvil con llama.cpp](https://farmaker47.medium.com/run-gemma-and-vlms-on-mobile-with-llama-cpp-dbb6e1b19a93)
- [vlm-on-a-mobile](https://github.com/sahit1011/vlm-on-a-mobile)
- [kotlinllamacpp](https://github.com/ljcamargo/kotlinllamacpp)
- [PolyEngineInfer](https://github.com/FilipFan/PolyEngineInfer)

## Tricount

- [go-tricount](https://github.com/federicobond/go-tricount)
- [tricount-mcp](https://pypi.org/project/tricount-mcp/)
- [tricount-flow](https://github.com/fetmo/tricount-flow)
- [Ayuda de Tricount](https://help.tricount.com/articles/how-can-i-manage-my-tricounts-and-expenses)

Consultadas el 2026-12-14:

- [tricount-api](https://pypi.org/project/tricount-api/) y su [API.md](https://github.com/elrandar/tricount-api/blob/main/API.md)
- [Ayuda de Tricount: índice](https://help.tricount.com/categories/knowledge)
- [Ayuda de Tricount: pagos de bunq como gastos](https://help.tricount.com/articles/add-bunq-payments-as-expenses)
- [Términos de Tricount](https://tricount.com/en/terms)
- [API de Splitwise y sus términos](https://dev.splitwise.com/)
- `https://www.tricount.com/en/api`: devuelve 404.
- Intents de la app Tricount 14.10.1, leídos en el Fold7 con `adb shell dumpsys package com.tribab.tricount.android`.
