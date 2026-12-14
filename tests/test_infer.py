import base64
from pathlib import Path

import pytest

from tickets import chat, grammar
from tickets.infer import (
    MODELS,
    PROMPT,
    build_request,
    exported,
    image_url,
    output_path,
    server_command,
    server_env,
)
from tickets.schema import Receipt, json_schema


@pytest.fixture
def image(tmp_path: Path) -> Path:
    path = tmp_path / "ticket.jpg"
    path.write_bytes(b"\xff\xd8 no es una foto de verdad")
    return path


def test_los_tres_modelos_del_plan_estan_registrados():
    assert sorted(MODELS) == ["qwen3.5-0.8b", "qwen3.5-2b", "visionpsy2-850m"]
    for name, model in MODELS.items():
        assert model.name == name
        assert model.folder == Path("models") / name
        assert len(model.revision) == 40  # revisión fija, no una rama
        assert model.weights.endswith(".gguf")
        assert model.mmproj.startswith("mmproj")


def test_el_prompt_nombra_todas_las_claves_del_esquema():
    for key in Receipt.model_fields:
        assert f'"{key}"' in PROMPT
    for key in ("name", "qty", "unit_price"):
        assert f'"{key}"' in PROMPT


def test_image_url_codifica_la_imagen(image, tmp_path):
    url = image_url(image)
    assert url.startswith("data:image/jpeg;base64,")
    assert base64.b64decode(url.split(",", 1)[1]) == image.read_bytes()
    png = tmp_path / "a.PNG"
    png.write_bytes(b"x")
    assert image_url(png).startswith("data:image/png;base64,")


def test_build_request_modo_libre(image):
    body = build_request(image, grammar=False)
    assert body["temperature"] == 0
    assert "response_format" not in body
    kinds = [part["type"] for part in body["messages"][0]["content"]]
    assert kinds == ["image_url", "text"]
    assert body["messages"][0]["content"][1]["text"] == PROMPT


def test_build_request_con_gramatica_envia_el_esquema(image):
    body = build_request(image, grammar=True)
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["schema"] == json_schema()


def test_server_command_carga_modelo_y_proyector_y_apaga_el_razonamiento():
    command = server_command(MODELS["visionpsy2-850m"], port=1234)
    assert command[command.index("--model") + 1].endswith("VisionPsy2-850M-q8_0.gguf")
    assert command[command.index("--mmproj") + 1].endswith("mmproj-VisionPsy2-850M-q8.gguf")
    assert command[command.index("--chat-template-kwargs") + 1] == '{"enable_thinking":false}'
    assert command[command.index("--port") + 1] == "1234"
    assert command[command.index("--host") + 1] == "127.0.0.1"


def test_output_path_distingue_el_modo():
    model = MODELS["qwen3.5-2b"]
    assert output_path(model, "val", False) == Path("predictions/val/qwen3.5-2b.jsonl")
    assert output_path(model, "val", True) == Path("predictions/val/qwen3.5-2b_grammar.jsonl")


def test_server_env_pone_las_bibliotecas_de_cuda_en_el_path(tmp_path, monkeypatch):
    monkeypatch.setenv("LLAMA_CUDA_DIR", str(tmp_path))
    assert server_env()["PATH"].startswith(str(tmp_path))


def test_server_env_no_toca_el_path_si_la_carpeta_no_existe(tmp_path, monkeypatch):
    monkeypatch.setenv("LLAMA_CUDA_DIR", str(tmp_path / "no-existe"))
    monkeypatch.setenv("PATH", "original")
    assert server_env()["PATH"] == "original"


def test_exported_apunta_a_la_carpeta_de_exportacion():
    model = exported("mi-run", "Q4_K_M")
    assert model.finetuned
    assert model.folder == Path("models/export/mi-run")
    assert model.weights == "mi-run-Q4_K_M.gguf"
    assert model.mmproj == "mmproj-mi-run-q8_0.gguf"
    assert output_path(model, "val", True) == Path(
        "predictions/val/mi-run_Q4_K_M_mm-q8_0_grammar.jsonl"
    )
    command = server_command(model)
    assert Path(command[command.index("--model") + 1]) == model.folder / model.weights


def test_build_request_de_un_modelo_afinado(tmp_path):
    from PIL import Image

    photo = tmp_path / "ticket.jpg"
    Image.new("RGB", (3000, 1500), "white").save(photo)
    body = build_request(photo, grammar=True, finetuned=True)
    image_part, text_part = body["messages"][0]["content"]
    assert text_part["text"] == chat.INSTRUCTION  # la instrucción del entrenamiento
    assert body["grammar"] == grammar.build()  # la gramática estricta, no el esquema
    assert "response_format" not in body
    data = base64.b64decode(image_part["image_url"]["url"].split(",", 1)[1])
    import io

    assert Image.open(io.BytesIO(data)).size == (chat.MAX_SIDE, chat.MAX_SIDE // 2)


def test_build_request_de_un_modelo_afinado_sin_gramatica(image, tmp_path):
    from PIL import Image

    photo = tmp_path / "ticket.png"
    Image.new("RGB", (40, 80), "white").save(photo)
    body = build_request(photo, grammar=False, finetuned=True)
    assert "grammar" not in body and "response_format" not in body
