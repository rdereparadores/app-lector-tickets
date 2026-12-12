---
title: Integración con Tricount
tags:
  - proyecto-aap
  - integracion
---

# Integración con Tricount

> [!failure] Sin vía oficial
> Tricount no publica API, deep link ni intent para añadir gastos. El centro de ayuda solo describe la entrada manual dentro de la app.

## Opciones

| Opción | Funciona | Problema |
|---|---|---|
| API privada no oficial | Sí | Hay que suplantar el User-Agent de la app Android, puede romperse y probablemente incumple los términos de bunq |
| Compartir texto o portapapeles | Sí | El usuario introduce el gasto a mano en Tricount |
| Servicio de accesibilidad | Frágil | Depende de la interfaz de Tricount; se rompe con cada actualización |

Proyectos que usan la API privada: `go-tricount`, `tricount-mcp`, `tricount-flow`. Detalle del modelo de datos: los gastos se guardan con signo negativo.

## Recomendación

1. Reparto de gastos propio dentro de la app, más compartir resumen.
2. Tricount como sección de análisis en la memoria.
3. Prototipo experimental opcional sobre la API privada, solo con cuenta propia y avisando del riesgo.

> [!tip] Alternativa
> Splitwise tiene API pública y sería la integración real. Dato sin verificar en esta investigación.

Relacionado: [[06 App Android]].
