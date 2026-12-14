from tickets.schema import Receipt
from tickets.validate import flags_for, validate


def receipt(**changes) -> Receipt:
    data = {
        "merchant": "BAR CENTRAL",
        "date": "2026-12-03",
        "time": "10:51",
        "currency": "EUR",
        "items": [
            {"name": "CAFE", "qty": 2, "unit_price": 1.30, "total": 2.60},
            {"name": "TOSTADA", "qty": 1, "unit_price": 2.40, "total": 2.40},
        ],
        "discount": None,
        "tip": None,
        "tax": 0.45,
        "total": 5.00,
        "payment_method": "cash",
    }
    data.update(changes)
    return Receipt.model_validate(data)


def codes(r: Receipt) -> list[str]:
    return [code for code, _ in flags_for(r)]


def test_ticket_que_cuadra_no_tiene_marcas():
    assert flags_for(receipt()) == []


def test_linea_que_no_cuadra():
    items = [{"name": "CAFE", "qty": 2, "unit_price": 1.30, "total": 5.00}]
    assert codes(receipt(items=items)) == ["linea"]


def test_peso_con_redondeo_de_un_centimo_cuadra():
    items = [{"name": "TOMATE", "qty": 0.855, "unit_price": 1.99, "total": 1.70}]
    assert codes(receipt(items=items, total=1.70)) == []


def test_suma_que_no_cuadra():
    assert codes(receipt(total=5.50)) == ["suma"]


def test_descuento_global_restado_del_total():
    assert codes(receipt(discount=1.00, total=4.00)) == []


def test_descuento_impreso_tras_el_total_no_reflejado():
    assert codes(receipt(discount=1.00, total=5.00)) == []


def test_propina_sumada_al_total():
    assert codes(receipt(tip=0.50, total=5.50)) == []


def test_impuesto_sumado_aparte():
    assert codes(receipt(tax=0.40, total=5.40)) == []


def test_descuento_de_linea_negativo_cuenta_en_la_suma():
    items = [
        {"name": "CAFE", "qty": 2, "unit_price": 1.30, "total": 2.60},
        {"name": "DESCUENTO", "qty": None, "unit_price": None, "total": -0.60},
    ]
    assert codes(receipt(items=items, total=2.00)) == []


def test_sin_comprobar_si_falta_un_importe():
    items = [{"name": "CAFE", "qty": 2, "unit_price": 1.30, "total": None}]
    assert codes(receipt(items=items)) == ["sin_comprobar"]
    assert codes(receipt(items=[])) == ["sin_comprobar"]
    assert codes(receipt(total=None)) == ["sin_comprobar"]


def test_impuesto_mayor_que_el_total():
    assert "impuesto" in codes(receipt(tax=5.00))


def test_comercio_o_fecha_nulos():
    assert flags_for(receipt(merchant=None, date=None)) == [("nulo", "merchant"), ("nulo", "date")]


def test_json_invalido_se_marca_como_esquema(tmp_path):
    path = tmp_path / "rota.json"
    path.write_text('{"merchant": "X"}', encoding="utf-8")
    assert [code for _, code, _ in validate([path])] == ["esquema"]
