@echo off
setlocal
chcp 65001 > nul

set "PR_NUMBER=%~1"
if "%PR_NUMBER%"=="" (
    set /p "PR_NUMBER=Numero del Pull Request que deseas fusionar: "
)

if "%PR_NUMBER%"=="" (
    echo [ERROR] Debes indicar un numero de Pull Request.
    pause
    exit /b 1
)

where gh >nul 2>nul
if errorlevel 1 (
    echo [ERROR] GitHub CLI no esta instalado o no esta en PATH.
    pause
    exit /b 1
)

gh auth status >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No existe una sesion activa de GitHub CLI.
    pause
    exit /b 1
)

for /f "delims=" %%b in ('gh pr view "%PR_NUMBER%" --json baseRefName --jq ".baseRefName"') do set "BASE_BRANCH=%%b"
if "%BASE_BRANCH%"=="" (
    echo [ERROR] No se pudo determinar la rama base del PR.
    pause
    exit /b 1
)

echo Se fusionara el PR #%PR_NUMBER% hacia "%BASE_BRANCH%".
set /p "CONFIRM=Continuar? (S/N): "
if /i not "%CONFIRM%"=="S" exit /b 0

git status --porcelain
if not errorlevel 1 (
    for /f "delims=" %%s in ('git status --porcelain') do (
        echo [ERROR] Hay cambios locales. Guarda o confirma los cambios antes de fusionar.
        pause
        exit /b 1
    )
)

gh pr merge "%PR_NUMBER%" --merge --delete-branch
if errorlevel 1 (
    echo [ERROR] No se pudo fusionar el PR #%PR_NUMBER%.
    pause
    exit /b 1
)

git fetch origin --prune
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero no se pudieron actualizar las referencias remotas.
    pause
    exit /b 1
)

git checkout "%BASE_BRANCH%"
if errorlevel 1 (
    git checkout --track -b "%BASE_BRANCH%" "origin/%BASE_BRANCH%"
)
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero no se pudo cambiar a la rama base.
    pause
    exit /b 1
)

git pull --ff-only origin "%BASE_BRANCH%"
if errorlevel 1 (
    echo [AVISO] El PR se fusiono, pero la rama base no pudo actualizarse por fast-forward.
    pause
    exit /b 1
)

echo.
echo PR #%PR_NUMBER% fusionado. Rama activa: %BASE_BRANCH%.
pause
