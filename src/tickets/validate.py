"""Validación automática de las etiquetas: esquema y aritmética.

No corrige nada. Marca las etiquetas que una persona debe mirar primero
y escribe la lista en ``data/review/flags.csv`` (fuera de git).

Una marca no es un error: la guía manda anotar lo impreso aunque no cuadre,
y hay tickets que no cuadran en el papel. La marca solo dice «mira esta».

Marcas:

- ``esquema``: el JSON no cumple ``Receipt``.
- ``linea``: en un producto, cantidad × precio unitario no da su importe.
- ``suma``: la suma de los productos no explica el total con ninguna
  combinación razonable de descuento, propina e impuestos.
- ``sin_comprobar``: falta algún importe y la suma no se puede comprobar.
- ``impuesto``: los impuestos no son menores que el total.
- ``nulo``: falta el comercio o la fecha.

Uso::

    uv run python -m tickets.validate
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from pydantic import ValidationError

from tickets.labels import LABELED_DIR, load_label
from tickets.schema import Receipt

FLAGS_PATH = Path("data/review/flags.csv")
# Un céntimo: lo que puede desviar el redondeo de una línea.
TOLERANCE_CENTS = 1


def _cents(value: float) -> int:
    return round(value * 100)


def _line_flags(receipt: Receipt) -> list[tuple[str, str]]:
    flags = []
    for item in receipt.items:
        if item.qty is None or item.unit_price is None or item.total is None:
            continue
        expected = _cents(item.qty * item.unit_price)
        if abs(expected - _cents(item.total)) > TOLERANCE_CENTS:
            flags.append(
                ("linea", f"{item.name}: {item.qty:g} x {item.unit_price:g} != {item.total:.2f}")
            )
    return flags


def _sum_flags(receipt: Receipt) -> list[tuple[str, str]]:
    if receipt.total is None:
        return [("sin_comprobar", "total nulo")]
    if not receipt.items:
        return [("sin_comprobar", "sin productos")]
    missing = sum(1 for item in receipt.items if item.total is None)
    if missing:
        return [("sin_comprobar", f"{missing} productos sin importe")]

    items = sum(_cents(item.total) for item in receipt.items)
    total = _cents(receipt.total)
    # El descuento puede estar ya reflejado en el total o no (regla de la rebaja
    # impresa tras «Total»); los impuestos pueden ir incluidos (España) o sumarse
    # aparte (EE. UU.). Se acepta cualquier combinación que cuadre.
    discounts = {0, _cents(receipt.discount or 0)}
    taxes = {0, _cents(receipt.tax or 0)}
    tip = _cents(receipt.tip or 0)
    for discount, tax in product(discounts, taxes):
        if abs(items - discount + tip + tax - total) <= TOLERANCE_CENTS:
            return []
    return [("suma", f"productos {items / 100:.2f}, total {total / 100:.2f}")]


def flags_for(receipt: Receipt) -> list[tuple[str, str]]:
    """Marcas de una etiqueta, como pares (código, detalle)."""
    flags = _line_flags(receipt) + _sum_flags(receipt)
    if receipt.tax is not None and receipt.total is not None and receipt.tax >= receipt.total > 0:
        flags.append(("impuesto", f"impuestos {receipt.tax:.2f}, total {receipt.total:.2f}"))
    for field in ("merchant", "date"):
        if getattr(receipt, field) is None:
            flags.append(("nulo", field))
    return flags


def validate(paths: list[Path]) -> list[tuple[Path, str, str]]:
    """Filas (etiqueta, código, detalle) de todas las marcas."""
    rows = []
    for path in paths:
        try:
            receipt = load_label(path)
        except ValidationError as error:
            rows.append((path, "esquema", f"{error.error_count()} errores"))
            continue
        rows.extend((path, code, detail) for code, detail in flags_for(receipt))
    return rows


def main() -> int:
    paths = sorted(LABELED_DIR.rglob("*.json"))
    rows = validate(paths)

    FLAGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FLAGS_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["label", "code", "detail"])
        for path, code, detail in rows:
            writer.writerow([path.relative_to(LABELED_DIR).as_posix(), code, detail])

    flagged = {path for path, _, _ in rows}
    print(
        f"Etiquetas: {len(paths)}  marcadas: {len(flagged)}  sin marcas: {len(paths) - len(flagged)}"
    )
    for code, count in sorted(Counter(code for _, code, _ in rows).items()):
        print(f"  {code}: {count}")
    print(f"Lista en {FLAGS_PATH.as_posix()}")
    return 1 if any(code == "esquema" for _, code, _ in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
