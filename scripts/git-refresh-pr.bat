@echo off
setlocal
chcp 65001 > nul

set "PR_NUMBER=%~1"
if "%PR_NUMBER%"=="" (
    set /p "PR_NUMBER=Numero del Pull Request que deseas actualizar: "
)

if "%PR_NUMBER%"=="" (
    echo [ERROR] Debes indicar un numero de Pull Request.
    pause
    exit /b 1
)

where gh >nul 2>&1
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no se encuentra en PATH.
    pause
    exit /b 1
)

echo Sincronizando el Pull Request #%PR_NUMBER%...
gh pr checkout "%PR_NUMBER%"
if errorlevel 1 (
    echo [ERROR] No se pudo obtener la rama del PR. No se forzaron cambios locales.
    pause
    exit /b 1
)

echo.
echo Pull Request #%PR_NUMBER% sincronizado.
pause
