"""Análisis de errores: qué campos fallan y de qué manera.

Las métricas dicen cuánto falla un modelo; este módulo dice cómo. Clasifica
cada diferencia entre predicción y etiqueta en un tipo de error y enseña
ejemplos de cada uno.

Tipos de error en un campo:

- ``omitido``: la etiqueta tiene valor y el modelo dio ``null``.
- ``inventado``: la etiqueta es ``null`` y el modelo dio un valor.
- ``formato``: mismo texto salvo mayúsculas, acentos, espacios o puntuación.
- ``de más``: el modelo copió el valor correcto con texto añadido.
- ``de menos``: el modelo copió solo una parte del valor.
- ``distinto``: cualquier otra diferencia.

En las líneas de producto, una línea de la etiqueta sin pareja exacta se
busca entre las sobrantes de la predicción: si hay una con el mismo importe,
el fallo está en el nombre (``nombre: formato``, ``nombre: distinto``...); si
hay una con el mismo nombre, en el ``importe``; si no hay ninguna, la línea
está ``omitida``. Las predichas que quedan sin pareja son ``inventadas``.

Los ejemplos llevan nombres de comercios: la salida es para leer en pantalla,
no para versionar.

Uso::

    uv run python -m tickets.errors --gold dataset/val.jsonl predictions/val/modelo.jsonl
"""

from __future__ import annotations

import argparse
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from tickets.evaluate import DEFAULT_GOLD, PredictionError, load_gold, load_outputs, table
from tickets.metrics import EMPTY, HEADER_FIELDS, ITEM_FIELDS, match_items, normalize, parse
from tickets.schema import Item, Receipt

KINDS = ("omitido", "inventado", "formato", "de más", "de menos", "distinto")


def loose(text: str) -> str:
    """Texto sin mayúsculas, acentos, espacios ni puntuación."""
    plain = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in plain if char.isalnum())


def classify(gold, pred) -> str | None:
    """Tipo de error de un valor; ``None`` si coincide."""
    gold, pred = normalize(gold), normalize(pred)
    if gold == pred:
        return None
    if pred is None:
        return "omitido"
    if gold is None:
        return "inventado"
    if isinstance(gold, str) and isinstance(pred, str):
        loose_gold, loose_pred = loose(gold), loose(pred)
        if loose_gold == loose_pred:
            return "formato"
        if loose_gold and loose_gold in loose_pred:
            return "de más"
        if loose_pred and loose_pred in loose_gold:
            return "de menos"
    return "distinto"


def item_errors(gold: list[Item], pred: list[Item]) -> list[tuple[str, Item | None, Item | None]]:
    """Errores de líneas: (tipo, línea de la etiqueta, línea predicha)."""
    matched_gold = {id(g) for g, _ in match_items(gold, pred)}
    matched_pred = {id(p) for _, p in match_items(gold, pred)}
    missing = [g for g in gold if id(g) not in matched_gold]
    spare = [p for p in pred if id(p) not in matched_pred]
    errors: list[tuple[str, Item | None, Item | None]] = []

    for item in missing:
        same_total = next((p for p in spare if p.total == item.total), None)
        same_name = next((p for p in spare if normalize(p.name) == normalize(item.name)), None)
        if same_total is not None:
            spare.remove(same_total)
            errors.append((f"nombre: {classify(item.name, same_total.name)}", item, same_total))
        elif same_name is not None:
            spare.remove(same_name)
            errors.append(("importe", item, same_name))
        else:
            errors.append(("omitida", item, None))
    errors += [("inventada", None, p) for p in spare]
    return errors


def analyze(golds: list[Receipt], outputs: list[str]) -> dict:
    """Recuento de errores por campo y tipo, con ejemplos (etiqueta, predicción)."""
    counts: dict[str, Counter] = defaultdict(Counter)
    examples: dict[tuple[str, str], list[tuple]] = defaultdict(list)

    def record(field: str, kind: str | None, gold, pred) -> None:
        if kind is not None:
            counts[field][kind] += 1
            examples[(field, kind)].append((gold, pred))

    invalid = 0
    for gold, output in zip(golds, outputs):
        parsed = parse(output)
        if parsed is None:
            # Una salida inválida no dice nada de cada campo: se cuenta aparte.
            invalid += 1
            continue
        pred = parsed or EMPTY
        for field in HEADER_FIELDS:
            value_gold, value_pred = getattr(gold, field), getattr(pred, field)
            record(field, classify(value_gold, value_pred), value_gold, value_pred)
        for kind, item_gold, item_pred in item_errors(gold.items, pred.items):
            record("items", kind, item_gold, item_pred)
        for item_gold, item_pred in match_items(gold.items, pred.items):
            for field in ITEM_FIELDS:
                value_gold, value_pred = getattr(item_gold, field), getattr(item_pred, field)
                record(field, classify(value_gold, value_pred), value_gold, value_pred)
    return {"n": len(golds), "invalid": invalid, "counts": counts, "examples": examples}


def describe(value) -> str:
    if isinstance(value, Item):
        return f"{value.name} | {value.qty} | {value.unit_price} | {value.total}"
    return repr(value) if value is not None else "null"


def report(analysis: dict, examples_per_kind: int = 4) -> str:
    counts = analysis["counts"]
    kinds = [kind for kind in KINDS if any(counts[f][kind] for f in counts)]
    fields = [f for f in (*HEADER_FIELDS, *ITEM_FIELDS) if f in counts]
    lines = [
        f"{analysis['n']} tickets, {analysis['invalid']} con salida inválida (sin analizar).",
        "",
        table(
            ["Campo", *kinds, "Total"],
            [
                [f"`{f}`", *(str(counts[f][k] or "") for k in kinds), str(sum(counts[f].values()))]
                for f in fields
            ],
        ),
    ]
    if "items" in counts:
        rows = [[kind, str(count)] for kind, count in counts["items"].most_common()]
        lines += ["", table(["Líneas de producto", "Casos"], rows)]
    lines += ["", "Ejemplos (etiqueta → predicción):"]
    for (field, kind), pairs in sorted(analysis["examples"].items()):
        lines.append(f"\n{field} · {kind} ({len(pairs)})")
        for gold, pred in pairs[:examples_per_kind]:
            lines.append(f"  {describe(gold)}  →  {describe(pred)}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tickets.errors", description="Análisis de errores.")
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--examples", type=int, default=4, help="ejemplos por tipo de error")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        gold = load_gold(args.gold)
        outputs = load_outputs(args.predictions, list(gold))
    except (PredictionError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(report(analyze(list(gold.values()), outputs), args.examples))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
