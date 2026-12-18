@echo off
setlocal
cd /d "%~dp0"
set "PROFILE=%~2"
if not defined PROFILE set "PROFILE=java"
if /I "%PROFILE%"=="java" (set "PROFILE=java") else if /I "%PROFILE%"=="flask" (set "PROFILE=flask") else goto :uso
set "ZENKAY_OFFLINE_PROFILE=%PROFILE%"
set "ZENKAY_SMTP_ENABLED=0"
if /I "%~1"=="preparar" (
    call iniciar_local.bat %PROFILE% preparar
    exit /b
)
if /I not "%~1"=="iniciar" goto :uso
if /I "%~3"=="con-lector" (
    call iniciar_local.bat %PROFILE%
) else (
    if not "%~3"=="" goto :uso
    call iniciar_local.bat %PROFILE% sin-lector
)
exit /b

:uso
echo Uso: iniciar_offline.bat preparar [java^|flask]
echo      iniciar_offline.bat iniciar [java^|flask] [con-lector]
exit /b 1
