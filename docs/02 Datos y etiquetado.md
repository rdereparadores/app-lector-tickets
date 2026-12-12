---
title: Datos y etiquetado
tags:
  - proyecto-aap
  - datos
---

# Datos y etiquetado

## Esquema de salida

Definido en `src/tickets/schema.py` (clases `Receipt` e `Item`) y usado en tres sitios: etiquetado, entrenamiento y gramática de inferencia. El JSON Schema se exporta a `schemas/receipt.schema.json` con:

```powershell
uv run python -m tickets.schema
```

| Campo | Tipo | Contenido |
|---|---|---|
| `merchant` | texto o `null` | Nombre comercial |
| `date` | `AAAA-MM-DD` o `null` | Fecha de la compra |
| `time` | `HH:MM` o `null` | Hora de la compra |
| `currency` | código ISO 4217 o `null` | Por ejemplo `EUR` |
| `items` | lista | Líneas en el orden impreso |
| `items[].name` | texto | Producto tal como aparece |
| `items[].qty` | número o `null` | Unidades, o peso con hasta 3 decimales |
| `items[].unit_price` | importe o `null` | Precio por unidad, kilo o litro; admite tres decimales (`1.914`) |
| `items[].total` | importe o `null` | Importe de la línea; negativo si es un descuento |
| `discount` | importe o `null` | Descuento global, en positivo |
| `tip` | importe o `null` | Propina o servicio |
| `tax` | importe o `null` | Suma de impuestos |
| `total` | importe o `null` | Importe final |
| `payment_method` | `cash`, `card`, `other` o `null` | Forma de pago |

### Decisiones (2026-12-12)

- **Alcance medio.** Sin NIF, dirección ni desglose de IVA por tipo: cada campo extra alarga la salida y la hace más lenta en el móvil.
- **Productos por peso:** cantidad decimal (`qty = 0.154`, `unit_price = 7.50`), sin campo de unidad.
- **Campos desconocidos prohibidos** y **todas las claves obligatorias**: lo que falta se escribe `null`. Así el modelo siempre genera la misma estructura.

### Serialización canónica

`to_canonical_json()` da una única forma de escribir cada ticket. Es el texto objetivo del entrenamiento.

- Claves en el orden del esquema, sin espacios.
- Importes con dos decimales (`3.90`); cantidades sin ceros sobrantes (`3`, `0.154`).
- Texto sin escapar (`EXTREMEÑA`, no `EXTREMEÑA`).

```json
{"merchant":"CAFETERIA FACULTAD DE DERECHO","date":"2026-12-03","time":"10:51","currency":"EUR","items":[{"name":"CAFE CON LECHE","qty":3,"unit_price":1.30,"total":3.90}],"discount":null,"tip":null,"tax":1.51,"total":16.60,"payment_method":null}
```

El ticket completo de `muestra-01` ocupa 569 caracteres.

## Proceso de etiquetado

Las reglas de qué se anota y cómo están en [[Guía de anotación]].

1. **Tickets sintéticos**: si el generador conserva los datos de origen, la etiqueta sale gratis. Si no, se tratan como los reales.
2. **Tickets reales**: preetiquetado con el modelo profesor y corrección humana en Label Studio.

> [!info] Modelo profesor (decisión 2026-12-10)
> El profesor es un subagente de Claude lanzado desde la sesión de trabajo. Lee cada imagen y devuelve el JSON según el esquema.
> - Las imágenes salen del equipo hacia el servicio de Anthropic. Los tickets reales llevan NIF y nombre del comercio.
> - Sus etiquetas son un borrador: la revisión humana y la validación automática siguen siendo obligatorias.
> - En la memoria hay que declarar que las etiquetas iniciales provienen de un modelo.
3. **Validación automática**: el JSON cumple el esquema y la suma de `items` coincide con `total` dentro de una tolerancia. Lo que falla vuelve a revisión.

## Datasets públicos de apoyo

| Dataset | Tamaño | Uso |
|---|---|---|
| CORD | 800/100/100 | Tiene líneas de producto; hay que mapear sus etiquetas jerárquicas al esquema |
| SROIE | 626 train / 347 test | Solo empresa, fecha, dirección y total; útil como benchmark |
| WildReceipt | ~1740 imágenes | Pares clave-valor con cajas; complemento |

## Particiones

- 70/15/15, separando por comercio o plantilla para evitar fuga entre train y test.
- **Test solo con tickets reales verificados a mano.**
- Sintéticos solo en train.

> [!question] Datos que faltan
> Ver [[Preguntas abiertas]]: número de tickets, idiomas y si los sintéticos conservan sus datos de origen.

Siguiente: [[03 Entrenamiento]].
