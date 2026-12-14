"""Cuantiza un modelo exportado con `scripts/export_gguf.py`.

Cuantizar es guardar cada peso con menos bits. El fichero encoge y el modelo
corre más rápido, a cambio de un pequeño error de redondeo en cada peso.

    uv run python scripts/quantize_gguf.py visionpsy2-850m-lr5e-4

Parte siempre del GGUF sin cuantizar (bf16) y deja, en la misma carpeta:

- `<RUN>-Q8_0.gguf` y `<RUN>-Q4_K_M.gguf`: el modelo de texto, con `llama-quantize`.
- `mmproj-<RUN>-q8_0.gguf`: el proyector de imagen a 8 bits. `llama-quantize` no
  cuantiza proyectores; lo hace el conversor, a partir del modelo fusionado.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv-train" / "Scripts" / "python.exe"
LLAMA_CPP = Path(os.environ.get("LLAMA_CPP", Path.home() / ".unsloth" / "llama.cpp"))
QUANTIZE = LLAMA_CPP / "build" / "bin" / "Release" / "llama-quantize.exe"
# Las bibliotecas de CUDA que necesita el ejecutable para arrancar (las mismas que `tickets.infer`).
CUDA_DIR = Path.home() / ".unsloth/studio/unsloth_studio/Lib/site-packages/torch/lib"
TYPES = ("Q8_0", "Q4_K_M")


def quantize(run: str) -> int:
    out = ROOT / "models" / "export" / run
    source = out / f"{run}-bf16.gguf"
    if not source.exists():
        print(f"Error: falta {source}; ejecuta antes scripts/export_gguf.py", file=sys.stderr)
        return 1
    env = dict(os.environ)
    env["PATH"] = str(CUDA_DIR) + os.pathsep + env.get("PATH", "")

    for kind in TYPES:
        target = out / f"{run}-{kind}.gguf"
        subprocess.run([str(QUANTIZE), str(source), str(target), kind], env=env, check=True)

    convert = [str(PYTHON), str(LLAMA_CPP / "convert_hf_to_gguf.py"), str(out / "merged")]
    mmproj = out / f"mmproj-{run}-q8_0.gguf"
    subprocess.run(
        [*convert, "--mmproj", "--outtype", "q8_0", "--outfile", str(mmproj)], check=True
    )

    for path in sorted(out.glob("*.gguf")):
        print(f"{path.relative_to(ROOT).as_posix()}  {path.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(quantize(sys.argv[1]))
