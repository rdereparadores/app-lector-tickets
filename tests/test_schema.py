import json

import pytest
from pydantic import ValidationError

from tickets.schema import SCHEMA_PATH, Receipt, json_schema, to_canonical_json

# Ticket real: data/raw/muestra-01/original.jpg
MUESTRA_01 = {
    "merchant": "CAFETERIA FACULTAD DE DERECHO",
    "date": "2026-12-03",
    "time": "10:51",
    "currency": "EUR",
    "items": [
        {"name": "CAFE CON LECHE", "qty": 3, "unit_price": 1.30, "total": 3.90},
        {"name": "COLA CAO", "qty": 1, "unit_price": 1.60, "total": 1.60},
        {"name": "COCA COLA ZERO", "qty": 1, "unit_price": 1.80, "total": 1.80},
        {"name": "CAFE CON LECHE", "qty": 1, "unit_price": 1.30, "total": 1.30},
        {"name": "TOSTADA PARISINA", "qty": 2, "unit_price": 2.00, "total": 4.00},
        {"name": "TOSTADA EXTREMEÑA", "qty": 2, "unit_price": 2.00, "total": 4.00},
    ],
    "discount": None,
    "tip": None,
    "tax": 1.51,
    "total": 16.60,
    "payment_method": None,
}


def test_ticket_real_valida():
    receipt = Receipt.model_validate(MUESTRA_01)
    assert receipt.total == 16.60
    assert len(receipt.items) == 6


def test_json_canonico_formato():
    text = to_canonical_json(Receipt.model_validate(MUESTRA_01))
    assert text.startswith('{"merchant":"CAFETERIA FACULTAD DE DERECHO","date":"2026-12-03"')
    assert '{"name":"CAFE CON LECHE","qty":3,"unit_price":1.30,"total":3.90}' in text
    assert '"name":"TOSTADA EXTREMEÑA"' in text  # sin escapar la ñ
    assert text.endswith('"discount":null,"tip":null,"tax":1.51,"total":16.60,"payment_method":null}')
    assert '": ' not in text and ', "' not in text  # sin espacios de relleno


def test_json_canonico_ida_y_vuelta():
    receipt = Receipt.model_validate(MUESTRA_01)
    again = Receipt.model_validate_json(to_canonical_json(receipt))
    assert again == receipt


def test_producto_por_peso():
    item = {"name": "BOLLERIA GRANEL", "qty": 0.154, "unit_price": 7.50, "total": 1.16}
    receipt = Receipt.model_validate({**MUESTRA_01, "items": [item]})
    assert '"qty":0.154,"unit_price":7.50,"total":1.16' in to_canonical_json(receipt)


def test_precio_unitario_con_tres_decimales():
    item = {"name": "HI ENERGY DIESEL", "qty": 20, "unit_price": 1.914, "total": 38.28}
    receipt = Receipt.model_validate({**MUESTRA_01, "items": [item]})
    assert '"qty":20,"unit_price":1.914,"total":38.28' in to_canonical_json(receipt)


def test_linea_de_descuento_negativa():
    item = {"name": "DESCUENTO", "qty": None, "unit_price": None, "total": -2.55}
    receipt = Receipt.model_validate({**MUESTRA_01, "items": [item]})
    assert '"qty":null,"unit_price":null,"total":-2.55' in to_canonical_json(receipt)


@pytest.mark.parametrize(
    "cambio",
    [
        {"date": "03/12/2026"},  # fecha sin normalizar
        {"time": "10:51:00"},  # hora con segundos
        {"currency": "€"},  # símbolo en vez de código ISO
        {"payment_method": "tarjeta"},  # valor fuera de la lista
        {"nif": "00000000T"},  # campo que no existe en el esquema
    ],
)
def test_rechaza_etiquetas_mal_formadas(cambio):
    with pytest.raises(ValidationError):
        Receipt.model_validate({**MUESTRA_01, **cambio})


def test_falta_un_campo():
    incompleto = {k: v for k, v in MUESTRA_01.items() if k != "tip"}
    with pytest.raises(ValidationError):
        Receipt.model_validate(incompleto)


def test_json_schema_exportado_al_dia():
    """Si falla: ejecutar `uv run python -m tickets.schema`."""
    assert json.loads(SCHEMA_PATH.read_text(encoding="utf-8")) == json_schema()
