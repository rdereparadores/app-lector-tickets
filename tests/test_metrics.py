import pytest

from tickets.metrics import (
    Counts,
    compare,
    edit_distance,
    evaluate,
    extract_json,
    item_counts,
    match_items,
    parse,
    parse_output,
)
from tickets.schema import Item, Receipt, to_canonical_json


def receipt(**changes) -> Receipt:
    base = {
        "merchant": "BAR CENTRAL",
        "date": "2026-12-03",
        "time": "10:51",
        "currency": "EUR",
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


def item(name: str, total: float | None, qty=None, unit_price=None) -> Item:
    return Item(name=name, qty=qty, unit_price=unit_price, total=total)


# --- parse


def test_parse_acepta_el_json_canonico():
    gold = receipt()
    assert parse(to_canonical_json(gold)) == gold


@pytest.mark.parametrize(
    "output",
    [
        "",
        "no es json",
        '{"merchant":"X"}',  # faltan claves
        "[1, 2]",
        to_canonical_json(receipt())[:-1],  # cortado
        to_canonical_json(receipt()).replace('"tip"', '"propina"'),  # clave desconocida
    ],
)
def test_parse_rechaza_lo_que_no_cumple_el_esquema(output):
    assert parse(output) is None


# --- extracción del JSON


@pytest.mark.parametrize(
    "wrapper",
    [
        "```json\n{}\n```",
        "Aquí tienes el ticket:\n{}",
        "{}\n\nEspero que te sirva.",
        "<think>veo un bar {raro}</think>{}",
    ],
)
def test_parse_extrae_el_json_envuelto_en_texto(wrapper):
    gold = receipt()
    parsed, alone = parse_output(wrapper.replace("{}", to_canonical_json(gold)))
    assert parsed == gold
    assert alone is False


def test_parse_output_distingue_el_json_sin_envolver():
    text = to_canonical_json(receipt())
    assert parse_output(text) == (receipt(), True)
    assert parse_output(f"  {text}\n") == (receipt(), True)


def test_extract_json_toma_el_primer_objeto_completo():
    assert extract_json('nada {"a": 1} y luego {"b": 2}') == ({"a": 1}, False)
    assert extract_json('{"a": {"b": "}"}}') == ({"a": {"b": "}"}}, True)
    assert extract_json("sin llaves") is None
    assert extract_json('{"a": 1') is None


def test_parse_no_valida_un_json_envuelto_que_incumple_el_esquema():
    assert parse_output('```json\n{"merchant": "X"}\n```') == (None, False)


# --- compare


def test_compare_null_con_null_no_cuenta():
    assert compare(None, None) == Counts()


def test_compare_acierto():
    assert compare(4.60, 4.6) == Counts(tp=1)


def test_compare_valor_inventado_es_falso_positivo():
    assert compare(None, 1.00) == Counts(fp=1)


def test_compare_valor_omitido_es_falso_negativo():
    assert compare(1.00, None) == Counts(fn=1)


def test_compare_valor_distinto_es_las_dos_cosas():
    assert compare("BAR CENTRAL", "BAR CENTRO") == Counts(fp=1, fn=1)


def test_compare_ignora_espacios_sobrantes_pero_no_mayusculas_ni_acentos():
    assert compare("BAR  CENTRAL", " BAR CENTRAL ") == Counts(tp=1)
    assert compare("BAR CENTRAL", "Bar Central") == Counts(fp=1, fn=1)
    assert compare("CAFETERÍA", "CAFETERIA") == Counts(fp=1, fn=1)


# --- Counts


def test_counts_precision_recall_f1():
    counts = Counts(tp=6, fp=2, fn=4)
    assert counts.precision == pytest.approx(0.75)
    assert counts.recall == pytest.approx(0.6)
    assert counts.f1 == pytest.approx(2 * 0.75 * 0.6 / (0.75 + 0.6))


def test_counts_vacio_da_cero_sin_dividir_por_cero():
    counts = Counts()
    assert (counts.precision, counts.recall, counts.f1) == (0.0, 0.0, 0.0)


# --- líneas


def test_match_items_no_depende_del_orden():
    gold = [item("A", 1.00), item("B", 2.00)]
    pred = [item("B", 2.00), item("A", 1.00)]
    assert len(match_items(gold, pred)) == 2


def test_match_items_exige_nombre_e_importe():
    gold = [item("A", 1.00), item("B", 2.00)]
    pred = [item("A", 1.50), item("C", 2.00)]
    assert match_items(gold, pred) == []


def test_match_items_cada_linea_se_usa_una_vez():
    gold = [item("CAFE", 1.30), item("CAFE", 1.30)]
    assert len(match_items(gold, [item("CAFE", 1.30)])) == 1
    pred = [item("CAFE", 1.30)] * 3
    assert len(match_items(gold, pred)) == 2


def test_item_counts_cuenta_sobrantes_y_omitidas():
    gold = receipt()
    pred = receipt(
        items=[
            {"name": "CAFE CON LECHE", "qty": 2, "unit_price": 1.30, "total": 2.60},
            {"name": "INVENTADA", "qty": None, "unit_price": None, "total": 9.99},
            {"name": "OTRA", "qty": None, "unit_price": None, "total": 1.00},
        ]
    )
    assert item_counts(gold, pred)["items"] == Counts(tp=1, fp=2, fn=1)


def test_item_counts_mide_qty_y_precio_solo_en_las_emparejadas():
    gold = receipt()
    pred = receipt(
        items=[
            {"name": "CAFE CON LECHE", "qty": 3, "unit_price": 1.30, "total": 2.60},
            {"name": "TOSTADA", "qty": 1, "unit_price": None, "total": 2.00},
        ]
    )
    counts = item_counts(gold, pred)
    assert counts["items"] == Counts(tp=2)
    assert counts["qty"] == Counts(tp=1, fp=1, fn=1)
    assert counts["unit_price"] == Counts(tp=1, fn=1)


# --- distancia de edición


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("", "", 0),
        ("abc", "abc", 0),
        ("abc", "", 3),
        ("", "abc", 3),
        ("kitten", "sitting", 3),
        ("1.30", "1.80", 1),
    ],
)
def test_edit_distance(a, b, expected):
    assert edit_distance(a, b) == expected
    assert edit_distance(b, a) == expected


# --- evaluate


def test_evaluate_prediccion_perfecta():
    golds = [receipt(), receipt(merchant=None, tax=None)]
    result = evaluate(golds, [to_canonical_json(g) for g in golds])
    assert result["n"] == 2
    assert result["json_valid"] == 1.0
    assert result["json_strict"] == 1.0
    assert result["field_f1"] == 1.0
    assert result["items_f1"] == 1.0
    assert result["total_exact"] == 1.0
    assert result["anls"] == pytest.approx(1.0)
    assert result["cer"] == 0.0
    assert result["fields"]["discount"]["tp"] == 0  # siempre null: no cuenta


def test_evaluate_salida_invalida_cuenta_como_ticket_vacio():
    gold = receipt()
    result = evaluate([gold], ["lo siento, no veo la imagen"])
    assert result["json_valid"] == 0.0
    assert result["field_f1"] == 0.0
    assert result["items_f1"] == 0.0
    assert result["total_exact"] == 0.0
    assert result["anls"] == 0.0
    assert result["cer"] > 0.9
    # Los 6 campos con valor son falsos negativos; no hay falsos positivos.
    assert sum(c["fn"] for c in result["fields"].values()) == 6
    assert sum(c["fp"] for c in result["fields"].values()) == 0
    assert result["items"]["items"]["fn"] == 2


def test_evaluate_json_envuelto_puntua_pero_no_es_estricto():
    gold = receipt()
    result = evaluate([gold], [f"```json\n{to_canonical_json(gold)}\n```"])
    assert result["json_valid"] == 1.0
    assert result["json_strict"] == 0.0
    assert result["field_f1"] == 1.0
    assert result["cer"] == 0.0


def test_evaluate_todo_null_no_saca_nota():
    gold = receipt()
    empty = receipt(
        merchant=None, date=None, time=None, currency=None, items=[], tax=None, total=None
    )
    result = evaluate([gold], [to_canonical_json(empty)])
    assert result["json_valid"] == 1.0
    assert result["field_f1"] == 0.0


def test_evaluate_agrega_en_micro():
    golds = [receipt(), receipt()]
    wrong = receipt(total=9.99, merchant="OTRO")
    result = evaluate(golds, [to_canonical_json(golds[0]), to_canonical_json(wrong)])
    assert result["json_valid"] == 1.0
    assert result["total_exact"] == 0.5
    assert result["fields"]["total"] == {
        "tp": 1, "fp": 1, "fn": 1, "precision": 0.5, "recall": 0.5, "f1": 0.5,
    }  # fmt: skip
    # 12 campos con valor; fallan 2 (total y merchant del segundo ticket).
    assert result["field_f1"] == pytest.approx(10 / 12)
    assert result["items_f1"] == 1.0
    assert 0 < result["cer"] < 0.05
    assert 0.8 < result["anls"] < 1.0


def test_evaluate_total_exact_ignora_tickets_sin_total():
    golds = [receipt(total=None), receipt()]
    outputs = [to_canonical_json(receipt(total=1.00)), to_canonical_json(receipt())]
    result = evaluate(golds, outputs)
    assert result["total_exact"] == 1.0
    assert result["fields"]["total"]["fp"] == 1


def test_evaluate_anls_da_puntuacion_parcial():
    gold = receipt()
    near = receipt(merchant="BAR CENTRAI")
    far = receipt(merchant="ZZZZZZZZZZZ")
    score_near = evaluate([gold], [to_canonical_json(near)])
    score_far = evaluate([gold], [to_canonical_json(far)])
    # El F1 exacto no distingue los dos fallos; ANLS* sí.
    assert score_near["field_f1"] == score_far["field_f1"]
    assert score_near["anls"] > score_far["anls"]


def test_evaluate_rechaza_listas_descuadradas_o_vacias():
    with pytest.raises(ValueError):
        evaluate([receipt()], [])
    with pytest.raises(ValueError):
        evaluate([], [])
