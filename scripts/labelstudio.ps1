# Arranca Label Studio para la revisión humana (tarea 1.6).
# Usa un entorno aparte (.venv-labelstudio) y guarda su base de datos en
# data/labelstudio, fuera de git. Sirve las imágenes de data/raw en local.
$root = Split-Path -Parent $PSScriptRoot
$env:LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED = "true"
# La raíz es data/ y no data/raw: Label Studio exige que el almacenamiento
# local (data\raw) sea una subcarpeta de la raíz, no la raíz misma.
$env:LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT = Join-Path $root "data"
# Sin telemetría: los tickets llevan datos personales.
$env:COLLECT_ANALYTICS = "false"
& (Join-Path $root ".venv-labelstudio\Scripts\label-studio.exe") start `
    --data-dir (Join-Path $root "data\labelstudio") --port 8080
