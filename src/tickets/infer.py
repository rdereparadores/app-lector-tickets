"""Inferencia con llama.cpp: de imágenes a predicciones.

Arranca ``llama-server`` con un modelo GGUF y su proyector de visión
(``mmproj``), le envía cada ticket de un conjunto y guarda las respuestas con
el formato de ``tickets.evaluate``. Es el mismo motor que irá en el móvil.

Dos modos por modelo:

- **Libre**: el modelo escribe lo que quiera. Mide si sabe dar el formato.
- **Con gramática** (``--grammar``): llama.cpp convierte el JSON Schema del
  ticket en una gramática y solo deja generar texto que la cumpla. La salida
  es siempre un JSON válido; lo que se mide es si su contenido es correcto.

Los modelos se buscan en ``models/<nombre>/`` (fuera de git). El binario de
``llama-server`` se toma de la variable ``LLAMA_SERVER`` o, si no existe, de
la instalación de Unsloth Studio. Para usar la GPU necesita las bibliotecas
de CUDA: se añaden al ``PATH`` desde ``LLAMA_CUDA_DIR`` o, si no existe, desde
el PyTorch de Unsloth Studio. Sin ellas el servidor funciona, pero en CPU y
unas diez veces más lento; por eso el script se para si no ve ninguna GPU.

Salida: ``predictions/<conjunto>/<nombre>.jsonl``, con sufijo ``_grammar`` en
el modo con gramática. Cada línea lleva además los segundos que tardó.

Uso::

    uv run python -m tickets.infer visionpsy2-850m val test
    uv run python -m tickets.infer visionpsy2-850m val test --grammar

Un modelo afinado y exportado con ``scripts/export_gguf.py`` se elige por el
nombre de su entrenamiento y su cuantización. Se le pregunta como en el
entrenamiento (instrucción corta, imagen reducida) y la gramática es la
estricta de ``tickets.grammar``::

    uv run python -m tickets.infer visionpsy2-850m-lr5e-4 val --quant Q4_K_M --grammar
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from tickets import chat
from tickets import grammar as gbnf
from tickets.evaluate import read_jsonl
from tickets.schema import json_schema

MODELS_DIR = Path("models")
DATASET_DIR = Path("dataset")
PREDICTIONS_DIR = Path("predictions")
DEFAULT_SERVER = Path.home() / ".unsloth/llama.cpp/build/bin/Release/llama-server.exe"
DEFAULT_CUDA_DIR = Path.home() / ".unsloth/studio/unsloth_studio/Lib/site-packages/torch/lib"
PORT = 8089
CONTEXT = 24576  # tokens: una foto grande ocupa unos 4000 y la respuesta, hasta 2048
MAX_TOKENS = 2048  # la etiqueta más larga del dataset ronda los 1000


@dataclass(frozen=True)
class Model:
    """Un modelo GGUF: de dónde salió y qué ficheros usa."""

    name: str
    repo: str
    revision: str
    weights: str
    mmproj: str
    finetuned: bool = False  # afinado por nosotros: se le pregunta como en el entrenamiento
    directory: Path | None = None

    @property
    def folder(self) -> Path:
        return self.directory or MODELS_DIR / self.name


MODELS = {
    model.name: model
    for model in (
        Model(
            "visionpsy2-850m",
            "qvac/VisionPsy2-850M-GGUF",
            "b5bc085688ccfa7000829ebfdc23dee970940b05",
            "VisionPsy2-850M-q8_0.gguf",
            "mmproj-VisionPsy2-850M-q8.gguf",
        ),
        Model(
            "qwen3.5-0.8b",
            "unsloth/Qwen3.5-0.8B-GGUF",
            "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0",
            "Qwen3.5-0.8B-Q8_0.gguf",
            "mmproj-F16.gguf",
        ),
        Model(
            "qwen3.5-2b",
            "unsloth/Qwen3.5-2B-GGUF",
            "f6d5376be1edb4d416d56da11e5397a961aca8ae",
            "Qwen3.5-2B-Q8_0.gguf",
            "mmproj-F16.gguf",
        ),
    )
}

# Instrucción zero-shot. Un modelo sin afinar no conoce el esquema: hay que
# describírselo. Va en inglés, el idioma principal de estos modelos.
PROMPT = """Extract the data printed on this receipt as a single JSON object. \
Output only the JSON, with exactly these keys in this order:

{"merchant": string or null,
 "date": "YYYY-MM-DD" or null,
 "time": "HH:MM" or null,
 "currency": ISO 4217 code such as "EUR", or null,
 "items": [{"name": string, "qty": number or null, "unit_price": number or null, \
"total": number or null}],
 "discount": number or null,
 "tip": number or null,
 "tax": number or null,
 "total": number or null,
 "payment_method": "cash", "card", "other" or null}

Rules:
- Copy text exactly as printed. Do not translate or correct it.
- Use null for anything that is not printed or not readable. Do not guess or calculate.
- Numbers use a dot as decimal separator: 1,30 becomes 1.30.
- "items" lists every product line in printed order; "total" of an item is its line amount.
- "tax" is the sum of the printed tax amounts. "total" is the final amount charged."""


def exported(run: str, quant: str, mmproj: str = "q8_0") -> Model:
    """Un modelo afinado que exportó ``scripts/export_gguf.py``, en una cuantización."""
    return Model(
        name=f"{run}_{quant}_mm-{mmproj}",
        repo="",
        revision="",
        weights=f"{run}-{quant}.gguf",
        mmproj=f"mmproj-{run}-{mmproj}.gguf",
        finetuned=True,
        directory=MODELS_DIR / "export" / run,
    )


def server_path() -> Path:
    return Path(os.environ.get("LLAMA_SERVER", DEFAULT_SERVER))


def server_env() -> dict[str, str]:
    """Entorno del servidor, con las bibliotecas de CUDA en el ``PATH``."""
    env = dict(os.environ)
    cuda_dir = Path(os.environ.get("LLAMA_CUDA_DIR", DEFAULT_CUDA_DIR))
    if cuda_dir.is_dir():
        env["PATH"] = str(cuda_dir) + os.pathsep + env.get("PATH", "")
    return env


def has_gpu() -> bool:
    """¿Ve ``llama-server`` alguna GPU?"""
    result = subprocess.run(
        [str(server_path()), "--list-devices"],
        check=False, env=server_env(), capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    return "CUDA" in result.stdout + result.stderr


def server_command(model: Model, port: int = PORT) -> list[str]:
    """Orden de arranque de ``llama-server`` para un modelo."""
    return [
        str(server_path()),
        "--model", str(model.folder / model.weights),
        "--mmproj", str(model.folder / model.mmproj),
        "--ctx-size", str(CONTEXT),
        "--gpu-layers", "99",  # todas las capas en la GPU
        "--jinja",  # plantilla de chat incluida en el GGUF
        # Sin esto, estos modelos «piensan» antes de responder y la respuesta llega vacía.
        "--chat-template-kwargs", '{"enable_thinking":false}',
        # Rango de tamaño de imagen que recomienda el fabricante de VisionPsy2.
        "--image-min-tokens", "64",
        "--image-max-tokens", "16384",
        "--parallel", "1",
        "--host", "127.0.0.1",
        "--port", str(port),
    ]  # fmt: skip


def image_url(path: Path) -> str:
    """La imagen como URL ``data:``, que es como la acepta el servidor."""
    kind = "png" if path.suffix.lower() == ".png" else "jpeg"
    return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def training_image_url(path: Path) -> str:
    """La imagen tal como la vio el modelo al entrenar: derecha y reducida."""
    buffer = io.BytesIO()
    chat.load_image(path).save(buffer, "PNG")  # PNG no pierde nada al guardar
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def build_request(image: Path, grammar: bool, finetuned: bool = False) -> dict:
    """Cuerpo de la petición de chat para un ticket."""
    url = training_image_url(image) if finetuned else image_url(image)
    body = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": chat.INSTRUCTION if finetuned else PROMPT},
                ],
            }
        ],
        "temperature": 0,  # decodificación voraz: misma entrada, misma salida
        "max_tokens": MAX_TOKENS,
    }
    if grammar and finetuned:
        # Gramática estricta: solo el JSON canónico que el modelo aprendió.
        body["grammar"] = gbnf.build()
    elif grammar:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "receipt", "schema": json_schema(), "strict": True},
        }
    return body


def post(url: str, body: dict, timeout: float = 600) -> dict:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def wait_until_ready(process: subprocess.Popen, port: int, timeout: float = 180) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"llama-server terminó con código {process.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(1)
    raise RuntimeError("llama-server no respondió a tiempo")


def output_path(model: Model, split: str, grammar: bool) -> Path:
    suffix = "_grammar" if grammar else ""
    return PREDICTIONS_DIR / split / f"{model.name}{suffix}.jsonl"


def predict(model: Model, split: str, grammar: bool, port: int = PORT) -> Path:
    """Predicciones de un conjunto con el servidor ya arrancado."""
    out = output_path(model, split, grammar)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = read_jsonl(DATASET_DIR / f"{split}.jsonl")
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for number, row in enumerate(rows, start=1):
            start = time.time()
            try:
                answer = post(url, build_request(Path(row["image"]), grammar, model.finetuned))
                choice = answer["choices"][0]
                output = choice["message"].get("content") or ""
                extra = {
                    "finish": choice.get("finish_reason"),
                    "prompt_tokens": answer.get("usage", {}).get("prompt_tokens"),
                    "output_tokens": answer.get("usage", {}).get("completion_tokens"),
                }
            except (urllib.error.URLError, OSError, KeyError, ValueError) as error:
                # Un fallo del servidor cuenta como respuesta vacía, no para la tanda.
                output, extra = "", {"error": str(error)[:200]}
            line = {"id": row["id"], "output": output, "seconds": round(time.time() - start, 2)}
            handle.write(json.dumps(line | extra, ensure_ascii=False) + "\n")
            handle.flush()
            if number % 10 == 0 or number == len(rows):
                print(f"  {out.as_posix()}  {number}/{len(rows)}", flush=True)
    return out


def run(model: Model, splits: list[str], grammar: bool, port: int = PORT) -> None:
    for name in (model.weights, model.mmproj):
        if not (model.folder / name).exists():
            raise FileNotFoundError(f"falta {(model.folder / name).as_posix()}")
    if not has_gpu():
        raise RuntimeError("llama-server no ve ninguna GPU: revisa LLAMA_CUDA_DIR")
    log = (model.folder / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen(
        server_command(model, port), env=server_env(), stdout=log, stderr=subprocess.STDOUT
    )
    try:
        wait_until_ready(process, port)
        for split in splits:
            predict(model, split, grammar, port)
    finally:
        process.terminate()
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
        log.close()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tickets.infer", description="Inferencia con llama.cpp.")
    parser.add_argument("model", help=f"uno de {sorted(MODELS)}, o un entrenamiento exportado")
    parser.add_argument("--quant", help="cuantización de un modelo exportado, p. ej. Q4_K_M")
    parser.add_argument("--mmproj", default="q8_0", help="tipo del proyector exportado")
    parser.add_argument("splits", nargs="+", help="conjuntos de dataset/, p. ej. val test")
    parser.add_argument("--grammar", action="store_true", help="restringe la salida al esquema")
    args = parser.parse_args(argv)
    if args.quant:
        model = exported(args.model, args.quant, args.mmproj)
    elif args.model in MODELS:
        model = MODELS[args.model]
    else:
        parser.error(f"modelo desconocido: {args.model} (¿falta --quant?)")
    try:
        run(model, args.splits, args.grammar)
    except (FileNotFoundError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
