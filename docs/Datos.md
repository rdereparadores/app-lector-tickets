---
title: Datos
tags:
  - proyecto-aap
  - datos
---

# Datos

Cómo se pasa de fotos de tickets a un dataset listo para entrenar. Cifras en [[Ficha del dataset]]; reglas de etiquetado en [[Guía de anotación]].

```mermaid
graph LR
    A[data/raw] --> B[Etiquetado]
    B --> C[Validación]
    C --> D[Revisión humana]
    D --> E[Particiones]
    E --> F[Aumento de train]
    G[CORD] --> H[Mapeo al esquema]
    F --> I[dataset/*.jsonl]
    H --> I
```

Todo lo que cuelga de `data/` y `dataset/` queda fuera de git: las imágenes y las etiquetas llevan datos personales y nombres de comercios reales.

## Comandos

| Paso | Comando | Escribe |
|---|---|---|
| Inventario | `uv run python -m tickets.inventory` | `data/inventory.csv` |
| Esquema | `uv run python -m tickets.schema` | `schemas/receipt.schema.json` |
| Estado del etiquetado | `uv run python -m tickets.labels status` | — |
| Validar esquema | `uv run python -m tickets.labels check` | normaliza `data/labeled` |
| Validar aritmética | `uv run python -m tickets.validate` | `data/review/flags.csv` |
| Particiones | `uv run python -m tickets.splits` | `splits/groups.csv`, `data/splits.csv` |
| Aumento | `uv run python -m tickets.augment` | `data/augmented` |
| CORD | `uv run python -m tickets.cord` | `data/cord` |
| Tickets dibujados | `uv run python -m tickets.generate` | `data/generated` |
| Dataset final | `uv run python -m tickets.dataset` | `dataset/*.jsonl`, `dataset/manifest.json` |

## Esquema

Definido en `src/tickets/schema.py` (clases `Receipt` e `Item`). Se usa en el etiquetado, en el entrenamiento y en la gramática de inferencia.

| Campo | Tipo | Contenido |
|---|---|---|
| `merchant` | texto o `null` | Nombre comercial |
| `date` | `AAAA-MM-DD` o `null` | Fecha de la compra |
| `time` | `HH:MM` o `null` | Hora de la compra |
| `currency` | código ISO 4217 o `null` | Por ejemplo `EUR` |
| `items` | lista | Líneas en el orden impreso |
| `items[].name` | texto | Producto tal como aparece |
| `items[].qty` | número o `null` | Unidades, o peso con hasta 3 decimales |
| `items[].unit_price` | importe o `null` | Precio por unidad, kilo o litro |
| `items[].total` | importe o `null` | Importe de la línea; negativo si es un descuento |
| `discount` | importe o `null` | Descuento global, en positivo |
| `tip` | importe o `null` | Propina o servicio |
| `tax` | importe o `null` | Suma de impuestos |
| `total` | importe o `null` | Importe final |
| `payment_method` | `cash`, `card`, `other` o `null` | Forma de pago |

Todas las claves son obligatorias y no se admiten otras. Lo que falta se escribe `null`.

`to_canonical_json()` da una única forma de escribir cada ticket, que es el texto objetivo del entrenamiento: claves en el orden del esquema, sin espacios, importes con dos decimales y cantidades sin ceros sobrantes.

```json
{"merchant":"CAFETERIA FACULTAD DE DERECHO","date":"2026-12-03","time":"10:51","currency":"EUR","items":[{"name":"CAFE CON LECHE","qty":3,"unit_price":1.30,"total":3.90}],"discount":null,"tip":null,"tax":1.51,"total":16.60,"payment_method":null}
```

## Etiquetado

La etiqueta de `data/raw/<grupo>/<origen>/foto.png` es `data/labeled/<grupo>/<origen>/foto.png.json`.

1. **Modelo profesor**: escribe la etiqueta de cada imagen siguiendo la guía.
2. **Validación automática**: `tickets.validate` marca lo dudoso. Una marca no es un error: se anota lo impreso aunque el ticket sume mal.
3. **Revisión humana** en Label Studio, empezando por lo marcado.

| Marca | Significado |
|---|---|
| `esquema` | El JSON no cumple `Receipt` |
| `linea` | Cantidad × precio unitario no da el importe |
| `suma` | Los productos no explican el total |
| `sin_comprobar` | Falta un importe y la suma no se puede comprobar |
| `impuesto` | Los impuestos no son menores que el total |
| `nulo` | Falta el comercio o la fecha |

Tolerancia de un céntimo. La suma se acepta con el descuento restado o no, y con los impuestos incluidos o aparte.

### Label Studio

En un entorno aparte (`.venv-labelstudio`), con su base de datos en `data/labelstudio`.

1. Generar las tareas: `uv run python -m tickets.labelstudio export`.
2. Arrancar: `scripts\labelstudio.ps1`, en `http://localhost:8080`.
3. Crear el proyecto con `data/review/labelstudio/config.xml` como plantilla.
4. Añadir un almacenamiento «Local files» con la ruta absoluta de `data\raw`, sin sincronizarlo.
5. Importar `tasks.json`.
6. Al terminar, exportar en JSON y volcar: `uv run python -m tickets.labelstudio import <export.json>`.

Los productos van en una sola caja, uno por línea: `nombre | cantidad | precio unitario | importe`. Vacío significa `null`.

Recrear el entorno:

```powershell
uv venv .venv-labelstudio --python 3.12
```

```powershell
uv pip install --python .venv-labelstudio label-studio "sentry-sdk<3"
```

`sentry-sdk` 3 rompe el arranque de Label Studio 1.23.2.

## Particiones

`tickets.splits` reparte los **grupos** al azar con semilla fija. Un grupo es un ticket real más sus variantes generadas.

- Un grupo va entero a un lado, y los grupos de un mismo comercio van juntos (`SAME_MERCHANT`).
- Los grupos grandes, `muestra-01` a `04`, van siempre a train.
- `test` solo tiene los originales reales de sus grupos. Sus variantes forman `test_synth`: no entrenan.

## Datos extra

Ninguno forma parte del modelo final; están para los experimentos de [[Desarrollo]].

- **Aumento** (`tickets.augment`): copias de las imágenes de train con giro de hasta 4°, perspectiva, luz, sombra, desenfoque, ruido y compresión. Reproducible: la semilla sale de la ruta.
- **CORD v2** (`tickets.cord`): 1000 tickets indonesios (`naver-clova-ix/cord-v2`, CC BY 4.0) traducidos al esquema. Los parquet van en `data/external/cord`. El mapeo es estricto: lo que no se traduce con fidelidad se excluye, con su motivo en `data/cord/manifest.csv`.
- **Tickets dibujados** (`tickets.generate`): 120 tickets hechos con Pillow, con etiqueta exacta por construcción.

## Dataset final

`tickets.dataset` reúne todo en JSONL. Al generar comprueba que ningún grupo está en dos lados y que en test solo hay originales.
