@echo off
chcp 65001 >nul
title NIA Plugin Factory - Instalacao
cd /d "%~dp0"

echo.
echo ============================================================
echo  NIA Plugin Factory - Instalacao do ambiente
echo ============================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1"
set CODIGO=%ERRORLEVEL%

echo.
if not "%CODIGO%"=="0" (
    echo Falha na instalacao. Codigo: %CODIGO%
    echo Verifique a mensagem acima e tente novamente.
    pause
    exit /b %CODIGO%
)

echo Instalacao concluida com sucesso.
echo Para iniciar a interface, execute INICIAR.bat
echo.
pause
exit /b 0
