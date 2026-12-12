---
title: App Android
tags:
  - proyecto-aap
  - android
---

# App Android

## Arquitectura

```mermaid
graph TD
    A[CameraX + ML Kit Document Scanner] --> B[Imagen recortada y enderezada]
    B --> C[llama.cpp por JNI: modelo GGUF + mmproj]
    C --> D[JSON restringido por gramática]
    D --> E[Validación: suma de líneas = total]
    E --> F[Pantalla de revisión editable]
    F --> G[Room: historial]
    F --> H[Exportar o compartir]
```

## Componentes

- **UI**: Kotlin + Jetpack Compose.
- **Captura**: CameraX y ML Kit Document Scanner para recorte y enderezado.
- **Inferencia**: llama.cpp por JNI (binding propio o `kotlinllamacpp`).
  - `ctx_shift = false`, obligatorio en modelos de visión.
  - mmproj cargado junto al modelo.
  - OpenCL en GPU Adreno como opción a medir.
- **Modelo**: descarga en el primer arranque, fuera del APK.
- **Persistencia**: Room.
- **Salida**: exportar JSON/CSV y compartir resumen. Ver [[07 Integración Tricount]].

## Requisitos funcionales

- Todo el procesamiento es local; sin red tras descargar el modelo.
- El usuario revisa y corrige antes de guardar.
- Las correcciones se pueden guardar para reentrenar ([[02 Datos y etiquetado]]).

> [!todo] Sin medir
> Latencia y RAM reales en el móvil de pruebas. Ver [[Preguntas abiertas]].
