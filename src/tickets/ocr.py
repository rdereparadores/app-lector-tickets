"""OCR de las imágenes: primer paso del baseline clásico.

El OCR es lento y no cambia, así que se ejecuta una vez y su resultado se
guarda en disco. El extractor de ``tickets.baseline`` trabaja sobre ese
texto, sin volver a mirar la imagen.

Motor: RapidOCR (modelos PP-OCR sobre ONNX Runtime), en CPU.

Salida, en ``data/ocr`` (fuera de git: es el texto de los tickets, con sus
datos personales). Un fichero por imagen, ``data/ocr/<ruta bajo data/raw>.json``,
con la lista de trozos de texto que encontró el OCR::

    [{"text": "CAFE CON LECHE", "score": 0.99, "quad": [x0, y0, ..., x3, y3]}, ...]

``quad`` son las cuatro esquinas del trozo, en píxeles: arriba izquierda,
arriba derecha, abajo derecha y abajo izquierda. Se guardan las cuatro, y no
un rectángulo, porque su inclinación dice cuánto está girado el ticket.

Uso::

    uv run python -m tickets.ocr
"""

from __future__ import annotations

import json
import math
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from tickets.inventory import RAW_DIR
from tickets.labels import all_images

OCR_DIR = Path("data/ocr")


@dataclass(frozen=True)
class Word:
    """Un trozo de texto reconocido: suele ser una palabra o varias seguidas."""

    text: str
    score: float
    quad: tuple[float, ...]  # x0, y0, x1, y1, x2, y2, x3, y3

    @property
    def angle(self) -> float:
        """Inclinación del borde superior, en radianes."""
        x0, y0, x1, y1 = self.quad[:4]
        return math.atan2(y1 - y0, x1 - x0)

    @property
    def width(self) -> float:
        x0, y0, x1, y1 = self.quad[:4]
        return math.hypot(x1 - x0, y1 - y0)

    @property
    def height(self) -> float:
        x0, y0 = self.quad[:2]
        x3, y3 = self.quad[6:]
        return math.hypot(x3 - x0, y3 - y0)

    @property
    def left(self) -> tuple[float, float]:
        """Centro del borde izquierdo."""
        x0, y0 = self.quad[:2]
        x3, y3 = self.quad[6:]
        return (x0 + x3) / 2, (y0 + y3) / 2


def ocr_path(image: Path) -> Path:
    """Fichero de OCR de una imagen de ``data/raw``."""
    relative = image.relative_to(RAW_DIR)
    return OCR_DIR / relative.parent / (relative.name + ".json")


def load_words(path: Path) -> list[Word]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [Word(row["text"], row["score"], tuple(row["quad"])) for row in rows]


def save_words(path: Path, words: list[Word]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"text": w.text, "score": w.score, "quad": list(w.quad)} for w in words]
    path.write_text(json.dumps(rows, ensure_ascii=False) + "\n", encoding="utf-8")


def skew(words: list[Word]) -> float:
    """Giro del ticket en la foto: la inclinación mediana de sus trozos de texto."""
    return statistics.median(w.angle for w in words) if words else 0.0


def to_rows(words: list[Word]) -> list[list[Word]]:
    """Agrupa los trozos en filas, de arriba abajo, y cada fila de izquierda a derecha.

    El OCR devuelve trozos sueltos: en un ticket, el nombre del producto y su
    importe son dos trozos separados por un hueco. Primero se endereza el
    ticket (se deshace su giro) y después se juntan los trozos cuya altura en
    la página dista menos de media altura de letra.
    """
    if not words:
        return []
    angle = skew(words)
    cos, sin = math.cos(angle), math.sin(angle)

    def straightened(word: Word) -> tuple[float, float]:
        x, y = word.left
        return x * cos + y * sin, -x * sin + y * cos

    position = {id(word): straightened(word) for word in words}
    tolerance = statistics.median(w.height for w in words) / 2
    rows: list[list[Word]] = []
    for word in sorted(words, key=lambda w: position[id(w)][1]):
        y = position[id(word)][1]
        if rows and abs(y - statistics.fmean(position[id(w)][1] for w in rows[-1])) <= tolerance:
            rows[-1].append(word)
        else:
            rows.append([word])
    return [sorted(row, key=lambda w: position[id(w)][0]) for row in rows]


def to_lines(words: list[Word]) -> list[str]:
    """Texto del ticket, una cadena por fila."""
    return [" ".join(w.text for w in row) for row in to_rows(words)]


def recognize(engine, image: Path) -> list[Word]:
    """Ejecuta el OCR sobre una imagen."""
    result = engine(str(image))
    if result.txts is None:
        return []
    words = []
    for box, text, score in zip(result.boxes, result.txts, result.scores):
        quad = tuple(round(float(value), 1) for point in box for value in point)
        words.append(Word(text, round(float(score), 4), quad))
    return words


def main() -> int:
    # Se importa aquí para que el resto del paquete no dependa del motor.
    from rapidocr import RapidOCR

    pending = [image for image in all_images() if not ocr_path(image).exists()]
    print(f"{len(pending)} imágenes sin OCR")
    if not pending:
        return 0

    engine = RapidOCR(params={"Global.log_level": "error"})
    start = time.time()
    for number, image in enumerate(pending, start=1):
        save_words(ocr_path(image), recognize(engine, image))
        if number % 50 == 0 or number == len(pending):
            print(f"  {number}/{len(pending)}  {time.time() - start:.0f} s", flush=True)
    print(f"OCR en {OCR_DIR.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
