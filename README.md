# Dynamic CVV Security App

Prototipo educativo que muestra cómo funciona un código de seguridad dinámico: se genera, caduca, se valida una sola vez y queda registrado.

> **SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES.** Los códigos son números aleatorios. No usan el algoritmo dCVV2 de Visa y no sirven para ninguna tarjeta real.

## Qué hace

- Gestiona tarjetas **ficticias** con un identificador interno (`SIM-VISA-…`), nunca un número de tarjeta.
- Genera códigos simulados con vigencia de 1, 2, 6, 12 o 18 horas.
- Valida códigos de forma atómica: un código solo puede consumirse una vez, aunque lleguen peticiones simultáneas.
- Reproduce los casos válido, incorrecto, vencido, ya utilizado, tarjeta desactivada y solicitud inválida.
- Registra eventos de seguridad sin guardar códigos.
- Incluye cuentas, roles, verificación en dos pasos (TOTP) y panel de administración.
- Deja preparado un adaptador para el Sandbox de **Visa dCVV2 Generate**.

## Qué no hace

- No acepta ni guarda PAN, CVV, PIN u OTP reales.
- No calcula, deduce ni imita códigos de tarjetas reales.
- No se conecta a Visa por defecto, ni admite el entorno de producción de Visa.
- No admite Mastercard: solo existe el punto de extensión.
- No es un producto certificado ni auditado (PCI DSS, prueba de penetración).

## Inicio rápido (Windows 11)

Requiere Python 3.14 y Node.js 26. Desde la carpeta del proyecto:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Sqlite
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

| Servicio | Dirección local |
|---|---|
| Aplicación | http://localhost:3000 |
| API | http://127.0.0.1:8000 |
| Swagger | http://127.0.0.1:8000/docs |

Sin `-Sqlite`, el instalador usa PostgreSQL en Docker, que es la base principal del proyecto. Detalles en [INSTALLATION.md](documentation/INSTALLATION.md).

Cree su cuenta en la aplicación. Para hacerla administradora, en `backend`:

```powershell
.\.venv\Scripts\python -m app.cli promote-admin su-correo@ejemplo.com
```

## Modos

| `VISA_PROVIDER` | Comportamiento |
|---|---|
| `disabled` | Rutas Visa apagadas. La simulación local funciona igual. |
| `mock` | Respuestas ficticias etiquetadas. No se contacta con Visa. Es el valor de `.env.example`. |
| `sandbox` | Llamadas reales al Sandbox. Requiere certificado y credenciales del portal. |

Nunca hay sustitución silenciosa: cada petición indica el proveedor y se rechaza si no es el configurado. Guía: [VISA_INTEGRATION.md](documentation/VISA_INTEGRATION.md).

## Documentación

- [Instalación](documentation/INSTALLATION.md)
- [Manual de usuario](documentation/USER_GUIDE.md)
- [Arquitectura](documentation/ARCHITECTURE.md)
- [Referencia de la API](documentation/API_REFERENCE.md)
- [Evaluación de seguridad](documentation/SECURITY.md)
- [Integración con Visa](documentation/VISA_INTEGRATION.md)
- [Informe de pruebas](documentation/TEST_REPORT.md)
- [Informe final y progreso](documentation/FINAL_REPORT.md)

## Limitaciones principales

- La integración con Visa no se ha ejecutado contra el Sandbox real: faltan credenciales.
- Visa no documenta públicamente un endpoint *Authenticate* para dCVV2, así que no se implementa.
- El límite de peticiones vive en memoria y sirve para un solo proceso.
- No hay recuperación de contraseña ni verificación de correo.

## Posibles mejoras

Sandbox real con credenciales, limitador compartido (Redis), recuperación de cuenta, passkeys, códigos de respaldo para MFA, exportación de auditoría y un proveedor Mastercard con su propia documentación y acceso autorizado.
