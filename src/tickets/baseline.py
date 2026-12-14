"""Baseline clásico: OCR más reglas escritas a mano.

Es la referencia sin aprendizaje propio: lo que se consigue leyendo el texto
con un OCR (``tickets.ocr``) y buscando cada campo con expresiones regulares.
Un modelo afinado tiene que superarlo para justificar su coste.

El extractor recibe las filas de texto del ticket y devuelve un ``Receipt``.
Las reglas se ajustaron mirando solo train y validación.

Reglas, en resumen:

- ``merchant``: la primera fila con letras que no sea una fecha, un importe
  ni un adorno.
- ``date`` y ``time``: el primer texto con forma de fecha y de hora.
- ``currency``: ``EUR`` si aparece ``€``, ``EUR`` o ``euro``.
- ``total``: el mayor importe que sigue a la palabra ``TOTAL``, sin contar
  subtotales ni ``Total IVA``. Un total es mayor que sus parciales.
- ``tax``: entre los importes de las filas de impuestos, el que sumado a otro
  importe del ticket (la base) da el total. Si ninguno cuadra, el que sigue a
  ``Total IVA``, ``Cuota`` o ``IVA``.
- ``items``: las filas que acaban en importe, entre la cabecera y el total.
  Si el precio unitario es igual al importe y no se lee cantidad, es 1: el
  OCR suele perder un «1» suelto.
- ``payment_method``: por palabras clave (``EFECTIVO``, ``TARJETA``...).
- ``discount`` y ``tip``: siempre ``null``; en train no hay ejemplos.

Escribe las predicciones en ``predictions/<conjunto>/ocr_regex.jsonl``, con el
formato que espera ``tickets.evaluate``.

Uso::

    uv run python -m tickets.baseline val
    uv run python -m tickets.baseline test test_synth
"""

from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

from tickets.evaluate import read_jsonl
from tickets.ocr import load_words, ocr_path, to_lines
from tickets.schema import Item, Receipt, to_canonical_json

DATASET_DIR = Path("dataset")
PREDICTIONS_DIR = Path("predictions")
NAME = "ocr_regex"

# Importe: "1,30", "1.30", "1.000,00", "-2,55". El OCR a veces mete un espacio tras la coma.
AMOUNT = r"-?\d{1,3}(?:[.\s]\d{3})*[.,]\s?\d{2}(?!\d)"
AMOUNT_RE = re.compile(AMOUNT)
DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})(?!\d)")
ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
TIME_RE = re.compile(r"(?<![\d:,.])([01]?\d|2[0-3]):([0-5]\d)(?![\d,.])")
EUR_RE = re.compile(r"€|\bEUR\b|\bEUROS?\b", re.IGNORECASE)

# "TOTAL" seguido de su importe, con poco texto en medio: "TOTAL (IVA incl.) 66,00".
# No valen "SUBTOTAL", "Total IVA" ni los totales por sección ("TOTAL ALIMENTACION").
TOTAL_RE = re.compile(
    rf"(?<!SUB)(?<!SUB )(?<!SUB-)\bTOTAL\b(?!\s*:?\s*I\.?V\.?A)(?!\s+(?:NO\s+)?ALIMENT)"
    rf"[^\d\n-]{{0,25}}({AMOUNT})",
    re.IGNORECASE,
)
# Sin la palabra "TOTAL", otras formas de llamarlo.
OTHER_TOTAL_RE = re.compile(
    rf"(?:\bIMPORTE\b|\bA PAGAR\b|\bSUMA\b)[^\d\n-]{{0,25}}({AMOUNT})", re.IGNORECASE
)
TAX_LINE_RE = re.compile(r"\bI\.?V\.?A\b|\bCUOTA\b|IMPUESTO", re.IGNORECASE)
TAX_RE = re.compile(
    rf"(?:TOTAL\s+I\.?V\.?A\.?|\bCUOTA\b|\bI\.?V\.?A\.?\b)[^\d\n-]*(?:\d{{1,2}}(?:[.,]\d+)?\s?%\D*)?({AMOUNT})",
    re.IGNORECASE,
)
CASH_RE = re.compile(r"\bEFECTIVO\b|\bCONTADO\b|\bCAMBIO\b|\bENTREGADO\b", re.IGNORECASE)
CARD_RE = re.compile(r"\bTARJETA\b|\bVISA\b|MASTERCARD|\bTARJ\b|CONTACTLESS|\bTCR\b", re.IGNORECASE)

# Filas que acaban en importe pero no son productos.
NOT_ITEM_RE = re.compile(
    r"TOTAL|\bBASE\b|\bCUOTA\b|\bIVA\b|I\.V\.A|ENTREGADO|CAMBIO|EFECTIVO|TARJETA|\bVISA\b|"
    r"MASTERCARD|\bSUMA\b|IMPORTE|A PAGAR|\bNIF\b|\bCIF\b|\bTEL|%",
    re.IGNORECASE,
)
# Fila de producto: [cantidad] nombre [cantidad] [precio unitario] importe [código].
ITEM_RE = re.compile(
    rf"^(?:\[?[xX]?\]?(?P<lead>\d{{1,3}})(?:[.,]000)?\s*[xX×]?\s+)?"
    rf"(?P<name>.*?[A-Za-zÀ-ÿ].*?)\s+"
    rf"(?:(?P<qty>\d{{1,3}}(?:[.,]\d{{3}})?)\s*[xX×]?\s+)?"
    rf"(?:(?P<unit>{AMOUNT})\s*€?\s+)?"
    rf"(?P<total>{AMOUNT})\s*€?(?:\s+[A-Z]{{1,2}})?$"
)


def money(text: str) -> float:
    """``1.000,00`` → 1000.0. El último separador es el decimal."""
    digits = re.sub(r"\s", "", text)
    whole, decimals = digits[:-3], digits[-2:]
    return float(re.sub(r"[.,]", "", whole) + "." + decimals)


def amounts(lines: list[str]) -> list[float]:
    return [money(text) for line in lines for text in AMOUNT_RE.findall(line)]


def valid_date(year: int, month: int, day: int) -> datetime.date | None:
    try:
        return datetime.date(year, month, day)
    except ValueError:
        return None


def find_date(lines: list[str]) -> datetime.date | None:
    for line in lines:
        for match in ISO_DATE_RE.finditer(line):
            year, month, day = (int(g) for g in match.groups())
            if (found := valid_date(year, month, day)) is not None:
                return found
        for match in DATE_RE.finditer(line):
            day, month, year = (int(g) for g in match.groups())
            if (found := valid_date(year + 2000 if year < 100 else year, month, day)) is not None:
                return found
    return None


def find_time(lines: list[str]) -> str | None:
    for line in lines:
        if match := TIME_RE.search(line):
            return f"{int(match.group(1)):02d}:{match.group(2)}"
    return None


def find_merchant(lines: list[str]) -> str | None:
    for line in lines:
        text = line.strip(" *=-_")
        if DATE_RE.search(text) or AMOUNT_RE.search(text):
            continue
        if len(re.findall(r"[A-Za-zÀ-ÿ]", text)) >= 4:
            return text
    return None


def find_total(lines: list[str]) -> tuple[float | None, int | None]:
    """Total del ticket y fila donde acaban los productos (la primera que habla de un total)."""
    for pattern in (TOTAL_RE, OTHER_TOTAL_RE):
        found = [
            (money(match.group(1)), index)
            for index, line in enumerate(lines)
            for match in pattern.finditer(line)
        ]
        if found:
            return max(amount for amount, _ in found), min(index for _, index in found)
    return None, None


def find_tax(lines: list[str], total: float | None = None) -> float | None:
    tax_lines = [
        line
        for index, line in enumerate(lines)
        # La fila de impuestos, o la que sigue a su cabecera ("BASE  CUOTA").
        if TAX_LINE_RE.search(line) or (index and TAX_LINE_RE.search(lines[index - 1]))
    ]
    if total is not None:
        everything = set(amounts(lines))
        for tax in sorted(set(amounts(tax_lines))):
            base = round(total - tax, 2)
            if 0 < tax < base and base in everything:
                return tax
    for line in tax_lines:
        if match := TAX_RE.search(line):
            return money(match.group(1))
    return None


def find_payment(lines: list[str]) -> str | None:
    text = "\n".join(lines)
    if CARD_RE.search(text):
        return "card"
    return "cash" if CASH_RE.search(text) else None


def parse_item(line: str) -> Item | None:
    if NOT_ITEM_RE.search(line):
        return None
    match = ITEM_RE.match(line.strip())
    if match is None:
        return None
    quantity = match.group("qty") or match.group("lead")
    name = match.group("name").strip(" .:-*")
    if match.group("qty") and match.group("lead"):
        # Dos números: el del principio forma parte del nombre.
        name = f"{match.group('lead')} {name}"
    if not name:
        return None
    qty = float(quantity.replace(".", "").replace(",", ".")) if quantity else None
    unit_price = money(match.group("unit")) if match.group("unit") else None
    total = money(match.group("total"))
    if qty is None and unit_price is not None and unit_price == total:
        qty = 1.0
    return Item(name=name, qty=qty, unit_price=unit_price, total=total)


def find_items(lines: list[str], end: int | None) -> list[Item]:
    """Productos: filas con forma de producto antes de la fila del total."""
    body = lines[1:end] if end is not None else lines[1:]
    return [item for line in body if (item := parse_item(line)) is not None]


def extract(lines: list[str]) -> Receipt:
    """Aplica todas las reglas a las filas de texto de un ticket."""
    lines = [" ".join(line.split()) for line in lines if line.strip()]
    total, end = find_total(lines)
    return Receipt(
        merchant=find_merchant(lines),
        date=find_date(lines),
        time=find_time(lines),
        currency="EUR" if any(EUR_RE.search(line) for line in lines) else None,
        items=find_items(lines, end),
        discount=None,
        tip=None,
        tax=find_tax(lines, total),
        total=total,
        payment_method=find_payment(lines),
    )


def predict(split: str) -> Path:
    """Predicciones del baseline para un conjunto de ``dataset/``."""
    out = PREDICTIONS_DIR / split / f"{NAME}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for row in read_jsonl(DATASET_DIR / f"{split}.jsonl"):
            lines = to_lines(load_words(ocr_path(Path(row["image"]))))
            prediction = {"id": row["id"], "output": to_canonical_json(extract(lines))}
            handle.write(json.dumps(prediction, ensure_ascii=False) + "\n")
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    for split in argv:
        print(predict(split).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
