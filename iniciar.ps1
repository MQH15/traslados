# Levanta el agente (API + frontend) en un solo servidor.
# Uso:  powershell -ExecutionPolicy Bypass -File .\iniciar.ps1 [-Port 8000]
param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
$backend = Join-Path $PSScriptRoot "backend"

if (-not (Test-Path "$backend\.venv")) {
    Write-Host "Primero ejecuta .\instalar.ps1" -ForegroundColor Red
    exit 1
}
Set-Location $backend
$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
       Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
       Select-Object -First 1).IPAddress
Write-Host "Agente disponible en:" -ForegroundColor Green
Write-Host "   http://localhost:$Port   (este equipo)"
if ($ip) { Write-Host "   http://${ip}:$Port   (tu equipo en la red interna)" }
Write-Host "Ctrl+C para detenerlo."
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port $Port
