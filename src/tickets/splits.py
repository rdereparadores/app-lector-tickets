"""Particiones del dataset: train, validación y test.

La unidad es el **grupo**: un ticket real y las variantes sintéticas generadas
a partir de él comparten plantilla, así que van siempre al mismo lado. Si no,
el modelo vería en entrenamiento casi lo mismo que luego se le pregunta (fuga).
Los grupos de un mismo comercio se mueven juntos por la misma razón.

Particiones:

- ``train``: todo lo de los grupos de entrenamiento.
- ``val``: todo lo de los grupos de validación.
- ``test``: solo los originales reales de los grupos de test. Métrica principal.
- ``test_synth``: las variantes sintéticas de los grupos de test. No entrenan;
  se informan aparte.

El reparto es aleatorio con semilla fija: siempre sale igual.

Uso::

    uv run python -m tickets.splits

Escribe ``splits/groups.csv`` (grupo y partición, versionado) y
``data/splits.csv`` (una fila por imagen, fuera de git).
"""

from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from pathlib import Path

from tickets.inventory import RAW_DIR, source_of
from tickets.labels import all_images, label_path

GROUPS_CSV = Path("splits/groups.csv")
IMAGES_CSV = Path("data/splits.csv")

SEED = 2026
TEST_GROUPS = 10
VAL_GROUPS = 5

# Grupos del mismo comercio: van juntos.
SAME_MERCHANT = [
    ["muestra-01", "muestra-02", "muestra-04"],  # Cafetería Facultad de Derecho
    ["muestra-03", "muestra-externa-01"],  # Mercadona
    ["muestra-externa-05", "muestra-externa-12"],  # Aldi
    ["muestra-externa-21", "muestra-externa-23"],  # Carrefour
]
# Grupos grandes (más de 60 imágenes): a test perderían demasiados datos.
TRAIN_ONLY = {"muestra-01", "muestra-02", "muestra-03", "muestra-04"}


def units(groups: list[str]) -> list[list[str]]:
    """Agrupa los grupos en unidades indivisibles (mismo comercio)."""
    known = set(groups)
    result = [[g for g in unit if g in known] for unit in SAME_MERCHANT]
    result = [unit for unit in result if unit]
    joined = {g for unit in result for g in unit}
    result += [[g] for g in sorted(known - joined)]
    return sorted(result)


def _take(pool: list[list[str]], count: int) -> list[str]:
    """Saca unidades de ``pool`` hasta sumar exactamente ``count`` grupos."""
    taken: list[str] = []
    for unit in list(pool):
        if len(taken) + len(unit) <= count:
            taken += unit
            pool.remove(unit)
        if len(taken) == count:
            return taken
    raise ValueError(f"No hay unidades para sumar {count} grupos")


def assign(groups: list[str], seed: int = SEED) -> dict[str, str]:
    """Partición de cada grupo: ``train``, ``val`` o ``test``."""
    all_units = units(groups)
    pinned = [unit for unit in all_units if TRAIN_ONLY & set(unit)]
    pool = [unit for unit in all_units if unit not in pinned]
    random.Random(seed).shuffle(pool)

    split = {group: "test" for group in _take(pool, TEST_GROUPS)}
    split |= {group: "val" for group in _take(pool, VAL_GROUPS)}
    split |= {group: "train" for unit in pool + pinned for group in unit}
    return dict(sorted(split.items()))


def image_split(group_split: str, source: str) -> str:
    if group_split == "test" and source != "original":
        return "test_synth"
    return group_split


def main() -> int:
    images = [image for image in all_images() if label_path(image).exists()]
    relatives = [image.relative_to(RAW_DIR) for image in images]
    groups = assign(sorted({relative.parts[0] for relative in relatives}))

    GROUPS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with GROUPS_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["group", "split"])
        writer.writerows(groups.items())

    counts: Counter[tuple[str, str]] = Counter()
    with IMAGES_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["path", "group", "source", "split"])
        for relative in relatives:
            group, source = relative.parts[0], source_of(relative)
            split = image_split(groups[group], source)
            kind = "real" if source == "original" else "sintetica"
            counts[split, kind] += 1
            writer.writerow([relative.as_posix(), group, source, split])

    print(f"{'partición':11} {'grupos':>6} {'reales':>6} {'sintéticas':>10}")
    for split in ("train", "val", "test", "test_synth"):
        group_count = sum(1 for s in groups.values() if s == split.removesuffix("_synth"))
        print(
            f"{split:11} {group_count:6} {counts[split, 'real']:6} {counts[split, 'sintetica']:10}"
        )
    print(f"\n{GROUPS_CSV.as_posix()} y {IMAGES_CSV.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
