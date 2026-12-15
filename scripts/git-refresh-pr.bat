@echo off
setlocal
chcp 65001 > nul
title HookProiectum - Actualizar Pull Request

set "PR_NUMBER=%~1"
if "%PR_NUMBER%"=="" (
    set /p "PR_NUMBER=Numero del Pull Request que deseas actualizar: "
)

if "%PR_NUMBER%"=="" (
    echo [ERROR] Debes indicar un numero de Pull Request.
    goto :failed
)

where git >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Git no esta instalado o no se encuentra en PATH.
    goto :failed
)

where gh >nul 2>&1
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no se encuentra en PATH.
    goto :failed
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] El directorio actual no es un repositorio Git.
    goto :failed
)

for /f "delims=" %%S in ('git status --porcelain --untracked-files=all') do (
    echo [ERROR] Hay cambios locales sin confirmar. No se modifico el repositorio.
    echo %%S
    goto :failed
)

echo.
echo ============================================================
echo   ACTUALIZAR PULL REQUEST #%PR_NUMBER%
echo ============================================================
echo.
echo [1/3] Obteniendo la rama del Pull Request con GitHub CLI...
gh pr checkout "%PR_NUMBER%"
if errorlevel 1 goto :failed

echo.
echo [2/3] Descargando la referencia remota del Pull Request...
git fetch origin "refs/pull/%PR_NUMBER%/head"
if errorlevel 1 goto :failed

echo.
echo [3/3] Integrando los cambios mediante fast-forward...
git merge --ff-only FETCH_HEAD
if errorlevel 1 goto :failed

echo.
echo [OK] Pull Request #%PR_NUMBER% actualizado correctamente.
goto :finish

:failed
set "EXIT_CODE=1"
goto :finish

:finish
if not defined EXIT_CODE set "EXIT_CODE=0"
echo.
echo La terminal permanecera abierta para consultar el resultado.
pause
exit /b %EXIT_CODE%
