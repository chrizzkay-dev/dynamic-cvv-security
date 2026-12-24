<#
.SYNOPSIS
  Ejecuta todas las pruebas y la auditoría de dependencias.
.PARAMETER SkipE2E
  Omite Playwright.
#>
param([switch]$SkipE2E)
$root = Split-Path $PSScriptRoot -Parent
$failed = @()

function Invoke-Step([string]$name, [scriptblock]$action) {
    Write-Host "`n== $name ==" -ForegroundColor Cyan
    & $action
    if ($LASTEXITCODE -ne 0) { $script:failed += $name }
}

Push-Location "$root\backend"
Invoke-Step 'Backend (Pytest)' { .\.venv\Scripts\python -m pytest }
Invoke-Step 'Auditoría de Python' { .\.venv\Scripts\python -m pip_audit -r requirements.txt --disable-pip --no-deps }
Pop-Location
Push-Location "$root\frontend"
Invoke-Step 'Tipos' { npm.cmd run --silent typecheck }
Invoke-Step 'Componentes (Vitest)' { npm.cmd test --silent }
Invoke-Step 'Auditoría de Node.js' { npm.cmd audit }
if (-not $SkipE2E) { Invoke-Step 'E2E (Playwright)' { npm.cmd run --silent test:e2e } }
Pop-Location

if ($failed) { Write-Host "`nFallaron: $($failed -join ', ')" -ForegroundColor Red; exit 1 }
Write-Host "`nTodo correcto." -ForegroundColor Green
