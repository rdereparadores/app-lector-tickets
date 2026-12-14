---
title: Guía de anotación
tags:
  - proyecto-aap
  - datos
  - etiquetado
date: 2026-12-12
---

# Guía de anotación

Reglas para convertir la imagen de un ticket en una etiqueta JSON. Las siguen el modelo profesor y la persona que revisa. El esquema está en [[Datos]].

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

- **Erratas.** Una errata impresa se copia sin corregir: `TOSTADA EXTREÑA`, `Tarta de chocclate`.
- **Carácter con tinta incompleta.** Se anota si su forma visible solo admite una lectura: una `O` con el trazo abierto es `O`. Si admite dos lecturas en la cantidad o el precio unitario, ese campo es `null` y la fila se conserva. Si lo dudoso es el importe de la fila, se omite la fila entera (regla de fila ilegible). En un nombre se anota la lectura más probable.
- **Espacios.** Varios espacios seguidos se reducen a uno.
- **Puntuación suelta al final.** Se quita, sea punto, coma o punto y coma: `bacon,` es `bacon`. El punto de una abreviatura se conserva: `2 ROL.`
- **Nombre en dos líneas.** Se une con un espacio.

## Cabecera

### `merchant`

- El nombre comercial más destacado de la cabecera o del logotipo.
- Si aparecen nombre comercial y razón social, se elige el comercial: `Farggi`, no `Farggi-Loft, S.L.`
- Si solo hay razón social, se copia entera, con la forma jurídica y la puntuación impresas: `SUPERMERCADOS ALBORADA, S.A.`, `MERCADONA S.A.`
- Si el logotipo y una línea de texto difieren, manda el logotipo: `ASADOR EL PORTALÓN`, no `RESTAURANTE ASADOR EL PORTALÓN`.
- Dos líneas del mismo tamaño que forman un solo nombre se unen con un espacio: `Bar` / `CENTRAL` es `Bar CENTRAL`. Si son dos nombres distintos, o van separados por `/`, el primero.
- Sin dirección, ciudad ni NIF.
- **Palabra genérica** (`BAR`, `CAFETERÍA`, `MESÓN`, `FARMACIA`, `SUPERMERCADOS`, `ESTACIÓN DE SERVICIO`...). Se conserva si va en la misma línea y con el mismo tamaño que el nombre: `BAR CENTRAL`, `CAFETERIA FACULTAD DE DERECHO`, `FARMACIA LDO. CARLOS ALONSO`. Se quita solo si va en letra claramente más pequeña que el nombre: `Cafetería` pequeño sobre `Avenida 55` grande es `Avenida 55`. Si va en una línea aparte pero es igual o mayor que el nombre, se une: `FARMÀCIA` grande sobre `ESTHER COLLADO` es `FARMÀCIA ESTHER COLLADO`. Dos palabras genéricas seguidas se tratan igual (`BAR CAFETERÍA EL RECREO`).
- La razón social sola se copia entera aunque empiece por una palabra genérica (`SUPERMERCADOS EL PRADO, S.A.`).
- Un logotipo sin texto legible (un dibujo, un número) no cuenta como nombre.
- No se unifica entre tickets: si uno imprime `CAFETERÍA` y otro `CAFETERIA`, cada etiqueta copia el suyo.
- **Localidad y ubicación.** Se quitan si son un añadido al nombre: `- PUESTO 14`, `(MADRID)`, `AP-68 KM 252`, la ciudad tras la marca. Se conservan si forman parte del nombre: `MESÓN EL PORTÓN DE SEGOVIA`.
- Solo cuenta lo impreso en el propio ticket. Logotipos de cartas, bolsas o soportes que salen en la foto se ignoran.
- Las letras espaciadas se juntan (`A L D I` es `ALDI`) y se quitan adornos como asteriscos.
- Tapado, tachado o cortado: `null`.

### `date` y `time`

- Fecha y hora de la compra o de emisión del ticket.
- Año de dos cifras: `AA` es `20AA`. `26` es `2026`, `21` es `2021`.
- Si hay varias fechas (emisión, impresión, caducidad de devolución), la de la venta.
- Si la única fecha u hora está en el justificante de tarjeta, se usa esa.
- En entradas y billetes, si solo hay fecha de uso, se anota. En aparcamientos, la hora de salida o pago.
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

Si la moneda solo aparece en el justificante de tarjeta (`10,37 EUR`), cuenta.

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

`qty` es el peso aunque la fila del nombre lleve una cantidad entera. Un peso escrito dentro de la descripción es nombre y `qty` queda `null`: `Tomate Rama (0,850 kg)`. Si además hay columna de cantidad, `qty` es la de la columna: `1 MANDARINA 2 KG` da `qty` 1 y nombre `MANDARINA 2 KG`.

**Sublíneas sin precio.** Salsas de un menú, `SIN COMPLEMENTO`, `sin cebolla`: no se anotan.

**Descuento ligado a un producto.** Una fila propia con importe negativo. Es un item más.

```json
{"name":"DESCUENTO","qty":null,"unit_price":null,"total":-2.55}
```

Si la fila del descuento lleva cantidad y precio impresos (`1 -1,00 -1,00`), se anotan también.

**Línea anulada o devolución.** Se anota como está impresa, con sus signos negativos. Una anulación con importe `0,00` también es un item.

**Suplementos y servicios.** `SERVICIO TERRAZA`, `Pan y cubierto`, bolsas, envases: son items normales. Un cargo de servicio impreso dentro de la lista de productos es un item y `tip` queda `null`. Una sublínea con importe propio (`cargo por tortilla "SIN CEBOLLA" 1,00`) es un item.

**Línea repetida.** Si el mismo producto aparece dos veces, se anotan dos items. No se agrupan.

**Fila ilegible.** Si no se lee el nombre o el importe con certeza, se omite la fila entera.

**Campo destruido.** Si un agujero o un pliegue tapa solo la cantidad o el precio unitario, ese campo es `null` y la fila se conserva.

**Filas de resultado.** `PRECIO CON DESCUENTO`, subtotales parciales y totales por sección no son productos y no se anotan. El producto se anota a su precio original y el descuento como item negativo.

**Columnas desplazadas.** Con el papel curvado o en perspectiva, los importes pueden quedar una fila por encima o por debajo de su nombre. Si hay tantos nombres como importes, se emparejan por orden. Si no coinciden, se omiten las filas dudosas; si no se sabe cuál sobra, `items` queda vacío (`[]`). El emparejado por orden vale también para los precios unitarios, la tabla de IVA y los importes del pie. Si hay menos precios unitarios que filas, se asignan solo cuando cantidad por precio da el importe de la fila; si no, `unit_price` es `null`.

**Producto en vertical.** En gasolineras el producto se imprime como pares clave y valor (`PRODUCTO`, `VOLUMEN`, `PRECIO/LITRO`, `IMPORTE`). Es un solo item.

**Justificante de tarjeta.** El bloque del datáfono repite importes de la venta. No se anota como item.

## Pie

### `discount`

Descuento global sobre el conjunto del ticket, en positivo: `Descuento: - 6.30` es `6.30`. Los descuentos de una línea concreta van en `items`.

Si hay varios descuentos globales impresos (bonificaciones, promociones), se suman: `4,00 + 1,53 + 5,00` es `10.53`.

Solo importes: una bonificación expresada como tarifa (`0,05 €/L`) sin importe es `null`.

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
- Si la rebaja impresa tras `Total` no se refleja en ningún importe cobrado, `total` es el `Total` impreso y la rebaja va en `discount`.
- `SUMA` cuenta como total si no hay otra fila de total.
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

Manda el medio de pago nombrado (`VISA`, `TARJETA`, `EFECTIVO`):

- `Entregado` y `Cambio` junto a una línea `VISA` o `TARJETA` con importe: `card`. `Entregado` es solo el importe tecleado.
- `Entregado` y `Cambio` sin ningún medio nombrado: `cash`. Un número de tarjeta suelto en la cabecera (suele ser de fidelización) no cuenta como medio.
- Dos medios distintos nombrados, como `EFECTIVO` y `TARJ. BANCARIA`: `other`.
- Una abreviatura que puede ser un medio de pago pero no se entiende con certeza (`ENTREGA: 13,00 VI`, ¿VISA?): `null`, aunque haya entrega y cambio.

## Tickets problemáticos

| Situación | Qué hacer |
|---|---|
| Ticket cortado | Se anota lo visible; lo que queda fuera es `null` |
| Proforma o borrador | Se anota igual que un ticket normal |
| Marcas ajenas: círculos, tachones, subrayados | Se ignoran; se anota lo impreso debajo si se lee |
| Texto del reverso que se transparenta | Se ignora |
| Dato tapado por quien publicó la foto | `null` |
| Dos fotos del mismo ticket | La misma etiqueta para las dos |
| Varios tickets en la foto | Se anota solo el completo y en primer plano |
| Foto girada o boca abajo | Se gira antes de leer; un 9 invertido parece un 6 |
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

## Cuando la guía no basta

Toda duda que esta guía no resuelva se añade aquí como regla antes de seguir, y las etiquetas ya hechas a las que afecte se releen. Cómo se llegó a estas reglas, en [[Desarrollo]].
