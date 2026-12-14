"""Evaluación: de ficheros de predicciones a tabla de resultados.

Es el único punto de entrada para medir un modelo, sea cual sea: baseline,
zero-shot, afinado o cuantizado. Cada uno escribe sus predicciones en un
JSONL y este script las compara con las etiquetas.

Formato de las predicciones, una línea por ticket::

    {"id": "data/raw/muestra-externa-04/original.jpg", "output": "{...}"}

``id`` es el del dataset y ``output`` el texto que generó el modelo, tal
cual, sin limpiar: el JSON se extrae aquí, igual para todos. Se admiten claves extra (tiempos, por ejemplo).

Las predicciones tienen que cubrir exactamente los tickets del conjunto: si
falta o sobra alguno, el script se para. Un modelo que no responde a un
ticket debe escribir ``"output": ""``, que cuenta como salida inválida.

Las predicciones llevan nombres de comercios reales: van en ``predictions/``,
fuera de git. La tabla y el JSON de resultados solo llevan cifras.

Uso::

    uv run python -m tickets.evaluate predictions/a.jsonl predictions/b.jsonl
    uv run python -m tickets.evaluate --gold dataset/val.jsonl --detail predictions/a.jsonl
    uv run python -m tickets.evaluate --json results/test.json predictions/*.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tickets import metrics
from tickets.schema import Receipt

DEFAULT_GOLD = Path("dataset/test.jsonl")

# Columnas de la tabla resumen: clave del resultado y cabecera.
SUMMARY = (
    ("json_valid", "JSON válido"),
    ("json_strict", "JSON estricto"),
    ("field_f1", "F1 campos"),
    ("items_f1", "F1 líneas"),
    ("total_exact", "Total exacto"),
    ("anls", "ANLS*"),
    ("cer", "CER"),
)


class PredictionError(Exception):
    """Las predicciones no se pueden evaluar contra el conjunto."""


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_gold(path: Path) -> dict[str, Receipt]:
    """Etiquetas del conjunto, por ``id``."""
    return {row["id"]: Receipt.model_validate_json(row["target"]) for row in read_jsonl(path)}


def load_outputs(path: Path, ids: list[str]) -> list[str]:
    """Salidas del modelo en el orden de ``ids``. Falla si no coinciden uno a uno."""
    outputs: dict[str, str] = {}
    for number, row in enumerate(read_jsonl(path), start=1):
        if not isinstance(row.get("id"), str) or not isinstance(row.get("output"), str):
            raise PredictionError(f"{path}: la línea {number} no tiene «id» y «output» de texto")
        if row["id"] in outputs:
            raise PredictionError(f"{path}: id repetido: {row['id']}")
        outputs[row["id"]] = row["output"]

    missing = [i for i in ids if i not in outputs]
    extra = [i for i in outputs if i not in set(ids)]
    if missing or extra:
        details = [
            f"faltan {len(missing)}" if missing else "",
            f"sobran {len(extra)}" if extra else "",
        ]
        example = (missing or extra)[0]
        raise PredictionError(
            f"{path}: {' y '.join(d for d in details if d)} (por ejemplo, {example})"
        )
    return [outputs[i] for i in ids]


def evaluate_file(path: Path, gold: dict[str, Receipt]) -> dict:
    ids = list(gold)
    return metrics.evaluate([gold[i] for i in ids], load_outputs(path, ids))


def percent(value: float) -> str:
    return f"{100 * value:.1f}"


def table(header: list[str], rows: list[list[str]]) -> str:
    """Tabla en Markdown: la primera columna a la izquierda, las demás a la derecha."""
    lines = [
        "| " + " | ".join(header) + " |",
        "|---|" + "---:|" * (len(header) - 1),
    ]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def summary_table(results: dict[str, dict]) -> str:
    """Una fila por modelo. Todo en porcentaje; en CER, más bajo es mejor."""
    header = ["Modelo", *(title for _, title in SUMMARY)]
    rows = [
        [name, *(percent(result[key]) for key, _ in SUMMARY)] for name, result in results.items()
    ]
    return table(header, rows)


def detail_table(result: dict) -> str:
    """Una fila por campo, con los recuentos que hay detrás de cada F1."""
    header = [
        "Campo",
        "Aciertos",
        "Inventados o mal",
        "Omitidos o mal",
        "Precisión",
        "Recall",
        "F1",
    ]
    rows = []
    for name, counts in (result["fields"] | result["items"]).items():
        # Sin ningún caso que medir, un 0.0 parecería un fallo: se deja en blanco.
        measured = counts["tp"] + counts["fp"] + counts["fn"] > 0
        scores = [counts["precision"], counts["recall"], counts["f1"]]
        rows.append([
            f"`{name}`", str(counts["tp"]), str(counts["fp"]), str(counts["fn"]),
            *(percent(score) if measured else "—" for score in scores),
        ])  # fmt: skip
    return table(header, rows)


def run(gold_path: Path, prediction_paths: list[Path]) -> dict[str, dict]:
    """Resultados por fichero de predicciones; el nombre del fichero hace de nombre del modelo."""
    gold = load_gold(gold_path)
    results = {}
    for path in prediction_paths:
        if path.stem in results:
            raise PredictionError(f"dos ficheros se llaman «{path.stem}»: la tabla los confundiría")
        results[path.stem] = evaluate_file(path, gold)
    return results


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tickets.evaluate", description="Evalúa predicciones.")
    parser.add_argument("predictions", nargs="+", type=Path, help="JSONL con «id» y «output»")
    parser.add_argument(
        "--gold", type=Path, default=DEFAULT_GOLD, help="conjunto con las etiquetas"
    )
    parser.add_argument("--detail", action="store_true", help="añade la tabla por campo")
    parser.add_argument("--json", type=Path, help="guarda aquí los resultados completos")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        results = run(args.gold, args.predictions)
    except (PredictionError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    count = next(iter(results.values()))["n"]
    print(
        f"Conjunto: {args.gold.as_posix()} ({count} tickets). Cifras en %; en CER, menos es mejor.\n"
    )
    print(summary_table(results))
    if args.detail:
        for name, result in results.items():
            print(f"\n**{name}**\n")
            print(detail_table(result))

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        payload = {"gold": args.gold.as_posix(), "results": results}
        args.json.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"\nResultados completos en {args.json.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
