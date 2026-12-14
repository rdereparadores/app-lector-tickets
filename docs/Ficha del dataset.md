---
title: Ficha del dataset
tags:
  - proyecto-aap
  - datos
date: 2026-12-13
---

# Ficha del dataset

Describe el dataset con el que se entrena y se evalúa el lector de tickets. El proceso está en [[Datos]] y las reglas de etiquetado en [[Guía de anotación]].

Se regenera con:

```powershell
uv run python -m tickets.dataset
```

## Qué es

Fotos de tickets de compra con su contenido en JSON: comercio, fecha, hora, moneda, líneas de producto, descuento, propina, impuestos, total y forma de pago. El esquema está en `src/tickets/schema.py`.

Cada ejemplo es una línea de un fichero JSONL:

```json
{"id": "...", "image": "data/raw/...", "source": "gemini", "group": "muestra-externa-02", "target": "{\"merchant\":...}"}
```

`target` es el JSON canónico del ticket: el texto exacto que el modelo aprende a generar.

## Ficheros

Están en `dataset/`, fuera de git.

| Fichero | Ejemplos | Grupos | Líneas de producto | Contenido |
|---|---|---|---|---|
| `train.jsonl` | 476 | 22 | 3098 | 23 reales, 211 de ChatGPT, 242 de Gemini |
| `train_aug.jsonl` | 812 | 22 | 5644 | Copias aumentadas de `train` |
| `train_cord.jsonl` | 727 | — | 1982 | Partición train de CORD v2 |
| `train_gen.jsonl` | 120 | — | 633 | Tickets dibujados por código |
| `val.jsonl` | 51 | 5 | 312 | 5 reales, 24 de ChatGPT, 22 de Gemini |
| `test.jsonl` | 10 | 10 | 41 | 10 reales. Métrica principal |
| `test_synth.jsonl` | 93 | 10 | 524 | 48 de ChatGPT, 45 de Gemini. Métrica secundaria |

Los cuatro ficheros de train van separados para decidir la mezcla al entrenar.

## De dónde sale

- **Reales (38)**: los originales de cada grupo. 5 fotos propias (`muestra-01` a `04`) y 33 recogidas de internet (`muestra-externa-*`: prensa, foros y blogs). Las externas tienen licencia desconocida y se usan solo en local. En tres el comercio viene tapado por quien las publicó.
- **Sintéticas (592)**: 283 de ChatGPT y 309 de Gemini, generadas a partir de un original. Inventan comercio y productos, pero copian la plantilla. Las de `muestra-01` a `04` conservan también la escena; el resto cambia fondo, luz y estado del papel. No se guardaron los prompts.
- **Idioma**: español, con un ticket en inglés y alguna cabecera en catalán.
- **Resolución**: las más frecuentes son 1086x1448 y 1728x2304.
- **Aumentadas (812)**: la misma imagen de `train` con otro giro, luz, sombra, desenfoque y compresión. Comparten etiqueta con su origen.
- **Generadas (120)**: tickets dibujados con Pillow por `tickets.generate`, con comercios, direcciones y NIF inventados. Cubren casos que `train` no tiene: base imponible sin cuota (37 %), `tax` nulo por otras causas (28 %), descuento global (41 %), sublíneas sin precio (27 %), localidad tras la marca (37 %) y `Entregado` sin medio de pago (19 %). La etiqueta se construye a la vez que el texto impreso: no la lee nadie. Llevan el aumento de `tickets.augment`.
- **CORD v2 (727)**: tickets indonesios de `naver-clova-ix/cord-v2`, licencia CC BY 4.0, con sus etiquetas traducidas a este esquema.

## Cómo se etiquetó

1. Un modelo (Claude Opus) etiquetó las 630 imágenes propias siguiendo la guía.
2. Un segundo pase del mismo modelo releyó las 630 contra su imagen tras ampliar la guía. Cambió 61 etiquetas.
3. Validación automática de esquema y aritmética.
4. Una persona repasó las 630 en Label Studio, sin correcciones. Fue un repaso rápido, no una verificación campo a campo.
5. Los 10 tickets de test se compararon campo a campo con su imagen.

Las etiquetas de CORD son las de sus autores, traducidas de forma automática. No se revisaron una a una.

## Particiones

- La unidad es el **grupo**: un original y sus variantes van al mismo lado, porque comparten plantilla. Los grupos de un mismo comercio también.
- El reparto es aleatorio con semilla fija. La lista está en `splits/groups.csv`.
- `test` solo tiene originales reales. Las variantes de esos grupos van a `test_synth` y no entrenan.
- Comprobado al generar: ningún grupo aparece en dos lados.

## Distribución

Porcentaje de ejemplos con el campo vacío (`null`):

| Campo | train | train_cord | val | test | test_synth |
|---|---|---|---|---|---|
| `merchant` | 1 | 100 | 0 | 30 | 0 |
| `date` | 0 | 100 | 0 | 20 | 4 |
| `time` | 1 | 100 | 4 | 10 | 4 |
| `currency` | 8 | 100 | 2 | 20 | 9 |
| `discount` | 100 | 94 | 98 | 90 | 98 |
| `tip` | 100 | 87 | 100 | 100 | 100 |
| `tax` | 1 | 55 | 0 | 40 | 8 |
| `total` | 0 | 3 | 0 | 0 | 0 |
| `payment_method` | 55 | 15 | 18 | 40 | 10 |

Otros datos:

| | train | train_cord | val | test | test_synth |
|---|---|---|---|---|---|
| Productos por ticket, media | 6,5 | 2,7 | 6,1 | 4,1 | 5,6 |
| Productos por ticket, máximo | 30 | 22 | 14 | 15 | 12 |
| Longitud media del JSON, caracteres | 605 | 340 | 579 | 436 | 549 |
| Longitud máxima del JSON, caracteres | 2225 | 1642 | 1119 | 1171 | 1000 |
| Tickets que no cuadran al céntimo | 18 | 49 | 0 | 0 | 1 |

- **Moneda**: en los datos propios casi todo es EUR; hay un ticket en USD y otro en ARS.
- **Pago en train**: 130 con tarjeta, 84 en efectivo, 1 mixto, 261 sin indicar.
- **Tickets que no cuadran**: se etiqueta lo impreso aunque sume mal. No son errores de etiqueta.

## Límites conocidos

- **Test pequeño**: 10 tickets, 90 campos y 41 líneas de producto. Un fallo mueve mucho la métrica; los resultados se dan con esa cautela.
- **Test distinto de train**: en test falta el comercio en el 30 % y los impuestos en el 40 %, porque los tickets reales vienen tapados o cortados. En train eso casi no ocurre (1 %). El modelo ve pocos ejemplos de «este campo no se lee».
- **Descuento y propina casi ausentes**: ningún ticket propio de train lleva descuento global ni propina. Solo CORD aporta ejemplos (6 % y 13 %). En test hay un ticket con descuento.
- **Sesgo de comercio**: 319 de las 476 imágenes de train son de dos comercios. El aumento lo baja del 67 % al 51 %.
- **Plantillas repetidas**: las variantes sintéticas copian la plantilla de 22 originales. Hay 476 imágenes, pero mucha menos variedad de formatos.
- **Generadas**: son dibujos con cuatro fuentes monoespaciadas y un fondo liso con manchas, no fotos. Su vocabulario es corto; entrenar con ellas arregla los casos que cubren y estropea otros (ver [[Desarrollo]]). No forman parte del modelo elegido.
- **Aumento**: no añade tickets nuevos. Deja un marco de color liso en el borde de la copia.
- **CORD es otro dominio**: indonesio, importes de miles sin decimales, cabecera difuminada. Enseña estructura de ticket, no español ni euros.
- **Etiquetas de un modelo**: el repaso humano fue rápido. Fuera de test puede quedar algún error de lectura.

## Versión y reproducción

El dataset no se sube a git: lleva nombres de comercios reales y las imágenes muestran datos personales. Se reconstruye con el código del repositorio:

```powershell
uv run python -m tickets.splits
```

```powershell
uv run python -m tickets.augment
```

```powershell
uv run python -m tickets.cord
```

```powershell
uv run python -m tickets.generate
```

```powershell
uv run python -m tickets.dataset
```

`dataset/manifest.json` guarda las estadísticas y la huella SHA-256 de cada fichero. Versión del 2026-12-13:

| Fichero | SHA-256 (primeros 16) |
|---|---|
| `train.jsonl` | `ae5b45dd29573b9f` |
| `train_aug.jsonl` | `e5e6d0721bf5b279` |
| `train_cord.jsonl` | `d8c1a78658792c01` |
| `train_gen.jsonl` | `25ce848da8571e1b` |
| `val.jsonl` | `83793bed757ebc2c` |
| `test.jsonl` | `7faff421918ae956` |
| `test_synth.jsonl` | `e9bd8164fbddfca8` |

Si una huella cambia, cambió una etiqueta, una partición o una regla. Hay que anotarlo aquí.
