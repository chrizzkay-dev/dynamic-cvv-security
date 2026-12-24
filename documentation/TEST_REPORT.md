# Informe de pruebas

Ejecutado el 24 de diciembre de 2026 en Windows 11 con Python 3.14.3 y Node.js 26.13.0.

| Conjunto | Resultado |
|---|---|
| Backend con SQLite (Pytest) | 104 de 104 |
| Backend con PostgreSQL 17 (Pytest) | 104 de 104 |
| Componentes (Vitest) | 19 de 19 |
| Extremo a extremo (Playwright, Edge, compilación de producción) | 9 de 9 |
| Tipos (TypeScript estricto) | Sin errores |
| `pip-audit` y `npm audit` | Sin vulnerabilidades conocidas |
| Alembic: modelos y migración | Sin diferencias |

Para repetirlo: `powershell -ExecutionPolicy Bypass -File scripts\test.ps1`.

## Cobertura funcional

| Requisito | Archivo |
|---|---|
| Autenticación, MFA, tokens, CSRF, límite de inicio de sesión | `backend/tests/test_auth.py` |
| Tarjetas, rechazo de datos de pago, aislamiento entre cuentas | `backend/tests/test_cards.py` |
| Generación, validación, vencimiento, reutilización, bloqueo, concurrencia | `backend/tests/test_simulator.py` |
| Historial, panel, administración, ajustes | `backend/tests/test_history_admin.py` |
| Contrato Visa, errores, reintentos, ausencia de sustitución silenciosa | `backend/tests/test_visa.py` |
| Cabeceras, CORS, inyección, errores, registros, configuración | `backend/tests/test_security.py` |
| Pantallas, cuenta atrás, errores, cliente HTTP | `frontend/tests/` |
| Recorridos completos, móvil, CSP | `frontend/e2e/app.spec.ts` |

En la prueba de concurrencia, 8 hilos validan a la vez el mismo código, 5 veces seguidas. Siempre se acepta exactamente uno.

## Errores encontrados y corregidos

- El generador se desbordaba en móvil con alias largos.
- El vencimiento se mostraba como `5/2029` en lugar de `05/2029`.

## No probado

- **Visa Sandbox real:** el adaptador se probó con respuestas simuladas según la referencia oficial.
- **Imágenes Docker:** Docker Desktop no arrancó en el equipo. `docker compose config` es válido, pero las imágenes no se han construido y la opción PostgreSQL de `setup.ps1` no se ha ejecutado. PostgreSQL se probó con una instalación temporal.
- Firefox y Safari, lectores de pantalla, carga y penetración.
- La vigencia se probó adelantando el reloj, no esperando horas reales.
