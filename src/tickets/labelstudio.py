"""Puente con Label Studio para la revisión humana de las etiquetas.

Label Studio no edita bien un JSON anidado, así que cada campo del ticket es
una caja de texto y los productos van en una sola caja, uno por línea::

    nombre | cantidad | precio unitario | importe

Una caja vacía (o un hueco entre barras) significa ``null``.

Uso::

    uv run python -m tickets.labelstudio export            # etiquetas -> tareas
    uv run python -m tickets.labelstudio import <fichero>  # export de LS -> etiquetas

``export`` escribe ``data/review/labelstudio/tasks.json`` y ``config.xml``.
``import`` lee el JSON que exporta Label Studio, valida cada ticket contra el
esquema y reescribe solo las etiquetas revisadas.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from urllib.parse import quote

from pydantic import ValidationError

from tickets.labels import LABELED_DIR, all_images, label_path, load_label
from tickets.schema import Receipt, to_canonical_json
from tickets.validate import FLAGS_PATH

OUT_DIR = Path("data/review/labelstudio")
TEXT_FIELDS = ("merchant", "date", "time", "currency", "discount", "tip", "tax", "total")
NUMBER_FIELDS = ("discount", "tip", "tax", "total")
SEPARATOR = " | "


def _config() -> str:
    boxes = "\n".join(
        f'    <Header value="{name}" size="6"/>\n'
        f'    <TextArea name="{name}" toName="image" rows="1" maxSubmissions="1" editable="true"/>'
        for name in TEXT_FIELDS[:4]
    )
    amounts = "\n".join(
        f'    <Header value="{name}" size="6"/>\n'
        f'    <TextArea name="{name}" toName="image" rows="1" maxSubmissions="1" editable="true"/>'
        for name in NUMBER_FIELDS
    )
    return f"""<View style="display:flex; gap:1em">
  <View style="flex:1; position:sticky; top:0; align-self:flex-start">
    <Image name="image" value="$image" zoom="true" zoomControl="true" rotateControl="true"/>
  </View>
  <View style="flex:1">
    <Text name="flags" value="$flags"/>
{boxes}
    <Header value="items: nombre | cantidad | precio unitario | importe" size="6"/>
    <TextArea name="items" toName="image" rows="14" maxSubmissions="1" editable="true"/>
{amounts}
    <Header value="payment_method" size="6"/>
    <Choices name="payment_method" toName="image" choice="single" showInline="true">
      <Choice value="cash"/><Choice value="card"/><Choice value="other"/>
    </Choices>
  </View>
</View>
"""


def receipt_to_fields(receipt: Receipt) -> dict[str, str | None]:
    """Campos de texto tal como se ven en Label Studio."""
    # Se parte del JSON canónico para que los números lleven el mismo formato.
    data = json.loads(to_canonical_json(receipt), parse_float=str, parse_int=str)
    fields = {name: data[name] for name in TEXT_FIELDS}
    lines = [
        SEPARATOR.join(item[key] or "" for key in ("name", "qty", "unit_price", "total")).rstrip()
        for item in data["items"]
    ]
    fields["items"] = "\n".join(lines) or None
    fields["payment_method"] = data["payment_method"]
    return fields


def _number(text: str) -> float | None:
    text = text.strip()
    return float(text.replace(",", ".")) if text else None


def fields_to_receipt(fields: dict[str, str | None]) -> Receipt:
    """Inversa de ``receipt_to_fields``. Lanza ``ValueError`` si algo no encaja."""
    data: dict = {}
    for name in TEXT_FIELDS:
        text = (fields.get(name) or "").strip()
        if name in NUMBER_FIELDS:
            data[name] = _number(text)
        else:
            data[name] = text or None
    items = []
    for line in (fields.get("items") or "").splitlines():
        if not line.strip():
            continue
        # El nombre puede llevar barras; los tres últimos huecos son los números.
        parts = [part.strip() for part in line.split("|")]
        if len(parts) < 4:
            parts += [""] * (4 - len(parts))
        name = " | ".join(parts[:-3]).strip()
        qty, unit_price, total = (_number(part) for part in parts[-3:])
        items.append({"name": name, "qty": qty, "unit_price": unit_price, "total": total})
    data["items"] = items
    data["payment_method"] = fields.get("payment_method") or None
    return Receipt.model_validate(data)


def _result(fields: dict[str, str | None]) -> list[dict]:
    result = []
    for name, value in fields.items():
        if value is None:
            continue
        if name == "payment_method":
            entry = {"type": "choices", "value": {"choices": [value]}}
        else:
            entry = {"type": "textarea", "value": {"text": [value]}}
        result.append({"from_name": name, "to_name": "image", **entry})
    return result


def _flags() -> dict[str, str]:
    if not FLAGS_PATH.exists():
        return {}
    flags: dict[str, list[str]] = {}
    with FLAGS_PATH.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            flags.setdefault(row["label"], []).append(f"{row['code']}: {row['detail']}")
    return {label: "; ".join(details) for label, details in flags.items()}


def build_tasks() -> list[dict]:
    """Una tarea por imagen etiquetada, con la etiqueta actual como predicción.

    Orden: primero las marcadas por la validación, luego los originales reales
    y al final el resto.
    """
    flags = _flags()
    tasks = []
    for image in all_images():
        path = label_path(image)
        if not path.exists():
            continue
        label = path.relative_to(LABELED_DIR).as_posix()
        relative = path.relative_to(LABELED_DIR).with_suffix("").as_posix()
        task = {
            "data": {
                # Ruta relativa a la raíz de ficheros locales, que es ``data/``.
                "image": "/data/local-files/?d=" + quote("raw/" + relative),
                "label": label,
                "flags": flags.get(label, "Sin marcas"),
            },
            "predictions": [
                {
                    "model_version": "profesor",
                    "result": _result(receipt_to_fields(load_label(path))),
                }
            ],
        }
        is_original = Path(label).name.startswith("original.")
        tasks.append(((label not in flags, not is_original, label), task))
    return [task for _, task in sorted(tasks, key=lambda pair: pair[0])]


def export() -> int:
    tasks = build_tasks()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "tasks.json").write_text(
        json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (OUT_DIR / "config.xml").write_text(_config(), encoding="utf-8")
    print(f"{len(tasks)} tareas en {(OUT_DIR / 'tasks.json').as_posix()}")
    print(f"Plantilla en {(OUT_DIR / 'config.xml').as_posix()}")
    return 0


def _annotation_fields(annotation: dict) -> dict[str, str | None]:
    fields: dict[str, str | None] = {}
    for entry in annotation["result"]:
        value = entry["value"]
        if entry["type"] == "choices":
            fields[entry["from_name"]] = value["choices"][0] if value["choices"] else None
        else:
            fields[entry["from_name"]] = "\n".join(value["text"])
    return fields


def import_export(export_path: Path) -> int:
    """Vuelca a ``data/labeled`` las tareas revisadas de un export de Label Studio."""
    tasks = json.loads(export_path.read_text(encoding="utf-8"))
    reviewed = changed = errors = 0
    for task in tasks:
        annotations = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
        if not annotations:
            continue
        label = task["data"]["label"]
        path = LABELED_DIR / label
        try:
            receipt = fields_to_receipt(_annotation_fields(annotations[-1]))
        except (ValidationError, ValueError) as error:
            errors += 1
            print(f"ERROR {label}: {str(error).splitlines()[0]}")
            continue
        reviewed += 1
        text = to_canonical_json(receipt) + "\n"
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            changed += 1
            print(f"CAMBIA {label}")
            path.write_text(text, encoding="utf-8")
    print(f"{reviewed} revisadas, {changed} cambiadas, {errors} con errores")
    return 1 if errors else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["export"]:
        return export()
    if argv[:1] == ["import"] and len(argv) == 2:
        return import_export(Path(argv[1]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
