@echo off
setlocal
chcp 65001 > nul

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No estas dentro de un repositorio Git.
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

git status --porcelain
for /f "delims=" %%s in ('git status --porcelain') do (
    echo [ERROR] Hay cambios locales pendientes.
    echo Usa el flujo de HookProiectum para revisar y confirmar los cambios explicitamente.
    pause
    exit /b 1
)

git checkout -b "%BRANCH_NAME%"
if errorlevel 1 (
    echo [ERROR] No se pudo crear la rama.
    pause
    exit /b 1
)

git push --set-upstream origin "%BRANCH_NAME%"
if errorlevel 1 (
    echo [ERROR] La rama existe localmente, pero no se pudo publicar en origin.
    pause
    exit /b 1
)

echo Rama "%BRANCH_NAME%" creada y publicada.
echo Crea el Pull Request desde HookProiectum o con gh pr create.
pause
