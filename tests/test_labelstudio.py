import json

import pytest
from pydantic import ValidationError

from tickets import labelstudio
from tickets.labelstudio import fields_to_receipt, receipt_to_fields
from tickets.schema import Receipt, to_canonical_json

DATA = {
    "merchant": "BAR CENTRAL",
    "date": "2026-12-03",
    "time": "10:51",
    "currency": "EUR",
    "items": [
        {"name": "CAFE CON LECHE", "qty": 3, "unit_price": 1.30, "total": 3.90},
        {"name": "GASOLINA 95", "qty": 31.35, "unit_price": 1.914, "total": 60.00},
        {"name": "DESCUENTO", "qty": None, "unit_price": None, "total": -2.55},
        {"name": "PAN", "qty": 1, "unit_price": None, "total": None},
    ],
    "discount": None,
    "tip": None,
    "tax": 1.51,
    "total": 61.35,
    "payment_method": "card",
}


def test_campos_como_se_ven_en_label_studio():
    fields = receipt_to_fields(Receipt.model_validate(DATA))
    assert fields["total"] == "61.35"
    assert fields["discount"] is None
    assert fields["items"].splitlines() == [
        "CAFE CON LECHE | 3 | 1.30 | 3.90",
        "GASOLINA 95 | 31.35 | 1.914 | 60.00",
        "DESCUENTO |  |  | -2.55",
        "PAN | 1 |  |",
    ]


def test_ida_y_vuelta_conserva_el_json_canonico():
    receipt = Receipt.model_validate(DATA)
    back = fields_to_receipt(receipt_to_fields(receipt))
    assert to_canonical_json(back) == to_canonical_json(receipt)


def test_ticket_vacio_ida_y_vuelta():
    empty = Receipt.model_validate({**dict.fromkeys(DATA), "items": []})
    assert fields_to_receipt(receipt_to_fields(empty)) == empty


def test_edicion_humana_con_coma_decimal_y_barra_en_el_nombre():
    fields = receipt_to_fields(Receipt.model_validate(DATA))
    fields["total"] = " 61,35 "
    fields["items"] = "MENU A | B | 2 | 6,50 | 13,00\n\n"
    receipt = fields_to_receipt(fields)
    assert receipt.total == 61.35
    assert receipt.items[0].model_dump() == {
        "name": "MENU A | B",
        "qty": 2,
        "unit_price": 6.5,
        "total": 13.0,
    }


def test_campo_invalido_no_pasa():
    fields = receipt_to_fields(Receipt.model_validate(DATA))
    with pytest.raises(ValidationError):
        fields_to_receipt({**fields, "time": "10.51"})
    with pytest.raises(ValueError):
        fields_to_receipt({**fields, "total": "abc"})


def test_import_solo_reescribe_las_tareas_revisadas(tmp_path, monkeypatch):
    labeled = tmp_path / "labeled"
    labeled.mkdir()
    monkeypatch.setattr(labelstudio, "LABELED_DIR", labeled)
    original = to_canonical_json(Receipt.model_validate(DATA)) + "\n"
    for name in ("a.png.json", "b.png.json"):
        (labeled / name).write_text(original, encoding="utf-8")

    fields = receipt_to_fields(Receipt.model_validate(DATA))
    fields["merchant"] = "BAR NUEVO"
    result = labelstudio._result(fields)
    export = [
        {"data": {"label": "a.png.json"}, "annotations": [{"result": result}]},
        {"data": {"label": "b.png.json"}, "annotations": []},
    ]
    export_path = tmp_path / "export.json"
    export_path.write_text(json.dumps(export), encoding="utf-8")

    assert labelstudio.import_export(export_path) == 0
    assert '"merchant":"BAR NUEVO"' in (labeled / "a.png.json").read_text(encoding="utf-8")
    assert (labeled / "b.png.json").read_text(encoding="utf-8") == original
