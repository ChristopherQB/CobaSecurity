# CobaSecurity · ZENKAY

![Java 21](https://img.shields.io/badge/Java-21-E76F00)
![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.5-6DB33F?logo=springboot&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-API-3B434A?logo=flask&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-Next.js-3178C6?logo=typescript&logoColor=white)

Sistema de asistencia escolar desarrollado para el **COBACAM, Plantel 10 Chicbul, Campeche**. El personal puede registrar entradas y salidas con un lector de huellas USB o desde la interfaz web, corregir movimientos con auditoría y consultar reportes. En una PC con Windows, el registro sigue disponible cuando se cae internet y los avisos a las familias quedan en cola.

**Java 21 y Spring Boot** implementan el registro manual individual y la anulación. **PostgreSQL** guarda los movimientos y la cola de correo. **Python y Flask** gestionan las sesiones, las consultas, el lector ZKTeco y el envío SMTP. La interfaz está hecha con **Next.js y TypeScript**.

*School attendance system with a Java and Spring Boot API, PostgreSQL, USB fingerprint integration, and offline operation on a single Windows PC.*

[Arquitectura](#arquitectura) · [API en Java](#api-de-asistencia-manual) · [Inicio en Windows](#inicio-en-windows) · [Pruebas](#pruebas)

La variante [CobaSecurity-Offline](https://github.com/ChristopherQB/CobaSecurity-Offline) documenta el arranque de la aplicación ya compilada con cuentas locales y el envío de correo en pausa.

## Capturas

Capturas de una demo local con datos ficticios y sin lector USB conectado.

### Control biométrico

![Controles de entrada y salida y estado del lector ZKTeco en la demo](docs/capturas/control-biometrico.png)

### Panel de control

![Resumen y movimientos de asistencia de ejemplo](docs/capturas/panel.png)

### Alumnos

![Listado de alumnos ficticios con filtros por nombre y grupo](docs/capturas/alumnos.png)

### Asistencia

![Calendario e historial de asistencia con registros ficticios](docs/capturas/asistencia.png)

### Asistencia manual

![Filtros de alumnos y controles de entrada y salida manual](docs/capturas/registro-manual.png)

## Funcionalidades

- **Asistencia biométrica y manual.** Enrolamiento e identificación con un lector ZKTeco ZK9500. Si el USB se desconecta, el personal puede seguir registrando desde la pantalla de asistencia manual.
- **Cuentas del personal.** El modo local usa usuario y contraseña, hashes scrypt y sesiones revocables. Firebase Authentication está disponible para instalaciones que usan Google.
- **Correcciones auditadas.** Una anulación conserva el movimiento junto con el motivo, el responsable y la fecha.
- **Avisos a familias.** PostgreSQL conserva los correos pendientes y la hora original del movimiento. El servicio reintenta fallos temporales de SMTP y admite remitentes distintos para entradas y salidas.
- **Historial y reportes.** El cálculo de asistencia y retardos usa el calendario lectivo, la zona horaria del plantel y la primera entrada válida del día.

## Arquitectura

```mermaid
flowchart LR
    Web["Next.js · interfaz del personal"] -->|Registro y anulación individual| Java["Spring Boot · API manual"]
    Web -->|Sesión, consultas y operaciones por lote| Flask["Flask · API de datos"]
    Java -->|Valida sesión y rol| Flask
    Lector["ZKTeco ZK9500 · USB"] --> Sensor["Python · servicio biométrico"]
    Java --> PG[("PostgreSQL · asistencia y cola SMTP")]
    Flask --> PG
    Sensor --> PG
    PG --> Cola["Python · procesamiento de la cola"]
    Cola --> SMTP["Proveedor SMTP"]
```

| Código | Responsabilidad |
| --- | --- |
| [`attendance-java/`](attendance-java/) | Controladores, permisos, transacciones y pruebas de integración del flujo manual |
| [`docs/postgres_api.py`](docs/postgres_api.py) y [`docs/pg_store.py`](docs/pg_store.py) | API de datos y persistencia compartida |
| [`docs/fingerprint_reader.py`](docs/fingerprint_reader.py) y [`docs/enroll_gui.py`](docs/enroll_gui.py) | Conexión al lector, enrolamiento y captura en Windows |
| [`docs/email_queue.py`](docs/email_queue.py) | Procesamiento y reintentos de notificaciones |
| [`docs/schema_postgres.sql`](docs/schema_postgres.sql) | Esquema de alumnos, asistencia, biometría, sesiones y correo |
| [`src/app/`](src/app/) | Pantallas de asistencia, alumnos, configuración y reportes |

Los datos escolares migraron de Firestore a PostgreSQL en la versión 9. Spring Boot y Flask comparten la misma base. El iniciador local acepta el argumento `java` para enviar las operaciones manuales individuales a Spring Boot.

## API de asistencia manual

| Endpoint | Rol | Comportamiento |
| --- | --- | --- |
| `POST /api/manual-attendance` | `staff` o `admin` | Registra una entrada o salida con un UUID en `Idempotency-Key`. Responde `201` al crear, `200` al repetir la misma petición o `409` si la clave se reutiliza con otros datos. |
| `POST /api/manual-attendance/{id}/void` | `admin` | Anula un movimiento y conserva el motivo, el usuario y la fecha. |

**¿Qué pasa si el operador reintenta después de perder la respuesta?** La interfaz reutiliza la clave del intento. PostgreSQL evita que dos solicitudes con esa clave creen movimientos duplicados, incluso si llegan al mismo tiempo. El movimiento y el aviso pendiente se guardan en una sola transacción. [Contrato HTTP y configuración de Java](attendance-java/README.md)

## Inicio en Windows

Necesitas Git, Node.js 22 con npm, Python 3.10 o posterior, PostgreSQL, Java 21 y Maven. Haz la instalación inicial y la compilación de Java con internet. Para probar huellas, instala el controlador y el SDK de Windows compatibles con el ZK9500.

1. Clona el repositorio y ejecuta `.\INSTALAR_WINDOWS.bat` desde la raíz para instalar las dependencias y crear los archivos de configuración. Para probar asistencia manual, ejecuta `.\INSTALAR_WINDOWS.bat sin-lector`.
2. Crea una base PostgreSQL local y aplica [el esquema inicial](docs/schema_postgres.sql). Si ya tienes una base V9, sigue la ruta de actualización de la [guía de operación local](docs/OPERACION_LOCAL.md).
3. Completa `docs/.env` con la conexión a PostgreSQL y, si vas a usar el lector, la clave de cifrado. Crea una cuenta con `.\docs\venv\Scripts\python.exe docs\create_local_account.py demo-admin admin`. El comando solicita la contraseña de forma interactiva.
4. Configura las variables `ATTENDANCE_JDBC_URL`, `ATTENDANCE_DB_USER` y `ATTENDANCE_DB_PASSWORD` para la misma base. Compila y arranca desde esa terminal. [Configuración JDBC](attendance-java/README.md#arranque-local)

   ```powershell
   mvn -f attendance-java/pom.xml package
   .\iniciar_local.bat java
   ```

5. Para una instalación sin lector, arranca con `.\iniciar_local.bat java sin-lector`. Abre [la aplicación local](http://127.0.0.1:9002), inicia sesión y registra una entrada manual con un alumno ficticio. Revisa el historial y prueba la anulación con la cuenta de administrador.

[Operación sin internet y configuración SMTP](docs/OPERACION_LOCAL.md) · [Instalación con Google](docs/INSTALACION_GOOGLE.md) · [Piloto por red local](docs/PILOTO_RED_LOCAL.md) · [Historial de cambios](docs/HISTORIAL.md)

## Pruebas

| Prueba | Qué comprueba |
| --- | --- |
| Java y PostgreSQL | Reintentos concurrentes, permisos, auditoría de anulación y fecha del plantel |
| Python y PostgreSQL | Cuentas locales, calendario, asistencia y reintentos SMTP. El lector y el correo se simulan. |
| TypeScript | Fecha local, días lectivos, retardos y exclusión de movimientos anulados |

Usa una base PostgreSQL dedicada a pruebas y un usuario con permiso para crear esquemas. Configura `ZENKAY_TEST_DATABASE_URL` para Python y `ATTENDANCE_TEST_JDBC_URL`, `ATTENDANCE_TEST_DB_USER` y `ATTENDANCE_TEST_DB_PASSWORD` para Java. Las suites omiten los casos dependientes de PostgreSQL si falta la conexión de pruebas. [Ejemplo de configuración para Maven](attendance-java/README.md#pruebas-de-integración)

```powershell
mvn -f attendance-java/pom.xml test
.\docs\venv\Scripts\python.exe -m unittest discover -s docs/tests
npm test
```

El [flujo de GitHub Actions](.github/workflows/pruebas.yml) ejecuta las suites contra PostgreSQL 18, empaqueta Java y compila Next.js. Las dependencias de Python para CI están en [`docs/requirements-api.txt`](docs/requirements-api.txt).

## Alcance operativo

- **Una PC en Windows.** La web, las APIs y PostgreSQL funcionan en el mismo equipo. El correo requiere conexión al proveedor SMTP. Docker incluye el frontend y los servicios se configuran por separado.
- **Pruebas del plantel pendientes.** Falta validar el flujo completo con el lector físico y los remitentes institucionales. La guía de red local documenta el piloto para varios puestos.
- **Datos de desarrollo.** Usa alumnos ficticios y conserva fuera de Git las credenciales, las bases escolares y la clave de cifrado de las plantillas biométricas.

**Autor.** [Christopher · GitHub](https://github.com/ChristopherQB)
