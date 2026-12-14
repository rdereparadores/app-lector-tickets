"""Dibuja las gráficas de `docs/figuras/` a partir de las cifras de `results/`.

Uso:
    uv run python scripts/make_figures.py

Escribe SVG a mano, sin bibliotecas de gráficas: así no hay dependencias nuevas
y las figuras se ven tanto en Obsidian como en GitHub.
"""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "docs" / "figuras"

# Colores de las series, siempre en este orden. Fondo blanco fijo.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"

WIDTH = 760
LEFT = 56
RIGHT = 24


def load(path: str) -> dict:
    return json.loads((RESULTS / path).read_text(encoding="utf-8"))


def number(value: float, decimals: int = 1) -> str:
    """Número con coma decimal, como en el resto de la bóveda."""
    return f"{value:.{decimals}f}".replace(".", ",")


def text(
    x: float,
    y: float,
    content: str,
    *,
    size: int = 12,
    color: str = TEXT,
    anchor: str = "start",
    bold: bool = False,
) -> str:
    weight = " font-weight='600'" if bold else ""
    return f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' fill='{color}' text-anchor='{anchor}'{weight}>{escape(content)}</text>"


def header(title: str, subtitle: str) -> list[str]:
    return [
        text(LEFT, 28, title, size=16, bold=True),
        text(LEFT, 48, subtitle, size=12, color=MUTED),
    ]


def legend(names: list[str], y: float) -> list[str]:
    parts, x = [], float(LEFT)
    for name, color in zip(names, SERIES):
        parts.append(
            f"<rect x='{x:.1f}' y='{y - 10:.1f}' width='12' height='12' rx='3' fill='{color}'/>"
        )
        parts.append(text(x + 18, y, name))
        x += 18 + 7.0 * len(name) + 22
    return parts


def document(height: int, parts: list[str], description: str) -> str:
    body = "\n".join(parts)
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {WIDTH} {height}' width='{WIDTH}' height='{height}' {FONT} role='img'>\n"
        f"<desc>{escape(description)}</desc>\n"
        f"<rect width='{WIDTH}' height='{height}' fill='#ffffff'/>\n{body}\n</svg>\n"
    )


def bar_up(x: float, y: float, width: float, height: float, color: str, tooltip: str) -> str:
    """Barra vertical apoyada en la base, con las esquinas de arriba redondeadas."""
    r = min(4.0, width / 2, height)
    path = (
        f"M{x:.1f},{y + height:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
        f"H{x + width - r:.1f} Q{x + width:.1f},{y:.1f} {x + width:.1f},{y + r:.1f} V{y + height:.1f} Z"
    )
    return f"<path d='{path}' fill='{color}'><title>{escape(tooltip)}</title></path>"


def grouped_bars(
    title: str,
    subtitle: str,
    groups: list[str],
    series: list[str],
    values: list[list[float]],
    note: str,
) -> str:
    """Barras agrupadas de 0 a 100. `values[g][s]` es el valor de la serie `s` en el grupo `g`."""
    top, plot_height = 96, 250
    bottom = top + plot_height
    height = bottom + 66
    plot_width = WIDTH - LEFT - RIGHT
    parts = header(title, subtitle) + legend(series, 74)

    for tick in range(0, 101, 25):
        y = bottom - plot_height * tick / 100
        parts.append(
            f"<line x1='{LEFT}' x2='{WIDTH - RIGHT}' y1='{y:.1f}' y2='{y:.1f}' stroke='{GRID}'/>"
        )
        parts.append(text(LEFT - 8, y + 4, str(tick), size=11, color=MUTED, anchor="end"))

    slot = plot_width / len(groups)
    gap = 2.0
    bar = min(40.0, (slot * 0.78 - gap * (len(series) - 1)) / len(series))
    block = bar * len(series) + gap * (len(series) - 1)
    for g, group in enumerate(groups):
        start = LEFT + slot * g + (slot - block) / 2
        for s, value in enumerate(values[g]):
            x = start + s * (bar + gap)
            h = plot_height * value / 100
            parts.append(
                bar_up(x, bottom - h, bar, h, SERIES[s], f"{group} · {series[s]}: {number(value)}")
            )
            parts.append(
                text(
                    x + bar / 2,
                    bottom - h - 5,
                    number(value),
                    size=10 if bar < 30 else 11,
                    anchor="middle",
                )
            )
        for i, line in enumerate(group.split("\n")):
            parts.append(
                text(LEFT + slot * g + slot / 2, bottom + 18 + 14 * i, line, anchor="middle")
            )
    parts.append(
        f"<line x1='{LEFT}' x2='{WIDTH - RIGHT}' y1='{bottom}' y2='{bottom}' stroke='{MUTED}'/>"
    )
    parts.append(text(LEFT, height - 10, note, size=11, color=MUTED))
    return document(height, parts, f"{title}. {subtitle}")


def stacked_rows(
    title: str,
    subtitle: str,
    rows: list[str],
    series: list[str],
    values: list[list[float]],
    unit: str,
    note: str,
) -> str:
    """Barras horizontales apiladas. `values[r][s]` es el tramo de la serie `s` en la fila `r`."""
    top, row_height, bar = 96, 46, 22
    label_width = 110
    height = top + row_height * len(rows) + 60
    x0 = LEFT + label_width
    plot_width = WIDTH - x0 - RIGHT - 70
    biggest = max(sum(row) for row in values)
    step = 5 if biggest > 10 else 1
    limit = (int(biggest / step) + 1) * step
    bottom = top + row_height * len(rows)
    parts = header(title, subtitle) + legend(series, 74)

    for tick in range(0, limit + 1, step):
        x = x0 + plot_width * tick / limit
        parts.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top}' y2='{bottom}' stroke='{GRID}'/>")
        parts.append(text(x, bottom + 16, f"{tick} {unit}", size=11, color=MUTED, anchor="middle"))

    for r, row in enumerate(rows):
        y = top + row_height * r + (row_height - bar) / 2
        parts.append(text(x0 - 10, y + bar / 2 + 4, row, anchor="end"))
        x = float(x0)
        for s, value in enumerate(values[r]):
            w = plot_width * value / limit
            # 2 px de fondo entre tramos, para que no se toquen.
            parts.append(
                f"<rect x='{x:.1f}' y='{y:.1f}' width='{max(w - 2, 1):.1f}' height='{bar}' rx='3' fill='{SERIES[s]}'>"
                f"<title>{escape(f'{row} · {series[s]}: {number(value)} {unit}')}</title></rect>"
            )
            x += w
        parts.append(text(x + 6, y + bar / 2 + 4, f"{number(sum(values[r]))} {unit}", bold=True))
    parts.append(f"<line x1='{x0}' x2='{x0}' y1='{top}' y2='{bottom}' stroke='{MUTED}'/>")
    parts.append(text(LEFT, height - 10, note, size=11, color=MUTED))
    return document(height, parts, f"{title}. {subtitle}")


def figure_test() -> str:
    results = load("test/final.json")["results"]
    models = {
        "Afinado, 4 bits": "visionpsy2-850m-lr5e-4_Q4_K_M_mm-q8_0_grammar",
        "VisionPsy2 sin afinar": "visionpsy2-850m_grammar",
        "Qwen3.5-2B sin afinar": "qwen3.5-2b_grammar",
        "OCR + reglas": "ocr_regex",
    }
    metrics = {
        "F1 de campos": "field_f1",
        "F1 de líneas": "items_f1",
        "Total exacto": "total_exact",
    }
    values = [
        [results[key][metric] * 100 for key in models.values()] for metric in metrics.values()
    ]
    return grouped_bars(
        "Resultado final en test",
        "10 tickets reales. Modelos de visión con gramática. En %, más es mejor.",
        list(metrics),
        list(models),
        values,
        "Con 10 tickets, uno solo mueve el total exacto 10 puntos. Fuente: results/test/final.json",
    )


def figure_ablations() -> str:
    ablations = load("ablations_val_test_synth.json")
    generated = load("generated_val_test_synth.json")
    runs = {
        "Base\n(476)": ablations["visionpsy2-850m-lr5e-4"],
        "Solo reales\n(23)": ablations["visionpsy2-850m-abl-real"],
        "Sin capas\nde visión": ablations["visionpsy2-850m-abl-novision"],
        "+ aumento\n(1288)": ablations["visionpsy2-850m-abl-aug"],
        "+ CORD\n(1203)": ablations["visionpsy2-850m-abl-cord727"],
        "+ generados\n(596)": generated["visionpsy2-850m-gen"],
    }
    values = [
        [run["val+test_synth"][key] * 100 for key in ("field_f1", "items_f1")]
        for run in runs.values()
    ]
    return grouped_bars(
        "Ablaciones",
        "val más test_synth, 144 tickets (139 sintéticos). Sin gramática. Entre paréntesis, tickets de entrenamiento.",
        list(runs),
        ["F1 de campos", "F1 de líneas"],
        values,
        "Dos entrenamientos iguales difieren en un punto. Fuente: results/ablations_val_test_synth.json",
    )


def figure_device() -> str:
    rows, values = [], []
    for name, key in (("CPU", "cpu"), ("GPU (OpenCL)", "gpu"), ("NPU (Hexagon)", "npu")):
        runs = [load(f"device/snap_{key}_{run}.json") for run in ("a", "b")]
        rows.append(name)
        values.append(
            [
                sum(run[field] for run in runs) / len(runs)
                for field in ("prompt_seconds_mean", "generation_seconds_mean")
            ]
        )
    return stacked_rows(
        "Tiempo por ticket en el móvil",
        "Galaxy Z Fold7, 8 tickets sintéticos de val, media de dos tandas. Menos es mejor.",
        rows,
        ["Imagen y pregunta", "Respuesta"],
        values,
        "s",
        "En GPU solo corre el proyector de imagen. Fuente: results/device/snap_*.json",
    )


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    figures = {
        "test.svg": figure_test(),
        "ablaciones.svg": figure_ablations(),
        "movil.svg": figure_device(),
    }
    for name, svg in figures.items():
        (FIGURES / name).write_text(svg, encoding="utf-8")
        print(f"docs/figuras/{name}")


if __name__ == "__main__":
    main()
