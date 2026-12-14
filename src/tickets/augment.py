"""Aumento de datos: copias de las imágenes de ``train`` con otra «foto».

Cada copia simula otra toma del mismo ticket: algo girada, con perspectiva,
otra luz, una sombra, algo de desenfoque, ruido y compresión JPEG. El texto
impreso no cambia, así que la copia usa la **misma etiqueta** que su imagen.

Límites a propósito:

- Solo ``train``. Validación y test miden fotos reales, sin retocar.
- Transformaciones suaves. Si un dígito dejara de leerse, la etiqueta diría
  algo que ya no está en la imagen y el modelo aprendería a inventar.
- Sin volteos ni recortes: darían texto ilegible o tickets incompletos.

Los grupos grandes reciben menos copias que los pequeños, para no agrandar
el peso de los dos comercios que ya dominan ``train``.

Todo es reproducible: la semilla de cada copia sale de su ruta.

Uso::

    uv run python -m tickets.augment

Escribe las copias en ``data/augmented`` y la lista en ``data/augmented.csv``
(las dos fuera de git).
"""

from __future__ import annotations

import csv
import random
import sys
import zlib
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

from tickets.inventory import RAW_DIR
from tickets.splits import IMAGES_CSV, TRAIN_ONLY

OUT_DIR = Path("data/augmented")
OUT_CSV = Path("data/augmented.csv")

COPIES_SMALL_GROUP = 3
COPIES_BIG_GROUP = 1


@dataclass
class Params:
    """Una «foto» distinta. Los rangos están pensados para no dañar el texto."""

    angle: float  # grados de giro
    corners: tuple[float, ...]  # desplazamiento de cada esquina, fracción del lado
    brightness: float
    contrast: float
    color: float
    shadow: float  # 0 = sin sombra; oscurecimiento máximo en un borde
    shadow_angle: int  # 0, 90, 180 o 270
    blur: float  # radio, en milésimas del lado menor
    noise: float  # amplitud del ruido, en niveles de gris
    noise_seed: int
    quality: int  # calidad JPEG


def sample(rng: random.Random) -> Params:
    return Params(
        angle=round(rng.uniform(-4, 4), 2),
        corners=tuple(round(rng.uniform(0, 0.03), 4) for _ in range(8)),
        brightness=round(rng.uniform(0.85, 1.12), 3),
        contrast=round(rng.uniform(0.85, 1.15), 3),
        color=round(rng.uniform(0.8, 1.15), 3),
        shadow=round(rng.uniform(0, 0.25), 3) if rng.random() < 0.5 else 0.0,
        shadow_angle=rng.choice([0, 90, 180, 270]),
        blur=round(rng.uniform(0, 0.6), 3),
        noise=round(rng.uniform(0, 8), 2),
        noise_seed=rng.getrandbits(32),
        quality=rng.randint(70, 92),
    )


def _border_color(image: Image.Image) -> tuple[int, ...]:
    """Color medio del marco de la foto: rellena los huecos al girar."""
    width, height = image.size
    margin = max(2, min(width, height) // 50)
    strips = [
        image.crop((0, 0, width, margin)),
        image.crop((0, height - margin, width, height)),
        image.crop((0, 0, margin, height)),
        image.crop((width - margin, 0, width, height)),
    ]
    means = [ImageStat.Stat(strip).mean for strip in strips]
    return tuple(round(sum(channel) / len(means)) for channel in zip(*means, strict=True))


def apply(image: Image.Image, params: Params) -> Image.Image:
    """Aplica una «foto» a una imagen. No modifica la original."""
    image = ImageOps.exif_transpose(image).convert("RGB")
    width, height = image.size
    fill = _border_color(image)

    # Geometría: giro y perspectiva. Las esquinas se mueven hacia fuera, así
    # que el ticket entero sigue dentro del encuadre.
    image = image.rotate(params.angle, resample=Image.Resampling.BICUBIC, fillcolor=fill)
    c = params.corners
    quad = (
        -c[0] * width, -c[1] * height,  # arriba izquierda
        -c[2] * width, height + c[3] * height,  # abajo izquierda
        width + c[4] * width, height + c[5] * height,  # abajo derecha
        width + c[6] * width, -c[7] * height,  # arriba derecha
    )  # fmt: skip
    image = image.transform(
        (width, height),
        Image.Transform.QUAD,
        quad,
        resample=Image.Resampling.BICUBIC,
        fillcolor=fill,
    )

    # Luz y color.
    image = ImageEnhance.Brightness(image).enhance(params.brightness)
    image = ImageEnhance.Contrast(image).enhance(params.contrast)
    image = ImageEnhance.Color(image).enhance(params.color)
    if params.shadow:
        gradient = Image.linear_gradient("L").rotate(params.shadow_angle).resize((width, height))
        lowest = round(255 * (1 - params.shadow))
        shade = gradient.point(lambda value: lowest + value * (255 - lowest) // 255)
        image = ImageChops.multiply(image, Image.merge("RGB", (shade, shade, shade)))

    # Óptica y sensor.
    if params.blur:
        image = image.filter(ImageFilter.GaussianBlur(params.blur * min(width, height) / 1000))
    if params.noise:
        # Ruido uniforme con semilla propia: ``Image.effect_noise`` no es reproducible.
        raw = random.Random(params.noise_seed).randbytes(width * height)
        noise = Image.frombytes("L", (width, height), raw)
        noise = noise.point(lambda value: round(128 + (value - 128) * params.noise / 128))
        image = ImageChops.add(image, noise.convert("RGB"), scale=1, offset=-128)
    return image


def copies_for(group: str) -> int:
    return COPIES_BIG_GROUP if group in TRAIN_ONLY else COPIES_SMALL_GROUP


def seed_for(path: str, copy: int) -> int:
    return zlib.crc32(f"{path}#{copy}".encode())


def train_rows(images_csv: Path = IMAGES_CSV) -> list[dict[str, str]]:
    with images_csv.open(encoding="utf-8", newline="") as handle:
        return [row for row in csv.DictReader(handle) if row["split"] == "train"]


def main() -> int:
    rows = train_rows()
    per_group: Counter[str] = Counter()
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        fields = ["path", "source_path", "group", *Params.__dataclass_fields__]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            source = Path(row["path"])
            with Image.open(RAW_DIR / source) as original:
                original.load()
            for copy in range(1, copies_for(row["group"]) + 1):
                params = sample(random.Random(seed_for(row["path"], copy)))
                out = source.with_name(f"{source.stem}__aug{copy}.jpg")
                (OUT_DIR / out).parent.mkdir(parents=True, exist_ok=True)
                apply(original, params).save(OUT_DIR / out, quality=params.quality)
                per_group[row["group"]] += 1
                writer.writerow(
                    {
                        "path": out.as_posix(),
                        "source_path": row["path"],
                        "group": row["group"],
                        **asdict(params),
                    }
                )
    total = sum(per_group.values())
    big = sum(count for group, count in per_group.items() if group in TRAIN_ONLY)
    print(f"Imágenes de train: {len(rows)}  copias: {total}  ({big} de grupos grandes)")
    print(f"{OUT_DIR.as_posix()} y {OUT_CSV.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
