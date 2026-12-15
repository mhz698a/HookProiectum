@echo off
setlocal enabledelayedexpansion
chcp 65001 > nul

echo ===================================================
echo    [PASO 2] FUSIONAR (MERGE) PR A MAIN CON GH CLI
echo ===================================================
echo.

REM 1. Comprobar si GitHub CLI "gh" esta instalado
where gh >nul 2>nul
if !errorlevel! neq 0 (
    echo [ERROR] GitHub CLI "gh" no esta instalado o no esta en el PATH.
    echo Instalalo desde: https://cli.github.com/
    pause
    exit /b 1
)

REM 2. Comprobar si hay una sesion activa en gh
gh auth status >nul 2>nul
if !errorlevel! neq 0 (
    echo [ERROR] No has iniciado sesion en GitHub CLI.
    echo Ejecuta "gh auth login" en la terminal antes de continuar.
    pause
    exit /b 1
)

REM 3. Leer el numero de la PR guardado por el primer script
if not exist .current_pr.tmp (
    echo [ERROR] No se detecto ninguna PR activa en pruebas.
    echo Ejecuta primero "1_traer_pr.bat".
    pause
    exit /b 1
)

set /p PR_NUMBER=<.current_pr.tmp
set PR_NUMBER=%PR_NUMBER: =%

echo Detectada la PR #%PR_NUMBER% en revision.
echo.
set /p CONFIRM="Deseas hacer merge de la PR #%PR_NUMBER% a main? (S/N): "

if /i "%CONFIRM%" neq "S" (
    echo.
    echo [INFO] Operacion cancelada.
    pause
    exit /b 0
)

REM 3.5 Quitar estado Draft si la PR es un borrador
echo.
echo [Prerrequisito] Asegurando que la PR #%PR_NUMBER% no sea un Draft...
gh pr ready %PR_NUMBER% >nul 2>nul

REM 4. Hacer el Merge en GitHub mediante GH CLI
echo.
echo [1/3] Fusionando PR #%PR_NUMBER% en GitHub...
gh pr merge %PR_NUMBER% --merge --delete-branch
if !errorlevel! neq 0 (
    echo [ERROR] No se pudo hacer el merge de la PR #%PR_NUMBER%.
    echo Verifica si hay conflictos o si la PR ya fue cerrada/fusionada.
    pause
    exit /b 1
)

REM 5. Traer los cambios actualizados a main local
echo.
echo [2/3] Cambiando a main y actualizando repositorio local...
git checkout main
git pull origin main

REM 6. Limpieza local
echo.
echo [3/3] Eliminando rama local temporal pr-%PR_NUMBER%...
git branch -D pr-%PR_NUMBER% >nul 2>nul
if exist .current_pr.tmp del .current_pr.tmp

echo.
echo ===================================================
echo  ¡PROCESO COMPLETADO! La PR #%PR_NUMBER% ha sido fusionada.
echo ===================================================
pause
