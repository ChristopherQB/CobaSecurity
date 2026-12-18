@echo off
setlocal
cd /d "%~dp0"
if not exist "node_modules\.bin\next.cmd" (echo Ejecuta npm ci con internet antes de usar este modo. & exit /b 1)
set "ZENKAY_LOCAL_AUTH=1"
set "ZENKAY_LAN_ORIGIN="
set "NEXT_PUBLIC_LOCAL_AUTH=1"
set "NEXT_PUBLIC_LAN_MODE=0"
set "NEXT_TELEMETRY_DISABLED=1"
set "NEXT_PUBLIC_DATA_API_URL=http://127.0.0.1:5050"
set "NEXT_PUBLIC_KIOSK_URL=http://127.0.0.1:5000"
rem La interfaz recorta el espacio y usa Flask aunque .env.local configure Java.
set "NEXT_PUBLIC_MANUAL_ATTENDANCE_API_URL= "
set "DATA_API_PORT=5050"
if /I "%~1"=="java" set "NEXT_PUBLIC_MANUAL_ATTENDANCE_API_URL=http://127.0.0.1:5051"
if defined ZENKAY_OFFLINE_PROFILE (
    set "ZENKAY_LAN_ORIGIN= "
    if /I "%~2"=="preparar" (
        call npm run build
        exit /b
    )
    if not exist ".next-offline-%ZENKAY_OFFLINE_PROFILE%\BUILD_ID" (
        echo Ejecuta iniciar_offline.bat preparar %ZENKAY_OFFLINE_PROFILE% primero.
        exit /b 1
    )
)
if not exist "docs\venv\Scripts\python.exe" (echo Ejecuta INSTALAR_WINDOWS.bat y configura docs\.env. & exit /b 1)
if not exist "docs\.env" (echo Configura docs\.env con PostgreSQL local y aplica el esquema indicado en README. & exit /b 1)
set "CHECK_OPTIONS="
if /I "%~2"=="sin-lector" set "CHECK_OPTIONS=--sin-lector"
"docs\venv\Scripts\python.exe" docs\check_postgres.py %CHECK_OPTIONS% || exit /b 1
if /I "%~1"=="java" (
    if not exist "attendance-java\target\manual-attendance-0.1.0-SNAPSHOT.jar" (echo Compila Java con mvn -f attendance-java/pom.xml package. & exit /b 1)
    where java.exe >nul 2>&1 || (echo Instala Java 21 antes de ejecutar este modo. & exit /b 1)
    if defined ZENKAY_OFFLINE_PROFILE (
        start "ZENKAY - Asistencia manual Java" cmd /k "docs\venv\Scripts\python.exe docs\iniciar_java_offline.py"
    ) else (
        if not defined ATTENDANCE_JDBC_URL (echo Configura ATTENDANCE_JDBC_URL con la misma base que usa Flask. & exit /b 1)
        if not defined ATTENDANCE_DB_USER (echo Configura ATTENDANCE_DB_USER. & exit /b 1)
        set "ATTENDANCE_AUTH_API=http://127.0.0.1:5050"
        set "ATTENDANCE_PORT=5051"
        start "ZENKAY - Asistencia manual Java" cmd /k "java -jar attendance-java\target\manual-attendance-0.1.0-SNAPSHOT.jar"
    )
)
start "ZENKAY - PostgreSQL API local" /D "%~dp0docs" cmd /k "venv\Scripts\python.exe postgres_api.py"
if /I not "%~2"=="sin-lector" start "ZENKAY - Lector ZKFinger" /D "%~dp0docs" cmd /k "venv\Scripts\python.exe enroll_gui.py"
echo Abre http://127.0.0.1:9002 cuando termine el arranque.
if defined ZENKAY_OFFLINE_PROFILE (
    call npm run start -- --hostname 127.0.0.1
    exit /b
)
call npm run dev -- --hostname 127.0.0.1
