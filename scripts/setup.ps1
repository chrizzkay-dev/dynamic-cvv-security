<#
.SYNOPSIS
  Prepara el proyecto: secretos, dependencias y base de datos.
.PARAMETER Sqlite
  Usa un archivo SQLite en lugar de PostgreSQL (no necesita Docker).
#>
param([switch]$Sqlite)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = "$root\backend\.venv\Scripts\python.exe"

function Assert-Exit([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "Falló: $step" }
}

if (-not (Test-Path $python)) {
    Write-Host 'Creando el entorno virtual de Python...'
    py -3 -m venv "$root\backend\.venv"
    Assert-Exit 'entorno virtual'
}
Write-Host 'Instalando dependencias del backend...'
& $python -m pip install --quiet --disable-pip-version-check -r "$root\backend\requirements-dev.txt"
Assert-Exit 'dependencias de Python'

$envFile = "$root\.env"
if (Test-Path $envFile) {
    Write-Host '.env ya existe: se conserva sin cambios.'
} else {
    Write-Host 'Generando .env con secretos aleatorios...'
    $text = [IO.File]::ReadAllText("$root\.env.example")
    foreach ($name in 'JWT_SECRET', 'CODE_PEPPER', 'DATA_ENCRYPTION_SECRET') {
        $secret = & $python -c 'import secrets; print(secrets.token_hex(32))'
        $text = $text -replace "(?m)^$name=\r?$", "$name=$secret"
    }
    $dbPassword = & $python -c 'import secrets; print(secrets.token_hex(16))'
    $text = $text.Replace('CAMBIAR', $dbPassword)
    if ($Sqlite) {
        $file = "$root\backend\dcvv.db".Replace('\', '/')
        $text = $text -replace '(?m)^DATABASE_URL=postgresql[^\r\n]*', "DATABASE_URL=sqlite:///$file"
    }
    [IO.File]::WriteAllText($envFile, $text)
}

if ((Get-Content $envFile) -match '^DATABASE_URL=postgresql') {
    Write-Host 'Iniciando PostgreSQL con Docker...'
    docker compose --env-file $envFile -f "$root\infrastructure\docker-compose.yml" up -d --wait db
    if ($LASTEXITCODE -ne 0) {
        throw 'No se pudo iniciar PostgreSQL. Abra Docker Desktop y repita; o borre .env y use -Sqlite.'
    }
}

Write-Host 'Aplicando migraciones...'
Push-Location "$root\backend"
try { & $python -m alembic upgrade head; Assert-Exit 'migraciones' } finally { Pop-Location }

Write-Host 'Instalando dependencias del frontend...'
Push-Location "$root\frontend"
try { npm.cmd ci --no-fund --no-audit; Assert-Exit 'dependencias de Node.js' } finally { Pop-Location }

Write-Host 'Listo. Inicie la aplicación con scripts\start.ps1' -ForegroundColor Green
