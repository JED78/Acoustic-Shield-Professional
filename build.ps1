# build.ps1 — empaquetado con PyInstaller (spec V3) + poda de binarios Qt no usados
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
$Py = if ($env:ACOUSTIC_PYTHON) { $env:ACOUSTIC_PYTHON } else { "python" }
& $Py -m PyInstaller --noconfirm AcousticShield.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Poda posterior verificada con arranque del exe: fuera QML/Quick/PDF y
# traducciones que no sean es/en (la UI ya está en castellano).
$Internal = Join-Path $Root "dist\AcousticShield\_internal\PySide6"
foreach ($dll in @("Qt6Quick.dll", "Qt6Qml.dll", "Qt6QmlModels.dll", "Qt6QmlWorkerScript.dll",
                   "Qt6Pdf.dll", "Qt6PdfWidgets.dll")) {
    $p = Join-Path $Internal $dll
    if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force }
}
$Trans = Join-Path $Internal "translations"
if (Test-Path -LiteralPath $Trans) {
    Get-ChildItem -LiteralPath $Trans -Filter "qtbase_*.qm" |
        Where-Object { $_.Name -notin @("qtbase_es.qm", "qtbase_en.qm", "qtbase_en_GB.qm") } |
        Remove-Item -Force
    $QmlTrans = Join-Path $Trans "qtwebengine_locales"
    if (Test-Path -LiteralPath $QmlTrans) { Remove-Item -Recurse -Force $QmlTrans }
}

$Dist = Join-Path $Root "dist\AcousticShield"
$size = (Get-ChildItem -Recurse -LiteralPath $Dist | Measure-Object Length -Sum).Sum / 1MB
Write-Host ("EXE: {0} (dist completa {1:N1} MB tras poda)" -f (Join-Path $Dist "AcousticShield.exe"), $size)
