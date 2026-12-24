# Manual de usuario

La franja **SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES** está siempre visible. Nunca escriba datos de una tarjeta real: no hacen falta y la aplicación los rechaza cuando los reconoce.

## Cuenta

1. En **Crear cuenta** elija usuario, correo y una contraseña de al menos 12 caracteres.
2. La sesión se renueva sola mientras la use, hasta 7 días sin actividad.
3. No hay recuperación de contraseña: guárdela en un gestor.

## Secciones

### Dashboard
Totales de tarjetas y códigos, últimos eventos, modo de operación y estado de las integraciones. Los totales se conservan aunque elimine una tarjeta.

### Mis tarjetas
**Crear tarjeta** pide un alias y un vencimiento. El identificador `SIM-VISA-…` lo pone el sistema. Puede cambiar el alias, desactivar, activar o eliminar. Eliminar borra también sus códigos, pero no el historial.

### Generador CVV
1. Elija tarjeta y vigencia (1, 2, 6, 12 o 18 horas).
2. Pulse **Generar código simulado**. La franja verde bajo el código se acorta con el tiempo.
3. Anote los 3 dígitos: se muestran **una sola vez** y desaparecen al salir de la página.

Al generar otro código, el anterior queda invalidado. **Forzar vencimiento** permite probar un código vencido sin esperar.

### Validación
Escriba el código y pulse **Validar código**, o use **Probar un caso**, que prepara y ejecuta cada situación:

| Caso | Resultado |
|---|---|
| Código válido | Aceptado; queda consumido |
| Código incorrecto | Rechazado; al quinto fallo se bloquea |
| Código vencido | Rechazado |
| Código ya utilizado | Rechazado |
| Tarjeta desactivada | Rechazado; la tarjeta se reactiva al terminar |
| Solicitud inválida | Rechazado por formato |

Siempre se compara con el **último** código de la tarjeta. Un código anterior reemplazado aparece como incorrecto.

### Historial
Eventos con fecha, estado, entorno e identificadores. Filtre por tipo o estado y pulse un evento para ver el detalle. Los códigos nunca aparecen.

### Seguridad
- **Verificación en dos pasos:** confirme su contraseña, añada la clave a una aplicación TOTP y escriba el código de 6 dígitos. Conserve la clave: no hay códigos de respaldo.
- **Contraseña:** al cambiarla se cierran las demás sesiones.

### Administración (solo administradores)
Resumen global, activación de cuentas, eventos de todos los usuarios y pruebas de la integración con Visa. Con el proveedor ficticio, cada respuesta indica **RESPUESTA FICTICIA**.

### Configuración
Un administrador puede cambiar la vigencia predeterminada, los intentos permitidos (3 a 10) y si se admiten cuentas nuevas.

## Límites de uso

Por minuto y cuenta: 20 generaciones y 30 validaciones. Al superarlos, la aplicación indica cuántos segundos esperar.
