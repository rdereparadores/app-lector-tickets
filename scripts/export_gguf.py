"""Fusiona un adaptador LoRA con su modelo base y lo exporta a GGUF.

Dos pasos, cada uno con su herramienta:

1. Fusión (Unsloth, entorno `.venv-train`): suma los pesos del adaptador a los
   del modelo base y guarda un modelo normal de Hugging Face en
   `models/export/<RUN>/merged`.
2. Conversión (llama.cpp): pasa ese modelo a dos ficheros GGUF sin cuantizar,
   el de texto y el proyector de imagen (mmproj).

    uv run python scripts/export_gguf.py visionpsy2-850m-lr5e-4

Se exporta sin cuantizar a propósito: las cuantizaciones se sacan después con
`llama-quantize` a partir de este fichero (ver docs/Exportación.md).
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv-train" / "Scripts" / "python.exe"
LLAMA_CPP = Path(os.environ.get("LLAMA_CPP", Path.home() / ".unsloth" / "llama.cpp"))

# Corre dentro de `.venv-train`: carga base + adaptador y guarda el modelo fusionado.
MERGE = """
import sys
from unsloth import FastVisionModel

adapter, merged = sys.argv[1], sys.argv[2]
model, tokenizer = FastVisionModel.from_pretrained(adapter, load_in_4bit=False)
model.save_pretrained_merged(merged, tokenizer, save_method="merged_16bit")
"""


def export(run: str) -> int:
    adapter = ROOT / "models" / "runs" / run / "adapter"
    if not adapter.is_dir():
        print(f"Error: no existe {adapter}", file=sys.stderr)
        return 1
    out = ROOT / "models" / "export" / run
    merged = out / "merged"
    out.mkdir(parents=True, exist_ok=True)

    if not (merged / "model.safetensors").exists():  # la fusión no se repite si ya está
        subprocess.run([str(PYTHON), "-c", MERGE, str(adapter), str(merged)], cwd=ROOT, check=True)

    convert = [str(PYTHON), str(LLAMA_CPP / "convert_hf_to_gguf.py"), str(merged)]
    # Texto en bf16, el tipo con el que se entrenó: la conversión no pierde nada.
    # `--no-mtp`: este modelo no trae cabeza MTP (predicción de varios tokens a la vez,
    # `mtp_num_hidden_layers` = 0) y sin el aviso el conversor la busca y falla.
    text = [*convert, "--no-mtp", "--outtype", "bf16", "--outfile", str(out / f"{run}-bf16.gguf")]
    # Proyector en f16, como los mmproj que publican Unsloth y llama.cpp.
    mmproj = [*convert, "--mmproj", "--outtype", "f16", "--outfile", str(out / f"mmproj-{run}-f16.gguf")]  # fmt: skip
    for command in (text, mmproj):
        subprocess.run(command, cwd=ROOT, check=True)

    for path in sorted(out.glob("*.gguf")):
        print(f"{path.relative_to(ROOT).as_posix()}  {path.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(export(sys.argv[1]))
