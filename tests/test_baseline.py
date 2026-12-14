import datetime

import pytest

from tickets.baseline import (
    extract,
    find_date,
    find_merchant,
    find_payment,
    find_tax,
    find_time,
    find_total,
    money,
    parse_item,
)
from tickets.schema import Item

# Ticket inventado, con la forma de los de train.
LINES = [
    "BAR CENTRAL",
    "NIF 00000000T",
    "CALLE MAYOR 1",
    "FACTURA SIMPLIFICADA",
    "001-00001 10:51 03/12/2026",
    "Articulo Unid Prec. Total",
    "CAFE CON LECHE 2 1,30 2,60",
    "TOSTADA 2,00 2,00",
    "ZUMO NATURAL 3,10",
    "Base: 7,00 Iva: 10% Total Iva: 0,70",
    "Total Factura: 7,70 Euros",
    "EFECTIVO 10,00",
    "CAMBIO 2,30",
    "GRACIAS POR SU VISITA",
]


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1,30", 1.30), ("1.30", 1.30), ("1.000,00", 1000.0), ("-2,55", -2.55), ("12, 50", 12.5)],
)
def test_money(text, expected):
    assert money(text) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("03/12/2026", datetime.date(2026, 12, 3)),
        ("Fecha: 3-12-26 10:51", datetime.date(2026, 12, 3)),
        ("03.12.2026", datetime.date(2026, 12, 3)),
        ("2026-12-03", datetime.date(2026, 12, 3)),
        ("31/02/2026", None),  # no existe
        ("TEL 927 12 34 56", None),
    ],
)
def test_find_date(line, expected):
    assert find_date([line]) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [("001-74215 10:51", "10:51"), ("9:05:33", "09:05"), ("25:99", None), ("1,30", None)],
)
def test_find_time(line, expected):
    assert find_time([line]) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["BAR CENTRAL", "NIF"], "BAR CENTRAL"),
        (["** BAR CENTRAL **"], "BAR CENTRAL"),
        (["=====", "03/12/2026 10:51", "42,80 EUR", "MERCADONA S.A."], "MERCADONA S.A."),
        (["sS", "BAR"], None),  # menos de cuatro letras
    ],
)
def test_find_merchant(lines, expected):
    assert find_merchant(lines) == expected


def test_find_total_ignora_subtotal_e_impuestos():
    assert find_total(LINES) == (7.70, 10)
    assert find_total(["SUBTOTAL 5,00", "TOTAL IVA 0,50", "Total Iva: 0,50"]) == (None, None)
    assert find_total(["TOTAL"]) == (None, None)  # sin importe
    assert find_total(["TOTAL ALIMENTACION - 4 ART. 7,19"]) == (None, None)


def test_find_total_se_queda_con_el_mayor():
    # La segunda fila es la tabla de impuestos: base y cuota.
    assert find_total(["CAFE 6,64", "TOTAL (€) 6,64", "TOTAL 5,76 0,88"]) == (6.64, 1)
    assert find_total(["Total: 42,09 € Total: 4,21 €", "Total (Impuestos Incl.) 46,30 €"]) == (
        46.30,
        0,
    )


def test_find_total_acepta_otras_palabras_si_no_hay_total():
    assert find_total(["PAN 1,00", "IMPORTE: 1,00"]) == (1.00, 1)
    assert find_total(["A PAGAR 3,50 €"]) == (3.50, 0)


def test_find_tax_por_palabra_clave():
    assert find_tax(LINES) == 0.70
    assert find_tax(["IVA 21% 3,47"]) == 3.47
    assert find_tax(["CUOTA 1,05"]) == 1.05
    assert find_tax(["10% IVA incluido"]) is None


def test_find_tax_elige_la_cuota_que_cuadra_con_el_total():
    # Sin el total, la regla de palabra clave se quedaría con la base.
    lines = ["Impuestos incluidos Base Cuota", "IVA AL 10% 35,45 3,55", "TOTAL 39,00"]
    assert find_tax(lines) == 35.45
    assert find_tax(lines, total=39.00) == 3.55


def test_find_tax_lee_la_fila_que_sigue_a_la_cabecera():
    lines = ["TIPO BASE CUOTA", "10% 7,00 0,70", "TOTAL 7,70"]
    assert find_tax(lines, total=7.70) == 0.70


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["EFECTIVO 10,00"], "cash"),
        (["TARJETA VISA"], "card"),
        (["ENTREGADO 20,00", "VISA 20,00"], "card"),
        (["GRACIAS"], None),
    ],
)
def test_find_payment(lines, expected):
    assert find_payment(lines) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("CAFE CON LECHE 2 1,30 2,60", Item(name="CAFE CON LECHE", qty=2, unit_price=1.30, total=2.60)),
        # Precio igual al importe y sin cantidad: el OCR perdió el «1».
        ("TOSTADA 2,00 2,00", Item(name="TOSTADA", qty=1, unit_price=2.00, total=2.00)),
        ("1,000 ZUMO 3,00 3,00", Item(name="ZUMO", qty=1, unit_price=3.00, total=3.00)),
        ("1 × CAÑA 1,50", Item(name="CAÑA", qty=1, unit_price=None, total=1.50)),
        ("Fruit Bar 1.39 FA", Item(name="Fruit Bar", qty=None, unit_price=None, total=1.39)),
        ("ZUMO NATURAL 3,10", Item(name="ZUMO NATURAL", qty=None, unit_price=None, total=3.10)),
        ("1 GRIEGO NATURAL 1,25", Item(name="GRIEGO NATURAL", qty=1, unit_price=None, total=1.25)),
        ("2 x CAÑA 1,50 3,00 €", Item(name="CAÑA", qty=2, unit_price=1.50, total=3.00)),
        ("DESCUENTO -2,55", Item(name="DESCUENTO", qty=None, unit_price=None, total=-2.55)),
        ("PAN 0,90 B", Item(name="PAN", qty=None, unit_price=None, total=0.90)),
    ],
)
def test_parse_item(line, expected):
    assert parse_item(line) == expected


@pytest.mark.parametrize(
    "line",
    ["Total Factura: 7,70", "Base: 7,00", "IVA 10% 0,70", "CAMBIO 2,30", "GRACIAS", "12,00", ""],
)
def test_parse_item_descarta_lo_que_no_es_producto(line):
    assert parse_item(line) is None


def test_extract_ticket_completo():
    receipt = extract(LINES)
    assert receipt.merchant == "BAR CENTRAL"
    assert receipt.date == datetime.date(2026, 12, 3)
    assert receipt.time == "10:51"
    assert receipt.currency == "EUR"
    assert [item.name for item in receipt.items] == ["CAFE CON LECHE", "TOSTADA", "ZUMO NATURAL"]
    assert receipt.tax == 0.70
    assert receipt.total == 7.70
    assert receipt.payment_method == "cash"
    assert receipt.discount is None
    assert receipt.tip is None


def test_extract_sin_texto_da_un_ticket_vacio():
    receipt = extract([])
    assert receipt.merchant is None
    assert receipt.items == []
    assert receipt.total is None
