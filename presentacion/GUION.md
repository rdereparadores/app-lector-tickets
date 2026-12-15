# Guion de la presentación

Diez minutos: unos 7 y medio de diapositivas y 2 y medio de demo. El peso va en lo que pide la asignatura: dataset, aumento de datos, fine-tune con Unsloth, hiperparámetros e inferencia en el móvil.

Los tiempos son orientativos. La columna «Acumulado» sirve para saber si se va tarde.

| Nº | Diapositiva | Tiempo | Acumulado |
|---:|---|---:|---:|
| 1 | Portada | 0:15 | 0:15 |
| 2 | Motivación | 0:20 | 0:35 |
| 3 | Planteamiento | 0:20 | 0:55 |
| 4 | Dataset: origen | 0:30 | 1:25 |
| 5 | Dataset: etiquetas y particiones | 0:30 | 1:55 |
| 6 | Label Studio | 0:15 | 2:10 |
| 7 | Aumento de datos | 0:30 | 2:40 |
| 8 | Modelo base | 0:20 | 3:00 |
| 9 | Antes de afinar | 0:25 | 3:25 |
| 10 | Qué es Unsloth | 0:20 | 3:45 |
| 11 | Fine-tune con Unsloth | 0:35 | 4:20 |
| 12 | Hiperparámetros | 0:30 | 4:50 |
| 13 | Qué aporta cada parte | 0:20 | 5:10 |
| 14 | Test | 0:25 | 5:35 |
| 15 | Lectura del resultado | 0:25 | 6:00 |
| 16 | Exportación | 0:20 | 6:20 |
| 17 | Móvil: chips | 0:30 | 6:50 |
| 18 | Móvil: tiempos | 0:25 | 7:15 |
| 19 | Demo | 2:10 | 9:25 |
| 20 | Reparto y Tricount | 0:15 | 9:40 |
| 21 | Conclusiones | 0:20 | 10:00 |

Si falta tiempo, se pueden pasar sin comentar la 8 (modelo base), la 16 (exportación) y la 20 (reparto): la demo ya enseña el reparto.

## Qué decir en cada una

**1. Portada.** Quiénes somos y qué es: una app que lee la foto de un ticket y devuelve sus datos, con un modelo que corre dentro del teléfono.

**2. Motivación.** Por qué este proyecto: todos los días tomamos el café en la cafetería de Derecho y repartimos el gasto con un Tricount. Cada vez toca leer el ticket, sumar lo de cada uno y teclear los importes. Es poco, pero es todos los días.

**3. Planteamiento.** Repartir un ticket obliga a copiarlo a mano, y las apps que lo leen suben la foto a un servidor. Queremos lo mismo sin que la foto salga del móvil. Adelantar el recorrido: dataset, aumento, fine-tune, hiperparámetros e inferencia.

**4. Dataset: origen.** Solo hay 38 tickets reales. Los otros 592 son sintéticos: un generador de imágenes parte de un ticket real, copia su plantilla e inventa lo demás. El coste es que hay muchas imágenes pero pocos formatos distintos, 22. Diez reales se apartan para el test desde el principio.

**5. Etiquetas y particiones.** Etiqueta un modelo grande con una guía de anotación; cada caso que la guía no resolvía se convirtió en una regla y se releyó todo. El test se verificó a mano, campo a campo. Las particiones se hacen por grupo: un ticket y sus variantes comparten plantilla, así que van juntos. Si se repartieran, el modelo vería en validación plantillas que ya conoce y las métricas saldrían infladas.

**6. Label Studio.** La revisión humana se hace aquí: la foto a un lado y la etiqueta al otro, campo a campo. Arriba sale el aviso automático; en este ticket, los productos suman 37,30 y el total dice 36,30.

**7. Aumento de datos.** Cada copia simula otra foto del mismo ticket: giro, perspectiva, luz, desenfoque, compresión. Sin volteos ni recortes, porque cambiarían lo que hay que leer y la etiqueta dejaría de ser cierta. Se usa también para compensar el sesgo hacia dos comercios. Resultado honesto: ni el aumento ni los otros dos conjuntos extra mejoran nada medible en validación.

**8. Modelo base.** VisionPsy2-850M: la misma nota en documentos que un modelo de 2B con menos de la mitad de RAM. Las cifras son del fabricante; por eso comparamos con dos Qwen y con un baseline de OCR.

**9. Antes de afinar.** Mismo ticket de la cafetería, modelo sin afinar. Tres fallos, fila a fila. La fecha: el ticket pone 03/12/2026 y el modelo escribe 0312-02-26, los mismos dígitos sin reordenar. El descuento: no hay, y escribe 0.0 en vez de null. La forma de pago: no aparece, y pone cash. Ha leído bien; lo que no conoce es nuestra convención, y eso se enseña afinando.

**10. Qué es Unsloth.** Una biblioteca de código abierto para afinar modelos en una sola GPU. No sustituye a PyTorch ni a Hugging Face: va encima de Transformers, PEFT (que implementa LoRA) y TRL (el entrenador), y ahorra memoria y código. La usamos para cuatro cosas: cargar el modelo, añadirle los adaptadores LoRA, entrenar y fusionar el resultado para exportarlo.

**11. Fine-tune con Unsloth.** LoRA: el modelo queda congelado y se entrenan unas matrices pequeñas añadidas a sus capas, el 1,5 % de los pesos. Cada ejemplo es la imagen, una instrucción de una frase y el JSON. La pérdida solo cuenta la respuesta. Seis minutos en una 4080.

**12. Hiperparámetros.** Un parámetro cada vez: rango, tasa de aprendizaje, épocas y resolución. Entrenar poco se nota (rango 8, una época, 768 px); entrenar más no aporta. Elegimos la tasa 5e-4 porque es la única sin salidas inválidas. Aviso importante: repetir el mismo entrenamiento mueve el resultado un punto, así que las diferencias pequeñas no significan nada.

**13. Qué aporta cada parte.** Se quita una pieza cada vez y se mide. Quitar los sintéticos hunde el modelo. Todo lo demás, incluido no entrenar las capas de visión, queda dentro del ruido: el codificador ya lee bien, lo que se aprende es el esquema.

**14. Test.** Diez tickets reales, medidos una sola vez. El modelo afinado gana en campos a todos, empata en totales y pierde en líneas frente al mismo modelo sin afinar.

**15. Lectura del resultado.** La pérdida en líneas es casi toda un ticket con un formato que no estaba en el entrenamiento. La causa de fondo: 23 tickets reales entre 476. Intentamos cubrir los casos que faltaban con tickets dibujados por código y los errores cambiaron de sitio.

**16. Exportación.** Fusión del LoRA, conversión a GGUF y cuantización a 4 bits: 651 MB sin pérdida medible.

**17. Móvil: chips.** El mismo modelo en tres sitios. La CPU funciona siempre. La GPU solo sirve para la imagen: con el texto, el modelo falla. La NPU ejecuta todo y es la opción por defecto.

**18. Móvil: tiempos.** En CPU, dos tercios del tiempo se van en procesar la imagen. La NPU la deja en medio segundo y duplica la velocidad de generación: de 18 a 3,3 segundos. Los tres escriben lo mismo.

**19. Demo.** Ver abajo.

**20. Reparto y Tricount.** Solo si hay tiempo: el reparto va en céntimos enteros y Tricount se usa por su API privada, de forma opcional.

**21. Conclusiones.** Un modelo pequeño basta si se le enseña el formato; lo que falta son tickets reales, y la app ya guarda las correcciones para eso. El QR lleva al repositorio.

## Demo

Antes de empezar:

- Móvil cargado, con la app abierta en el historial y el modelo ya descargado.
- Acelerador en NPU (Ajustes).
- Un ticket de papel a mano y, por si falla la cámara, una foto de ticket en la galería.
- Pantalla del móvil duplicada en el proyector, o cámara de documentos.
- Si se va a enseñar Tricount, usar un grupo de prueba: el envío es real y lo ve todo el grupo.

Pasos:

1. **Escanear** el ticket con la cámara.
2. **Leer**: señalar el tiempo que marca la app y que no hay red de por medio.
3. **Revisar**: corregir un campo y enseñar que los avisos aritméticos se recalculan.
4. **Repartir**: quitar a una persona de un producto y ver cómo cambian las partes.
5. **Enviar a Tricount** (opcional): vista previa y confirmación.

Si algo falla, la diapositiva 19 tiene tres capturas de la app para contarlo sobre ellas.

## Cómo pasarla

```powershell
npm --prefix presentacion install
```

```powershell
npm --prefix presentacion run dev
```

Se abre en <http://localhost:5199>. Pulsar `F` para pantalla completa.

| Acción | Teclas |
|---|---|
| Siguiente | Av Pág, flecha derecha, flecha abajo, Espacio, Intro, clic |
| Anterior | Re Pág, flecha izquierda, flecha arriba, Retroceso, clic en el tercio izquierdo |
| Primera / última | Inicio / Fin |
| Repetir la animación | R |
| Pantalla completa | F |
| Pantalla en negro | B o punto |

Un pasadiapositivas envía Av Pág y Re Pág, y su botón de pantalla en negro envía B o punto. Al volver atrás, la diapositiva aparece ya terminada, sin animación. La dirección lleva el número (`#9`), así que se puede recargar sin perder el sitio.
