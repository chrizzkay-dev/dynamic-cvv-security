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
- **Respuestas de error:** la guía de cifrado no dice si van cifradas. El adaptador descarta siempre su contenido.
- **Disponibilidad por región:** consulte la matriz de disponibilidad del portal.

No se usa `VISA_API_KEY`: pertenece al método X-Pay-Token, que la documentación de dCVV2 no menciona.

## Cifrado de mensajes (MLE)

El portal lo marca como **obligatorio** para dCVV2 Generate y dCVV2 Management (comprobado el 2026-12-24). El adaptador envía `{"encData": "<JWE>"}` y la cabecera `keyId`. Usa RSA-OAEP-256 y A128GCM, con `iat` en milisegundos: Visa acepta el mensaje durante dos minutos, así que el reloj del equipo debe estar en hora. Las respuestas con `encData` se descifran con la clave privada MLE.

## Comprobado contra el Sandbox (2026-12-24)

Consulta y generación responden HTTP 200 con los datos de prueba del portal. Diferencias con la referencia: la respuesta llega **sin envoltura** (`dCVV2GenerationResponse`, etc.), `pan` se devuelve como texto y cada código trae `dCVV2Value` y `dCVV2Expiry`, que el adaptador descarta. `panExpDt` usa el formato `AAAA-MM`. Inscribir y dar de baja también responden HTTP 200 con código `00`, pero la consulta siguió devolviendo `enrolled: false` justo después de inscribir. Dos consultas separadas devolvieron además el mismo `tranId`, lo que apunta a que el Sandbox da respuestas fijas; Visa no lo confirma en la documentación consultada. El panel muestra el valor de `enrolled` tal como llega.

## Activar el Sandbox

1. Cree una cuenta en https://developer.visa.com/ y verifique el correo.
2. **Add new project**: ponga nombre y descripción y elija *Visa dCVV2 Generate*. Si aparece un candado, use **Request access**; Visa decide si lo concede.
3. Genere en su equipo dos claves RSA de 2048 bits con sus solicitudes (CSR), una para la conexión y otra para el cifrado. Visa exige CN, OU, O, L, ST y C; la de cifrado lleva además `UID` con el Key ID. Guárdelas fuera del repositorio, por ejemplo en `C:\Users\USUARIO\visa-certs`.
   - **Credentials > Two-Way SSL > Add credential for inbound > Add CSR > Submit my own CSR.** Descargue el certificado y, en **Common Certificates**, las CA raíz y emisora de Sandbox. Una las dos CA en un solo `ca.pem`.
   - **Message Level Encryption > Generate key ID > Add CSR.** Despliegue la fila y descargue **Server Certificate**.
   - El usuario y la contraseña están al desplegar la fila de la credencial Two-Way SSL.
   - **Test Data** muestra el PAN de prueba, `clientId` y `agentId`. Generate y Management usan datos distintos: los de Management van en `VISA_MANAGEMENT_*`.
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
VISA_MLE_KEY_ID=
VISA_MLE_SERVER_CERTIFICATE_PATH=C:/Users/USUARIO/visa-certs/mle-server.pem
VISA_MLE_PRIVATE_KEY_PATH=C:/Users/USUARIO/visa-certs/mle-key.pem
VISA_CLIENT_ID=
VISA_AGENT_ID=
VISA_SANDBOX_TEST_PAN=
VISA_SANDBOX_TEST_PAN_EXPIRY=
VISA_MANAGEMENT_CLIENT_ID=
VISA_MANAGEMENT_TEST_PAN=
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
