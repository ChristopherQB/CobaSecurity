# Piloto de CobaSecurity en red local

Tres cuentas individuales usan la misma aplicación y base PostgreSQL. El lector USB se conecta a la PC servidor Windows. Ese lector se controla desde un solo puesto a la vez. Los dos puestos restantes pueden capturar asistencias manualmente. Para varios lectores en distintas PC hace falta registrar estaciones y adaptar el servicio biométrico.

## Servidor y puestos

1. En el servidor instala las dependencias, prepara PostgreSQL y crea las cuentas según la [guía local](OPERACION_LOCAL.md). Empieza con una base de prueba y datos ficticios.
2. Pide al encargado de la red una dirección reservada para el servidor. Haz que el nombre elegido resuelva a esa dirección en los tres puestos. El ejemplo usa `zenkay.home.arpa`. El firewall debe permitir TCP 443 desde la red privada de los puestos. PostgreSQL y los puertos 5000, 5050, 5051 y 9002 se usan por loopback en el servidor.
3. En la PC servidor, arranca Flask y el lector con `ZENKAY_LOCAL_AUTH=1` y `ZENKAY_LAN_ORIGIN=https://zenkay.home.arpa`. Arranca Java con los mismos valores y la conexión JDBC de la [guía Java](../attendance-java/README.md). Java realiza los registros y anulaciones individuales. Flask realiza las consultas y los movimientos por lote.
4. En la web configura las variables antes de compilar y arranca Next.js con estos comandos. En los demás procesos usa el mismo nombre HTTPS.

   ```powershell
   $env:NEXT_PUBLIC_LOCAL_AUTH = '1'
   $env:NEXT_PUBLIC_LAN_MODE = '1'
   $env:NEXT_PUBLIC_LAN_JAVA = '1'
   npm.cmd run build
   npm.cmd run start -- --hostname 127.0.0.1
   ```

5. En otra terminal del servidor ejecuta Caddy. Cambia la IP de ejemplo por la reservada. El archivo admite también `$env:ZENKAY_LAN_HOST` si elegiste otro nombre.

   ```powershell
   $env:ZENKAY_LAN_IP = '192.168.1.20'
   caddy validate --config deploy/Caddyfile --adapter caddyfile
   caddy run --config deploy/Caddyfile --adapter caddyfile
   ```

6. Instala el certificado público de la CA local de Caddy como raíz de confianza administrada en los tres puestos. Usa la CA de la cuenta de Windows que ejecuta Caddy. Después abre `https://zenkay.home.arpa` desde cada puesto. [HTTPS para nombres internos en Caddy](https://caddyserver.com/docs/automatic-https#local-https)

Para un piloto manual con Flask, compila con `NEXT_PUBLIC_LAN_JAVA=0`. Así puedes seguir usando el flujo manual durante el arranque de Java.

## Prueba de aceptación

1. Inicia sesión en tres navegadores con cuentas distintas. Registra desde dos de ellas, confirma el historial desde la tercera y verifica que cerrar una sesión conserva las otras dos.
2. Registra desde el ZK9500 de la PC servidor. Desde otro puesto confirma que apareció la asistencia y prueba que solo un administrador puede anularla.
3. Desconecta únicamente la salida a Internet, deja activa la red local y abre la web otra vez. Registra una entrada y una salida. Al volver Internet, comprueba con destinatarios de prueba que los avisos pendientes se procesan.
