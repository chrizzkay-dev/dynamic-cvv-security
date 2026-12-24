<#
.SYNOPSIS
  Abre el backend y el frontend, cada uno en su ventana.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path "$root\.env")) { throw 'Falta .env. Ejecute primero scripts\setup.ps1' }

$backend = "`$Host.UI.RawUI.WindowTitle='Backend CVV'; .\.venv\Scripts\python -m alembic upgrade head; .\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app --no-access-log"
$frontend = "`$Host.UI.RawUI.WindowTitle='Frontend CVV'; npm.cmd run dev"
Start-Process powershell -WorkingDirectory "$root\backend" -ArgumentList '-NoExit', '-NoProfile', '-Command', $backend
Start-Process powershell -WorkingDirectory "$root\frontend" -ArgumentList '-NoExit', '-NoProfile', '-Command', $frontend

Write-Host 'Aplicación: http://localhost:3000'
Write-Host 'Swagger:    http://127.0.0.1:8000/docs'
Write-Host 'Para detenerla, cierre las dos ventanas.'
