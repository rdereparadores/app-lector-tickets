"""Etiquetas: un fichero JSON por imagen, en ``data/labeled``.

La etiqueta de ``data/raw/<grupo>/<origen>/foto.png`` vive en
``data/labeled/<grupo>/<origen>/foto.png.json``. Un fichero por imagen permite
que varios anotadores trabajen a la vez sin pisarse.

Uso::

    uv run python -m tickets.labels status          # cuántas faltan
    uv run python -m tickets.labels pending         # rutas sin etiquetar
    uv run python -m tickets.labels check [rutas]   # valida y normaliza
"""

from __future__ import annotations

import sys
from pathlib import Path

from pydantic import ValidationError

from tickets.inventory import IMAGE_SUFFIXES, RAW_DIR
from tickets.schema import Receipt, to_canonical_json

LABELED_DIR = Path("data/labeled")


def label_path(image: Path) -> Path:
    """Ruta de la etiqueta que corresponde a una imagen de ``data/raw``."""
    relative = image.relative_to(RAW_DIR)
    return LABELED_DIR / relative.parent / (relative.name + ".json")


def all_images() -> list[Path]:
    return sorted(p for p in RAW_DIR.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES)


def pending_images() -> list[Path]:
    return [image for image in all_images() if not label_path(image).exists()]


def load_label(path: Path) -> Receipt:
    return Receipt.model_validate_json(path.read_text(encoding="utf-8"))


def check(paths: list[Path]) -> int:
    """Valida cada etiqueta contra el esquema y la reescribe en forma canónica.

    Devuelve el número de etiquetas inválidas.
    """
    errors = 0
    for path in paths:
        try:
            receipt = load_label(path)
        except ValidationError as error:
            errors += 1
            print(f"ERROR {path.as_posix()}")
            for detail in error.errors():
                where = ".".join(str(part) for part in detail["loc"])
                print(f"    {where}: {detail['msg']}")
            continue
        path.write_text(to_canonical_json(receipt) + "\n", encoding="utf-8")
    print(f"{len(paths) - errors} válidas, {errors} con errores")
    return errors


def main(argv: list[str]) -> int:
    command = argv[0] if argv else "status"
    if command == "status":
        total, pending = len(all_images()), len(pending_images())
        print(f"Imágenes: {total}  etiquetadas: {total - pending}  pendientes: {pending}")
        return 0
    if command == "pending":
        for image in pending_images():
            print(image.as_posix())
        return 0
    if command == "check":
        paths = [Path(p) for p in argv[1:]] or sorted(LABELED_DIR.rglob("*.json"))
        return 1 if check(paths) else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
