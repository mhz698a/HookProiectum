@echo off
setlocal EnableDelayedExpansion
chcp 65001 > nul

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No estas dentro de un repositorio Git.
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

set /p "BRANCH_NAME=Nombre de la nueva rama: "
if "%BRANCH_NAME%"=="" (
    echo [ERROR] El nombre de la rama no puede estar vacio.
    pause
    exit /b 1
)

git check-ref-format --branch "%BRANCH_NAME%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] El nombre de la rama no es valido.
    pause
    exit /b 1
)

set /p "PR_TITLE=Titulo del Pull Request: "
if "%PR_TITLE%"=="" (
    echo [ERROR] El titulo del Pull Request no puede estar vacio.
    pause
    exit /b 1
)
set /p "PR_DESC=Descripcion del Pull Request: "

set "HAS_CHANGES=0"
for /f "delims=" %%s in ('git status --porcelain --untracked-files=all') do set "HAS_CHANGES=1"

if "!HAS_CHANGES!"=="1" (
    echo.
    echo Se detectaron cambios locales. No se incluiran automaticamente.
    set /p "INCLUDE_CHANGES=Deseas incluir TODOS los cambios con git add --all? (S/N): "
    if /i not "!INCLUDE_CHANGES!"=="S" (
        echo [INFO] Operacion cancelada. No se creo la rama.
        pause
        exit /b 0
    )
    set /p "COMMIT_MSG=Mensaje del commit: "
    if "!COMMIT_MSG!"=="" (
        echo [ERROR] El mensaje del commit no puede estar vacio.
        pause
        exit /b 1
    )
)

git checkout -b "%BRANCH_NAME%"
if errorlevel 1 (
    echo [ERROR] No se pudo crear la rama.
    pause
    exit /b 1
)

if "%HAS_CHANGES%"=="1" (
    git add --all
    if errorlevel 1 (
        echo [ERROR] La rama fue creada, pero no se pudieron preparar los cambios.
        pause
        exit /b 1
    )
    git commit -m "!COMMIT_MSG!"
    if errorlevel 1 (
        echo [ERROR] La rama fue creada, pero no se pudo crear el commit.
        pause
        exit /b 1
    )
)

git push --set-upstream origin "%BRANCH_NAME%"
if errorlevel 1 (
    echo [ERROR] La rama existe localmente, pero no se pudo publicar en origin.
    pause
    exit /b 1
)

gh pr create --head "%BRANCH_NAME%" --title "%PR_TITLE%" --body "%PR_DESC%"
if errorlevel 1 (
    echo [ERROR] La rama fue publicada, pero no se pudo crear el Pull Request.
    pause
    exit /b 1
)

echo.
echo [OK] Pull Request creado. La asociacion ya no depende de un archivo temporal global.
pause
