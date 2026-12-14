import json
from pathlib import Path

import pytest
from PIL import Image

from tickets.chat import (
    INSTRUCTION,
    Conversations,
    load_image,
    read_rows,
    sample_rows,
    to_messages,
)

TARGET = '{"merchant":"BAR CENTRAL","total":4.60}'


def save_image(path: Path, size: tuple[int, int], mode: str = "RGB", exif: bytes = b"") -> Path:
    Image.new(mode, size, "white").save(path, exif=exif)
    return path


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    for split, count in (("train", 3), ("train_aug", 2)):
        rows = []
        for number in range(count):
            image = save_image(tmp_path / f"{split}{number}.png", (40, 20))
            rows.append({"id": image.name, "image": image.name, "target": f"{TARGET}{number}"})
        (tmp_path / f"{split}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
        )
    return tmp_path


def test_read_rows_concatena_los_conjuntos_en_orden(dataset):
    rows = read_rows("train", "train_aug", dataset_dir=dataset)
    assert [row["id"] for row in rows] == [
        "train0.png", "train1.png", "train2.png", "train_aug0.png", "train_aug1.png",
    ]  # fmt: skip


def test_sample_rows_es_reproducible_y_no_repite():
    rows = [{"id": number} for number in range(100)]
    first = sample_rows(rows, 10, seed=1)
    assert first == sample_rows(rows, 10, seed=1)
    assert first != sample_rows(rows, 10, seed=2)
    assert len({row["id"] for row in first}) == 10


def test_sample_rows_devuelve_todo_si_se_pide_de_mas():
    rows = [{"id": 1}, {"id": 2}]
    assert sample_rows(rows, 5) == rows
    assert sample_rows(rows, 0) == []


def test_load_image_reduce_el_lado_largo_y_conserva_la_proporcion(tmp_path):
    image = load_image(save_image(tmp_path / "a.png", (3000, 1500)), max_side=1000)
    assert image.size == (1000, 500)
    tall = load_image(save_image(tmp_path / "b.png", (500, 2000)), max_side=1000)
    assert tall.size == (250, 1000)


def test_load_image_no_amplia_las_pequenas(tmp_path):
    assert load_image(save_image(tmp_path / "a.png", (300, 200)), max_side=1000).size == (300, 200)


def test_load_image_convierte_a_rgb(tmp_path):
    assert load_image(save_image(tmp_path / "a.png", (10, 10), mode="RGBA")).mode == "RGB"
    assert load_image(save_image(tmp_path / "b.png", (10, 10), mode="L")).mode == "RGB"


def test_load_image_aplica_el_giro_de_los_metadatos(tmp_path):
    exif = Image.Exif()
    exif[0x0112] = 6  # orientación: girar 90 grados
    path = save_image(tmp_path / "a.jpg", (40, 20), exif=exif.tobytes())
    assert load_image(path).size == (20, 40)


def test_to_messages_tiene_el_formato_de_unsloth():
    image = Image.new("RGB", (10, 10))
    sample = to_messages(image, TARGET)
    user, assistant = sample["messages"]
    assert user["role"] == "user"
    assert user["content"] == [
        {"type": "image", "image": image},
        {"type": "text", "text": INSTRUCTION},
    ]
    assert assistant == {"role": "assistant", "content": [{"type": "text", "text": TARGET}]}


def test_to_messages_sin_respuesta_para_inferencia():
    sample = to_messages(Image.new("RGB", (10, 10)))
    assert [message["role"] for message in sample["messages"]] == ["user"]


def test_conversations_se_comporta_como_una_lista(dataset):
    rows = read_rows("train", dataset_dir=dataset)
    samples = Conversations(rows, max_side=20, root=dataset)
    assert len(samples) == 3
    first = samples[0]
    assert first["messages"][1]["content"][0]["text"] == f"{TARGET}0"
    assert first["messages"][0]["content"][0]["image"].size == (20, 10)
    assert samples[-1]["messages"][1]["content"][0]["text"] == f"{TARGET}2"
    assert len(samples[1:]) == 2
    assert len(list(samples)) == 3
    with pytest.raises(IndexError):
        samples[3]
    # El entrenador de Unsloth exige una lista.
    assert isinstance(samples, list)
