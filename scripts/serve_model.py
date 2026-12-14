"""Sirve los ficheros del modelo por HTTP para probar la descarga de la app.

    uv run python scripts/serve_model.py

Con el móvil conectado por USB redirige su puerto 8765 al del PC (`adb reverse`),
así la app descarga de `http://127.0.0.1:8765`, que es su origen por defecto.
Admite la cabecera `Range`, que la app usa para reanudar una descarga cortada.
"""

import re
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADB = ROOT / "tools" / "android-sdk" / "platform-tools" / "adb.exe"
EXPORT = ROOT / "models" / "export" / "visionpsy2-850m-lr5e-4"
FILES = ("visionpsy2-850m-lr5e-4-Q4_K_M.gguf", "mmproj-visionpsy2-850m-lr5e-4-q8_0.gguf")
PORT = 8765


def parse_range(header: str | None, size: int) -> int | None:
    """Primer byte pedido por una cabecera `Range: bytes=N-`, o None si no la hay o no vale."""
    match = re.fullmatch(r"bytes=(\d+)-", header or "")
    if not match:
        return None
    start = int(match.group(1))
    return start if start < size else None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        name = self.path.lstrip("/")
        if name not in FILES:  # solo los dos ficheros del modelo, nada más del disco
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        path = EXPORT / name
        size = path.stat().st_size
        start = parse_range(self.headers.get("Range"), size)
        if start is None:
            start = 0
            self.send_response(HTTPStatus.OK)
        else:
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Range", f"bytes {start}-{size - 1}/{size}")
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size - start))
        self.end_headers()
        with path.open("rb") as file:
            file.seek(start)
            try:
                while chunk := file.read(1 << 20):
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionError):
                pass  # el móvil cortó la descarga


def main() -> int:
    missing = [name for name in FILES if not (EXPORT / name).is_file()]
    if missing:
        print(f"faltan en {EXPORT}: {', '.join(missing)}", file=sys.stderr)
        return 1
    subprocess.run([str(ADB), "reverse", f"tcp:{PORT}", f"tcp:{PORT}"], check=False)
    print(f"sirviendo {EXPORT} en http://127.0.0.1:{PORT} (Ctrl+C para parar)")
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
