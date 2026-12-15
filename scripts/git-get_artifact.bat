@echo off
setlocal
chcp 65001 > nul

set "RUN_ID=%~1"
set "ARTIFACT_NAME=%~2"
set "OUT_DIR=%~3"

if "%RUN_ID%"=="" (
    set /p "RUN_ID=ID de la ejecucion de GitHub Actions: "
)

if "%RUN_ID%"=="" (
    echo [ERROR] Debes indicar un ID de ejecucion.
    pause
    exit /b 1
)

where gh >nul 2>nul
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no esta en PATH.
    pause
    exit /b 1
)

if "%OUT_DIR%"=="" set "OUT_DIR=%USERPROFILE%\Downloads\HookProiectum\run-%RUN_ID%"
if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"

echo Ejecucion seleccionada: #%RUN_ID%
if "%ARTIFACT_NAME%"=="" (
    echo Se descargaran todos los artefactos de esta ejecucion.
    gh run download "%RUN_ID%" --dir "%OUT_DIR%"
) else (
    echo Artefacto seleccionado: "%ARTIFACT_NAME%"
    gh run download "%RUN_ID%" --name "%ARTIFACT_NAME%" --dir "%OUT_DIR%"
)

if errorlevel 1 (
    echo.
    echo [ERROR] No se pudo descargar el artefacto.
    echo La carpeta de destino no se ha eliminado ni limpiado.
    pause
    exit /b 1
)

echo.
echo [OK] Descarga completada en:
echo "%OUT_DIR%"
pause
