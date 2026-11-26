@echo off
chcp 65001 >nul
title NIA Plugin Factory - Interface
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1" %*
set CODIGO=%ERRORLEVEL%

if not "%CODIGO%"=="0" (
    echo.
    echo A aplicacao encerrou com codigo: %CODIGO%
    echo Consulte logs\factory.log para detalhes.
    pause
)
exit /b %CODIGO%
