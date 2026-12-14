"""Métricas de evaluación: comparan la salida de un modelo con la etiqueta.

La entrada es siempre la misma: la etiqueta (un ``Receipt``) y el texto que
generó el modelo, tal cual. Del texto se extrae el primer objeto JSON, así que
un JSON correcto envuelto en `````json`` o en una frase se evalúa igual. Si no
hay objeto o no cumple el esquema, la salida cuenta como ticket vacío: no
acierta nada y todos los campos de la etiqueta son fallos.

Métricas:

- **Validez JSON**: fracción de salidas de las que se extrae un JSON que
  cumple el esquema.
- **Validez estricta**: fracción de salidas que son solo ese JSON, sin nada
  alrededor. Es lo que recibiría la app sin limpiar.
- **F1 por campo**: sobre los nueve campos de cabecera y pie. ``null`` frente
  a ``null`` no cuenta. Un valor donde la etiqueta dice ``null`` es un falso
  positivo; ``null`` donde hay valor, un falso negativo; un valor distinto,
  las dos cosas.
- **F1 de líneas**: una línea predicha acierta si coincide con una de la
  etiqueta en nombre e importe, sin importar el orden. Sobre las líneas
  emparejadas se mide además el F1 de ``qty`` y ``unit_price``.
- **Acierto del total**: fracción de tickets con total en la etiqueta cuyo
  total predicho es idéntico.
- **ANLS***: similitud estructurada, con puntuación parcial para textos casi
  iguales (librería oficial ``anls_star``).
- **CER**: distancia de edición entre los JSON canónicos, dividida por la
  longitud del de la etiqueta.

El texto se compara exacto, salvo espacios sobrantes. Los agregados son
micro: se suman los recuentos de todos los tickets antes de dividir.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass

from anls_star import anls_score
from pydantic import ValidationError

from tickets.schema import Item, Receipt, to_canonical_json

HEADER_FIELDS = (
    "merchant", "date", "time", "currency", "discount", "tip", "tax", "total", "payment_method"
)  # fmt: skip
ITEM_FIELDS = ("qty", "unit_price")

EMPTY = Receipt(
    merchant=None, date=None, time=None, currency=None, items=[],
    discount=None, tip=None, tax=None, total=None, payment_method=None,
)  # fmt: skip


@dataclass
class Counts:
    """Aciertos, falsos positivos y falsos negativos de un campo."""

    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, other: Counts) -> None:
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        total = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / total if total else 0.0

    def as_dict(self) -> dict:
        return {
            "tp": self.tp, "fp": self.fp, "fn": self.fn,
            "precision": self.precision, "recall": self.recall, "f1": self.f1,
        }  # fmt: skip


def extract_json(output: str) -> tuple[dict, bool] | None:
    """Primer objeto JSON del texto, y si el texto era solo ese objeto.

    Los modelos sin gramática suelen envolver el JSON en un bloque de código o
    en una frase. Se prueba a leer un objeto desde cada ``{``, de izquierda a
    derecha, y se toma el primero que se lee entero.
    """
    decoder = json.JSONDecoder()
    start = output.find("{")
    while start != -1:
        try:
            value, end = decoder.raw_decode(output, start)
        except ValueError:
            start = output.find("{", start + 1)
            continue
        alone = not output[:start].strip() and not output[end:].strip()
        return value, alone
    return None


def parse_output(output: str) -> tuple[Receipt | None, bool]:
    """``Receipt`` extraído de la salida (o ``None``) y si la salida era JSON sin envolver."""
    found = extract_json(output)
    if found is None:
        return None, False
    value, alone = found
    try:
        return Receipt.model_validate(value), alone
    except ValidationError:
        return None, False


def parse(output: str) -> Receipt | None:
    """Convierte la salida del modelo en ``Receipt``; ``None`` si no hay JSON que cumpla el esquema."""
    return parse_output(output)[0]


def normalize(value):
    """Forma comparable de un valor: el texto, sin espacios sobrantes."""
    if isinstance(value, str):
        return " ".join(value.split())
    return value


def compare(gold, pred) -> Counts:
    """Recuento de un solo valor. ``null`` frente a ``null`` no suma nada."""
    gold, pred = normalize(gold), normalize(pred)
    if gold is None and pred is None:
        return Counts()
    if gold == pred:
        return Counts(tp=1)
    return Counts(fp=int(pred is not None), fn=int(gold is not None))


def field_counts(gold: Receipt, pred: Receipt) -> dict[str, Counts]:
    return {f: compare(getattr(gold, f), getattr(pred, f)) for f in HEADER_FIELDS}


def match_items(gold: list[Item], pred: list[Item]) -> list[tuple[Item, Item]]:
    """Empareja líneas con el mismo nombre e importe, sin importar el orden.

    Cada línea se usa una sola vez: dos cafés iguales en la etiqueta necesitan
    dos cafés en la predicción.
    """
    waiting: dict[tuple, list[Item]] = defaultdict(list)
    for item in gold:
        waiting[(normalize(item.name), item.total)].append(item)
    pairs = []
    for item in pred:
        candidates = waiting[(normalize(item.name), item.total)]
        if candidates:
            pairs.append((candidates.pop(0), item))
    return pairs


def item_counts(gold: Receipt, pred: Receipt) -> dict[str, Counts]:
    """Recuento de líneas (``items``) y de ``qty`` y ``unit_price`` en las emparejadas."""
    pairs = match_items(gold.items, pred.items)
    counts = {
        "items": Counts(
            tp=len(pairs), fp=len(pred.items) - len(pairs), fn=len(gold.items) - len(pairs)
        )
    }
    for field in ITEM_FIELDS:
        counts[field] = Counts()
        for gold_item, pred_item in pairs:
            counts[field].add(compare(getattr(gold_item, field), getattr(pred_item, field)))
    return counts


def edit_distance(a: str, b: str) -> int:
    """Distancia de Levenshtein: inserciones, borrados y sustituciones."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b))
            )
        previous = current
    return previous[-1]


def anls(gold: Receipt, pred: Receipt | None) -> float:
    if pred is None:
        return 0.0
    return float(anls_score(gold.model_dump(mode="json"), pred.model_dump(mode="json")))


def evaluate(golds: list[Receipt], outputs: list[str]) -> dict:
    """Todas las métricas de un conjunto. ``outputs`` es el texto crudo del modelo."""
    if len(golds) != len(outputs):
        raise ValueError(f"{len(golds)} etiquetas y {len(outputs)} salidas")
    if not golds:
        raise ValueError("conjunto vacío")

    fields = {f: Counts() for f in HEADER_FIELDS}
    items = {f: Counts() for f in ("items", *ITEM_FIELDS)}
    valid = strict = with_total = total_hits = 0
    anls_sum = 0.0
    distance = length = 0

    for gold, output in zip(golds, outputs):
        parsed, alone = parse_output(output)
        valid += parsed is not None
        strict += alone
        pred = parsed or EMPTY

        for name, counts in field_counts(gold, pred).items():
            fields[name].add(counts)
        for name, counts in item_counts(gold, pred).items():
            items[name].add(counts)

        if gold.total is not None:
            with_total += 1
            total_hits += pred.total == gold.total

        anls_sum += anls(gold, parsed)

        gold_text = to_canonical_json(gold)
        # Si la salida no es válida, se compara su texto tal cual.
        pred_text = to_canonical_json(parsed) if parsed else output.strip()
        distance += edit_distance(gold_text, pred_text)
        length += len(gold_text)

    micro = Counts()
    for counts in fields.values():
        micro.add(counts)

    n = len(golds)
    return {
        "n": n,
        "json_valid": valid / n,
        "json_strict": strict / n,
        "field_f1": micro.f1,
        "fields": {name: counts.as_dict() for name, counts in fields.items()},
        "items_f1": items["items"].f1,
        "items": {name: counts.as_dict() for name, counts in items.items()},
        "total_exact": total_hits / with_total if with_total else 0.0,
        "anls": anls_sum / n,
        "cer": distance / length,
    }
