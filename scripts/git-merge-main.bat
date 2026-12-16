@echo off
setlocal
chcp 65001 > nul
title HookProiectum - Fusionar Pull Request

set "PR_NUMBER=%~1"
if "%PR_NUMBER%"=="" (
    echo [ERROR] No se recibio el numero del Pull Request.
    goto :failed
)

where gh >nul 2>nul
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no se encuentra en PATH.
    goto :failed
)

where git >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Git no esta instalado o no se encuentra en PATH.
    goto :failed
)

gh auth status >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No existe una sesion activa de GitHub CLI.
    goto :failed
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] El directorio actual no es un repositorio Git.
    goto :failed
)

echo.
echo ============================================================
echo   FUSIONAR PULL REQUEST #%PR_NUMBER%
echo ============================================================
echo.

for /f "delims=" %%s in ('git status --porcelain --untracked-files=all') do (
    echo [ERROR] Hay cambios locales. Guarda o confirma los cambios antes de fusionar.
    echo %%s
    goto :failed
)

for /f "delims=" %%b in ('gh pr view "%PR_NUMBER%" --json baseRefName --jq ".baseRefName"') do set "BASE_BRANCH=%%b"
if "%BASE_BRANCH%"=="" (
    echo [ERROR] No se pudo determinar la rama base del PR #%PR_NUMBER%.
    goto :failed
)

for /f "delims=" %%s in ('gh pr view "%PR_NUMBER%" --json state --jq ".state"') do set "PR_STATE=%%s"
if /i not "%PR_STATE%"=="OPEN" (
    echo [ERROR] El PR #%PR_NUMBER% no esta abierto. Estado: %PR_STATE%.
    goto :failed
)

for /f "delims=" %%d in ('gh pr view "%PR_NUMBER%" --json isDraft --jq ".isDraft"') do set "IS_DRAFT=%%d"
if /i "%IS_DRAFT%"=="true" (
    echo [1/4] El PR es Draft. Marcandolo como listo para revision...
    gh pr ready "%PR_NUMBER%"
    if errorlevel 1 goto :failed
) else (
    echo [1/4] El PR esta listo para fusionarse.
)

echo.
echo [2/4] Fusionando el PR #%PR_NUMBER% hacia "%BASE_BRANCH%"...
gh pr merge "%PR_NUMBER%" --merge --delete-branch
if errorlevel 1 goto :failed

for /f "delims=" %%s in ('gh pr view "%PR_NUMBER%" --json state --jq ".state"') do set "POST_MERGE_STATE=%%s"
if "%POST_MERGE_STATE%"=="" (
    echo [ERROR] No se pudo verificar el estado del PR despues del merge.
    goto :failed
)

echo.
echo [3/4] Actualizando referencias remotas...
git fetch origin --prune
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero no se pudieron actualizar las referencias remotas.
    goto :failed
)

echo.
echo [4/4] Cambiando a "%BASE_BRANCH%" y actualizando mediante fast-forward...
git checkout "%BASE_BRANCH%"
if errorlevel 1 (
    git checkout --track -b "%BASE_BRANCH%" "origin/%BASE_BRANCH%"
)
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero no se pudo cambiar a la rama base.
    goto :failed
)

git pull --ff-only origin "%BASE_BRANCH%"
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero la rama base no pudo actualizarse por fast-forward.
    goto :failed
)

echo.
if /i "%POST_MERGE_STATE%"=="MERGED" (
    echo [OK] PR #%PR_NUMBER% fusionado correctamente.
) else (
    echo [INFO] GitHub acepto la operacion, pero el PR sigue en estado "%POST_MERGE_STATE%".
    echo Puede estar esperando una merge queue o la finalizacion de requisitos.
)
echo Rama activa: %BASE_BRANCH%.
goto :finish

:failed
set "EXIT_CODE=1"

:finish
if not defined EXIT_CODE set "EXIT_CODE=0"
echo.
echo La terminal permanecera abierta para consultar el resultado.
pause
exit /b %EXIT_CODE%
