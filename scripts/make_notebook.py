"""Genera el notebook de entrenamiento a partir de la lista de celdas.

    uv run python scripts/make_notebook.py notebooks/01_entrenamiento.ipynb

Admite parámetros para generar la variante de un experimento:

    uv run python scripts/make_notebook.py salida.ipynb RUN='"prueba"' LORA_RANK=32
"""

import json
import re
import sys
from pathlib import Path

CELLS = []


def md(text: str) -> None:
    CELLS.append(("markdown", text.strip("\n")))


def code(text: str) -> None:
    CELLS.append(("code", text.strip("\n")))


md("""
# Entrenamiento: afinar un modelo de visión con Unsloth

Afina un modelo de visión-lenguaje para que lea un ticket y devuelva su JSON. El método es **LoRA**: el modelo base queda congelado y solo se entrenan unas matrices pequeñas añadidas a sus capas (los *adaptadores*).

Pasos:

1. Parámetros del experimento.
2. Datos: de `dataset/*.jsonl` a conversaciones.
3. Modelo base y adaptadores LoRA.
4. Entrenamiento.
5. Predicciones sobre validación, con el formato de `tickets.evaluate`.
6. Ficha del experimento.

Se ejecuta con el entorno `.venv-train`. Los detalles están en `docs/Entrenamiento.md`.
""")

code("""
import json
import os
import sys
import time
from pathlib import Path

# Se trabaja desde la raíz del proyecto: la carpeta que contiene pyproject.toml.
ROOT = next(folder for folder in (Path.cwd(), *Path.cwd().parents) if (folder / "pyproject.toml").exists())
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))

# Unsloth debe importarse antes que torch y transformers: parchea sus funciones al cargar.
import unsloth  # noqa: E402, I001
import torch  # noqa: E402

from tickets.chat import INSTRUCTION, MAX_SIDE, Conversations, load_image, read_rows, sample_rows

print(ROOT)
print(torch.__version__, torch.cuda.get_device_name(0))
""")

md("""
## 1. Parámetros

Todo lo que cambia entre experimentos está en esta celda. El resto del notebook no se toca.
""")

code("""
RUN = "visionpsy2-850m-r16"          # nombre del experimento: carpeta de salida y fichero de predicciones
BASE_MODEL = "qvac/VisionPsy2-850M"  # o "unsloth/Qwen3.5-0.8B", "unsloth/Qwen3.5-2B"

# Datos
TRAIN_SPLITS = ("train",)              # ficheros de dataset/ que entrenan: "train", "train_aug", "train_gen"
TRAIN_SOURCES = None                   # orígenes admitidos, p. ej. ("original",); None = todos
CORD_TICKETS = 0                       # cuántos tickets de CORD añadir (0 = ninguno, máximo 727)
IMAGE_MAX_SIDE = MAX_SIDE              # lado largo de la imagen, en píxeles

# LoRA
LORA_RANK = 16            # tamaño de los adaptadores: más rango, más capacidad y más riesgo de memorizar
FINETUNE_VISION = True    # entrenar también las capas de visión
LOAD_IN_4BIT = False      # True = QLoRA (base en 4 bits, menos memoria). El notebook oficial de 0.8B usa False

# Entrenamiento
EPOCHS = 3
LEARNING_RATE = 5e-4
BATCH_SIZE = 2
GRAD_ACCUMULATION = 4     # el gradiente se acumula 4 lotes: lote efectivo de 8
MAX_LENGTH = 2048         # tokens por ejemplo, imagen incluida
SEED = 3407

# Evaluación
PREDICT_SPLITS = ("val",)  # conjuntos sobre los que predice el modelo afinado
PREDICT_BATCH = 8          # tickets por lote al predecir

# Prueba rápida: pocos pasos y pocos tickets, para comprobar que todo funciona.
SMOKE_TEST = False
if SMOKE_TEST:
    RUN += "-smoke"
""")

md("""
## 2. Datos

Cada fila del dataset tiene la ruta de la imagen y el JSON canónico de su etiqueta. `Conversations` las convierte en conversaciones de un turno y abre cada imagen solo cuando se le pide.
""")

code("""
train_rows = read_rows(*TRAIN_SPLITS)
if TRAIN_SOURCES:
    train_rows = [row for row in train_rows if row["source"] in TRAIN_SOURCES]
if CORD_TICKETS:
    train_rows += sample_rows(read_rows("train_cord"), CORD_TICKETS, seed=SEED)
val_rows = read_rows("val")

if SMOKE_TEST:
    train_rows = sample_rows(train_rows, 16, seed=SEED)
    val_rows = val_rows[:4]

train_data = Conversations(train_rows, IMAGE_MAX_SIDE)
val_data = Conversations(val_rows, IMAGE_MAX_SIDE)
print(f"train: {len(train_data)}  val: {len(val_data)}")
""")

code("""
# Un ejemplo: la instrucción, la imagen y la respuesta que el modelo debe aprender.
example = train_data[0]["messages"]
print(example[0]["content"][1]["text"])
print(example[1]["content"][0]["text"])
example[0]["content"][0]["image"]
""")

md("""
## 3. Modelo base y adaptadores

`FastVisionModel.from_pretrained` descarga el modelo (la primera vez) y lo carga en la GPU. `get_peft_model` le añade los adaptadores LoRA: a partir de ahí solo se entrenan ellos.
""")

code("""
from unsloth import FastVisionModel

model, tokenizer = FastVisionModel.from_pretrained(
    BASE_MODEL,
    load_in_4bit=LOAD_IN_4BIT,
    use_gradient_checkpointing="unsloth",  # ahorra memoria a cambio de algo de tiempo
)

model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers=FINETUNE_VISION,
    finetune_language_layers=True,
    finetune_attention_modules=True,
    finetune_mlp_modules=True,
    r=LORA_RANK,
    lora_alpha=LORA_RANK,  # alpha = r: escala neutra
    lora_dropout=0,
    bias="none",
    random_state=SEED,
)
model.print_trainable_parameters()
""")

code("""
# ¿Cabe la respuesta más larga en MAX_LENGTH? Si no, el ejemplo se cortaría y
# el modelo aprendería JSON incompletos.
longest = max(train_rows + val_rows, key=lambda row: len(row["target"]))
answer_tokens = len(tokenizer.tokenizer(longest["target"])["input_ids"])
print(f"Respuesta más larga: {len(longest['target'])} caracteres, {answer_tokens} tokens")
""")

md("""
## 4. Entrenamiento

- `UnslothVisionDataCollator` convierte cada conversación en tensores: aplica la plantilla de chat del modelo e inserta los tokens de la imagen.
- `train_on_responses_only`: el error se calcula solo sobre la respuesta del asistente. El modelo no gasta capacidad en aprender a repetir la instrucción.
- `resize="max"`: la imagen ya viene reducida por `load_image`; el collator no la toca.
- Al final de cada época se mide el error en validación (`eval_loss`). Si baja en train y sube en validación, el modelo está memorizando.
""")

code("""
from trl import SFTConfig, SFTTrainer
from unsloth.trainer import UnslothVisionDataCollator

FastVisionModel.for_training(model)

collator = UnslothVisionDataCollator(
    model,
    tokenizer,
    resize="max",
    train_on_responses_only=True,
    instruction_part="<|im_start|>user\\n",
    response_part="<|im_start|>assistant\\n",
)

OUTPUT_DIR = Path("models/runs") / RUN
trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    data_collator=collator,
    train_dataset=train_data,
    eval_dataset=val_data,
    args=SFTConfig(
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=GRAD_ACCUMULATION,
        per_device_eval_batch_size=BATCH_SIZE,
        num_train_epochs=EPOCHS,
        max_steps=4 if SMOKE_TEST else -1,
        learning_rate=LEARNING_RATE,
        warmup_steps=1 if SMOKE_TEST else 10,
        lr_scheduler_type="linear",
        optim="adamw_8bit",
        weight_decay=0.001,
        logging_steps=1 if SMOKE_TEST else 10,
        eval_strategy="steps" if SMOKE_TEST else "epoch",
        eval_steps=4 if SMOKE_TEST else None,
        save_strategy="no",
        seed=SEED,
        output_dir=str(OUTPUT_DIR / "checkpoints"),
        report_to="none",
        # Obligatorio en visión: el dataset ya viene preparado.
        remove_unused_columns=False,
        dataset_text_field="",
        dataset_kwargs={"skip_prepare_dataset": True},
        max_length=MAX_LENGTH,
    ),
)
""")

code("""
torch.cuda.reset_peak_memory_stats()
stats = trainer.train()
minutes = stats.metrics["train_runtime"] / 60
peak_gb = torch.cuda.max_memory_reserved() / 1024**3
print(f"{minutes:.1f} min, pico de memoria {peak_gb:.1f} GB")

# Los adaptadores se guardan ya: unas decenas de MB, no el modelo entero.
# Si algo falla después, el entrenamiento no se pierde.
model.save_pretrained(str(OUTPUT_DIR / "adapter"))
tokenizer.save_pretrained(str(OUTPUT_DIR / "adapter"))
""")

code("""
# Curva de error: train cada pocos pasos, validación en cada evaluación.
history = trainer.state.log_history
for entry in history:
    if "eval_loss" in entry:
        print(f"paso {entry['step']:>4}  eval_loss {entry['eval_loss']:.4f}")
print("último loss de train:", [e["loss"] for e in history if "loss" in e][-1])
""")

md("""
## 5. Predicciones sobre validación

El modelo afinado lee cada ticket de validación con decodificación voraz (sin azar). Las respuestas se guardan en `predictions/<conjunto>/<RUN>.jsonl`, el formato que evalúa `tickets.evaluate`.

Aquí no hay gramática: se mide lo que el modelo aprendió por sí solo. La gramática se añade al ejecutar el GGUF con llama.cpp.
""")

code("""
FastVisionModel.for_inference(model)

# La misma pregunta que en el entrenamiento, sin respuesta.
question = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": INSTRUCTION}]}]
prompt = tokenizer.apply_chat_template(question, add_generation_prompt=True, enable_thinking=False)


def predict(image_paths: list[str]) -> list[str]:
    # Respuestas del modelo a un lote de tickets. En lote va unas cinco veces más rápido.
    images = [load_image(path, IMAGE_MAX_SIDE) for path in image_paths]
    inputs = tokenizer(images=images, text=[prompt] * len(images), return_tensors="pt", padding=True)
    inputs = inputs.to("cuda")
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=1536, do_sample=False, use_cache=True)
    answers = output[:, inputs["input_ids"].shape[1]:]
    return [text.strip() for text in tokenizer.batch_decode(answers, skip_special_tokens=True)]


# En un lote, los textos cortos se rellenan por la izquierda para que todos acaben a la vez.
tokenizer.tokenizer.padding_side = "left"

for split in PREDICT_SPLITS:
    rows = val_rows if split == "val" else read_rows(split)
    predictions_path = Path("predictions") / split / f"{RUN}.jsonl"
    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with predictions_path.open("w", encoding="utf-8", newline="\\n") as handle:
        for first in range(0, len(rows), PREDICT_BATCH):
            batch = rows[first : first + PREDICT_BATCH]
            outputs = predict([row["image"] for row in batch])
            for row, output in zip(batch, outputs, strict=True):
                handle.write(json.dumps({"id": row["id"], "output": output}, ensure_ascii=False) + "\\n")
    print(f"{predictions_path}: {len(rows)} tickets, {(time.time() - start) / len(rows):.1f} s por ticket")

# El último ticket, para ver a ojo qué hace el modelo.
print("Etiqueta:  ", rows[-1]["target"][:300])
print("Predicción:", output[:300])
""")

md("""
Para evaluar, desde una terminal en la raíz del proyecto (entorno normal, no `.venv-train`):

```powershell
uv run python -m tickets.evaluate --gold dataset/val.jsonl --detail predictions/val/<RUN>.jsonl
```

Con `SMOKE_TEST = True` el fichero solo cubre 4 tickets y `tickets.evaluate` lo rechazará: es lo esperado.
""")

md("""
## 6. Ficha del experimento

Una ficha con los parámetros y el resultado del entrenamiento, junto a los adaptadores. Todo en `models/runs/<RUN>`, fuera de git.
""")

code("""
card = {
    "run": RUN,
    "base_model": BASE_MODEL,
    "smoke_test": SMOKE_TEST,
    "data": {
        "train_splits": TRAIN_SPLITS,
        "train_sources": TRAIN_SOURCES,
        "cord_tickets": CORD_TICKETS,
        "train_examples": len(train_rows),
        "val_examples": len(val_rows),
        "image_max_side": IMAGE_MAX_SIDE,
        "predict_splits": PREDICT_SPLITS,
        "instruction": INSTRUCTION,
    },
    "lora": {"rank": LORA_RANK, "vision": FINETUNE_VISION, "load_in_4bit": LOAD_IN_4BIT},
    "training": {
        "epochs": EPOCHS,
        "learning_rate": LEARNING_RATE,
        "batch_size": BATCH_SIZE,
        "grad_accumulation": GRAD_ACCUMULATION,
        "max_length": MAX_LENGTH,
        "seed": SEED,
    },
    "result": {
        "minutes": round(minutes, 1),
        "peak_memory_gb": round(peak_gb, 1),
        "train_loss": round(stats.training_loss, 4),
        "eval_loss": [round(e["eval_loss"], 4) for e in history if "eval_loss" in e],
    },
    "versions": {"unsloth": unsloth.__version__, "torch": torch.__version__},
}
(OUTPUT_DIR / "run.json").write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
print(OUTPUT_DIR)
""")


def override(text: str, overrides: dict[str, str]) -> str:
    """Cambia el valor de los parámetros indicados en la celda de parámetros."""
    for name, value in overrides.items():
        text, count = re.subn(rf"(?m)^{name} = [^#\n]*?(\s*#.*)?$", rf"{name} = {value}\1", text)
        if count != 1:
            raise SystemExit(f"Parámetro desconocido: {name}")
    return text


def main(out: str, overrides: dict[str, str]) -> None:
    cells = []
    for kind, text in CELLS:
        if kind == "code" and text.startswith("RUN = "):
            text = override(text, overrides)
        if kind == "code":
            compile(text, "<celda>", "exec")  # un error de sintaxis se detecta aquí, no tras entrenar
        cell = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
        if kind == "code":
            cell |= {"execution_count": None, "outputs": []}
        cells.append(cell)
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3 (.venv-train)", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    Path(out).write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out, len(cells), "celdas")


if __name__ == "__main__":
    main(sys.argv[1], dict(arg.split("=", 1) for arg in sys.argv[2:]))
