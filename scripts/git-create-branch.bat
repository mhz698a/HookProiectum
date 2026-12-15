@echo off
setlocal enabledelayedexpansion

:: 1. Verificar que estamos dentro de un repositorio de Git
git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No estas dentro de un repositorio de Git.
    pause
    exit /b 1
)

:: 2. Solicitar los datos al usuario
set /p "BRANCH_NAME=Ingresa el nombre de la nueva rama: "
if "%BRANCH_NAME%"=="" (
    echo [ERROR] El nombre de la rama no puede estar vacio.
    pause
    exit /b 1
)

set /p "COMMIT_MSG=Ingresa el mensaje del commit: "
if "%COMMIT_MSG%"=="" (
    echo [ERROR] El mensaje del commit no puede estar vacio.
    pause
    exit /b 1
)

set /p "PR_TITLE=Ingresa el titulo del Pull Request (Enter para usar el commit): "
if "%PR_TITLE%"=="" (
    set "PR_TITLE=%COMMIT_MSG%"
)

set /p "PR_DESC=Ingresa la descripcion del Pull Request: "

:: 3. Verificar autenticación de GitHub CLI
gh auth status >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No estas autenticado en GitHub CLI.
    echo Ejecuta primero: gh auth login
    pause
    exit /b 1
)

:: 4. Crear y cambiar a la nueva rama
echo [+] Creando y cambiando a la rama '%BRANCH_NAME%'...
git checkout -b "%BRANCH_NAME%"
if errorlevel 1 (
    echo [ERROR] No se pudo crear la rama.
    pause
    exit /b 1
)

:: 5. Automatizar el guardado de cambios (Git Add y Commit)
echo [+] Guardando y confirmando tus cambios...
git add .
git commit -m "%COMMIT_MSG%" >nul 2>&1
if errorlevel 1 (
    echo [AVISO] No se detectaron cambios nuevos para hacer commit, continuando...
)

:: 6. Crear el Pull Request y obtener su número con gh pr view
echo [+] Subiendo rama y creando el Pull Request...
gh pr create --title "%PR_TITLE%" --body "%PR_DESC%"
if errorlevel 1 (
    echo [ERROR] No se pudo crear el Pull Request.
    pause
    exit /b 1
)

for /f "delims=" %%i in ('gh pr view --json number -q .number') do set "PR_NUM=%%i"

echo [+] Pull Request #!PR_NUM! creado con exito.
echo !PR_NUM! > .current_pr.tmp

endlocal
pause