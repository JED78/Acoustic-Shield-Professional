# start.ps1 — arranca Acoustic Shield V3 (interfaz nueva, sin web)
# Uso: .\start.ps1 [-FakeAudio] [-ForceFallback]
param([switch]$FakeAudio, [switch]$ForceFallback)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root
$args = @("main.py")
if ($FakeAudio) { $args += "--fake-audio" }
if ($ForceFallback) { $args += "--force-fallback" }
python @args
