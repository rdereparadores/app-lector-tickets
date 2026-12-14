"""Del dataset en JSONL al formato de conversación que entrena el modelo.

Un modelo de visión-lenguaje se afina con conversaciones: el usuario envía una
imagen y una instrucción, y el asistente responde. Aquí cada ticket se
convierte en una conversación de un solo turno cuya respuesta es el JSON
canónico de su etiqueta::

    {"messages": [
        {"role": "user", "content": [
            {"type": "image", "image": <imagen PIL>},
            {"type": "text", "text": INSTRUCTION},
        ]},
        {"role": "assistant", "content": [
            {"type": "text", "text": '{"merchant":...}'},
        ]},
    ]}

Es el formato que espera ``UnslothVisionDataCollator``.

Este módulo solo usa la biblioteca estándar y Pillow, para poder importarlo
desde el entorno de entrenamiento sin instalar el resto del proyecto.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageOps

DATASET_DIR = Path("dataset")

# Instrucción de entrenamiento e inferencia del modelo afinado. Es corta a
# propósito: el esquema y las reglas se aprenden de los ejemplos, y cada token
# de la instrucción se paga en cada ticket que lea el móvil.
INSTRUCTION = "Extract the data from this receipt as JSON."

# Lado largo máximo de la imagen, en píxeles. Unsloth recomienda entre 300 y
# 1000: más resolución son más tokens de imagen, más memoria y más tiempo.
MAX_SIDE = 1024


def read_rows(*splits: str, dataset_dir: Path = DATASET_DIR) -> list[dict]:
    """Filas de uno o varios conjuntos de ``dataset/``, en orden."""
    rows = []
    for split in splits:
        with (dataset_dir / f"{split}.jsonl").open(encoding="utf-8") as handle:
            rows += [json.loads(line) for line in handle if line.strip()]
    return rows


def sample_rows(rows: list[dict], count: int, seed: int = 2026) -> list[dict]:
    """``count`` filas al azar, siempre las mismas para una semilla."""
    if count >= len(rows):
        return list(rows)
    return random.Random(seed).sample(rows, count)


def load_image(path: Path | str, max_side: int = MAX_SIDE) -> Image.Image:
    """Imagen lista para el modelo: derecha, en RGB y con el lado largo acotado."""
    with Image.open(path) as image:
        # Las fotos de móvil guardan el giro en los metadatos; se aplica aquí.
        image = ImageOps.exif_transpose(image).convert("RGB")
    longest = max(image.size)
    if longest > max_side:
        scale = max_side / longest
        size = (round(image.width * scale), round(image.height * scale))
        image = image.resize(size, Image.Resampling.LANCZOS)
    return image


def to_messages(image: Image.Image, target: str | None = None) -> dict:
    """Conversación de un ticket. Sin ``target`` queda solo la pregunta, para inferencia."""
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": INSTRUCTION},
            ],
        }
    ]
    if target is not None:
        messages.append({"role": "assistant", "content": [{"type": "text", "text": target}]})
    return {"messages": messages}


class Conversations(list):
    """Lista de conversaciones que abre cada imagen cuando se le pide.

    Cargar dos mil imágenes de golpe ocuparía varios GB de memoria. Esta clase
    guarda solo las filas del dataset y lee y reduce la imagen al acceder.

    Hereda de ``list`` porque el entrenador de Unsloth solo acepta un
    ``Dataset`` de Hugging Face, una lista o una tupla.
    """

    def __init__(self, rows: list[dict], max_side: int = MAX_SIDE, root: Path = Path(".")):
        super().__init__(rows)
        self.max_side = max_side
        self.root = root

    def __getitem__(self, index):
        row = super().__getitem__(index)
        if isinstance(index, slice):
            return Conversations(row, self.max_side, self.root)
        return to_messages(load_image(self.root / row["image"], self.max_side), row["target"])

    def __iter__(self):
        return (self[index] for index in range(len(self)))
