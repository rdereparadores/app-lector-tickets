import pytest

from tickets.cord import Unmappable, parse_money, parse_quantity, to_receipt


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("17500", 17500),
        ("60.000", 60000),
        ("28,000", 28000),
        ("1,213,000", 1213000),
        ("@11000", 11000),
        ("@120,000", 120000),
        ("Rp 39.600", 39600),
        ("Rp.111,000", 111000),
        ("-60.000", -60000),
        ("(0)", 0),
        ("17,850.00", 17850),
        ("60.000,50", 60000.5),
        ("909", 909),
    ],
)
def test_importes_impresos(text, value):
    assert parse_money(text) == value


@pytest.mark.parametrize("text", ["100%", "0%", "Cap Cay", "", "1.2.3"])
def test_importes_que_no_lo_son(text):
    with pytest.raises(ValueError):
        parse_money(text)


@pytest.mark.parametrize(
    ("text", "value"),
    [("2", 2), ("1X", 1), ("x3", 3), ("2.00", 2), ("1.00xITEMs", 1), ("0,5", 0.5), ("2 pcs", 2)],
)
def test_cantidades(text, value):
    assert parse_quantity(text) == value


def test_ticket_con_un_solo_producto_y_sublinea_con_importe():
    receipt = to_receipt(
        {
            "menu": {
                "nm": "JASMINE MT ( L )",
                "cnt": "1",
                "price": "24,000",
                "sub": {"nm": "COCONUT JELLY ( L )", "price": "4,000"},
            },
            "sub_total": {"subtotal_price": "28,000"},
            "total": {"total_price": "28,000", "cashprice": "100,000", "changeprice": "72,000"},
        }
    )
    assert [(item.name, item.qty, item.total) for item in receipt.items] == [
        ("JASMINE MT ( L )", 1, 24000),
        ("COCONUT JELLY ( L )", None, 4000),
    ]
    assert receipt.total == 28000
    assert receipt.payment_method == "cash"
    assert receipt.merchant is None and receipt.date is None and receipt.currency is None


def test_pie_con_descuento_servicio_e_impuestos():
    receipt = to_receipt(
        {
            "menu": [{"nm": ["NASI", "GORENG"], "cnt": "2", "unitprice": "@25,000", "price": "50,000"}],
            "sub_total": {
                "discount_price": "-5,000",
                "service_price": "2,250",
                "tax_price": ["4,500", "500"],
            },
            "total": {"total_price": "52,250", "creditcardprice": "52,250"},
        }
    )
    assert receipt.items[0].name == "NASI GORENG"
    assert receipt.items[0].unit_price == 25000
    assert (receipt.discount, receipt.tip, receipt.tax) == (5000, 2250, 5000)
    assert receipt.payment_method == "card"


def test_sublinea_sin_importe_no_es_producto():
    receipt = to_receipt({"menu": {"nm": "TEH", "price": "5,000", "sub": [{"nm": "Ice"}]}})
    assert len(receipt.items) == 1
    assert receipt.total is None and receipt.payment_method is None


def test_efectivo_y_tarjeta_es_other():
    total = {"total_price": "9,000", "cashprice": "4,000", "creditcardprice": "5,000"}
    assert to_receipt({"menu": {"nm": "A", "price": "9,000"}, "total": total}).payment_method == "other"


@pytest.mark.parametrize(
    ("parse", "reason"),
    [
        ({"total": {"total_price": "1"}}, "sin productos"),
        ({"menu": {"price": "1,000"}}, "producto sin nombre"),
        ({"menu": {"nm": "A", "price": "100%"}}, "importe ilegible"),
        ({"menu": {"nm": "A", "price": ["1", "2"]}}, "importe repetido"),
        ({"menu": {"nm": "A", "price": "1", "discountprice": "-1"}}, "descuento de línea"),
        ({"menu": {"nm": "A", "price": "1"}, "void_menu": {"nm": "B"}}, "línea anulada"),
        ({"menu": {"nm": "A", "cnt": "dua", "price": "1"}}, "cantidad ilegible"),
    ],
)
def test_lo_que_no_se_traduce_con_fidelidad_se_excluye(parse, reason):
    with pytest.raises(Unmappable, match=reason):
        to_receipt(parse)
