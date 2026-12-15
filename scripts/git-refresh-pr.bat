@echo off
setlocal enabledelayedexpansion
chcp 65001 > nul

:: Definición de colores ANSI (Compatibles con Windows 10/11)
for /F "tokens=1,2 delims=#" %%a in ('"prompt #$H#$E# & echo on & for %%b in (1) do rem"') do set "ESC=%%b"
set "CLR_INFO=%ESC%[36m"
set "CLR_SUCCESS=%ESC%[32m"
set "CLR_WARN=%ESC%[33m"
set "CLR_ERROR=%ESC%[31m"
set "CLR_RESET=%ESC%[0m"

echo ===================================================
echo     ACTUALIZAR RAMA DE PR CON GITHUB CLI (GH)
echo ===================================================
echo.

:: 1. Verificar si GitHub CLI (gh) está instalado
where gh >nul 2>&1
if !errorlevel! neq 0 (
    echo [ERROR] GitHub CLI no está instalado o no se encuentra en el PATH.
    echo Descárgalo e instálalo desde: https://cli.github.com/
    pause
    exit /b 1
)

:: 2. Leer el número de la PR activa
if not exist .current_pr.tmp (
    echo [ERROR] No se detectó ninguna PR activa en pruebas.
    echo Ejecuta primero el script para traer la PR.
    pause
    exit /b 1
)

set /p PR_NUMBER=<.current_pr.tmp
set PR_NUMBER=%PR_NUMBER: =%

if "%PR_NUMBER%"=="" (
    echo [ERROR] El archivo .current_pr.tmp está vacío.
    pause
    exit /b 1
)

:: 3. Traer la PR y actualizar la rama local
echo [1/1] Sincronizando los cambios más recientes de la PR #%PR_NUMBER%...
echo.

gh pr checkout %PR_NUMBER% --force

if !errorlevel! neq 0 (
    echo.
    echo [ERROR] No se pudieron sincronizar los cambios de la PR #%PR_NUMBER%.
    echo Verifica tu conexión a internet o ejecuta: gh auth status
    pause
    exit /b 1
)

echo.
echo ===================================================
echo  ¡RAMA ACTUALIZADA EXITOSAMENTE!
echo  La PR #%PR_NUMBER% se encuentra al día con el remoto.
echo ===================================================
pause