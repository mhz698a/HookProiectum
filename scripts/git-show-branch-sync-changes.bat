@echo off
setlocal EnableExtensions
title HookProiectum - Cambios de sincronizacion
chcp 65001 >nul

set "DIRECTION=%~1"
set "CURRENT_BRANCH="
set "UPSTREAM="
set "REMOTE_NAME="
set "PENDING_COUNT="

for /f "delims=" %%B in ('git branch --show-current') do set "CURRENT_BRANCH=%%B"
if not defined CURRENT_BRANCH (
    echo ERROR: HEAD no esta asociado a una rama local.
    goto finish_error
)

git rev-parse --verify "@{upstream}" >nul 2>&1
if errorlevel 1 (
    echo ERROR: La rama "%CURRENT_BRANCH%" no tiene un upstream configurado.
    echo Configura el seguimiento remoto antes de consultar cambios pendientes.
    goto finish_error
)

for /f "delims=" %%R in ('git config --get branch.%CURRENT_BRANCH%.remote 2^>nul') do set "REMOTE_NAME=%%R"
if not defined REMOTE_NAME (
    echo ERROR: No se pudo identificar el remoto de la rama actual.
    goto finish_error
)

if not "%REMOTE_NAME%"=="." (
    echo.
    echo Actualizando referencias remotas desde "%REMOTE_NAME%"...
    git fetch --quiet "%REMOTE_NAME%"
    if errorlevel 1 (
        echo.
        echo ERROR: No se pudieron actualizar las referencias remotas.
        goto finish_error
    )
)

for /f "delims=" %%U in ('git rev-parse --abbrev-ref --symbolic-full-name "@{upstream}"') do set "UPSTREAM=%%U"
if not defined UPSTREAM (
    echo ERROR: No se pudo resolver el upstream de "%CURRENT_BRANCH%".
    goto finish_error
)

if /i "%DIRECTION%"=="incoming" goto incoming
if /i "%DIRECTION%"=="outgoing" goto outgoing

echo ERROR: Direccion de comparacion no valida.
goto finish_error

:incoming
set "REVISION_RANGE=HEAD..@{upstream}"
set "CHANGE_LABEL=CAMBIOS POR BAJAR"
goto show_changes

:outgoing
set "REVISION_RANGE=@{upstream}..HEAD"
set "CHANGE_LABEL=CAMBIOS POR SUBIR"
goto show_changes

:show_changes
echo.
echo ============================================================
echo  %CHANGE_LABEL%
echo ============================================================
echo Rama actual: %CURRENT_BRANCH%
echo Upstream:    %UPSTREAM%
echo.

for /f "delims=" %%C in ('git rev-list --count "%REVISION_RANGE%"') do set "PENDING_COUNT=%%C"
if not defined PENDING_COUNT (
    echo ERROR: No se pudo contar los commits pendientes.
    goto finish_error
)
echo Commits pendientes: %PENDING_COUNT%
if "%PENDING_COUNT%"=="0" (
    echo No hay commits pendientes en esta direccion.
) else (
    echo.
    git log --graph --decorate --oneline --date=short "%REVISION_RANGE%" | more
)

echo.
echo ============================================================
echo  ARCHIVOS MODIFICADOS
echo ============================================================
git diff --stat "%REVISION_RANGE%"

echo.
echo ============================================================
echo  DIFERENCIAS COMPLETAS
echo ============================================================
git diff --no-ext-diff --no-color "%REVISION_RANGE%" | more

echo.
echo ============================================================
echo  Consulta finalizada. No se modifico la rama ni los archivos.
echo ============================================================
goto finish

:finish_error
echo.
echo La consulta no pudo completarse.

:finish
echo.
pause
endlocal
