# Arquitectura

```mermaid
flowchart LR
  B[Navegador] -->|localhost:3000| N[Next.js]
  N -->|reenvía /api| F[FastAPI :8000]
  F --> S[Motor de simulación]
  F --> R[Registro de proveedores]
  S --> D[(PostgreSQL o SQLite)]
  F --> D
  R --> M[Visa ficticio]
  R --> V[Visa Sandbox]
  V -->|mTLS + Basic| X[sandbox.api.visa.com]
```

## Backend (`backend/app`)

| Carpeta | Responsabilidad |
|---|---|
| `api/` | Rutas HTTP, autenticación, permisos y límites |
| `core/` | Configuración, errores, registros y middleware |
| `database/` | Conexión y tipo de fecha UTC |
| `models/` | Tablas SQLAlchemy |
| `schemas/` | Contratos Pydantic; las entradas rechazan campos desconocidos |
| `services/` | Lógica: simulador, cuentas, eventos, ajustes y consultas |
| `security/` | Argon2id, JWT, CSRF, TOTP y límite de peticiones |
| `integrations/` | Interfaz de proveedor y adaptador Visa |

`services/simulator.py` no importa nada de `integrations/`; una prueba lo comprueba.

## Frontend (`frontend`)

`app/(panel)` agrupa las secciones privadas sin cambiar sus URL. `services/api.ts` es el único cliente HTTP. `proxy.ts` añade cabeceras y una CSP con nonce. El navegador solo habla con `localhost:3000`; Next.js reenvía `/api`, lo que permite cookies `SameSite=Strict`.

## Datos

```mermaid
erDiagram
  users ||--o{ auth_sessions : tiene
  users ||--o{ simulated_cards : posee
  users |o--o{ security_events : genera
  simulated_cards ||--o{ simulated_codes : tiene
  system_settings
```

- Los códigos se guardan como HMAC-SHA256 con una clave externa y el ID del registro. Un hash simple de 3 dígitos se invertiría probando mil valores.
- Un índice único parcial garantiza **un código activo por tarjeta**.
- `security_events` copia el alias para que el historial sobreviva a la tarjeta.
- `auth_sessions` es adicional a lo pedido: permite revocar sesiones y rotar el token de refresco.

## Ciclo de vida de un código

```mermaid
stateDiagram-v2
  [*] --> active: generar
  active --> consumed: validación correcta
  active --> expired: vence o se fuerza
  active --> invalidated: manual o reemplazado
  active --> locked: demasiados fallos
```

Toda salida de `active` es un `UPDATE … WHERE status = 'active'` que comprueba las filas afectadas. Solo una transacción puede ganar. En PostgreSQL además se bloquea la fila con `SELECT … FOR UPDATE`, de modo que los intentos fallidos simultáneos se cuentan uno a uno.

El vencimiento se comprueba al validar, así que un código vencido nunca se acepta. El estado visible se actualiza al consultar el panel, el historial o el código; no hay tarea en segundo plano.

## Sesiones

| Cookie | Duración | HttpOnly | Uso |
|---|---|---|---|
| `dcvv_access` | 15 min | Sí | JWT de acceso |
| `dcvv_refresh` | 7 días | Sí | JWT de un solo uso, solo en `/api/auth/refresh` |
| `dcvv_csrf` | 7 días | No | Token CSRF ligado a la sesión; no autentica |

Reutilizar un token de refresco ya rotado revoca la sesión.

## Proveedores

`SecurityCodeProvider` es la interfaz común. `LocalSimulationProvider` y las dos variantes de `VisaDcvv2Provider` la implementan. Para añadir Mastercard hay que crear su propia subinterfaz a partir de su documentación oficial y registrarla en `registry.py`. Las API de Visa no sirven para tarjetas Mastercard.

## Decisiones

- **Migraciones con Alembic** y no `create_all`, también en las pruebas.
- **SQLAlchemy síncrono**: más simple y suficiente para este uso.
- **Límite de peticiones propio en memoria**: evita una dependencia; vale para un proceso.
