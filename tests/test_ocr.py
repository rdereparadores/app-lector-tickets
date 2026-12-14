import math
from pathlib import Path

import pytest

from tickets.ocr import Word, load_words, ocr_path, save_words, skew, to_lines, to_rows


def word(text: str, x: float, y: float, width: float = 100, height: float = 20, angle: float = 0):
    """Trozo de texto con la esquina superior izquierda en (x, y), girado ``angle`` grados."""
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    corners = [(0, 0), (width, 0), (width, height), (0, height)]
    quad = tuple(v for cx, cy in corners for v in (x + cx * cos - cy * sin, y + cx * sin + cy * cos))
    return Word(text, 0.99, quad)


def rotate(x: float, y: float, degrees: float) -> tuple[float, float]:
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x * cos - y * sin, x * sin + y * cos


def test_ocr_path_refleja_la_ruta_de_la_imagen():
    image = Path("data/raw/muestra-01/chatgpt/a.png")
    assert ocr_path(image) == Path("data/ocr/muestra-01/chatgpt/a.png.json")


def test_guardar_y_cargar_devuelve_lo_mismo(tmp_path):
    words = [word("CAFÉ", 10, 20), word("1,30", 300, 20)]
    path = tmp_path / "sub" / "a.json"
    save_words(path, words)
    assert load_words(path) == words


def test_word_mide_giro_y_tamano():
    w = word("A", 0, 0, width=100, height=20, angle=10)
    assert math.degrees(w.angle) == pytest.approx(10)
    assert w.width == pytest.approx(100)
    assert w.height == pytest.approx(20)


def test_to_rows_sin_texto():
    assert to_rows([]) == []
    assert to_lines([]) == []


def test_to_lines_junta_nombre_e_importe_de_la_misma_fila():
    words = [
        word("2,60", 400, 52),  # un poco más abajo que su nombre
        word("TOSTADA", 10, 90),
        word("CAFE CON LECHE", 10, 50),
        word("2,00", 400, 88),
        word("BAR CENTRAL", 100, 0),
    ]
    assert to_lines(words) == ["BAR CENTRAL", "CAFE CON LECHE 2,60", "TOSTADA 2,00"]


def test_to_lines_separa_filas_contiguas():
    words = [word("A", 0, 0), word("B", 0, 25), word("C", 0, 50)]
    assert to_lines(words) == ["A", "B", "C"]


@pytest.mark.parametrize("degrees", [-12, -5, 5, 12])
def test_to_lines_endereza_un_ticket_girado(degrees):
    # Con 12 grados y 400 px de ancho, el importe queda 85 px más abajo que su
    # nombre: sin enderezar se iría tres filas más allá.
    flat = [("A", 0, 0), ("1,00", 400, 0), ("B", 0, 30), ("2,00", 400, 30), ("C", 0, 60)]
    words = [word(text, *rotate(x, y, degrees), angle=degrees) for text, x, y in flat]
    assert math.degrees(skew(words)) == pytest.approx(degrees)
    assert to_lines(words) == ["A 1,00", "B 2,00", "C"]
