# Asistencia manual con Spring Boot

Este servicio registra y anula entradas y salidas individuales desde la pantalla **Asistencia manual**. Next.js sigue consultando el historial en Flask. Ambos servicios escriben y leen la misma base PostgreSQL con el [esquema V9](../docs/schema_postgres.sql).

Flask comprueba la sesión local o el token de Firebase, según el modo de acceso. Devuelve el usuario y su rol mediante `/api/me`. Java requiere `staff` o `admin` para registrar y `admin` para anular. Las operaciones por lote, las justificaciones y el servicio USB siguen en Python.

## Arranque local

1. Usa Java 21, Maven y una base PostgreSQL de desarrollo con el esquema V9. Arranca la API Flask de esta copia con su configuración de desarrollo.
2. En PowerShell, configura la conexión con la misma base y arranca Java desde la raíz del repositorio. Sustituye los datos de ejemplo por los de tu entorno de desarrollo.

   ```powershell
   $env:ATTENDANCE_JDBC_URL = 'jdbc:postgresql://127.0.0.1:5432/zenkay_dev'
   $env:ATTENDANCE_DB_USER = 'zenkay_dev'
   $env:ATTENDANCE_DB_PASSWORD = 'contraseña-local'
   mvn -f attendance-java/pom.xml spring-boot:run
   ```

3. Agrega `NEXT_PUBLIC_MANUAL_ATTENDANCE_API_URL=http://127.0.0.1:5051` a `.env.local` y reinicia Next.js. Abre **Asistencia manual**, inicia sesión y prueba una entrada o salida individual. Con una cuenta `admin` podrás anularla y comprobar su estado en el historial. Si quitas la variable y reinicias Next.js, ese flujo vuelve a Flask.

Java escucha en `127.0.0.1:5051` y consulta Flask en `127.0.0.1:5050`. Si usas otro puerto para Flask, configura `ATTENDANCE_AUTH_API`. `SCHOOL_ID`, `SCHOOL_TIMEZONE` y `KIOSK_ALLOWED_ORIGINS` deben coincidir con la instalación que estés probando. Cuando el servicio Java está seleccionado, los errores se muestran en la interfaz para que el operador pueda reintentar la misma solicitud.

Para usar una cuenta local sin Internet, inicia también Java con `ZENKAY_LOCAL_AUTH=1`. La sesión local se valida en Flask. [Modo de operación local](../docs/OPERACION_LOCAL.md)

## Contrato

| Operación | Petición | Resultado |
| --- | --- | --- |
| Registrar | `POST /api/manual-attendance` con `{ "studentId": "…", "type": "entrada" }` e `Idempotency-Key` como UUID | `201` al crear, `200` al repetir la misma solicitud o `409` al reutilizar la clave con otros datos |
| Anular | `POST /api/manual-attendance/{id}/void` con `{ "reason": "…" }` | `200` al anular o repetir la misma anulación. La fila conserva el motivo, el autor y la fecha |

Ambos endpoints requieren el token de Firebase en el modo Google o la cookie de sesión en el modo local. La página conserva la clave de un intento fallido mientras está abierta. PostgreSQL usa la clave primaria existente para deduplicar, incluso si varias solicitudes llegan al mismo tiempo. El movimiento y la notificación pendiente se escriben en una transacción. La anulación cambia el estado de la notificación si todavía está pendiente. Flask procesa la cola de correo.

## Pruebas de integración

Usa una **base exclusiva para pruebas**. El test crea y limpia un esquema temporal, carga el SQL V9 y usa un servidor de autenticación simulado con perfiles ficticios.

```powershell
$env:ATTENDANCE_TEST_JDBC_URL = 'jdbc:postgresql://127.0.0.1:5432/zenkay_test'
$env:ATTENDANCE_TEST_DB_USER = 'zenkay_test'
$env:ATTENDANCE_TEST_DB_PASSWORD = 'contraseña-de-pruebas'
mvn -f attendance-java/pom.xml test
```

La suite comprueba reintentos concurrentes, reutilización de la clave con datos distintos, permisos y auditoría de anulación. Maven omite estas pruebas cuando `ATTENDANCE_TEST_JDBC_URL` está ausente.
