# Lector de tickets on-device

Proyecto de la asignatura AAP. Convierte la foto de un ticket en JSON estructurado con un modelo de visión-lenguaje que se ejecuta en un móvil Android.

## Estructura

| Carpeta | Contenido |
|---|---|
| `docs/` | Bóveda de Obsidian con la propuesta y el plan de fases |
| `data/` | `raw/`, `labeled/`, `splits/`. No se sube a git |
| `src/tickets/` | Código Python: esquema, etiquetado, evaluación, entrenamiento, exportación |
| `notebooks/` | Exploración y entrenamiento |
| `tests/` | Tests |
| `android/` | App |

## Entorno

```powershell
uv sync
```

```powershell
uv run pytest
```
