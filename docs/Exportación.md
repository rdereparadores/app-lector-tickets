---
title: Exportación
tags:
  - proyecto-aap
  - despliegue
---

# Exportación a GGUF

Cómo se pasa del modelo afinado a los ficheros que carga el móvil. La comparación entre cuantizaciones está en [[Desarrollo]].

## Lo que carga la app

| Fichero | Tamaño |
|---|---:|
| `visionpsy2-850m-lr5e-4-Q4_K_M.gguf` | 535 MB |
| `mmproj-visionpsy2-850m-lr5e-4-q8_0.gguf` | 116 MB |
| `schemas/receipt.gbnf` | 1 KB |

Los GGUF están en `models/export/visionpsy2-850m-lr5e-4`, fuera de git. Reserva: el Q8_0 (812 MB) está generado y evaluado.

## 1. Fusión y conversión

```powershell
uv run python scripts/export_gguf.py visionpsy2-850m-lr5e-4
```

- **Fusión.** Un adaptador LoRA guarda, para cada capa, dos matrices pequeñas cuyo producto se suma a los pesos originales. Fusionar es hacer esa suma una vez. Lo hace `save_pretrained_merged` de Unsloth, en `models/export/<RUN>/merged`.
- **Conversión.** `convert_hf_to_gguf.py` de llama.cpp, dos veces: una para el modelo de texto (bf16) y otra con `--mmproj` para el codificador de imagen y su proyector (f16).
- El texto necesita `--no-mtp`: el conversor espera una cabeza MTP que este modelo no trae, y sin la opción falla con un `assert`.
- Se usa el llama.cpp que instala Unsloth en `~/.unsloth/llama.cpp`, versión b13121.

> [!warning] No cuantizar directamente con Unsloth
> El issue #3899 de Unsloth reporta salida corrupta al exportar a GGUF ya cuantizado. Por eso se exporta en bf16 y se cuantiza después.

> [!warning] Versión de llama.cpp
> El conversor b13121 agrupa tensores que el GGUF oficial de VisionPsy2 trae separados (`attn_qkv_gate`, `ssm_beta_alpha`). Hace falta un llama.cpp igual de reciente para leerlos. La app usa esa misma versión.

## 2. Cuantización

```powershell
uv run python scripts/quantize_gguf.py visionpsy2-850m-lr5e-4
```

Cuantizar es guardar cada peso con menos bits: el fichero encoge y la inferencia se acelera, a cambio de un pequeño error de redondeo.

| Fichero | Tamaño | Bits por peso |
|---|---:|---:|
| `…-bf16.gguf` | 1517 MB | 16,0 |
| `…-Q8_0.gguf` | 812 MB | 8,5 |
| `…-Q4_K_M.gguf` | 535 MB | 5,6 |
| `mmproj-…-f16.gguf` | 205 MB | |
| `mmproj-…-q8_0.gguf` | 116 MB | |

- **Q4_K_M** es una mezcla: la mayoría de los tensores a 4 bits y los más sensibles a 6.
- Las dos cuantizaciones salen del bf16 con `llama-quantize`. Nunca se cuantiza un fichero ya cuantizado.
- `llama-quantize` no trata proyectores: el de 8 bits lo saca el conversor (`--mmproj --outtype q8_0`).

## 3. Gramática

```powershell
uv run python -m tickets.grammar
```

Escribe `schemas/receipt.gbnf` a partir del JSON Schema.

Una gramática le dice a llama.cpp qué caracteres puede escribir el modelo en cada momento: se descartan los tokens que la romperían y el modelo elige entre los que quedan. La salida siempre se puede leer; que sea correcta no lo garantiza.

Es **estricta**: solo admite el texto que produce `to_canonical_json`, el que el modelo vio al entrenar.

- Sin espacios ni saltos de línea; todas las claves, en el orden del esquema.
- Importes con dos decimales; precio unitario con un tercero solo si no es cero; cantidades sin ceros sobrantes.
- Fecha `AAAA-MM-DD` con mes de 01 a 12 y día de 01 a 31; hora de 00:00 a 23:59; moneda de tres mayúsculas.
- `payment_method`: `cash`, `card`, `other` o `null`.
- Parte entera de los números: siete cifras como mucho. Sin tope, un modelo atascado escribiría dígitos hasta agotar los tokens.

Límites: deja pasar fechas imposibles como el 31 de febrero, y no comprueba la aritmética. Eso lo hace la validación de la app.

Los tests traducen la gramática a una expresión regular (`tickets.grammar.to_regex`) y comprueban que acepta todas las etiquetas del dataset y rechaza 19 variantes no canónicas.

## 4. Comprobar

Con el arnés de [[Evaluación]]:

```powershell
uv run python -m tickets.infer visionpsy2-850m-lr5e-4 val test_synth --quant Q4_K_M --mmproj q8_0 --grammar
```

Siguiente: [[App Android]].
