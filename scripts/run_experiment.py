"""Lanza un entrenamiento sin abrir Jupyter.

Genera la variante del notebook con los parámetros indicados, la ejecuta con el
entorno `.venv-train` y deja el notebook ejecutado en `models/runs/<RUN>`.

    uv run python scripts/run_experiment.py visionpsy2-850m-r32 LORA_RANK=32

Los parámetros son los de la celda de parámetros del notebook.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv-train" / "Scripts" / "python.exe"


def main(run: str, overrides: list[str]) -> int:
    run_dir = ROOT / "models" / "runs" / run
    run_dir.mkdir(parents=True, exist_ok=True)
    notebook = run_dir / "notebook.ipynb"
    make = [sys.executable, str(ROOT / "scripts" / "make_notebook.py"), str(notebook)]
    subprocess.run([*make, f'RUN="{run}"', *overrides], check=True)
    execute = [
        str(PYTHON), "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace",
        "--ExecutePreprocessor.timeout=-1", str(notebook),
    ]  # fmt: skip
    return subprocess.run(execute, cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
