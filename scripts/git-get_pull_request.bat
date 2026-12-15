@echo off
chcp 65001 > nul
setlocal

echo ===================================================
echo    OBTENER RAMA DE PULL REQUEST (GITHUB CLI)
echo ===================================================
echo.

where gh >nul 2>nul
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no esta en PATH.
    pause
    exit /b 1
)

echo Pull Requests abiertos:
gh pr list
echo.

set /p "PR_NUMBER=Numero del Pull Request que deseas obtener: "
if "%PR_NUMBER%"=="" (
    echo [ERROR] No especificaste un numero de PR.
    pause
    exit /b 1
)

gh pr checkout "%PR_NUMBER%"
if errorlevel 1 (
    echo [ERROR] No se pudo obtener el Pull Request #%PR_NUMBER%.
    pause
    exit /b 1
)

echo.
echo Pull Request #%PR_NUMBER% obtenido.
echo No se guarda un PR global: cada repositorio administra su asociacion desde HookProiectum.
pause
