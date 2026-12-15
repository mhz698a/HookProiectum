@echo off
setlocal
chcp 65001 > nul
title HookProiectum - Commit y Push

echo ============================================================
echo                 HOOKPROIECTUM - COMMIT Y PUSH
echo ============================================================
echo.
echo [+] Directorio de trabajo: %CD%

where git >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Git no esta instalado o no se encuentra en PATH.
    goto :failed
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] El directorio actual no es un repositorio Git.
    goto :failed
)

for /f "delims=" %%i in ('git branch --show-current 2^>nul') do set "RAMA_ACTUAL=%%i"
if not defined RAMA_ACTUAL (
    echo [ERROR] No se pudo detectar la rama actual. El repositorio puede estar en detached HEAD.
    goto :failed
)

echo [+] Rama actual: %RAMA_ACTUAL%
echo.

git remote get-url origin >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No existe un remoto 'origin' configurado.
    goto :failed
)

if /i "%RAMA_ACTUAL%"=="main" (
    echo [+] Comprobando si 'main' esta protegida en GitHub...
    gh api repos/{owner}/{repo}/branches/main/protection --silent >nul 2>&1
    if not errorlevel 1 (
        echo [ERROR] La rama 'main' esta protegida.
        echo No se permite crear ni enviar commits directamente a esta rama.
        goto :failed
    )
)

echo [+] Estado actual:
git status --short --untracked-files=all
echo.

rem findstr comprueba las dos columnas de estado de porcelain sin
rem depender de FOR /F, que puede descartar o normalizar espacios iniciales.
git status --porcelain --untracked-files=all | findstr /r /c:"^.. " >nul
if errorlevel 1 (
    echo [INFO] No hay cambios nuevos para confirmar.
    goto :failed
)
echo [OK] Git detecto cambios pendientes.

set "MENSAJE="
echo Escribe el mensaje del commit y presiona ENTER:
set /p "MENSAJE=> "
if not defined MENSAJE (
    echo [ERROR] El mensaje del commit no puede estar vacio.
    goto :failed
)

echo.
echo [1/3] Preparando todos los cambios...
git add --all
if errorlevel 1 (
    echo [ERROR] No se pudieron preparar los cambios.
    goto :failed
)

echo.
echo [2/3] Creando el commit...
git commit -m "%MENSAJE%"
if errorlevel 1 (
    echo [ERROR] Git no pudo crear el commit. No se intentara el push.
    goto :failed
)

for /f "delims=" %%i in ('git rev-parse --short HEAD 2^>nul') do set "COMMIT_SHA=%%i"
echo.
echo [3/3] Enviando %RAMA_ACTUAL% a origin...
git push --set-upstream origin "%RAMA_ACTUAL%"
if errorlevel 1 (
    echo [ERROR] El commit se creo [%COMMIT_SHA%], pero el push fallo.
    echo Revisa la autenticacion, permisos y proteccion de la rama.
    goto :failed
)

echo.
echo ============================================================
echo [EXITO] COMMIT Y PUSH COMPLETADOS
echo Rama: %RAMA_ACTUAL%
echo Commit: %COMMIT_SHA%
echo El commit se envio correctamente a origin.
echo ============================================================
goto :finish

:failed
set "EXIT_CODE=1"
echo.
echo [RESULTADO] Commit y Push no completados correctamente.

:finish
if not defined EXIT_CODE set "EXIT_CODE=0"
echo.
echo La consola CMD permanecera abierta para consultar el resultado.
pause
exit /b %EXIT_CODE%
