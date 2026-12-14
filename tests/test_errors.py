import pytest

from tickets.errors import analyze, classify, item_errors, loose, report
from tickets.schema import Item, Receipt, to_canonical_json


def receipt(**changes) -> Receipt:
    base = {
        "merchant": "BAR CENTRAL",
        "date": "2026-12-03",
        "time": "10:51",
        "currency": None,
        "items": [
            {"name": "CAFE CON LECHE", "qty": 2, "unit_price": 1.30, "total": 2.60},
            {"name": "TOSTADA", "qty": 1, "unit_price": 2.00, "total": 2.00},
        ],
        "discount": None,
        "tip": None,
        "tax": 0.42,
        "total": 4.60,
        "payment_method": None,
    }
    return Receipt.model_validate(base | changes)


def item(name: str, total: float) -> Item:
    return Item(name=name, qty=None, unit_price=None, total=total)


def test_loose_quita_mayusculas_acentos_y_puntuacion():
    assert loose("Cafetería  El-Faro, S.L.") == "cafeteriaelfarosl"


@pytest.mark.parametrize(
    ("gold", "pred", "expected"),
    [
        ("BAR CENTRAL", "BAR  CENTRAL", None),
        (4.60, 4.6, None),
        (None, None, None),
        ("BAR CENTRAL", None, "omitido"),
        (None, "EUR", "inventado"),
        ("CAFETERÍA", "Cafeteria", "formato"),
        ("MERCADONA S.A.", "MERCADONA, S.A", "formato"),
        ("EL FARO", "CAFETERIA EL FARO", "de más"),
        ("CAFETERIA EL FARO", "EL FARO", "de menos"),
        ("BAR CENTRAL", "BAR CENTRO", "distinto"),
        (4.60, 4.06, "distinto"),
        ("cash", "card", "distinto"),
    ],
)
def test_classify(gold, pred, expected):
    assert classify(gold, pred) == expected


def test_item_errors_sin_diferencias():
    items = [item("A", 1.00), item("B", 2.00)]
    assert item_errors(items, list(reversed(items))) == []


def test_item_errors_distingue_nombre_importe_omitida_e_inventada():
    gold = [item("CAFÉ SOLO", 1.20), item("TOSTADA", 2.00), item("ZUMO", 3.00), item("PAN", 0.50)]
    pred = [item("CAFE SOLO", 1.20), item("TOSTADA", 2.80), item("ZUMO", 3.00), item("AGUA", 9.99)]
    kinds = [kind for kind, _, _ in item_errors(gold, pred)]
    assert kinds == ["nombre: formato", "importe", "omitida", "inventada"]


def test_item_errors_no_reutiliza_una_linea_sobrante():
    gold = [item("A", 1.00), item("B", 1.00)]
    pred = [item("X", 1.00)]
    kinds = [kind for kind, _, _ in item_errors(gold, pred)]
    assert kinds == ["nombre: distinto", "omitida"]


def test_analyze_cuenta_por_campo_y_tipo():
    gold = receipt()
    pred = receipt(
        merchant="Bar Central",
        currency="EUR",
        tax=None,
        items=[
            {"name": "CAFE CON LECHE", "qty": None, "unit_price": 1.30, "total": 2.60},
            {"name": "TOSTADAS", "qty": 1, "unit_price": 2.00, "total": 2.00},
        ],
    )
    analysis = analyze([gold, gold], [to_canonical_json(pred), "no es json"])
    counts = analysis["counts"]
    assert analysis["n"] == 2
    assert analysis["invalid"] == 1
    assert counts["merchant"] == {"formato": 1}
    assert counts["currency"] == {"inventado": 1}
    assert counts["tax"] == {"omitido": 1}
    assert counts["qty"] == {"omitido": 1}
    assert counts["items"] == {"nombre: de más": 1}
    assert "total" not in counts
    assert analysis["examples"][("merchant", "formato")] == [("BAR CENTRAL", "Bar Central")]


def test_report_incluye_tabla_y_ejemplos():
    gold = receipt()
    pred = receipt(merchant="Bar Central", items=[])
    text = report(analyze([gold], [to_canonical_json(pred)]))
    assert "1 tickets, 0 con salida inválida" in text
    assert "| `merchant` | 1 | 1 |" in text
    assert "| omitida | 2 |" in text
    assert "'BAR CENTRAL'  →  'Bar Central'" in text
    assert "CAFE CON LECHE | 2.0 | 1.3 | 2.6  →  null" in text
