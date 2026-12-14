"""Dataset final en JSONL: el entregable de la fase 1.

Reúne lo que producen los demás módulos (etiquetas, particiones, aumento y
CORD) en un fichero por conjunto. Cada línea es un ejemplo::

    {"id": ..., "image": ..., "source": ..., "group": ..., "target": ...}

``image`` es la ruta desde la raíz del proyecto y ``target`` el JSON canónico
del ticket: el texto exacto que el modelo aprende a generar.

Ficheros, en ``dataset/`` (fuera de git: llevan nombres de comercios reales):

- ``train.jsonl``: imágenes propias de entrenamiento.
- ``train_aug.jsonl``: sus copias aumentadas.
- ``train_cord.jsonl``: partición train de CORD.
- ``train_gen.jsonl``: tickets dibujados por código (``tickets.generate``).
- ``val.jsonl``, ``test.jsonl``, ``test_synth.jsonl``.

Los cuatro de train van separados para decidir la mezcla al entrenar.

El dataset no se versiona, pero se reconstruye igual con este código y con
``splits/groups.csv``. ``dataset/manifest.json`` guarda tamaño y huella de
cada fichero para comprobar que dos copias son la misma.

Uso::

    uv run python -m tickets.dataset
"""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from tickets.augment import OUT_CSV as AUGMENTED_CSV
from tickets.augment import OUT_DIR as AUGMENTED_DIR
from tickets.cord import OUT_DIR as CORD_DIR
from tickets.generate import LABELS as GENERATED_LABELS
from tickets.generate import OUT_DIR as GENERATED_DIR
from tickets.inventory import RAW_DIR
from tickets.labels import LABELED_DIR, load_label
from tickets.schema import Receipt, to_canonical_json
from tickets.splits import IMAGES_CSV
from tickets.validate import flags_for

OUT_DIR = Path("dataset")
FILES = ("train", "train_aug", "train_cord", "train_gen", "val", "test", "test_synth")
FIELDS = (
    "merchant", "date", "time", "currency", "discount", "tip", "tax", "total", "payment_method"
)  # fmt: skip


def example(image: Path, source: str, group: str, receipt: Receipt) -> dict:
    return {
        "id": image.as_posix(),
        "image": image.as_posix(),
        "source": source,
        "group": group,
        "target": to_canonical_json(receipt),
    }


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def collect() -> dict[str, list[dict]]:
    """Ejemplos de cada fichero. Falla si falta una imagen o una etiqueta."""
    sets: dict[str, list[dict]] = {name: [] for name in FILES}
    own = _rows(IMAGES_CSV)
    split_of = {row["path"]: row["split"] for row in own}

    def label(relative: str) -> Receipt:
        return load_label(LABELED_DIR / (relative + ".json"))

    for row in own:
        image = RAW_DIR / row["path"]
        sets[row["split"]].append(example(image, row["source"], row["group"], label(row["path"])))

    for row in _rows(AUGMENTED_CSV):
        # Una copia aumentada solo vale si su origen sigue en train.
        if split_of.get(row["source_path"]) != "train":
            raise ValueError(f"Copia aumentada de una imagen que no es de train: {row['path']}")
        image = AUGMENTED_DIR / row["path"]
        sets["train_aug"].append(
            example(image, "augmented", row["group"], label(row["source_path"]))
        )

    for row in _rows(CORD_DIR / "manifest.csv"):
        if row["split"] == "train" and row["status"] == "ok":
            image = CORD_DIR / row["image"]
            name = Path(row["image"]).name + ".json"
            receipt = load_label(CORD_DIR / "labeled" / "train" / name)
            sets["train_cord"].append(example(image, "cord", "cord", receipt))

    with (GENERATED_DIR / GENERATED_LABELS).open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            receipt = Receipt.model_validate_json(row["target"])
            image = GENERATED_DIR / row["image"]
            sets["train_gen"].append(example(image, "generated", "generated", receipt))

    for examples in sets.values():
        for item in examples:
            if not Path(item["image"]).exists():
                raise FileNotFoundError(item["image"])
    return sets


def check_no_leak(sets: dict[str, list[dict]]) -> None:
    """Ningún grupo puede estar a la vez en entrenamiento, validación y test."""
    sides = {
        "train": {e["group"] for name in ("train", "train_aug", "train_gen") for e in sets[name]},
        "val": {e["group"] for e in sets["val"]},
        "test": {e["group"] for name in ("test", "test_synth") for e in sets[name]},
    }
    for first, second in (("train", "val"), ("train", "test"), ("val", "test")):
        shared = sides[first] & sides[second]
        if shared:
            raise ValueError(f"Grupos en {first} y {second}: {sorted(shared)}")
    if any(e["source"] != "original" for e in sets["test"]):
        raise ValueError("En test solo puede haber originales reales")


def stats(examples: list[dict]) -> dict:
    """Resumen de un conjunto, sin nombres de comercio ni otros datos del ticket."""
    receipts = [Receipt.model_validate_json(e["target"]) for e in examples]
    item_counts = [len(r.items) for r in receipts]
    flagged = sum(1 for r in receipts if any(code in ("suma", "linea") for code, _ in flags_for(r)))
    return {
        "examples": len(examples),
        "sources": dict(Counter(e["source"] for e in examples).most_common()),
        "groups": len({e["group"] for e in examples}),
        "items_total": sum(item_counts),
        "items_mean": round(statistics.mean(item_counts), 1) if item_counts else 0,
        "items_median": statistics.median(item_counts) if item_counts else 0,
        "items_max": max(item_counts, default=0),
        "null_pct": {
            field: round(100 * sum(getattr(r, field) is None for r in receipts) / len(receipts))
            for field in FIELDS
        },
        "currencies": dict(Counter(str(r.currency) for r in receipts).most_common()),
        "payments": dict(Counter(str(r.payment_method) for r in receipts).most_common()),
        "arithmetic_flags": flagged,
        "target_chars_mean": round(statistics.mean(len(e["target"]) for e in examples)),
        "target_chars_max": max(len(e["target"]) for e in examples),
    }


def build(out_dir: Path = OUT_DIR) -> dict:
    sets = collect()
    check_no_leak(sets)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, examples in sets.items():
        text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in examples)
        data = text.encode("utf-8")
        (out_dir / f"{name}.jsonl").write_bytes(data)
        manifest[name] = {"sha256": hashlib.sha256(data).hexdigest(), **stats(examples)}
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    manifest = build()
    for name, info in manifest.items():
        print(f"\n== {name}.jsonl  sha256 {info['sha256'][:12]}")
        for key, value in info.items():
            if key != "sha256":
                print(f"  {key}: {value}")
    print(f"\n{(OUT_DIR / 'manifest.json').as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
