"""CORD v2: mapeo de sus etiquetas al esquema propio.

CORD (naver-clova-ix/cord-v2, CC BY 4.0) son 1000 tickets indonesios con sus
líneas de producto anotadas. Sirve como datos extra de ``train``.

Sus etiquetas no son las nuestras:

- Anidadas y con forma variable: un campo puede ser un valor o una lista, y
  ``menu`` un producto o una lista de productos.
- Los números son texto tal como se imprime: ``60.000``, ``28,000``, ``@11000``,
  ``Rp 39.600``. En rupias el punto y la coma separan millares.
- No anotan comercio, fecha ni hora: en las imágenes vienen difuminados, así
  que ``null`` es lo correcto según nuestra guía (solo lo legible).

El mapeo es **estricto**: un ticket que no se puede traducir con fidelidad se
excluye y se anota el motivo, en vez de adivinar. Mejor menos datos que
etiquetas que contradigan la guía.

Uso::

    uv run python -m tickets.cord

Lee los parquet de ``data/external/cord`` y escribe imágenes y etiquetas en
``data/cord`` y la lista en ``data/cord/manifest.csv`` (todo fuera de git).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

from tickets.schema import Receipt, to_canonical_json

SOURCE_DIR = Path("data/external/cord")
OUT_DIR = Path("data/cord")
MANIFEST = OUT_DIR / "manifest.csv"

_THOUSANDS = re.compile(r"^\d{1,3}(?:[.,]\d{3})+$")
_DECIMAL = re.compile(r"^(\d{1,3}(?:[.,]\d{3})+|\d+)[.,](\d{2})$")
_QUANTITY = re.compile(r"^[xX]?\s*(\d+(?:[.,]\d{1,3})?)\s*(?:[xX].*|pcs?\.?)?$", re.IGNORECASE)


class Unmappable(Exception):
    """El ticket no se puede traducir con fidelidad. El mensaje es el motivo."""


def parse_money(text: str) -> float:
    """Importe impreso en un ticket de CORD. Lanza ``ValueError`` si no lo es."""
    cleaned = re.sub(r"(?i)rp\.?|idr|@|\s", "", text)
    negative = cleaned.startswith(("-", "(")) or cleaned.endswith("-")
    cleaned = cleaned.strip("-()")
    if cleaned.isdigit():
        value = float(cleaned)
    elif _THOUSANDS.match(cleaned):
        value = float(re.sub(r"[.,]", "", cleaned))
    elif match := _DECIMAL.match(cleaned):
        value = float(re.sub(r"[.,]", "", match[1]) + "." + match[2])
    else:
        raise ValueError(text)
    return -value if negative else value


def parse_quantity(text: str) -> float:
    match = _QUANTITY.match(text.strip())
    if not match:
        raise ValueError(text)
    return float(match[1].replace(",", "."))


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _single(entry: dict, key: str, what: str) -> str | None:
    """Valor único de un campo; un campo repetido no se puede mapear."""
    values = _as_list(entry.get(key))
    if len(values) > 1:
        raise Unmappable(f"{what} repetido")
    return values[0] if values else None


def _money(entry: dict, key: str, what: str) -> float | None:
    text = _single(entry, key, what)
    if text is None:
        return None
    try:
        return parse_money(text)
    except ValueError:
        raise Unmappable(f"{what} ilegible") from None


def _item(entry: dict) -> dict:
    if not isinstance(entry, dict):
        raise Unmappable("producto sin estructura")
    if "discountprice" in entry:
        # Nuestra guía pide una fila propia con el texto impreso del descuento,
        # y CORD no guarda ese texto.
        raise Unmappable("descuento de línea")
    names = _as_list(entry.get("nm"))
    if not names:
        raise Unmappable("producto sin nombre")
    count = _single(entry, "cnt", "cantidad")
    try:
        qty = parse_quantity(count) if count is not None else None
    except ValueError:
        raise Unmappable("cantidad ilegible") from None
    return {
        # Un nombre en dos líneas se une con un espacio, como en la guía.
        "name": " ".join(name.strip() for name in names),
        "qty": qty,
        "unit_price": _money(entry, "unitprice", "precio unitario"),
        "total": _money(entry, "price", "importe"),
    }


def _items(parse: dict) -> list[dict]:
    items = []
    for entry in _as_list(parse.get("menu")):
        items.append(_item(entry))
        # Una sublínea con importe propio es un producto más; sin importe es
        # una nota del producto y no se anota.
        for sub in _as_list(entry.get("sub")):
            if isinstance(sub, dict) and "price" in sub:
                items.append(_item(sub))
    if not items:
        raise Unmappable("sin productos")
    return items


def _payment(total: dict) -> str | None:
    kinds = {
        kind
        for key, kind in (
            ("cashprice", "cash"),
            ("creditcardprice", "card"),
            ("emoneyprice", "other"),
        )
        if key in total
    }
    if not kinds:
        return None
    return kinds.pop() if len(kinds) == 1 else "other"


def to_receipt(parse: dict) -> Receipt:
    """Traduce el ``gt_parse`` de CORD. Lanza ``Unmappable`` si no es fiel."""
    if "void_menu" in parse:
        raise Unmappable("línea anulada")
    sub_total = parse.get("sub_total") or {}
    total = parse.get("total") or {}
    if not isinstance(sub_total, dict) or not isinstance(total, dict):
        raise Unmappable("pie repetido")

    discount = _money(sub_total, "discount_price", "descuento")
    taxes = []
    for text in _as_list(sub_total.get("tax_price")):
        try:
            taxes.append(parse_money(text))
        except ValueError:
            raise Unmappable("impuesto ilegible") from None
    return Receipt.model_validate(
        {
            "merchant": None,
            "date": None,
            "time": None,
            "currency": None,
            "items": _items(parse),
            "discount": abs(discount) if discount is not None else None,
            "tip": _money(sub_total, "service_price", "servicio"),
            # Varias cuotas impresas se suman, como en la guía.
            "tax": sum(taxes) if taxes else None,
            "total": _money(total, "total_price", "total"),
            "payment_method": _payment(total),
        }
    )


def _extension(data: bytes) -> str:
    return ".png" if data.startswith(b"\x89PNG") else ".jpg"


def convert(source_dir: Path = SOURCE_DIR, out_dir: Path = OUT_DIR) -> Counter[tuple[str, str]]:
    """Convierte todos los parquet. Devuelve el recuento por (partición, estado)."""
    counts: Counter[tuple[str, str]] = Counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["split", "index", "image", "status"])
        for split in ("train", "validation", "test"):
            index = 0
            for file in sorted(source_dir.glob(f"{split}-*.parquet")):
                for batch in pq.ParquetFile(file).iter_batches(batch_size=16):
                    for row in batch.to_pylist():
                        index += 1
                        parse = json.loads(row["ground_truth"])["gt_parse"]
                        try:
                            receipt = to_receipt(parse)
                        except Unmappable as reason:
                            counts[split, f"excluido: {reason}"] += 1
                            writer.writerow([split, index, "", f"excluido: {reason}"])
                            continue
                        data = row["image"]["bytes"]
                        image = Path("raw") / split / f"{index:04}{_extension(data)}"
                        label = out_dir / "labeled" / split / (image.name + ".json")
                        (out_dir / image).parent.mkdir(parents=True, exist_ok=True)
                        label.parent.mkdir(parents=True, exist_ok=True)
                        (out_dir / image).write_bytes(data)
                        label.write_text(to_canonical_json(receipt) + "\n", encoding="utf-8")
                        counts[split, "ok"] += 1
                        writer.writerow([split, index, image.as_posix(), "ok"])
    return counts


def main() -> int:
    counts = convert()
    for split in ("train", "validation", "test"):
        total = sum(count for (s, _), count in counts.items() if s == split)
        print(f"{split}: {counts[split, 'ok']} de {total} convertidos")
    print("\nExcluidos por motivo:")
    reasons: Counter[str] = Counter()
    for (_, status), count in counts.items():
        if status != "ok":
            reasons[status.removeprefix("excluido: ")] += count
    for reason, count in reasons.most_common():
        print(f"  {count:4} {reason}")
    print(f"\n{MANIFEST.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
