---
title: Inventario del dataset
tags:
  - proyecto-aap
  - datos
date: 2026-12-12
---

# Inventario del dataset

Resultado de la tarea 1.2 de [[08 Plan de fases]]. Se regenera con:

```powershell
uv run python -m tickets.inventory
```

El detalle por imagen queda en `data/inventory.csv`.

## Cifras

| | Imágenes |
|---|---|
| Total | 464 |
| Originales (fotos reales) | 38 |
| Variantes de Gemini | 225 |
| Variantes de ChatGPT | 201 |
| Duplicados exactos | 0 |

Hay 37 grupos. Un grupo es un ticket real más sus variantes generadas.

> [!info] Ampliación del 2026-12-12
> Se añadieron 21 fotos reales, `muestra-externa-13` a `muestra-externa-35`, buscadas en Google Imágenes por un subagente. No tienen variantes generadas. Proceden de prensa, Reddit, foros y blogs; licencia desconocida, uso solo local.
> - 20 de España y 1 de Argentina.
> - Comercios nuevos: Carrefour, Decathlon, GAME, Galp, Farggi, Santagloria, carnicería, pastelería y varios bares y restaurantes.
> - Los números 33 y 34 no existen: se eliminaron por ilegibles (gasolinera portuguesa y ticket de EE. UU. de 1982).
> - Con nombre del comercio tapado por quien las publicó: 15, 19 y 25.

| Grupo | Original | ChatGPT | Gemini | Comercio |
|---|---|---|---|---|
| muestra-01 | 1 | 34 | 32 | Cafetería Facultad de Derecho |
| muestra-02 | 1 | 32 | 30 | Cafetería Facultad de Derecho |
| muestra-03 | 1 | 32 | 30 | Mercadona |
| muestra-04 | 2 | 36 | 77 | Cafetería Facultad de Derecho (dos fotos del mismo ticket) |
| muestra-externa-01 a 12 | 1 cada uno | 3 a 6 | 3 a 5 | Mercadona, Lidl, ALDI, McDonald's, farmacia, bares y cafeterías |
| muestra-externa-13 a 35 | 1 cada uno | 0 | 0 | Ver ampliación arriba |

Resoluciones más frecuentes: 1086x1448 (144), 1728x2304 (141), 1600x1600 (47).

## Observaciones

- **Desequilibrio.** Los 4 grupos propios suman 309 imágenes, el 70 %. Tres de ellos son el mismo comercio y la misma plantilla.
- **Las variantes comparten escena.** Cambian productos, precios y a veces comercio, pero conservan mano, fondo y plantilla del original. Variantes de un mismo grupo no pueden repartirse entre train y test.
- **Reales.** 38 fotos reales tras la ampliación. Las 21 nuevas, sin variantes, son candidatas naturales al conjunto de test.
- **Idiomas.** Casi todo en español; un ticket en inglés (ALDI de EE. UU.) y uno con cabecera en catalán.
- **Sin etiquetas.** No se guardaron los prompts de generación: hay que etiquetar todas las imágenes.

## Casos límite detectados

Entran en la guía de anotación (tarea 1.4).

- Productos por peso: línea extra con `kg x €/kg`.
- Varios tipos de IVA en el mismo ticket.
- Descuento sobre el subtotal (McDonald's).
- Modificadores y sublíneas sin precio (salsas, "sin complemento").
- Líneas sin cantidad ni precio unitario, solo importe.
- Tickets proforma y borradores ("DRAFT RECEIPT").
- Ticket cortado: falta cabecera o pie.
- Ticket de donación sin productos (Lidl).
- Marcas ajenas al ticket: círculo rojo dibujado, zonas tachadas.
- Papel arrugado o texto del reverso que se transparenta.

## Consecuencias para las particiones

1. La unidad de partición es el **grupo**, nunca la imagen.
2. Las dos fotos de muestra-04 van siempre juntas.
3. Los tres grupos de la Cafetería Facultad de Derecho van al mismo lado, para medir generalización a comercios no vistos.

Ver [[02 Datos y etiquetado]].
