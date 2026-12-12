---
title: Guía de anotación
tags:
  - proyecto-aap
  - datos
  - etiquetado
date: 2026-12-12
---

# Guía de anotación

Reglas para convertir la imagen de un ticket en una etiqueta JSON. Las siguen el modelo profesor y la persona que revisa. El esquema está en [[02 Datos y etiquetado]].

> [!important] Principio único
> **Se anota solo lo que está impreso y se lee con certeza.** Lo que no aparece, no se ve o no se lee con seguridad es `null`. No se calcula, no se deduce y no se corrige nada.

Consecuencias directas:

- Sin columna de unidades, `qty` es `null`, aunque sea evidente que es 1.
- Sin símbolo ni nombre de moneda, `currency` es `null`, aunque el ticket sea español.
- Si la aritmética del ticket no cuadra, se anota lo impreso. No se arregla.

Solo hay dos sumas permitidas: las cuotas de impuestos y los descuentos globales. Están descritas en el pie.

## Formato de los valores

| Impreso | Etiqueta |
|---|---|
| `1,30` | `1.30` |
| `1.000,00` | `1000.00` |
| `-2,55` | `-2.55` |
| `03/12/2026`, `3-12-26` | `2026-12-03` |
| `10:51:37` | `10:51` |
| `2x`, `2 x`, `2,000` | `2` |
| `0,154 kg` | `0.154` |
| `1,914 €/L` | `1.914` |

Los importes llevan dos decimales. El precio unitario admite un tercero cuando está impreso.

El texto se copia tal cual: mismas mayúsculas, abreviaturas y acentos que el papel. No se traduce ni se expande (`C. COLOMBIA ALU` se queda así).

## Cabecera

### `merchant`

- El nombre comercial más destacado de la cabecera o del logotipo.
- Si aparecen nombre comercial y razón social, se elige el comercial: `Farggi`, no `Farggi-Loft, S.L.`
- Si solo hay razón social, se usa esa.
- Con dos líneas comerciales, la primera.
- Sin dirección, ciudad ni NIF.
- Se quitan la palabra genérica y la localidad que acompañan a la marca: `Restaurante McDonald's Sestao` es `McDonald's`.
- Las letras espaciadas se juntan (`A L D I` es `ALDI`) y se quitan adornos como asteriscos.
- Tapado, tachado o cortado: `null`.

### `date` y `time`

- Fecha y hora de la compra o de emisión del ticket.
- Año de dos cifras: `26` es `2026`.
- Si hay varias fechas (emisión, impresión, caducidad de devolución), la de la venta.
- Si hay varias horas, la de la cabecera de venta, no la del justificante de tarjeta. Si van juntas (`13:32 (13:31)`), la primera.
- Orden día/mes, salvo en tickets de Estados Unidos, que usan mes/día: `09/03/20` en un ticket de Nueva York es `2020-09-03`.
- Fecha sin hora: `time` es `null`, y al revés.

### `currency`

| Impreso | Etiqueta |
|---|---|
| `€`, `EUR`, `Euros` | `EUR` |
| `$` y el país se lee en la dirección | código de ese país (`USD`, `ARS`) |
| `$` sin país legible | `null` |
| Nada | `null` |

## Líneas de producto: `items`

Se anotan en el orden impreso, de arriba abajo.

**Qué es una línea:** una fila con importe propio. Las filas sin importe no se anotan.

| Campo | Regla |
|---|---|
| `name` | Descripción del producto, sin la cantidad ni códigos |
| `qty` | Cantidad impresa; `null` si no hay |
| `unit_price` | Precio unitario impreso; `null` si no hay, aunque la cantidad sea 1 |
| `total` | Importe de la línea |

Si la fila tiene un único número, ese número es `total`.

**Cantidad o nombre.** El primer número aislado de la fila es la cantidad, aunque la columna no tenga cabecera: `1 GRIEGO NATURAL` da `qty` 1. Un número que forma parte de la descripción es nombre: `12 HUEVOS GRANDES-L`, `200 SERVIL. BLANCAS`. Si la fila tiene los dos (`1 12 HUEVOS GRANDES-L`), el primero es cantidad.

**Qué no entra en `name`.** Códigos junto al importe (`FA`, `SSAA`, el dígito del tipo de IVA), códigos de barras y puntos sueltos al final (`Croissant .` es `Croissant`).

### Casos

**Producto por peso.** El peso y el precio por kilo suelen ir en una fila aparte, encima o debajo del nombre según el comercio. Se funde con el producto contiguo en una sola línea; la aritmética indica cuál es.

```text
1 BOLLERIA GRANEL
  0,154 kg   7,50 €/kg     1,16
```

```json
{"name":"BOLLERIA GRANEL","qty":0.154,"unit_price":7.50,"total":1.16}
```

**Sublíneas sin precio.** Salsas de un menú, `SIN COMPLEMENTO`, `sin cebolla`: no se anotan.

**Descuento ligado a un producto.** Una fila propia con importe negativo. Es un item más.

```json
{"name":"DESCUENTO","qty":null,"unit_price":null,"total":-2.55}
```

**Línea anulada o devolución.** Se anota como está impresa, con sus signos negativos.

**Suplementos y servicios.** `SERVICIO TERRAZA`, `Pan y cubierto`, bolsas, envases: son items normales.

**Línea repetida.** Si el mismo producto aparece dos veces, se anotan dos items. No se agrupan.

**Fila ilegible.** Si no se lee el nombre o el importe con certeza, se omite la fila entera.

**Campo destruido.** Si un agujero o un pliegue tapa solo la cantidad o el precio unitario, ese campo es `null` y la fila se conserva.

**Filas de resultado.** `PRECIO CON DESCUENTO`, subtotales parciales y totales por sección no son productos y no se anotan. El producto se anota a su precio original y el descuento como item negativo.

**Columnas desplazadas.** Con el papel curvado o en perspectiva, los importes pueden quedar una fila por encima o por debajo de su nombre. Si hay tantos nombres como importes, se emparejan por orden. Si no coinciden, se omiten las filas dudosas.

**Producto en vertical.** En gasolineras el producto se imprime como pares clave y valor (`PRODUCTO`, `VOLUMEN`, `PRECIO/LITRO`, `IMPORTE`). Es un solo item.

**Justificante de tarjeta.** El bloque del datáfono repite importes de la venta. No se anota como item.

## Pie

### `discount`

Descuento global sobre el conjunto del ticket, en positivo: `Descuento: - 6.30` es `6.30`. Los descuentos de una línea concreta van en `items`.

Si hay varios descuentos globales impresos (bonificaciones, promociones), se suman: `4,00 + 1,53 + 5,00` es `10.53`.

### `tip`

Solo la propina o cargo de servicio **cobrado** e impreso aparte del total de productos. Una propina sugerida o recomendada es `null`.

### `tax`

- La suma de las cuotas de impuestos impresas.
- Con varios tipos de IVA, se usa la fila de total de la tabla si existe; si no, se suman las cuotas impresas.
- Si solo se imprime el porcentaje (`10% IVA incluido`) sin importe: `null`.
- La base imponible no se anota.

### `total`

- El importe final cobrado.
- Después de descuentos. Si hay rebajas impresas tras la fila `Total`, vale el importe finalmente cobrado: `Total 38,28` seguido de bonificaciones y `VISA 27,75` da `27.75`.
- Si hay `Total` y `Total con propina sugerida`, se anota el primero.
- No es `Entregado`, ni `Cambio`, ni `Subtotal`.

### `payment_method`

| Impreso | Etiqueta |
|---|---|
| `EFECTIVO`, `CONTADO`, o importes de entregado y cambio | `cash` |
| `TARJETA`, `TCR`, `VISA`, `MASTERCARD`, `CONTACTLESS`, número de tarjeta enmascarado | `card` |
| Bizum, cheque restaurante, vale, o pago mixto | `other` |
| `PENDIENTE DE COBRO`, `Pago no recibido`, o nada | `null` |

`Contado` cuenta como pago solo cuando describe el pago. `Cliente: Contado` describe al cliente y no dice nada del pago.

## Tickets problemáticos

| Situación | Qué hacer |
|---|---|
| Ticket cortado | Se anota lo visible; lo que queda fuera es `null` |
| Proforma o borrador | Se anota igual que un ticket normal |
| Marcas ajenas: círculos, tachones, subrayados | Se ignoran; se anota lo impreso debajo si se lee |
| Texto del reverso que se transparenta | Se ignora |
| Dato tapado por quien publicó la foto | `null` |
| Dos fotos del mismo ticket | La misma etiqueta para las dos |
| Ticket sintético con sumas que no cuadran | Se anota lo impreso |
| Ticket sin productos (donación, recarga) | La fila con importe es el único item |

## Ejemplo completo

Ticket real `muestra-01`:

```json
{"merchant":"CAFETERIA FACULTAD DE DERECHO","date":"2026-12-03","time":"10:51","currency":"EUR","items":[{"name":"CAFE CON LECHE","qty":3,"unit_price":1.30,"total":3.90},{"name":"COLA CAO","qty":1,"unit_price":1.60,"total":1.60},{"name":"COCA COLA ZERO","qty":1,"unit_price":1.80,"total":1.80},{"name":"CAFE CON LECHE","qty":1,"unit_price":1.30,"total":1.30},{"name":"TOSTADA PARISINA","qty":2,"unit_price":2.00,"total":4.00},{"name":"TOSTADA EXTREMEÑA","qty":2,"unit_price":2.00,"total":4.00}],"discount":null,"tip":null,"tax":1.51,"total":16.60,"payment_method":null}
```

Por qué cada valor:

- `merchant`: primera línea de la cabecera; la segunda es el titular y no se anota.
- `currency`: el pie dice `Euros`.
- `tax`: `Total Iva: 1,51`. La base de 15,09 no se anota.
- `payment_method`: el ticket no lo indica.

## Revisión

1. El profesor genera la etiqueta siguiendo esta guía.
2. La validación automática comprueba el esquema y la aritmética (tarea 1.7 de [[08 Plan de fases]]).
3. Una persona revisa las etiquetas marcadas y una muestra de las demás.
4. Toda duda que esta guía no resuelva se añade aquí como regla nueva antes de seguir.

## Historial

- 2026-12-12: primera versión.
- 2026-12-12: 16 reglas añadidas tras un piloto de 20 imágenes: fila de peso encima o debajo, filas de resultado, cantidad frente a nombre, códigos y puntos fuera del nombre, campo destruido, columnas desplazadas, producto en vertical, justificante de tarjeta, normalización de `merchant`, fechas de EE. UU., varias horas, suma de descuentos globales, total cobrado, `TCR` y `Contado`, y precio unitario con tres decimales.
