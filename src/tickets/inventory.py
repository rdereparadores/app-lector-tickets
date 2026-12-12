"""Inventario del dataset en bruto.

Recorre ``data/raw`` y genera una fila por imagen con su grupo, origen,
resolución y huella. Uso::

    uv run python -m tickets.inventory
"""

from __future__ import annotations

import csv
import hashlib
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from PIL import Image

RAW_DIR = Path("data/raw")
OUT_CSV = Path("data/inventory.csv")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class ImageRecord:
    path: str  # relativa a data/raw
    group: str  # carpeta del ticket de origen, p. ej. "muestra-01"
    source: str  # "original", "chatgpt" o "gemini"
    width: int
    height: int
    size_kb: int
    md5: str


def source_of(relative: Path) -> str:
    """El origen es la subcarpeta; una imagen suelta en el grupo es un original."""
    return relative.parts[1] if len(relative.parts) > 2 else "original"


def scan(raw_dir: Path = RAW_DIR) -> list[ImageRecord]:
    records = []
    for file in sorted(raw_dir.rglob("*")):
        if file.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        relative = file.relative_to(raw_dir)
        with Image.open(file) as image:
            width, height = image.size
        records.append(
            ImageRecord(
                path=relative.as_posix(),
                group=relative.parts[0],
                source=source_of(relative),
                width=width,
                height=height,
                size_kb=file.stat().st_size // 1024,
                md5=hashlib.md5(file.read_bytes()).hexdigest(),
            )
        )
    return records


def duplicates(records: list[ImageRecord]) -> list[list[str]]:
    """Grupos de rutas con contenido idéntico byte a byte."""
    by_hash = defaultdict(list)
    for record in records:
        by_hash[record.md5].append(record.path)
    return [paths for paths in by_hash.values() if len(paths) > 1]


def write_csv(records: list[ImageRecord], out: Path = OUT_CSV) -> None:
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[f.name for f in fields(ImageRecord)])
        writer.writeheader()
        writer.writerows(asdict(record) for record in records)


def main() -> None:
    records = scan()
    write_csv(records)

    print(f"Imágenes: {len(records)}  ->  {OUT_CSV}")
    print("\nPor origen:")
    for source, count in Counter(r.source for r in records).most_common():
        print(f"  {source:10} {count}")

    print("\nPor grupo (original / chatgpt / gemini):")
    per_group = defaultdict(Counter)
    for record in records:
        per_group[record.group][record.source] += 1
    for group, counts in sorted(per_group.items()):
        print(f"  {group:20} {counts['original']:3} {counts['chatgpt']:4} {counts['gemini']:4}")

    print("\nResoluciones más frecuentes:")
    for (width, height), count in Counter((r.width, r.height) for r in records).most_common(8):
        print(f"  {width}x{height}: {count}")

    dupes = duplicates(records)
    print(f"\nDuplicados exactos: {len(dupes)} grupos")
    for paths in dupes:
        print("  " + " == ".join(paths))


if __name__ == "__main__":
    main()
