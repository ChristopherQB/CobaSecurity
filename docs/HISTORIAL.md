# Historial de CobaSecurity

## Operación local y limpieza del repositorio

- El perfil sin internet inicia una compilación preparada, limita PostgreSQL a la PC y pausa SMTP. El plantel habilita el lector de forma explícita después de revisar el [procedimiento de privacidad](PRIVACIDAD.md).
- El personal puede entrar con cuentas locales y capturar asistencia en una PC cuando se interrumpe internet.
- Spring Boot registra y anula movimientos manuales individuales. PostgreSQL conserva la auditoría y los avisos pendientes.
- El iniciador verifica PostgreSQL y ofrece un modo de asistencia manual sin el SDK biométrico.
- La importación de alumnos valida el lote completo, guarda los cambios en una transacción y omite matrículas repetidas entre importaciones concurrentes del mismo plantel.
- Las pruebas de Java, Python y TypeScript se ejecutan desde el flujo de GitHub Actions.

## Versión 9

Los datos escolares se migraron de Firestore a PostgreSQL. Las plantillas biométricas se cifran localmente y la autenticación con Google sigue disponible. Las instalaciones anteriores cuentan con una [guía de migración](MIGRACION_POSTGRESQL.md).

## Versiones 8 y anteriores

Las primeras revisiones incorporaron los filtros de asistencia, el registro y la corrección de movimientos, los reportes y la sincronización con el lector USB. Las notas de cada revisión se conservan en el [historial de Git](https://github.com/christomdf-oss/CobaSecurity/commits/67490cd82dc4facac1e41c06a970d05ee8c7911f/).
