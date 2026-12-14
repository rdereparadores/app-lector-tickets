---
title: Desarrollo
tags:
  - proyecto-aap
  - desarrollo
date: 2026-12-14
---

# Desarrollo del proyecto

Cómo se hizo el lector de tickets, de principio a fin: qué se probó, qué salió, qué se decidió y por qué. Es el único documento con la historia. El resto de la bóveda describe cómo es y cómo se usa lo que hay ([[Inicio]]).

## 1. Resumen

Una app Android lee la foto de un ticket y devuelve sus datos en JSON, sin enviar la foto a ningún servidor. Dentro lleva un modelo de visión y lenguaje de 850 millones de parámetros, afinado para esta tarea.

| Pieza | Resultado |
|---|---|
| Datos | 630 imágenes propias etiquetadas: 38 reales y 592 sintéticas |
| Modelo | VisionPsy2-850M afinado con LoRA en 6 minutos (RTX 4080 SUPER) |
| Exportación | GGUF a 4 bits con gramática: 651 MB, sin pérdida medible |
| App | Lee un ticket en 3,3 s con la NPU de un Galaxy Z Fold7 |
| Reparto | Divide el ticket entre personas y lo envía a Tricount |

Resultado en `test`, 10 tickets reales que no se usaron para entrenar ni para elegir nada:

![Resultado final en test](figuras/test.svg)

El modelo afinado gana a todos en campos de cabecera y pie (85,0 de F1), acierta 9 de 10 totales y pierde en líneas de producto frente al mismo modelo sin afinar. La lectura completa está en el apartado 7.

## 2. Planteamiento

- **Objetivo**: foto de un ticket → JSON, con todo el procesamiento dentro del móvil.
- **Propuesta**: afinar un modelo pequeño de visión y lenguaje con Unsloth, exportarlo a GGUF, ejecutarlo con llama.cpp y forzar JSON válido con una gramática.
- **Medios**: una RTX 4080 SUPER de 16 GB y un Samsung Galaxy Z Fold7 (Snapdragon 8 Elite, 12 GB).
- **Plazo**: del 2026-12-10 a la entrega, hacia el 2026-12-26.
- **Alcance**: tickets de tienda y hostelería en español.

Seis fases en orden, cada una con un criterio de salida. No se pasaba a la siguiente sin cumplirlo.

| Fase | Criterio de salida | Estado |
|---|---|---|
| 1. Datos | Test real verificado a mano y esquema válido en todo el conjunto | Cumplido (2026-12-13) |
| 2. Evaluación y baselines | Los tres modelos generan sobre el test y las métricas pasan sus tests | Cumplido (2026-12-13) |
| 3. Fine-tune | El modelo afinado supera a todos los baselines en F1 de campos y en total | A medias: sí en campos, no en total |
| 4. Exportación | El GGUF elegido mantiene las métricas del modelo afinado | Cumplido (2026-12-14) |
| 5. App Android | Un ticket del test se procesa en el móvil, sin red, con el mismo JSON que en PC | Con matices: 6 de 10 idénticos, métricas equivalentes |
| 6. Reparto, Tricount, documentación y presentación | — | Hecho (2026-12-14) |

Queda fuera, por plazo: afinar con aprendizaje por refuerzo (GRPO), que era opcional.

## 3. Modelo base

Se eligió **VisionPsy2-850M** (Tether AI Research, 2026-12-03, Apache 2.0), construido sobre Qwen3.5-0.8B. Plan B: Qwen3.5-2B.

Por qué, con cifras del fabricante en un Galaxy S26+:

| | VisionPsy2-850M | Qwen3.5-2B | Gemma 4 E2B |
|---|---|---|---|
| Documentos y OCR (media de 8 benchmarks) | 77,8 | 77,3 | sin dato |
| RAM pico (512 px / 2048 px) | 1,2 / 1,4 GB | 2,7 / 3,0 GB | 4,8 / 5,2 GB |
| Tiempo al primer token | 2,08 s | 5,93 s | 4,04 s |
| Decodificación | 74,9 tok/s | 36,5 tok/s | 21,0 tok/s |

Misma calidad en documentos que un modelo de 2B, con menos de la mitad de RAM y el doble de velocidad.

Riesgos asumidos al elegirlo: todas las cifras eran del fabricante, y el modelo tenía una semana, sin evidencia de que nadie lo hubiera afinado. Se resolvieron por el camino: Unsloth lo carga y lo entrena como un Qwen3.5.

Papeles en la comparativa:

| Modelo | Papel |
|---|---|
| VisionPsy2-850M | Principal |
| Qwen3.5-0.8B | Control: misma arquitectura base, aísla lo que aporta VisionPsy2 |
| Qwen3.5-2B | Plan B y referencia de un modelo mayor |
| OCR (RapidOCR) + reglas | Baseline clásico, sin aprendizaje propio |
| Claude Opus | Profesor: etiqueta, no se despliega |

Descartados: modelos de 7-8B (no caben en un móvil), Donut (sigue fallando el JSON estricto tras afinar), Gemma 4 E2B (más RAM y más lento) y VisionPsy2-490M, que quedó de reserva por si el 850M no cabía.

## 4. Fase 1: datos

### De dónde salen

- **38 tickets reales**: 5 fotos propias y 33 recogidas de internet (prensa, foros y blogs), de licencia desconocida y usadas solo en local.
- **592 sintéticos**: 283 de ChatGPT y 309 de Gemini, generados a partir de un ticket real. Inventan comercio y productos, pero copian la plantilla. No se guardaron los prompts.
- **CORD v2** (727 tickets indonesios, CC BY 4.0), traducido al esquema propio para probar si ayudaba.

Tamaños, distribución y límites en [[Ficha del dataset]].

### Esquema

Catorce claves: comercio, fecha, hora, moneda, líneas de producto (nombre, cantidad, precio unitario, importe), descuento, propina, impuestos, total y forma de pago.

- **Alcance medio**: sin NIF, dirección ni IVA por tipo. Cada campo alarga la salida y la hace más lenta en el móvil.
- **Todas las claves obligatorias; lo que falta es `null`.** El modelo genera siempre la misma estructura.
- **Una única forma de escribir cada ticket** (JSON canónico): es el texto exacto que el modelo aprende.

### Etiquetado

1. **Modelo profesor.** Claude Opus, en lotes de unas 35 imágenes, lee cada foto y escribe la etiqueta siguiendo la [[Guía de anotación]]. Informa de los casos que la guía no resuelve.
2. **Regla nueva, relectura.** Tras un piloto de 20 imágenes se añadieron 16 reglas. Los 18 lotes informaron de más huecos: 12 reglas más y una relectura de las 630 etiquetas, que cambió 61.
3. **Validación automática** de esquema y aritmética. Marca lo dudoso; se anota lo impreso aunque el ticket sume mal.
4. **Revisión humana** en Label Studio: un repaso rápido de las 630, sin cambios. Solo los 10 tickets de `test` se verificaron campo a campo.

Principio único de la guía: **se anota solo lo impreso y legible**, para que el modelo no aprenda a inventar.

Lección: una regla nueva obliga a releer lo ya etiquetado. No basta con aplicarla hacia delante.

### Particiones

- La unidad es el **grupo**: un ticket real y sus variantes van al mismo lado. Las variantes copian la plantilla; repartirlas sería fuga. Los grupos de un mismo comercio también van juntos.
- `test`: los 10 originales reales de 10 grupos. Sus variantes forman `test_synth` (93), que no entrena.
- `val`: 51 tickets de 5 grupos. `train`: 476 tickets de 22 grupos, de los que 23 son reales.
- Los cuatro grupos grandes (308 imágenes) se fijaron en `train`: en `test` se perdería la mitad del dataset.

### Datos extra

- **Aumento** (`train_aug`, 812): copias de `train` con otro giro, luz, sombra, desenfoque y compresión. Sin volteos ni recortes, que harían falsa la etiqueta.
- **CORD** (`train_cord`, 727): mapeo estricto; lo que no se traduce con fidelidad se excluye.

Si ayudan o no se midió en la fase 3.

## 5. Fase 2: evaluación y baselines

### Métricas

| Métrica | Qué mide |
|---|---|
| Validez JSON | Salidas con un JSON que cumple el esquema |
| F1 de campos | Acierto en los nueve campos de cabecera y pie |
| F1 de líneas | Líneas de producto acertadas, por nombre e importe |
| Total exacto | El campo que más importa para repartir gastos |
| ANLS* | Similitud con puntuación parcial |
| CER | Error de caracteres sobre el JSON canónico |

Decisiones:

- **Texto exacto en el F1.** La guía manda copiar lo impreso; los fallos pequeños ya los mide ANLS*.
- **`null` frente a `null` no cuenta.** `discount` y `tip` son casi siempre `null`; contarlos inflaría la nota.
- **Una salida inválida cuenta como ticket vacío.** Excluirla premiaría al modelo que falla el formato.
- **Un solo arnés para todos**: cada modelo escribe sus predicciones y el mismo código las compara.
- **`test` se ejecuta una vez**, con todo ya elegido.

### Baseline clásico

RapidOCR lee la foto, se reconstruyen las filas y una regla por campo, casi siempre una expresión regular, saca cada dato. Las reglas se ajustaron con `train` y `val`.

| Conjunto | Tickets | F1 campos | F1 líneas | Total exacto |
|---|---:|---:|---:|---:|
| `val` | 51 | 94,4 | 73,5 | 96,1 |
| `test` | 10 | 78,9 | 61,0 | 80,0 |

El listón es alto en sintéticos, nítidos y regulares, y cae en fotos reales. Las líneas fallan por el OCR: una letra mal leída tumba la línea entera.

### Modelos sin afinar

Con llama.cpp, el mismo motor que irá en el móvil. En `test`:

| Modelo | JSON válido | F1 campos | F1 líneas | Total exacto |
|---|---:|---:|---:|---:|
| VisionPsy2-850M | 0 | 0 | 0 | 0 |
| VisionPsy2-850M + gramática | 100 | 51,8 | 93,8 | 90,0 |
| Qwen3.5-0.8B + gramática | 90 | 48,5 | 26,7 | 80,0 |
| Qwen3.5-2B | 60 | 57,4 | 84,9 | 60,0 |
| Qwen3.5-2B + gramática | 100 | 68,2 | 92,7 | 100 |

- **Sin gramática, los modelos pequeños no sirven**: leen bien, pero escriben importes como texto y fechas sin normalizar. 0 % de salidas válidas.
- **La gramática lo cambia todo**: de 0 a 100 % de validez por 0,15 s por ticket.
- **Los modelos de visión ya ganan al baseline en líneas** (93,8 frente a 61,0), y pierden en campos.
- **VisionPsy2 supera a su base Qwen3.5-0.8B** en todo.

Un fallo encontrado por el camino: el conversor de gramática de llama.cpp ignora `\d`. Con `^\d{2}:\d{2}$` la hora salía libre y hasta un 28 % de las salidas dejaban de ser válidas. El esquema usa `[0-9]`.

### Por qué fallan sin afinar

Errores en `val`, de más a menos peso:

1. **No saben decir `null`**: donde no hay descuento ni propina escriben `0.0`. Es más de la mitad del error de campos.
2. **Fecha sin reordenar**: `07/11/2026` sale como `0711-02-26`. La gramática impone la forma, no el significado.
3. **Rellenan lo que falta**: precio unitario copiado del importe, `cash` por defecto, `00:00` sin hora.
4. **Confunden columnas**: la base imponible por la cuota.
5. **Criterio de la guía**: razón social en el comercio, cantidad dentro del nombre.

Casi todo es convención, no lectura: reglas del esquema y de la guía que un modelo sin afinar no puede conocer. Es justo lo que el fine-tune enseña mejor.

## 6. Fase 3: fine-tune

### Método

Ajuste supervisado con LoRA: el modelo base queda congelado y se entrenan unas matrices pequeñas añadidas a sus capas, 13,2 millones de parámetros de 866 (1,5 %). El modelo se carga en 16 bits; con 16 GB de VRAM no hace falta cuantizarlo.

- **Instrucción de una frase.** El esquema se aprende de los ejemplos, y cada token de la instrucción se paga en cada ticket que lea el móvil: ahorra unos 300.
- **Imagen a 1024 px** de lado largo. **Respuesta**: el JSON canónico.
- El error se calcula solo sobre la respuesta.

Primer entrenamiento, con la configuración por defecto: 95,7 de F1 de campos y 93,9 de líneas en `val`, en 6 minutos y 9,5 GB de VRAM. Los errores sistemáticos del modelo sin afinar desaparecen: ningún `discount`, `tip` ni `unit_price` inventado.

### Barrido de hiperparámetros

Un parámetro cada vez, evaluado sin gramática sobre `val` más `test_synth` (144 tickets).

| Variante | Inválidos | F1 campos | F1 líneas | Total exacto |
|---|---:|---:|---:|---:|
| base: rango 16, tasa 2e-4, 3 épocas, 1024 px | 2 | 96,4 | 95,0 | 97,9 |
| rango 8 | 7 | 95,4 | 91,7 | 94,4 |
| rango 32 | 1 | 96,9 | 94,6 | 98,6 |
| tasa 1e-4 | 6 | 95,2 | 93,2 | 95,1 |
| **tasa 5e-4** | **0** | **97,1** | 94,9 | **99,3** |
| 1 época | 3 | 94,5 | 93,6 | 97,2 |
| 5 épocas | 2 | 97,1 | 94,6 | 98,6 |
| 768 px | 4 | 94,2 | 91,9 | 96,5 |
| 1280 px | 3 | 96,5 | 95,7 | 97,9 |

- **El ruido manda en las diferencias pequeñas**: la misma configuración entrenada dos veces dio 95,7 y 96,5. Un punto no significa nada.
- **Entrenar poco se nota; entrenar más no aporta.**
- **Elegida**: rango 16, tasa 5e-4, 3 épocas, 1024 px. La única sin salidas inválidas, al mismo coste que la base.

### Modelos de control

Misma receta y mismos datos.

| Modelo afinado | Inválidos | F1 campos | F1 líneas | Total exacto | Minutos |
|---|---:|---:|---:|---:|---:|
| **VisionPsy2-850M** | 0 | 97,1 | 94,9 | 99,3 | 6,2 |
| Qwen3.5-0.8B | 2 | 96,1 | 95,0 | 97,9 | 6,2 |
| Qwen3.5-2B | 2 | 97,4 | 98,0 | 98,6 | 13,7 |

Afinados, VisionPsy2 y Qwen3.5-0.8B empatan: el fine-tune borra la ventaja que VisionPsy2 tenía sin afinar. El 2B gana 3 puntos en líneas, pesa casi el triple y empieza a sobreajustar. VisionPsy2-850M se mantiene.

### Ablaciones

![Ablaciones](figuras/ablaciones.svg)

| Ablación | Tickets | Inválidos | F1 campos | F1 líneas |
|---|---:|---:|---:|---:|
| base | 476 | 0 | 97,1 | 94,9 |
| solo los 23 reales, mismos pasos | 23 | 14 | 90,0 | 82,6 |
| sin entrenar las capas de visión | 476 | 1 | 97,4 | 95,1 |
| + aumento | 1288 | 0 | 97,2 | 94,2 |
| + CORD (100 / 250 / 727) | hasta 1203 | 2 / 1 / 0 | 96,9 / 97,0 / 96,6 | 96,3 / 94,4 / 94,7 |

- **Los sintéticos son imprescindibles**: sin ellos, 7 puntos menos en campos y 12 en líneas.
- **Lo demás no cambia nada medible.** El codificador de imagen ya lee bien los tickets; lo que se aprende es el esquema.
- Se entrena solo con `train`: es lo más barato y nada lo mejora.

Límite de esta tabla: 139 de los 144 tickets son sintéticos. No mide lo que el aumento y CORD prometen, que es robustez ante fotos reales.

### El salto entre sintéticos y reales

| Subconjunto | Tickets | F1 campos | F1 líneas |
|---|---:|---:|---:|
| Sintéticos | 139 | 97,7 | 95,9 |
| Reales de `val` | 5 | 78,1 | 65,5 |

El análisis de errores del modelo afinado separa dos clases:

- **Errores de lectura**: erratas en nombres de producto (`TORTILLA` → `TORTELLA`), acentos y `Ñ`, algún dígito. Son de capacidad: el modelo de 2B los reduce.
- **Errores de criterio**: lee bien y aplica mal la guía. Da la base imponible como `tax` (9 casos), nunca rellena `discount` (3 de 3) y anota como productos las sublíneas sin precio de un menú.

Los errores de criterio se repiten en todas las variantes y en el 2B: no es tamaño, son casos que `train` no enseña. El modelo nunca ha visto un `discount` y casi nunca un `tax` nulo. Los tickets reales traen pies fiscales, menús y descuentos; por eso concentran los fallos. La causa del salto no es la calidad de la foto.

### Intento de arreglo: tickets dibujados

Se escribieron 120 tickets dibujados por código (`train_gen`) que cubren esos casos, con etiqueta exacta por construcción.

| Fallo | base | con `train_gen` |
|---|---:|---:|
| `tax` inventado o con la base | 9 | **0** |
| `tax` omitido u otro importe | 3 | 14 |
| `discount` omitido | 3 | 1 |

El método funciona: el modelo aprende la regla que se le enseña. Pero se pasa de frenada: el 64 % de los generados lleva `tax` nulo y su vocabulario es corto, así que aparecen fallos nuevos en plantillas que antes acertaba. Los errores cambian de sitio, no bajan.

Decisión: `train_gen` no entra en el modelo. No se rehízo el generador: otra vuelta se habría ajustado contra los mismos tickets de validación, y quedaban 13 días para la exportación y la app. Modelo final: `visionpsy2-850m-lr5e-4`.

## 7. Fase 4: exportación

1. **Fusión** de los adaptadores en el modelo base, con Unsloth.
2. **Conversión a GGUF sin cuantizar** con el conversor de llama.cpp: un fichero de texto y otro con el proyector de imagen.
3. **Cuantización** con `llama-quantize` a partir de ese fichero.

Se hizo en dos pasos porque un fallo conocido de Unsloth (issue #3899) da salida corrupta al cuantizar directamente. Por este camino no aparece: 8 de 8 salidas idénticas a PyTorch.

Cinco combinaciones sobre `val` más `test_synth`, con gramática:

| Modelo + proyector | F1 campos | F1 líneas | Total exacto | Iguales a PyTorch | MB |
|---|---:|---:|---:|---:|---:|
| PyTorch (16 bits), sin gramática | 97,1 | 94,9 | 99,3 | 144 | — |
| bf16 + f16 | 97,2 | 94,9 | 99,3 | 138 | 1722 |
| Q8_0 + q8_0 | 97,4 | 94,9 | 99,3 | 136 | 928 |
| **Q4_K_M + q8_0** | 97,5 | 94,3 | 99,3 | 129 | **651** |

- **Ninguna cuantización pierde calidad medible.** El de 4 bits cambia 15 salidas de 144, unas a mejor y otras a peor.
- **Elegida**: Q4_K_M con el proyector a 8 bits, la más pequeña.

**Gramática estricta.** En la fase 2 el servidor convertía el JSON Schema en una gramática laxa. Para el móvil se escribió una que solo admite el JSON canónico del entrenamiento: sin espacios, claves en orden, importes con dos decimales. Quita la única salida inválida que quedaba y cuesta entre un 5 y un 10 % de tiempo. Garantiza que la salida se puede leer, no que sea correcta.

### Resultado final en test

Medido una sola vez, el 2026-12-14, con todo ya elegido.

| Modelo | JSON válido | F1 campos | F1 líneas | Total exacto | ANLS* | CER |
|---|---:|---:|---:|---:|---:|---:|
| **VisionPsy2-850M afinado, Q4_K_M + gramática** | 100 | **85,0** | 69,9 | 90,0 | **87,0** | 7,5 |
| VisionPsy2-850M sin afinar + gramática | 100 | 51,8 | **93,8** | 90,0 | 72,6 | 8,1 |
| Qwen3.5-2B sin afinar + gramática | 100 | 68,2 | 92,7 | **100** | 80,6 | **6,3** |
| OCR + reglas | 100 | 78,9 | 61,0 | 80,0 | 76,7 | 11,8 |

- **Campos: gana a todos.** 33 puntos más que el mismo modelo sin afinar.
- **Total: no gana.** Falla un ticket de gasolinera (lee 3,82 donde pone 38,28), el mismo que falla sin afinar.
- **Líneas: pierde frente al modelo sin afinar.** Casi toda la diferencia es un ticket de 9 líneas con el formato `1x 1,20 Producto`: mete `1x 1,20` en el nombre y falla las 9. Son 9 de las 41 líneas de `test`.
- Los errores de campos son los de criterio ya vistos: `tax`, `discount` y qué se toma por nombre del comercio.

El modelo aprendió el esquema y los campos, pero ante formatos de línea reales que no vio se equivoca más que sin afinar. Con 23 tickets reales en `train`, es la limitación principal del trabajo.

## 8. Fase 5: app Android

### Construcción

- **Herramientas dentro del proyecto** (`tools/`): JDK, Gradle y SDK de Android. Sin Android Studio.
- **Kotlin y Compose**, un módulo y una actividad. Seis pantallas: historial, captura, revisión, reparto, ajustes y modelo.
- **Puente JNI propio** a llama.cpp, unas 250 líneas. Hacía falta la misma versión que convirtió el modelo, con imagen y gramática.
- **Captura con el escáner de documentos de ML Kit**, que trae cámara, recorte y enderezado y no pide permiso de cámara. También se puede elegir una foto.
- **Revisión editable**, con avisos aritméticos que se recalculan al corregir. Un aviso no impide guardar.
- **Historial en Room.** Se guardan la lectura del modelo y la corrección del usuario: cada corrección es un ejemplo ya etiquetado.
- **Modelo fuera del APK** (651 MB), con descarga reanudable y huella SHA-256.

| Captura | Revisión | Reparto |
|---|---|---|
| ![Pantalla de captura](figuras/app-captura.png) | ![Pantalla de revisión](figuras/app-revision.png) | ![Pantalla de reparto](figuras/app-reparto.png) |

### Rendimiento

Primero solo con CPU: de 2, 4, 6 y 8 hilos, 6 es el mejor (17 s por ticket). Dos tercios del tiempo se van en procesar la imagen.

Después se probó la GPU. Con una compilación propia de llama.cpp con OpenCL, el proyector de imagen ahorraba un 26 %, pero el modelo de texto en GPU escribía siempre el mismo carácter en cuanto entraban los tokens de la imagen. El fallo se acotó a la multiplicación de matrices de OpenCL y no tiene arreglo desde fuera.

El salto llegó con la NPU. Su backend pide el SDK de Qualcomm, que se descarga con cuenta, así que la app pasó a enlazar con el paquete oficial de llama.cpp ya compilado para Snapdragon, con CPU, OpenCL y Hexagon.

![Tiempo por ticket en el móvil](figuras/movil.svg)

| Chip | Qué hace | Total (s) | Tokens/s | RAM pico (MB) |
|---|---|---:|---:|---:|
| CPU | Todo | 18,0 | 36 | 1823 |
| GPU (OpenCL) | El proyector de imagen | 13,6 | 35 | 1796 |
| NPU (Hexagon) | Proyector y texto | 3,3 | 75 | 658 |

- **NPU: cinco veces menos que la CPU.** La imagen pasa de 12 s a medio segundo. Los tres chips escriben exactamente lo mismo.
- La app usa la NPU si el móvil la tiene; si no arranca, sigue con la CPU.
- Una mejora del puente: preguntar a la gramática solo por el token más probable, y recorrer el vocabulario entero únicamente si lo rechaza. La generación pasó de 13 a 75 tokens por segundo.

### Los tickets reales, en el móvil

| Dónde | Iguales al PC | F1 campos | F1 líneas | Total exacto |
|---|---:|---:|---:|---:|
| PC | — | 85,0 | 69,9 | 90,0 |
| Móvil | 6 de 10 | 86,0 | 69,9 | 90,0 |
| Móvil, imagen reducida en el PC | 9 de 10 | 85,0 | 91,6 | 90,0 |

Las métricas equivalen. Las salidas que difieren vienen del reescalado: Android y PIL no reducen la foto igual. No se ajustó, porque habría que elegirlo mirando `test`. El salto de líneas a 91,6 es un solo ticket; no se puede atribuir a nada.

## 9. Fase 6: reparto y Tricount

### Reparto

Desde la revisión, el ticket se divide entre personas: cada producto es de todos hasta que se quita a alguien. Decidido por los autores: reparto por producto, alcance de un ticket (sin grupos ni saldo acumulado) y nombres recordados en el móvil.

Las cuentas van en céntimos enteros, para que las partes sumen el total exacto. Lo que no es de ninguna línea (descuento, propina) se reparte en proporción a lo que lleva cada uno.

### Tricount

El gasto tenía que acabar en Tricount, que es lo que usa el grupo. Se comprobó que no hay vía oficial: ni API pública, ni importación de ficheros, ni forma de pasarle un gasto desde otra app (su app no acepta «compartir» y sus enlaces solo abren pantallas).

| Vía | Veredicto |
|---|---|
| Compartir el reparto como texto | Hecho; hay que copiarlo a mano |
| API privada de Tricount | **Elegida** |
| Servicio de accesibilidad que pulse por el usuario | Descartada: frágil y con un permiso demasiado amplio |
| Cambiar a Splitwise, con API oficial | Descartada: sus términos prohíben apps que repliquen sus funciones, y el grupo usa Tricount |

La API privada la usan tres proyectos de código abierto. Se probó entera contra un tricount de prueba (registrar, enlazar, crear gasto, leerlo, borrarlo) antes de tocar la app. Riesgos asumidos: el cliente se identifica como la app oficial, puede romperse sin aviso y toca datos de todo el grupo.

Decisiones:

- **Integración opcional.** La app sigue sirviendo sin red y sin Tricount.
- **Conexión por el enlace del grupo, no por inicio de sesión.** Ningún cliente implementa el login; replicarlo exigiría descompilar la app oficial y manejar credenciales.
- **Nada se escribe sin vista previa y confirmación.**
- **Solo se envía si todas las personas son miembros del grupo.** Crear miembros desde la app cambiaría el grupo de todos.
- **La foto del ticket se puede adjuntar**, con la casilla desmarcada: la ve todo el grupo y puede llevar datos personales.

Probado en el Fold7 contra un tricount de prueba (enlazar, enviar, leer del servidor, quitar, foto adjunta) y, después, por uno de los autores con su grupo real.

### Cierre

Limpieza de herramientas y cachés que ya no se usaban y refactorización de la app: una pantalla por fichero, el estado separado del ViewModel y todo el dinero por un único módulo. Tras ella, 52 tests de JVM y 292 de Python pasan, y la app se volvió a probar en el Fold7.

La presentación de la defensa está en `presentacion/`: una web de 20 diapositivas animadas con Remotion, que se pasa con un pasadiapositivas, y un guion de diez minutos con demo (`presentacion/GUION.md`). Da más peso a lo que pide la asignatura: dataset, aumento de datos, fine-tune, hiperparámetros e inferencia en el móvil.

## 10. Limitaciones

1. **Test pequeño.** 10 tickets: cada uno mueve 10 puntos el total exacto. Ninguna diferencia de un ticket es concluyente.
2. **Pocos tickets reales en el entrenamiento.** 23 de 476. El modelo rinde 20 puntos menos en reales que en sintéticos, y lee peor las líneas reales que sin afinar.
3. **Etiquetas de un modelo.** El repaso humano fue rápido; solo `test` se verificó campo a campo.
4. **Ablaciones evaluadas casi solo en sintéticos.** No dicen si el aumento o CORD ayudan con fotos reales.
5. **Un solo móvil.** NPU y GPU dependen de bibliotecas de Qualcomm; sin probar en otros.
6. **Tricount sin vía oficial.** La API privada puede cambiar sin aviso.
7. **El modelo no se descarga de internet.** Hoy se sirve desde el PC por USB.

## 11. Sin comprobar

- Por qué el modelo afinado lee peor las líneas reales que sin afinar. Hipótesis: pocos reales y formatos de línea que los sintéticos no cubren.
- Si la cuantización a 4 bits afecta a las fotos reales: en `test` solo se midió esa.
- Un generador con menos `tax` nulo y más formas de imprimir la cuota.
- Por qué el GGUF sin cuantizar difiere de PyTorch en 6 salidas de 144. Sospecha: el preprocesado de la imagen.
- La app en otros móviles, en modo avión, en modo claro y en la pantalla interior del Fold; el escáner con un ticket de papel.
- La memoria que el modelo ocupa en el lado de la NPU: los 658 MB son solo el proceso de la app.
- Tricount: duración del token, límites de uso, fallos de red y tamaño máximo de la foto.
- Fallos conocidos sin corregir: una foto queda huérfana si la app se cierra durante la revisión; un ticket enviado a Tricount y no guardado deja el gasto sin rastro en la app; el céntimo sobrante del reparto se redondea producto a producto y puede acumularse (9,36 € y 6,29 € donde lo exacto era 9,35 € y 6,30 €).

## 12. Uso de IA

| Qué | Con qué | Alcance |
|---|---|---|
| Imágenes sintéticas | ChatGPT y Gemini | 592 de las 630 imágenes propias |
| Etiquetas | Claude Opus | Las 630: un primer pase y una relectura |
| Código, tests, documentación, gráficas y diapositivas | Claude Code (Anthropic) | Todo el repositorio |

- Las etiquetas de `train` y `val` son las de un modelo. La medida que cuenta es `test`, verificado a mano.
- Las métricas sobre sintéticos miden imágenes hechas por un modelo y etiquetadas por otro.
- Para generar y etiquetar, las imágenes salieron del equipo hacia los servicios de OpenAI, Google y Anthropic.
- El desarrollo fue por tareas: el asistente proponía y escribía; los autores fijaban el alcance, elegían entre las opciones y daban el visto bueno antes de la siguiente.
- Las cifras salen de ejecuciones reales, guardadas en `results/`.
- La app no usa ninguna IA externa: lee con el modelo afinado, dentro del móvil.
