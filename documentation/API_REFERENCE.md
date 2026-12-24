# Referencia de la API

La referencia interactiva, con todos los esquemas, está en http://127.0.0.1:8000/docs.

## Autenticación

La sesión viaja en cookies. En `POST`, `PATCH`, `PUT` y `DELETE` envíe además `X-CSRF-Token` con el valor `csrf_token` del inicio de sesión. En Swagger: ejecute `POST /api/auth/login`, copie `csrf_token` y péguelo en **Authorize**.

## Rutas


### Autenticación

| Ruta | Acceso | Descripción |
|---|---|---|
| `POST /api/auth/register` | Público | Crea una cuenta con rol `user` |
| `POST /api/auth/login` | Público | Inicia sesión; devuelve usuario y `csrf_token` |
| `POST /api/auth/refresh` | Público | Renueva la sesión con la cookie de refresco |
| `POST /api/auth/logout` | Sesión | Cierra y revoca la sesión |
| `GET /api/auth/me` | Sesión | Usuario actual |
| `POST /api/auth/password` | Sesión | Cambia la contraseña |
| `POST /api/auth/mfa/setup` | Sesión | Genera la clave TOTP |
| `POST /api/auth/mfa/enable` | Sesión | Activa los dos pasos |
| `POST /api/auth/mfa/disable` | Sesión | Desactiva los dos pasos |

### Tarjetas ficticias

| Ruta | Acceso | Descripción |
|---|---|---|
| `GET /api/cards` | Sesión | Lista las tarjetas ficticias |
| `POST /api/cards` | Sesión | Crea una tarjeta ficticia |
| `GET /api/cards/{card_id}` | Sesión | Consulta una tarjeta |
| `PATCH /api/cards/{card_id}` | Sesión | Cambia alias o estado |
| `DELETE /api/cards/{card_id}` | Sesión | Elimina la tarjeta y sus códigos |

### Simulación CVV

| Ruta | Acceso | Descripción |
|---|---|---|
| `POST /api/cvv/generate` | Sesión | Genera un código simulado; se devuelve una sola vez |
| `POST /api/cvv/validate` | Sesión | Valida y consume el último código |
| `GET /api/cvv/status/{code_id}` | Sesión | Estado de un código, sin su valor |
| `POST /api/cvv/invalidate` | Sesión | Invalida un código activo |
| `POST /api/cvv/expire` | Sesión | Fuerza el vencimiento (pruebas) |

### Historial

| Ruta | Acceso | Descripción |
|---|---|---|
| `GET /api/history` | Sesión | Eventos propios; filtros `event_type`, `status`, `page`, `page_size` |
| `GET /api/history/{event_id}` | Sesión | Un evento propio |

### Administración

| Ruta | Acceso | Descripción |
|---|---|---|
| `GET /api/admin/overview` | Administrador | Totales globales |
| `GET /api/admin/security-events` | Administrador | Eventos de todas las cuentas |
| `GET /api/admin/users` | Administrador | Lista de cuentas |
| `PATCH /api/admin/users/{user_id}` | Administrador | Activa o desactiva una cuenta |

### Sistema

| Ruta | Acceso | Descripción |
|---|---|---|
| `GET /api/health` | Público | Estado del servicio y la base |
| `GET /api/system/environment` | Público | Modo y proveedores |
| `GET /api/system/settings` | Sesión | Ajustes de simulación |
| `PUT /api/system/settings` | Administrador | Cambia los ajustes (administrador) |
| `GET /api/dashboard` | Sesión | Datos del panel |

### Visa (Sandbox)

| Ruta | Acceso | Descripción |
|---|---|---|
| `GET /api/visa/status` | Administrador | Proveedor, configuración y capacidades |
| `POST /api/visa/generate` | Administrador | dCVV2 Generate |
| `POST /api/visa/enroll` | Administrador | Inscripción |
| `POST /api/visa/unenroll` | Administrador | Baja |
| `POST /api/visa/inquiry` | Administrador | Consulta de inscripción |

## Ejemplo

```http
POST /api/cvv/generate
{"card_id": "…", "ttl_hours": 6}
```

```json
{
  "id": "…", "card_id": "…", "status": "active",
  "created_at": "2026-12-24T18:00:00Z", "expires_at": "2026-12-25T00:00:00Z",
  "consumed_at": null, "provider": "local_simulation", "simulated": true,
  "label": "SIMULADO — NO UTILIZAR PARA COMPRAS REALES", "code": "042"
}
```

`POST /api/cvv/validate` responde 200 tanto si acepta como si rechaza; mire `accepted` y `result`: `valid`, `incorrect_code`, `expired_code`, `already_used`, `invalidated_code`, `code_locked`, `card_disabled`, `card_expired` o `no_code`. Un formato incorrecto devuelve 422.

## Errores

```json
{"error": {"code": "not_found", "message": "…", "request_id": "…"}}
```

| Estado | Significado |
|---|---|
| 401 | Sin sesión, credenciales incorrectas o `mfa_required` |
| 403 | Rol insuficiente, `csrf_failed` u `origin_rejected` |
| 404 | No existe o pertenece a otra cuenta |
| 409 | Conflicto con el estado actual |
| 422 | Datos no válidos; `fields` indica cuáles, sin repetir su valor |
| 429 | Límite superado; vea `Retry-After` |
| 502, 503, 504 | Error del proveedor Visa o de su configuración |

`request_id` coincide con la cabecera `X-Request-ID` y con el historial.

## Rutas no incluidas

`POST /api/visa/authenticate` no existe porque Visa no publica ese endpoint. Vea [VISA_INTEGRATION.md](VISA_INTEGRATION.md).
