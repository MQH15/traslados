# Instala dependencias y compila el frontend.
# Uso:  powershell -ExecutionPolicy Bypass -File .\instalar.ps1
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

function Check($step) {
    if ($LASTEXITCODE -ne 0) { Write-Host "Fallo: $step" -ForegroundColor Red; exit 1 }
}
function Require($cmd, $hint) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "No se encontro '$cmd'. $hint" -ForegroundColor Red
        exit 1
    }
}
Require "python" "Instala Python 3.10 o superior desde https://www.python.org/downloads/ (marca 'Add to PATH')."
Require "npm" "Instala Node.js 20 o superior desde https://nodejs.org/."

Write-Host "1/4 Creando entorno virtual de Python..." -ForegroundColor Cyan
Set-Location "$root\backend"
if (-not (Test-Path ".venv")) { python -m venv .venv }
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
& ".\.venv\Scripts\python.exe" -m pip install -r requirements-dev.txt --quiet
Check "instalacion de dependencias de Python"

Write-Host "2/4 Preparando configuracion..." -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Copy-Item "$root\.env.example" ".env"
    Write-Host "   Se creo backend\.env. Completa AIFOUNDRY_ENDPOINT, AIFOUNDRY_API_KEY y AIFOUNDRY_MODEL." -ForegroundColor Yellow
}

Write-Host "3/4 Instalando y compilando el frontend..." -ForegroundColor Cyan
Set-Location "$root\frontend"
npm install --no-fund --no-audit
Check "npm install"
npm run build
Check "compilacion del frontend"

Write-Host "4/4 Copiando el frontend al backend..." -ForegroundColor Cyan
$static = "$root\backend\static"
if (Test-Path $static) { Remove-Item $static -Recurse -Force }
Copy-Item "$root\frontend\dist" $static -Recurse

Set-Location $root
Write-Host "Listo. Ejecuta .\iniciar.ps1 para levantar el agente." -ForegroundColor Green
