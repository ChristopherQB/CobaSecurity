# Protección de datos del alumnado

## Antes de usar datos reales

Dirección y la Unidad de Transparencia del plantel deben aprobar el tratamiento y validar el aviso de privacidad antes de recopilar datos o huellas. Definan la finalidad, la base jurídica, la participación de madres, padres o tutores cuando corresponda, los plazos de conservación y los canales para ejercer derechos. Ofrezcan asistencia manual si la biometría no está autorizada. CobaSecurity recuerda al operador que debe comprobar la autorización antes de cada captura. El plantel conserva la constancia que corresponda y pone el aviso institucional a disposición de las familias.

Referencias para la revisión institucional. [Ley General de Protección de Datos Personales en Posesión de Sujetos Obligados](https://www.diputados.gob.mx/LeyesBiblio/pdf/LGPDPPSO.pdf) · [Publicación estatal de Campeche del 10 de junio de 2026](https://periodicooficial.campeche.gob.mx/sipoec/public/periodicos/202606/PO2670SS10062026.pdf)

## Borrador para el aviso a familias

Completa y valida estos campos antes de entregar el aviso. Mantén una copia impresa disponible para cuando falte internet.

| Campo | Información que debe proporcionar el plantel |
| --- | --- |
| Responsable y domicilio | Institución responsable y datos de contacto oficiales. |
| Datos y finalidades | Identidad escolar, asistencia, contacto del tutor y plantilla biométrica, cuando proceda. Explicar qué se usa para acreditar asistencia y qué se usa para enviar avisos. |
| Fundamento y autorización | Base jurídica aplicable, finalidades que requieren autorización y procedimiento para comprobarla. |
| Opciones y destinatarios | Modalidad de asistencia manual, mecanismos para limitar uso o divulgación y, si se habilita correo, destinatarios y proveedores autorizados. |
| Conservación y derechos | Plazos por tipo de dato, canal institucional para acceso, rectificación, cancelación y oposición, y procedimiento para comunicar cambios. |
| Aviso integral | Ubicación y medio para solicitarlo en el plantel. |

## Operación y respuesta ante incidentes

- Usa cuentas nominativas. Asigna administración solo a quien la necesita, revoca cuentas al dejar el puesto y bloquea Windows cuando se quede sola la estación.
- Las plantillas se cifran con Fernet. Cifra también el disco, los respaldos y cualquier Excel autorizado. Guarda la clave biométrica por separado de la copia de la base. Limita el acceso a la carpeta del sistema, a la base y a los respaldos. Comprueba periódicamente la restauración con acceso controlado.
- Usa datos ficticios en GitHub, capturas y soporte. Mantén fuera del repositorio padrón, datos de tutores, huellas, respaldos, archivos de entorno y credenciales. Evita carpetas sincronizadas con cuentas personales y conexiones de acceso remoto sin aprobación institucional.
- El envío SMTP queda pausado en el modo sin internet. La cola conserva los avisos pendientes en PostgreSQL. Antes de habilitar SMTP, valida proveedor y destinatarios con el plantel. Los avisos contienen datos de asistencia, por lo que deben llegar únicamente a contactos autorizados.
- Ante pérdida del equipo, exposición de una clave o envío a un destinatario incorrecto, avisa al responsable institucional, preserva la evidencia en un lugar restringido y sigue el procedimiento de incidentes del plantel. Usa un canal privado para los reportes.
