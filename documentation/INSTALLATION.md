# Instalación en Windows 11

Todos los comandos son de PowerShell y se ejecutan desde la carpeta del proyecto, salvo que se indique otra.

## 1. Programas necesarios

```powershell
winget install --id Python.Python.3.14 -e
```

```powershell
winget install --id OpenJS.NodeJS -e
```

```powershell
winget install --id Microsoft.VisualStudioCode -e
```

```powershell
winget install --id Docker.DockerDesktop -e
```

Docker solo hace falta para PostgreSQL. Cierre y vuelva a abrir PowerShell y compruebe:

```powershell
python --version; node --version; npm.cmd --version; docker --version
```

Versiones usadas en el desarrollo: Python 3.14.3, Node.js 26.13.0, npm 11.20.0, Git 2.54.0 y Docker 29.4.2. Las versiones exactas de las bibliotecas están en `backend/requirements.txt` y `frontend/package-lock.json`.

### Visual Studio Code

```powershell
code .
```

Extensiones recomendadas: *Python* (Microsoft) y *Tailwind CSS IntelliSense*. Con **Python: Select Interpreter** elija `backend\.venv\Scripts\python.exe`.

## 2. Instalación automática

Con PostgreSQL (abra antes Docker Desktop y espere a que esté en marcha):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

Con SQLite, sin Docker, para uso local ligero:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Sqlite
```

El script crea el entorno virtual, instala dependencias, genera `.env` con secretos aleatorios, prepara la base de datos y aplica migraciones. Si `.env` ya existe, lo respeta.

## 3. Instalación manual

### Backend

```powershell
cd backend
```

```powershell
py -3 -m venv .venv
```

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

```powershell
cd ..
```

### Variables de entorno

```powershell
Copy-Item .env.example .env
```

Genere tres secretos **distintos** y colóquelos en `JWT_SECRET`, `CODE_PEPPER` y `DATA_ENCRYPTION_SECRET`:

```powershell
1..3 | ForEach-Object { python -c "import secrets; print(secrets.token_hex(32))" }
```

Sustituya `CAMBIAR` por una misma contraseña en `POSTGRES_PASSWORD` y `DATABASE_URL`.

### PostgreSQL

Con Docker:

```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml up -d --wait db
```

Con una instalación nativa de PostgreSQL, cree el usuario y la base con `psql -U postgres`:

```sql
CREATE USER dcvv WITH PASSWORD 'su-contraseña';
CREATE DATABASE dcvv OWNER dcvv;
```

### Inicializar y migrar la base

```powershell
cd backend
```

```powershell
.\.venv\Scripts\python -m alembic upgrade head
```

Tras cambiar un modelo, genere la migración y revísela antes de aplicarla:

```powershell
.\.venv\Scripts\python -m alembic revision --autogenerate -m "descripcion"
```

### Frontend

```powershell
cd ..\frontend
```

```powershell
npm.cmd ci
```

## 4. Iniciar

Ambos servicios a la vez:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

O por separado. Backend, desde `backend`:

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

Frontend, desde `frontend`:

```powershell
npm.cmd run dev
```

Abra http://localhost:3000. Use `localhost` y no `127.0.0.1` para la aplicación.

## 5. Primer administrador

Regístrese en la aplicación y, desde `backend`:

```powershell
.\.venv\Scripts\python -m app.cli promote-admin su-correo@ejemplo.com
```

## 6. Todo en Docker

```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml --profile full up -d --build
```

Requiere un `.env` generado para PostgreSQL. Compose usa las variables `POSTGRES_*` e ignora `DATABASE_URL`.

## 7. Pruebas

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

Playwright usa Microsoft Edge, incluido en Windows 11, y una base temporal en los puertos 3100 y 8100. No toca sus datos. Para usar Chrome: `$env:PW_CHANNEL='chrome'`.

Para probar el backend con PostgreSQL, use una base **exclusiva**, porque se vacía en cada prueba:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://dcvv:CONTRASEÑA@127.0.0.1:5432/dcvv_test'; .\.venv\Scripts\python -m pytest
```

## 8. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| «El servidor no responde» en la aplicación | El backend no está en marcha en el puerto 8000. |
| El backend termina con `Field required` o `at least 32 characters` | Falta un secreto en `.env`. |
| `failed to connect to the docker API` | Docker Desktop no está iniciado. Use `-Sqlite` mientras tanto. |
| Puerto ocupado | `Get-NetTCPConnection -State Listen -LocalPort 8000` muestra el proceso. |
| `npm` bloqueado por la política de scripts | Use `npm.cmd`. |
| Cambié `CODE_PEPPER` | Los códigos simulados existentes dejan de validar. Genere otros. |
| Cambié `DATA_ENCRYPTION_SECRET` | Las cuentas con dos pasos no podrán entrar. No lo cambie sin desactivarlos antes. |
