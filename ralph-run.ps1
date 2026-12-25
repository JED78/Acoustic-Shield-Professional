# ralph-run.ps1 — validación obligatoria antes de cerrar una iteración
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
if (-not $env:QT_QPA_PLATFORM) { $env:QT_QPA_PLATFORM = "offscreen" }
python -m ruff format src tests main.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m ruff check src tests main.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m pytest -q -p no:cacheprovider -m "not hardware and not opengl"
exit $LASTEXITCODE
