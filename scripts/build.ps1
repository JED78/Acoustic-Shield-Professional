# Build reproducible de Acoustic Shield Professional (T10).
# Requisitos: pyinstaller, ruff instalados en el entorno activo.
# Uso: .\scripts\build.ps1

$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\.."
$dist = Join-Path $root "dist"
$build = Join-Path $root "build"
$entry = Join-Path $root "src\ui\main_window.py"

Write-Host "== [T10] Verificando dependencias fijadas =="
& python scripts\verify_deps.py

Write-Host "== [T10] Lint (ruff) =="
if (Get-Command ruff -ErrorAction SilentlyContinue) {
    ruff check src tests --config pyproject.toml
} else {
    Write-Warning "ruff no instalado; omitiendo lint"
}

Write-Host "== [T10] Empaquetando con PyInstaller =="
if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    Write-Error "pyinstaller no instalado. Ejecuta: pip install pyinstaller"
    exit 1
}

# Limpia salidas previas para reproducibilidad
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist | Out-Null }
if (Test-Path $build) { Remove-Item -Recurse -Force $build | Out-Null }

$pyinstallerArgs = @(
    "--name=AcousticShield",
    "--onedir",
    "--clean",
    "--noconfirm",
    "--distpath=$dist",
    "--workpath=$build",
    $entry
)
& pyinstaller @pyinstallerArgs

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller falló con código $LASTEXITCODE"
    exit $LASTEXITCODE
}

$appDir = Join-Path $dist "AcousticShield"
if (-not (Test-Path $appDir)) {
    Write-Error "No se encontró el directorio de salida: $appDir"
    exit 1
}

Write-Host "== [T10] Checksums SHA256 =="
$checksumFile = Join-Path $root "dist\checksums.sha256"
$files = Get-ChildItem -Recurse -File -Path $appDir | Sort-Object FullName
$hashes = @{}
foreach ($f in $files) {
    $hash = Get-FileHash -Path $f.FullName -Algorithm SHA256
    $rel = $f.FullName.Substring($root.Length).TrimStart("\")
    $hashes[$rel] = $hash.Hash
}
$hashes | ConvertTo-Json | Out-File -FilePath $checksumFile -Encoding utf8
Write-Host "Checksums escritos en $checksumFile"

Write-Host "== [T10] Tamaño del paquete =="
$sizeBytes = 0
foreach ($f in $files) { $sizeBytes += $f.Length }
$sizeMB = [math]::Round($sizeBytes / 1MB, 2)
Write-Host "Tamaño total: $sizeMB MB ($sizeBytes bytes)"

Write-Host "== [T10] Medición de arranque =="
$start = Get-Date
# Lanzar el empaquetado en modo offscreen sin dispositivo (si soporta --fake) y salir rápido.
# Nota: el arranque real depende del backend de audio; aquí se mide el tiempo hasta que el proceso responde.
$proc = Start-Process -FilePath (Join-Path $appDir "AcousticShield.exe") -ArgumentList "--help" -Wait -PassThru
$elapsed = (Get-Date) - $start
Write-Host "Tiempo de arranque (--help): $($elapsed.TotalSeconds) s"

Write-Host "== [T10] Build completado =="
Write-Host "Salida: $appDir"
exit 0
