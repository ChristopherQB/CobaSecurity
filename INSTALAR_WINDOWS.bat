@echo off
setlocal
cd /d "%~dp0"
where node.exe >nul 2>&1 || (echo Instala Node.js 22 primero. & exit /b 1)
where npm.cmd >nul 2>&1 || (echo Instala npm junto con Node.js. & exit /b 1)
set "PYTHON_CMD=py -3"
%PYTHON_CMD% -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 set "PYTHON_CMD=python"
%PYTHON_CMD% -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 || (echo Instala Python 3.10 o posterior y agrega su comando al PATH. & exit /b 1)
set "REQUIREMENTS=docs\requirements.txt"
if /I "%~1"=="sin-lector" set "REQUIREMENTS=docs\requirements-api.txt"
echo Instalando dependencias de Next.js...
call npm ci || exit /b 1
echo Instalando dependencias de Python...
%PYTHON_CMD% -m venv docs\venv || exit /b 1
docs\venv\Scripts\python.exe -m pip install -r "%REQUIREMENTS%" || exit /b 1
if not exist .env.local (copy .env.example .env.local >nul || exit /b 1)
if not exist docs\.env (copy docs\.env.example docs\.env >nul || exit /b 1)
echo Sigue docs\OPERACION_LOCAL.md para configurar PostgreSQL y crear la primera cuenta.
