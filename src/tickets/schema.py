"""Esquema del ticket: la única definición de la salida estructurada.

Se usa en tres sitios:

1. Etiquetado: toda etiqueta debe validar contra ``Receipt``.
2. Entrenamiento: el texto objetivo es ``to_canonical_json(receipt)``.
3. Inferencia: el JSON Schema exportado se convierte en gramática para llama.cpp.

Exportar el JSON Schema::

    uv run python -m tickets.schema
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

SCHEMA_PATH = Path("schemas/receipt.schema.json")


def _round(digits: int):
    def rounder(value: float) -> float:
        return round(value, digits)

    return AfterValidator(rounder)


# Importes en la moneda del ticket, con dos decimales. Admiten negativos (descuentos).
Money = Annotated[float, _round(2)]
# Precio unitario: hasta tres decimales, como el combustible (1,914 €/L).
UnitPrice = Annotated[float, _round(3)]
# Cantidades: unidades enteras o peso/volumen con hasta tres decimales.
Quantity = Annotated[float, _round(3)]


class Item(BaseModel):
    """Una línea de producto del ticket."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, description="Texto del producto tal como aparece impreso.")
    qty: Quantity | None = Field(description="Unidades, o peso en productos a granel.")
    unit_price: UnitPrice | None = Field(description="Precio por unidad o por kilo.")
    total: Money | None = Field(description="Importe de la línea.")


class Receipt(BaseModel):
    """Contenido estructurado de un ticket de compra."""

    model_config = ConfigDict(extra="forbid")

    merchant: str | None = Field(description="Nombre comercial del establecimiento.")
    date: datetime.date | None = Field(description="Fecha de la compra, AAAA-MM-DD.")
    # [0-9] y no \d: el conversor de esquema a gramática de llama.cpp ignora \d
    # y dejaría pasar cualquier texto.
    time: str | None = Field(
        pattern=r"^[0-9]{2}:[0-9]{2}$", description="Hora de la compra, HH:MM."
    )
    currency: str | None = Field(pattern=r"^[A-Z]{3}$", description="Código ISO 4217, p. ej. EUR.")
    items: list[Item] = Field(description="Líneas de producto, en el orden impreso.")
    discount: Money | None = Field(description="Descuento global, como importe positivo.")
    tip: Money | None = Field(description="Propina o servicio cobrado aparte.")
    tax: Money | None = Field(description="Suma de todos los impuestos.")
    total: Money | None = Field(description="Importe final a pagar.")
    payment_method: Literal["cash", "card", "other"] | None = Field(
        description="Forma de pago, si el ticket la indica."
    )


def _format_number(value: float, key: str | None) -> str:
    if key == "qty":
        # Cantidad: sin ceros sobrantes ("3", "0.154").
        text = format(Decimal(str(value)).normalize(), "f")
        return "0" if text == "-0" else text
    if key == "unit_price":
        # Dos decimales, o tres si el tercero no es cero ("1.30", "1.914").
        text = f"{value:.3f}"
        return text.removesuffix("0")
    return f"{value:.2f}"


def _encode(value, key: str | None = None) -> str:
    if value is None:
        return "null"
    if isinstance(value, dict):
        body = ",".join(f"{json.dumps(k)}:{_encode(v, k)}" for k, v in value.items())
        return "{" + body + "}"
    if isinstance(value, list):
        return "[" + ",".join(_encode(v) for v in value) + "]"
    if isinstance(value, float):
        return _format_number(value, key)
    return json.dumps(value, ensure_ascii=False)


def to_canonical_json(receipt: Receipt) -> str:
    """Serialización canónica: una sola forma de escribir cada ticket.

    Claves siempre presentes y en el orden del esquema, sin espacios,
    importes con dos decimales (el precio unitario admite un tercero)
    y cantidades sin ceros sobrantes.
    Es el texto que el modelo aprende a generar.
    """
    return _encode(receipt.model_dump(mode="json"))


def json_schema() -> dict:
    return Receipt.model_json_schema()


def main() -> None:
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(
        json.dumps(json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"JSON Schema escrito en {SCHEMA_PATH}")


if __name__ == "__main__":
    main()
