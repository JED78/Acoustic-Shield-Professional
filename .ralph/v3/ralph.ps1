# ralph.ps1 — itera la validación V3 (sin hardware ni OpenGL real por defecto)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Repo = Split-Path -Parent (Split-Path -Parent $Root)
Set-Location -LiteralPath $Repo
if (-not $env:QT_QPA_PLATFORM) { $env:QT_QPA_PLATFORM = "offscreen" }
python -m ruff check src tests main.py scripts
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m ruff format --check src tests main.py scripts
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m pytest -q -p no:cacheprovider -m "not hardware and not opengl"
exit $LASTEXITCODE
