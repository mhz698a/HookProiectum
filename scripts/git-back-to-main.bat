@echo off
setlocal
chcp 65001 > nul

echo ==========================================
echo Actualizando la rama principal...
echo ==========================================
echo.

set "BASE_BRANCH=%~1"
if "%BASE_BRANCH%"=="" (
    for /f "delims=" %%b in ('gh repo view --json defaultBranchRef --jq ".defaultBranchRef.name" 2^>nul') do set "BASE_BRANCH=%%b"
)
if "%BASE_BRANCH%"=="" set "BASE_BRANCH=main"

git fetch origin --prune
if errorlevel 1 (
    echo [ERROR] No se pudieron actualizar las referencias remotas.
    pause
    exit /b 1
)

git checkout "%BASE_BRANCH%"
if errorlevel 1 (
    git checkout --track -b "%BASE_BRANCH%" "origin/%BASE_BRANCH%"
)
if errorlevel 1 (
    echo [ERROR] No se pudo cambiar a la rama "%BASE_BRANCH%".
    pause
    exit /b 1
)

git pull --ff-only origin "%BASE_BRANCH%"
if errorlevel 1 (
    echo [ERROR] La rama no se pudo actualizar mediante fast-forward.
    pause
    exit /b 1
)

echo.
echo Rama activa y actualizada: %BASE_BRANCH%.
pause
