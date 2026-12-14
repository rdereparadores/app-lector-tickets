import json
from pathlib import Path

import pytest

from tickets.evaluate import (
    PredictionError,
    detail_table,
    load_gold,
    load_outputs,
    main,
    run,
    summary_table,
)
from tickets.schema import Receipt, to_canonical_json


def receipt(merchant: str, total: float) -> Receipt:
    return Receipt.model_validate(
        {
            "merchant": merchant,
            "date": "2026-12-03",
            "time": None,
            "currency": "EUR",
            "items": [{"name": "CAFE", "qty": 2, "unit_price": 1.30, "total": 2.60}],
            "discount": None,
            "tip": None,
            "tax": None,
            "total": total,
            "payment_method": "cash",
        }
    )


GOLD = {"a.jpg": receipt("BAR UNO", 2.60), "b.jpg": receipt("BAR DOS", 5.00)}


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )
    return path


@pytest.fixture
def gold_path(tmp_path: Path) -> Path:
    rows = [{"id": i, "image": i, "target": to_canonical_json(r)} for i, r in GOLD.items()]
    return write_jsonl(tmp_path / "test.jsonl", rows)


def predictions(tmp_path: Path, name: str, outputs: dict[str, str]) -> Path:
    return write_jsonl(tmp_path / name, [{"id": i, "output": o} for i, o in outputs.items()])


def perfect() -> dict[str, str]:
    return {i: to_canonical_json(r) for i, r in GOLD.items()}


# --- carga


def test_load_gold_lee_las_etiquetas_por_id(gold_path):
    assert load_gold(gold_path) == GOLD


def test_load_outputs_ordena_por_los_ids_pedidos_y_admite_claves_extra(tmp_path):
    path = write_jsonl(
        tmp_path / "p.jsonl",
        [{"id": "b.jpg", "output": "B", "seconds": 1.2}, {"id": "a.jpg", "output": "A"}],
    )
    assert load_outputs(path, ["a.jpg", "b.jpg"]) == ["A", "B"]


def test_load_outputs_falla_si_falta_un_ticket(tmp_path):
    path = predictions(tmp_path, "p.jsonl", {"a.jpg": "A"})
    with pytest.raises(PredictionError, match="faltan 1"):
        load_outputs(path, ["a.jpg", "b.jpg"])


def test_load_outputs_falla_si_sobra_un_ticket(tmp_path):
    path = predictions(tmp_path, "p.jsonl", {"a.jpg": "A", "z.jpg": "Z"})
    with pytest.raises(PredictionError, match="sobran 1"):
        load_outputs(path, ["a.jpg"])


def test_load_outputs_falla_con_id_repetido(tmp_path):
    path = write_jsonl(
        tmp_path / "p.jsonl", [{"id": "a.jpg", "output": "A"}, {"id": "a.jpg", "output": "B"}]
    )
    with pytest.raises(PredictionError, match="repetido"):
        load_outputs(path, ["a.jpg"])


@pytest.mark.parametrize("row", [{"id": "a.jpg"}, {"output": "A"}, {"id": "a.jpg", "output": None}])
def test_load_outputs_falla_si_la_linea_esta_incompleta(tmp_path, row):
    path = write_jsonl(tmp_path / "p.jsonl", [row])
    with pytest.raises(PredictionError, match="línea 1"):
        load_outputs(path, ["a.jpg"])


# --- evaluación


def test_run_evalua_cada_fichero_con_su_nombre(tmp_path, gold_path):
    good = predictions(tmp_path, "bueno.jsonl", perfect())
    bad = predictions(tmp_path, "malo.jsonl", {"a.jpg": "", "b.jpg": "no sé"})
    results = run(gold_path, [good, bad])
    assert list(results) == ["bueno", "malo"]
    assert results["bueno"]["field_f1"] == 1.0
    assert results["bueno"]["cer"] == 0.0
    assert results["malo"]["json_valid"] == 0.0
    assert results["malo"]["field_f1"] == 0.0


def test_run_no_depende_del_orden_de_las_predicciones(tmp_path, gold_path):
    reversed_outputs = dict(reversed(perfect().items()))
    path = predictions(tmp_path, "p.jsonl", reversed_outputs)
    assert run(gold_path, [path])["p"]["field_f1"] == 1.0


def test_run_rechaza_dos_ficheros_con_el_mismo_nombre(tmp_path, gold_path):
    first = predictions(tmp_path, "p.jsonl", perfect())
    (tmp_path / "otro").mkdir()
    second = predictions(tmp_path / "otro", "p.jsonl", perfect())
    with pytest.raises(PredictionError, match="se llaman"):
        run(gold_path, [first, second])


# --- tablas


def test_summary_table_una_fila_por_modelo(tmp_path, gold_path):
    half = perfect() | {"b.jpg": ""}
    results = run(
        gold_path,
        [
            predictions(tmp_path, "bueno.jsonl", perfect()),
            predictions(tmp_path, "medio.jsonl", half),
        ],
    )
    lines = summary_table(results).splitlines()
    assert lines[0] == (
        "| Modelo | JSON válido | JSON estricto | F1 campos | F1 líneas | Total exacto | ANLS* | CER |"
    )
    assert lines[2] == "| bueno | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 0.0 |"
    assert lines[3].startswith("| medio | 50.0 | 50.0 | 66.7 | 66.7 | 50.0 | 50.0 | ")
    assert len(lines) == 4


def test_detail_table_lleva_campos_y_lineas(tmp_path, gold_path):
    result = run(gold_path, [predictions(tmp_path, "p.jsonl", perfect())])["p"]
    text = detail_table(result)
    assert "| `merchant` | 2 | 0 | 0 | 100.0 | 100.0 | 100.0 |" in text
    assert "| `tip` | 0 | 0 | 0 | — | — | — |" in text
    assert "| `items` | 2 | 0 | 0 | 100.0 | 100.0 | 100.0 |" in text
    assert "| `unit_price` |" in text


# --- línea de órdenes


def test_main_imprime_la_tabla_y_guarda_el_json(tmp_path, gold_path, capsys):
    path = predictions(tmp_path, "modelo.jsonl", perfect())
    out = tmp_path / "results" / "r.json"
    code = main(["--gold", str(gold_path), "--detail", "--json", str(out), str(path)])
    printed = capsys.readouterr().out
    assert code == 0
    assert "(2 tickets)" in printed
    assert "| modelo | 100.0 | 100.0 |" in printed
    assert "`payment_method`" in printed
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["results"]["modelo"]["n"] == 2
    assert "BAR UNO" not in out.read_text(encoding="utf-8")  # solo cifras


def test_main_devuelve_error_si_las_predicciones_no_cuadran(tmp_path, gold_path, capsys):
    path = predictions(tmp_path, "p.jsonl", {"a.jpg": "A"})
    assert main(["--gold", str(gold_path), str(path)]) == 1
    assert "faltan 1" in capsys.readouterr().err


def test_main_devuelve_error_si_no_existe_el_fichero(tmp_path, gold_path, capsys):
    assert main(["--gold", str(gold_path), str(tmp_path / "nada.jsonl")]) == 1
    assert "Error" in capsys.readouterr().err
