from pathlib import Path

import pytest

from tickets.dataset import FILES, check_no_leak, example, stats
from tickets.schema import Receipt, to_canonical_json

RECEIPT = Receipt.model_validate(
    {
        "merchant": "BAR CENTRAL",
        "date": "2026-12-03",
        "time": None,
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
)


def make(group: str, source: str = "gemini") -> dict:
    return example(Path(f"data/raw/{group}/{source}/a.png"), source, group, RECEIPT)


def sets(**examples: list[dict]) -> dict[str, list[dict]]:
    return {name: examples.get(name, []) for name in FILES}


def test_el_ejemplo_lleva_el_json_canonico_como_objetivo():
    item = make("g1")
    assert item["target"] == to_canonical_json(RECEIPT)
    assert item["image"] == "data/raw/g1/gemini/a.png"
    assert Receipt.model_validate_json(item["target"]) == RECEIPT


def test_sin_fuga_pasa():
    check_no_leak(
        sets(
            train=[make("g1")],
            train_aug=[make("g1", "augmented")],
            val=[make("g2")],
            test=[make("g3", "original")],
            test_synth=[make("g3")],
        )
    )


def test_grupo_en_train_y_test_es_fuga():
    with pytest.raises(ValueError, match="g1"):
        check_no_leak(sets(train=[make("g1")], test_synth=[make("g1")]))


def test_copia_aumentada_de_un_grupo_de_validacion_es_fuga():
    with pytest.raises(ValueError, match="g2"):
        check_no_leak(sets(train_aug=[make("g2", "augmented")], val=[make("g2")]))


def test_en_test_solo_originales():
    with pytest.raises(ValueError, match="originales"):
        check_no_leak(sets(test=[make("g3", "chatgpt")]))


def test_estadisticas_sin_datos_del_ticket():
    info = stats([make("g1"), make("g2")])
    assert info["examples"] == 2
    assert info["items_total"] == 4
    assert info["null_pct"]["time"] == 100
    assert info["null_pct"]["merchant"] == 0
    assert info["arithmetic_flags"] == 0
    assert "BAR CENTRAL" not in str(info)
