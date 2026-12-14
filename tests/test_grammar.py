import json
from pathlib import Path

import pytest

from tickets.grammar import GRAMMAR_PATH, accepts, build, to_regex
from tickets.schema import Item, Receipt, to_canonical_json

DATASET = Path("dataset")


def receipt(**changes) -> Receipt:
    base = {
        "merchant": "BAR PEPE",
        "date": "2026-12-03",
        "time": "10:51",
        "currency": "EUR",
        "items": [{"name": "CAFE", "qty": 2, "unit_price": 1.3, "total": 2.6}],
        "discount": None,
        "tip": None,
        "tax": 0.24,
        "total": 2.6,
        "payment_method": "cash",
    }
    return Receipt.model_validate(base | changes)


def test_el_fichero_versionado_esta_al_dia():
    assert GRAMMAR_PATH.read_text(encoding="utf-8") == build()


def test_la_gramatica_nombra_todas_las_claves_en_orden():
    root = next(line for line in build().splitlines() if line.startswith("root ::="))
    positions = [root.index(f'\\"{key}\\":') for key in Receipt.model_fields]
    assert positions == sorted(positions)
    item = next(line for line in build().splitlines() if line.startswith("item ::="))
    for key in Item.model_fields:
        assert f'\\"{key}\\":' in item


def test_acepta_un_ticket_normal():
    assert accepts(to_canonical_json(receipt()))


def test_acepta_un_ticket_vacio():
    empty = dict.fromkeys(Receipt.model_fields) | {"items": []}
    assert accepts(to_canonical_json(Receipt.model_validate(empty)))


@pytest.mark.parametrize(
    "item",
    [
        {"name": "TOMATE", "qty": 0.154, "unit_price": 1.914, "total": 0.29},
        {"name": "DTO", "qty": -1, "unit_price": -0.5, "total": -0.5},
        {"name": "SOLO NOMBRE", "qty": None, "unit_price": None, "total": None},
        {"name": 'VINO "RIOJA" 3/4 \\ AÑO\tÇ', "qty": 10, "unit_price": 12, "total": 1234567.5},
    ],
)
def test_acepta_todas_las_formas_de_linea(item):
    assert accepts(to_canonical_json(receipt(items=[item, item])))


def test_acepta_todas_las_formas_de_pago():
    for method in ("cash", "card", "other", None):
        assert accepts(to_canonical_json(receipt(payment_method=method)))


CANONICAL = to_canonical_json(receipt())


@pytest.mark.parametrize(
    "text",
    [
        CANONICAL.replace(":", ": ", 1),  # espacios
        json.dumps(json.loads(CANONICAL), indent=1),  # saltos de línea
        CANONICAL.replace('"total":2.60}', '"total":2.6}'),  # un decimal
        CANONICAL.replace('"qty":2,', '"qty":2.0,'),  # cero sobrante
        CANONICAL.replace('"qty":2,', '"qty":02,'),  # cero a la izquierda
        CANONICAL.replace('"tip":null,', ""),  # falta una clave
        CANONICAL.replace('"tip":null,', '"tip":null,"iva":null,'),  # clave de más
        CANONICAL.replace('"tip":null,"tax":0.24', '"tax":0.24,"tip":null'),  # otro orden
        CANONICAL.replace('"CAFE"', '""'),  # producto sin nombre
        CANONICAL.replace("2026-12-03", "03/12/2026"),
        CANONICAL.replace("2026-12-03", "2026-13-03"),  # mes 13
        CANONICAL.replace("10:51", "25:51"),
        CANONICAL.replace("EUR", "€"),
        CANONICAL.replace('"cash"', '"efectivo"'),
        CANONICAL.replace('"tax":0.24', '"tax":"0.24"'),  # número entre comillas
        CANONICAL.replace('"BAR PEPE"', '"BAR "PEPE""'),  # comillas sin escapar
        CANONICAL + "\n",
        CANONICAL[:-1],  # sin cerrar
        "",
    ],
)
def test_rechaza_lo_que_no_es_canonico(text):
    assert not accepts(text)


def test_todo_lo_que_acepta_valida_contra_el_esquema():
    # Con fecha posible: la gramática deja pasar un 31 de febrero, el esquema no.
    for changes in ({}, {"items": []}, {"merchant": None, "date": None, "time": None}):
        text = to_canonical_json(receipt(**changes))
        assert accepts(text)
        assert to_canonical_json(Receipt.model_validate_json(text)) == text


@pytest.mark.parametrize("name", ["train", "train_gen", "train_cord", "val", "test_synth"])
def test_acepta_todas_las_etiquetas_del_dataset(name):
    path = DATASET / f"{name}.jsonl"
    if not path.exists():
        pytest.skip("dataset/ no está en git: se reconstruye con tickets.dataset")
    pattern = to_regex(build())
    lines = path.read_text(encoding="utf-8").splitlines()
    rejected = [row["id"] for row in map(json.loads, lines) if not pattern.fullmatch(row["target"])]
    assert rejected == []
