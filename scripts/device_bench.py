"""Lee tickets en el móvil conectado y compara con las salidas del PC.

Copia a la carpeta de la app unos tickets sintéticos de `val`, lanza el test
instrumentado `ReceiptReaderDeviceTest` (que los lee con el modelo del móvil) y
recoge salidas y tiempos. Antes hay que tener instalada la app y su APK de
pruebas. La primera vez, `--push-model` copia también el modelo:

    .\\scripts\\android.ps1 :app:installDebug :app:installDebugAndroidTest
    uv run python scripts/device_bench.py --push-model
    uv run python scripts/device_bench.py --count 8 --threads 6 --accelerator npu

`--accelerator` elige el chip: `cpu`, `gpu` (OpenCL) o `npu` (Hexagon).

Los ficheros no se copian directamente a la carpeta de la app: lo que deja ahí
adb pertenece al usuario `shell` y la app no lo ve. Se suben a `/data/local/tmp`
y los copia la propia app con `run-as`, que solo existe en compilaciones de depuración.

Por defecto usa tickets sintéticos de `val`. Con `--split test` lee los tickets
reales de `test`: las imágenes van a la carpeta privada de la app y se borran al acabar.
El resultado va a `results/device/`, con cifras y sin textos. Las salidas del modelo
se guardan en `predictions/<split>/device_*.jsonl`, fuera de git, para puntuarlas con
`tickets.evaluate`.

`--pc-resize` manda las imágenes ya reducidas por el PC (`tickets.chat.load_image`).
Sirve para separar el efecto del reescalado de Android del resto de diferencias.
"""

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tickets import chat

ADB = ROOT / "tools" / "android-sdk" / "platform-tools" / "adb.exe"
PACKAGE = "com.proyectoaap.tickets"
FILES_DIR = f"/sdcard/Android/data/{PACKAGE}/files"
DEVICE_DIR = f"{FILES_DIR}/bench"
STAGING = "/data/local/tmp/tickets-staging"
EXPORT = ROOT / "models" / "export" / "visionpsy2-850m-lr5e-4"
MODEL_FILES = ("visionpsy2-850m-lr5e-4-Q4_K_M.gguf", "mmproj-visionpsy2-850m-lr5e-4-q8_0.gguf")
RUN = "visionpsy2-850m-lr5e-4_Q4_K_M_mm-q8_0"
TEST = f"{PACKAGE}.ReceiptReaderDeviceTest"
RUNNER = f"{PACKAGE}.test/androidx.test.runner.AndroidJUnitRunner"


def adb(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        [str(ADB), *args], capture_output=True, text=True, encoding="utf-8", check=False
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"adb {' '.join(args)}: {result.stderr.strip() or result.stdout.strip()}"
        )
    return result.stdout


def as_app(command: str) -> str:
    """Ejecuta una orden de consola en el móvil con el usuario de la app."""
    return adb("shell", f"run-as {PACKAGE} sh -c '{command}'")


def to_app(local: Path, folder: str, name: str) -> None:
    """Copia un fichero del PC a una carpeta de la app, quedando como dueña la app."""
    adb("shell", f"mkdir -p {STAGING}")
    adb("push", str(local), f"{STAGING}/{name}")
    as_app(f"mkdir -p {folder}")
    adb("shell", f"cat {STAGING}/{name} | run-as {PACKAGE} sh -c 'cat > {folder}/{name}'")
    adb("shell", f"rm -f {STAGING}/{name}")


def push_model() -> None:
    as_app(f"rm -rf {FILES_DIR}/models")
    for name in MODEL_FILES:
        to_app(EXPORT / name, f"{FILES_DIR}/models", name)
        print(f"copiado {name}")
    print(as_app(f"ls -la {FILES_DIR}/models"))


def sample(count: int, split: str) -> list[dict]:
    """`count` tickets repartidos por todo el conjunto: sintéticos de val o reales de test."""
    lines = (ROOT / "dataset" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [row for row in map(json.loads, lines) if split == "test" or row["source"] != "original"]
    step = max(1, len(rows) // count)
    return rows[::step][:count]


def pc_outputs(grammar: bool, split: str) -> dict[str, str]:
    path = ROOT / "predictions" / split / f"{RUN}{'_grammar' if grammar else ''}.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    return {row["id"]: row["output"].strip() for row in map(json.loads, lines)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=8, help="tickets que se leen")
    parser.add_argument(
        "--split", choices=("val", "test"), default="val", help="conjunto del que salen los tickets"
    )
    parser.add_argument("--threads", type=int, default=6, help="hilos de CPU")
    parser.add_argument("--no-grammar", action="store_true", help="sin gramática")
    parser.add_argument(
        "--pc-resize", action="store_true", help="reduce las imágenes en el PC antes de mandarlas"
    )
    parser.add_argument(
        "--accelerator",
        choices=("cpu", "gpu", "npu"),
        default="cpu",
        help="chip que hace las cuentas: procesador, gráfica (OpenCL) o NPU (Hexagon)",
    )
    parser.add_argument("--name", help="nombre del fichero de resultados")
    parser.add_argument(
        "--push-model", action="store_true", help="copia el modelo al móvil y termina"
    )
    args = parser.parse_args()
    grammar = not args.no_grammar
    if args.push_model:
        push_model()
        return 0

    rows = sample(args.count, args.split)
    as_app(f"rm -rf {DEVICE_DIR}")
    with tempfile.TemporaryDirectory() as folder:
        for number, row in enumerate(rows):
            image = ROOT / row["image"]
            if args.pc_resize:
                resized = Path(folder) / f"{number:02d}.png"
                chat.load_image(image).save(resized)
                image = resized
            to_app(image, DEVICE_DIR, f"{number:02d}{image.suffix.lower()}")

    command = [
        "shell", "am", "instrument", "-w",
        "-e", "class", TEST, "-e", "threads", str(args.threads), "-e", "grammar", str(grammar).lower(),
        "-e", "accelerator", args.accelerator,
        RUNNER,
    ]  # fmt: skip
    report = adb(*command)
    if "OK (1 test)" not in report:
        print(report, file=sys.stderr)
        return 1

    results = [json.loads(line) for line in as_app(f"cat {DEVICE_DIR}/out.jsonl").splitlines()]
    as_app(f"rm -rf {DEVICE_DIR}")

    expected = pc_outputs(grammar, args.split)
    same = sum(
        result["output"] == expected[row["id"]] for row, result in zip(rows, results, strict=True)
    )
    seconds = [(r["prompt_ms"] + r["generation_ms"]) / 1000 for r in results]
    summary = {
        "device": adb("shell", "getprop", "ro.product.model").strip(),
        "soc": adb("shell", "getprop", "ro.soc.model").strip(),
        "model": RUN,
        "split": args.split,
        "pc_resize": args.pc_resize,
        "threads": args.threads,
        "grammar": grammar,
        "accelerator": args.accelerator,
        # Chip con el que se leyó de verdad: si el pedido no arranca, la app sigue en CPU.
        "accelerator_used": sorted({r["accelerator"].lower() for r in results}),
        "tickets": len(results),
        "valid": sum(r["valid"] for r in results),
        "same_as_pc": same,
        "load_seconds": round(results[0]["load_ms"] / 1000, 2),
        "prompt_seconds_mean": round(statistics.mean(r["prompt_ms"] for r in results) / 1000, 2),
        "generation_seconds_mean": round(
            statistics.mean(r["generation_ms"] for r in results) / 1000, 2
        ),
        "total_seconds_mean": round(statistics.mean(seconds), 2),
        "total_seconds_max": round(max(seconds), 2),
        "prompt_tokens_mean": round(statistics.mean(r["prompt_tokens"] for r in results)),
        "output_tokens_mean": round(statistics.mean(r["output_tokens"] for r in results)),
        "peak_rss_mb": max(r["peak_rss_mb"] for r in results),
        "tokens_per_second": round(
            sum(r["output_tokens"] for r in results)
            / (sum(r["generation_ms"] for r in results) / 1000),
            1,
        ),
    }
    for key, value in summary.items():
        print(f"{key}: {value}")
    name = args.name or "".join([
        "test_" if args.split == "test" else "",
        f"threads{args.threads}",
        "" if args.accelerator == "cpu" else f"_{args.accelerator}",
        "_pcresize" if args.pc_resize else "",
        "" if grammar else "_nogrammar",
    ])  # fmt: skip
    predictions = ROOT / "predictions" / args.split / f"device_{name}.jsonl"
    with predictions.open("w", encoding="utf-8", newline="\n") as file:
        for row, result in zip(rows, results, strict=True):
            file.write(
                json.dumps({"id": row["id"], "output": result["output"]}, ensure_ascii=False) + "\n"
            )
    out = ROOT / "results" / "device" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
