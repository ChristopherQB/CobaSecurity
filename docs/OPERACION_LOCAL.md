# Operación local del plantel

El modo sin internet permite iniciar sesión y registrar asistencia en una sola PC con Windows. La aplicación, las APIs y PostgreSQL están en el mismo equipo. El envío SMTP se pausa en este modo y los avisos quedan en PostgreSQL. Antes de usar datos reales o habilitar el lector, consulta la [guía de privacidad del alumnado](PRIVACIDAD.md).

Para tres puestos que comparten un servidor, consulta la [guía del piloto por red local](PILOTO_RED_LOCAL.md).

## Preparar la computadora

1. Instala las dependencias con Internet antes del primer uso. Copia `.env.example` a `.env.local` y `docs/.env.example` a `docs/.env`. Usa el mismo host `127.0.0.1` para la web y los servicios. Configura `DATABASE_URL` con PostgreSQL local y la clave Fernet que usa el lector.
2. Para una base nueva, carga `docs/schema_postgres.sql`. Para una base V9 existente, respáldala y aplica `docs/ACTUALIZAR_OPERACION_LOCAL.sql` con el propietario de las tablas. Conserva una copia protegida de la clave Fernet por separado. Verifica periódicamente que el respaldo se pueda restaurar.
3. Crea cuentas nominativas para el personal mediante PowerShell desde la raíz del repositorio. La herramienta pide la contraseña de forma interactiva. Si se vuelve a ejecutar para el mismo usuario, actualiza su contraseña y rol y revoca las sesiones anteriores.

   ```powershell
   .\docs\venv\Scripts\python.exe docs\create_local_account.py direccion admin
   .\docs\venv\Scripts\python.exe docs\create_local_account.py recepcion staff
   ```

4. En `docs/.env` indica una base PostgreSQL explícita en `127.0.0.1` y el usuario de la aplicación. Si cambiaste `SCHOOL_ID`, usa el mismo valor en `NEXT_PUBLIC_SCHOOL_ID` de `.env.local` antes de compilar. Termina la preparación en la misma PC que usará el plantel.
5. Con las dependencias instaladas, compila la aplicación una vez. Para el perfil Java, empaqueta Spring Boot en la misma preparación.

   ```powershell
   mvn -f attendance-java/pom.xml package
   .\iniciar_offline.bat preparar java
   ```

6. Desconecta internet, ejecuta `.\iniciar_offline.bat iniciar java` y abre [CobaSecurity local](http://127.0.0.1:9002). El arranque usa los archivos ya compilados y Java toma la conexión y el identificador de plantel del mismo entorno que Flask. Para el lector previamente instalado y autorizado, ejecuta `.\iniciar_offline.bat iniciar java con-lector`. Para una instalación solo con Flask, usa `flask` en los dos comandos del iniciador y omite Maven. Si únicamente necesitas capturas manuales, instala con `.\INSTALAR_WINDOWS.bat sin-lector`.

Durante la operación diaria, conserva PostgreSQL encendido. El perfil sin internet usa cuentas con contraseñas protegidas mediante scrypt y sesiones revocables de ocho horas. Si cambias la versión o las variables públicas de la web, prepara de nuevo el perfil. Los ejecutores con Google y de desarrollo se documentan por separado. [Servicio de Java](../attendance-java/README.md)

### Dos remitentes y cola SMTP

Para procesar los avisos ya en cola, cierra los servicios del modo sin internet y arranca el modo local con `.\iniciar_local.bat` cuando el plantel autorice la conexión SMTP. Si necesitas conservar el registro individual en Java durante ese arranque, usa `.\iniciar_local.bat java` con la [configuración JDBC](../attendance-java/README.md#arranque-local).

Configura un par `SMTP_ENTRADA_USER` / `SMTP_ENTRADA_PASSWORD` y otro `SMTP_SALIDA_USER` / `SMTP_SALIDA_PASSWORD` en `docs/.env`. Puedes usar `SMTP_ENTRADA_FROM` y `SMTP_SALIDA_FROM` para alias autorizados. Ambos usan `SMTP_HOST`, `SMTP_PORT` y `SMTP_TLS`. Los modos de TLS admitidos son `starttls` y `ssl`. Si el relay autorizado no requiere usuario y contraseña, configura únicamente su `SMTP_*_FROM`. Si un movimiento carece de variables específicas, el par antiguo `GMAIL_USER` / `GMAIL_APP_PASSWORD` sigue disponible.

Para más de 500 avisos diarios, confirma con el administrador la capacidad contratada del servicio transaccional o del relay institucional. Dos identidades permiten distinguir las notificaciones y cada una debe respetar su cuota. Reparte el envío en el tiempo y prueba ambas rutas con destinatarios autorizados antes de habilitar el volumen real.

La cola registra la hora del movimiento original. Las caídas de conectividad y las respuestas temporales se reintentan con espera creciente. Un error de destinatario queda visible en el estado `failed`. Un correo ya aceptado por SMTP puede llegar aunque la asistencia se anule después. En caso de corte justo después de que SMTP acepte un mensaje, el reintento conserva su `Message-ID`, aunque el proveedor puede entregar el aviso dos veces.

## Revisar PostgreSQL y el lector

- Ejecuta `docs/AUDITAR_OPERACION.sql` desde PostgreSQL para revisar movimientos sin alumno, anulaciones incompletas, plantillas faltantes y estado de la cola. El diagnóstico muestra cantidades y no necesita escribir datos. Revisa los resultados de la base real antes de agregar restricciones a registros históricos.
- El ZK9500 usa ZKFinger SDK para Windows. El fabricante también lista SLK20R, ZK6500 y ZK8500R para esa familia de SDK. Son candidatos a una prueba física con `ZKFINGER_DEVICE_INDEX`, que por defecto es `0`. Comprueba enrolamiento, re-enrolamiento, identificación y reconexión antes de poner otro modelo en operación. [ZKFinger SDK para Windows](https://www.zkteco.com/en/ZKFingerSDKforWindows)
- Para un lector de otra familia se requiere un adaptador de su fabricante y una prueba de compatibilidad de plantillas. Planea volver a enrolar si los formatos son diferentes. `docs/fingerprint_reader.py` concentra la detección y conexión actual.

## Calendario escolar y reportes

En **Configuración del plantel** registra el horario de entrada y los minutos de tolerancia. En **Días lectivos** guarda las fechas oficiales de cada mes. Un mes sin configurar permite consultar movimientos, pero sus reportes dejan sin calcular ausencias y porcentaje. Guarda una lista vacía para marcar un mes sin clases. El sistema usa la primera entrada válida del día para contar presencia y retardos; las anulaciones y los días futuros se excluyen.

Las fechas se agrupan por el día que PostgreSQL guardó en `local_date`. Las horas se muestran según `SCHOOL_TIMEZONE` (por defecto `America/Merida`). Los reportes de grupo parten del padrón activo disponible; para reconstruir altas y bajas de periodos anteriores se necesita un padrón histórico.

## Prueba de aceptación en el plantel

1. Desconecta Internet y arranca la versión compilada en el perfil sin internet. Inicia sesión con una cuenta de pruebas. Registra una entrada manual y comprueba que aparece en el historial.
2. Con el lector físico, prueba una entrada y una salida. Desconecta el USB y verifica que la asistencia manual siga disponible. Conecta el lector y vuelve a iniciar el modo de captura.
3. Comprueba que, aun al volver la conexión, el perfil sin internet mantiene los avisos en cola y rechaza el correo de prueba. En una prueba separada, inicia el modo local con SMTP autorizado, comprueba los dos remitentes con datos ficticios y verifica que el mensaje conserva la hora original de asistencia.
