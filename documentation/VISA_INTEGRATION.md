# Integración con Visa Developer Sandbox

Documentación consultada el 24 de diciembre de 2026.

## Estado

| Elemento | Estado |
|---|---|
| Adaptador y contrato HTTP | Implementado; probado con respuestas simuladas |
| Conexión real al Sandbox | **No probada**: faltan credenciales y certificado |
| Producción | Bloqueada en el código |

Tener cuenta en Visa Developer **no autoriza transacciones de producción**. Según Visa, el producto es para bancos emisores y terceros aprobados, y el BIN debe registrarse mediante un cuestionario (CIQ).

## Qué documenta Visa

Servidor: `https://sandbox.api.visa.com`. Autenticación: Two-Way SSL (mTLS) más HTTP Basic.

| Operación | Endpoint | Ruta local |
|---|---|---|
| Generar | `POST /dCVV2/v1/PanDB/dCVV2GenerationRequest` | `POST /api/visa/generate` |
| Inscribir | `POST /dCVV2/v1/PanDB/Enroll` | `POST /api/visa/enroll` |
| Dar de baja | `POST /dCVV2/v1/PanDB/Unenroll` | `POST /api/visa/unenroll` |
| Consultar | `POST /dCVV2/v1/PanDB/Inquiry` | `POST /api/visa/inquiry` |

Visa admite de 1 a 24 códigos por llamada y una vigencia de 1 a 18 horas enteras. La vigencia la fija el emisor en el CIQ, no la petición.

Fuentes: [descripción](https://developer.visa.com/docs/visa-dcvv2-generate), [referencia](https://developer.visa.com/api-reference/visa-dcvv2-generate), [Two-Way SSL](https://developer.visa.com/pages/working-with-visa-apis/two-way-ssl), [cifrado de mensajes](https://developer.visa.com/pages/encryption_guide).

## Qué no se pudo verificar

- **Authenticate:** las direcciones probadas para ese producto devuelven 404 y la referencia no incluye esa operación. No hay ruta `/api/visa/authenticate`; el adaptador responde `visa_capability_unavailable` y el panel la muestra como «No disponible».
- **Campos de cada código** dentro de `dCVV2ItemList`: la referencia solo indica «object».
- **Formato de `panExpDt`** y campos obligatorios: no se especifican.
- **Message Level Encryption:** Visa la exige en algunas API, pero no indica si en esta. No está implementada. Si su proyecto la requiere, habrá que añadir `encData` y la cabecera `keyId`.
- **Disponibilidad por región:** consulte la matriz de disponibilidad del portal.

No se usa `VISA_API_KEY`: pertenece al método X-Pay-Token, que la documentación de dCVV2 no menciona.

## Activar el Sandbox

1. Cree una cuenta en https://developer.visa.com/ y verifique el correo.
2. **Add new project**: ponga nombre y descripción y elija *Visa dCVV2 Generate*. Si aparece un candado, use **Request access**; Visa decide si lo concede.
3. En el proyecto, entorno Sandbox, abra **Credentials > Two-Way SSL > Add Credential for Inbound** y luego **Add CSR**. La opción más sencilla es **Generate a CSR for me**. Guarde la clave privada en cuanto el portal la ofrezca.
   - Cuando el certificado esté emitido, descárguelo junto con las CA de Sandbox (**Common Certificates**).
   - En la misma sección, despliegue la fila del usuario *HTTP Basic Authentication* para ver usuario y contraseña.
   - Guarde los archivos fuera del repositorio, por ejemplo en `C:\Users\USUARIO\visa-certs`. Si descarga varias CA, únalas en un solo `ca.pem`.
   - Busque el PAN de prueba, `clientId` y `agentId` en los datos de prueba del proyecto. La guía pública no indica dónde aparecen; si no están, pídalos al soporte de Visa.
4. Complete `.env` usted mismo. No comparta estos valores por chat ni correo:

```dotenv
VISA_PROVIDER=sandbox
VISA_ENVIRONMENT=sandbox
VISA_BASE_URL=https://sandbox.api.visa.com
VISA_USER_ID=
VISA_PASSWORD=
VISA_CERTIFICATE_PATH=C:/Users/USUARIO/visa-certs/cert.pem
VISA_PRIVATE_KEY_PATH=C:/Users/USUARIO/visa-certs/key.pem
VISA_CA_PATH=C:/Users/USUARIO/visa-certs/ca.pem
VISA_CLIENT_ID=
VISA_AGENT_ID=
VISA_SANDBOX_TEST_PAN=
VISA_SANDBOX_TEST_PAN_EXPIRY=
```

5. Compruebe la configuración desde `backend`. No envía nada a Visa ni muestra secretos:

```powershell
.\.venv\Scripts\python -m app.cli check-visa
```

6. Reinicie el backend, entre como administrador y abra **Administración, Integración con Visa**. Si falta algo, se indica qué variable.
7. Empiece por **Consultar inscripción**, que no modifica nada.

`VISA_SANDBOX_TEST_PAN` debe ser **solo** el número de prueba que entrega el portal. El código no puede distinguirlo de uno real: es responsabilidad de quien configura. Ninguna ruta acepta un PAN.

## Comportamiento

- El cliente indica `provider` en cada petición. Si no coincide con el configurado: `409 visa_provider_mismatch`. Nunca se recurre a la simulación.
- `visa_authorized` es `false` en el proveedor ficticio.
- Tiempo máximo: 10 s. Se reintenta una vez si no hubo conexión; tras enviar la petición, solo se repite la consulta.
- Un tiempo agotado al generar, inscribir o dar de baja significa **resultado desconocido**: consulte antes de repetir.
- El PAN y los códigos que devuelve Visa se descartan en el adaptador; solo se informa cuántos llegaron.
- Cada operación se registra con el entorno `visa_mock` o `visa_sandbox` y su identificador de solicitud. Ese identificador es interno: no se envía a Visa porque no documenta una cabecera para ello en esta API.

## Antes de producción

Requiere acuerdo con Visa, registro del BIN, proyecto y certificados de producción, cumplimiento PCI DSS y una revisión de seguridad independiente. Vea [SECURITY.md](SECURITY.md).
