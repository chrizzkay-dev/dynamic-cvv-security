# Evaluación de seguridad

Autoevaluación del desarrollo, no una auditoría independiente. Que las pruebas pasen **no demuestra que la aplicación sea segura**.

## Controles

| Riesgo | Control | Prueba |
|---|---|---|
| Datos reales de tarjeta | Sin campos para PAN, CVV, PIN u OTP; campos desconocidos rechazados; textos con 12 o más dígitos rechazados | Sí |
| Robo de contraseñas | Argon2id; respuesta igual para usuario inexistente | Sí |
| Robo de sesión | Cookies HttpOnly y SameSite=Strict; acceso de 15 min; refresco de un solo uso; revocación en servidor | Sí |
| CSRF | Token ligado a la sesión, comprobación de `Origin` y SameSite | Sí |
| XSS | Escapado de React y CSP con nonce, sin `unsafe-inline` en scripts | Cabecera |
| Inyección SQL | Consultas parametrizadas del ORM | Sí |
| Acceso a datos ajenos | Propiedad comprobada en cada recurso; responde 404 | Sí |
| Elevación de privilegios | El rol no se puede enviar; administrador solo por consola | Sí |
| Adivinar códigos | Límite por cuenta y bloqueo del código tras 5 fallos | Sí |
| Doble uso | Actualización condicional atómica | Sí, 8 hilos |
| Fuga de códigos | HMAC con clave externa; se muestran una vez; no van a registros ni historial | Sí |
| Fuga en errores | Mensajes genéricos con identificador; nunca se devuelve el valor recibido | Sí |
| Fuga en registros | Redacción por nombre de campo y patrón de PAN | Sí |
| TOTP repetido | Se guarda el último paso usado; secreto cifrado (Fernet) | Sí |
| Configuración insegura | El backend no arranca con secretos cortos o iguales, CORS `*` o producción sin HTTPS | Sí |
| Dependencias | `pip-audit` y `npm audit` | Sin avisos el 2026-12-24 |

## Riesgos no resueltos

| Riesgo | Gravedad en local | Qué haría falta |
|---|---|---|
| Límite de peticiones en memoria: se reinicia con el proceso y no se comparte | Baja | Redis o pasarela |
| Tras el proxy de Next.js, todos los navegadores comparten IP; el límite por IP es común. No se confía en `X-Forwarded-For` porque es falsificable | Baja | Proxy de confianza configurado |
| Un tercero puede agotar los intentos de una cuenta y bloquear su acceso durante un minuto | Baja | Límite combinado y alertas |
| El registro revela si un usuario o correo existe | Baja | Verificación por correo |
| Sin verificación de correo, recuperación de cuenta ni códigos de respaldo MFA | Media | Servicio de correo |
| Sin HTTPS en local | Baja | Proxy TLS y `COOKIE_SECURE=true` |
| Secretos en `.env` sin cifrar | Media | Gestor de secretos |
| Base de datos y registros sin cifrado propio ni política de retención | Media | Cifrado de disco y retención |
| Los eventos pueden modificarse con acceso a la base | Media | Registro de solo adición externo |
| La CSP permite estilos en línea y Swagger usa recursos de jsDelivr | Baja | Swagger se desactiva en producción |
| El rechazo de textos con números de tarjeta es heurístico | Baja | Formación y revisión |
| Las imágenes Docker no están fijadas por *digest* ni analizadas | Media | Análisis en CI |

No se hizo prueba de penetración, análisis dinámico (DAST) ni prueba de carga.

## PCI DSS

En simulación no hay datos de titulares, por lo que no se procesa información dentro del alcance de PCI DSS. Una versión con tarjetas reales cambiaría eso por completo:

- El CVV2 y el dCVV2 son **datos sensibles de autenticación**. No pueden conservarse tras la autorización, ni siquiera cifrados; los emisores tienen excepciones limitadas y justificadas.
- El PAN almacenado debe ser ilegible y con gestión formal de claves, normalmente con HSM.
- Harían falta segmentación de red, control de acceso y MFA administrativo, registros protegidos y revisados, gestión de vulnerabilidades, análisis ASV, pruebas de penetración y evaluación por QSA o SAQ según el caso.
- Este prototipo **no** cumple esos requisitos. Conviene diseñar la solución para que el PAN nunca llegue a la aplicación.

Consulte a un asesor cualificado (QSA) antes de tratar datos reales.

## Buenas prácticas

- No suba `.env`, certificados ni claves; `.gitignore` los excluye.
- No exponga los puertos 3000 y 8000 a Internet.
- Repita las auditorías de dependencias con `scripts\test.ps1`.
