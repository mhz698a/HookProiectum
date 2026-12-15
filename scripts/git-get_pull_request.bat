:: git-get-pr.bat
@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion

echo.
echo Directorio actual: "%CD%"
echo.
echo ===================================================
echo    OBTENER RAMA DE PULL REQUEST (GITHUB CLI / GIT)
echo ===================================================
echo.

:: 1. Verificar si 'gh' (GitHub CLI) está disponible
where gh >nul 2>nul
if %errorlevel% equ 0 (
    set "HAS_GH=1"
) else (
    set "HAS_GH=0"
)

:: 2. Listar PRs abiertos si gh está disponible
if "!HAS_GH!"=="1" (
    echo Pull Requests abiertos en el repositorio:
    echo.
    gh pr list
    echo ---------------------------------------------------
    echo.
)

:: 3. Solicitar número del PR
set /p PR_NUMBER="Introduce el NÚMERO del Pull Request que deseas cargar: "

if "%PR_NUMBER%"=="" (
    echo [ERROR] No especificaste ningún número de PR.
    pause
    exit /b
)

echo.
echo [✓] Procesando PR #%PR_NUMBER%...
echo.

:: 4. Descargar y cambiar a la rama real
if "!HAS_GH!"=="1" (
    echo [Sincronizando con GitHub CLI...]
    gh pr checkout %PR_NUMBER%
    if !errorlevel! neq 0 (
        echo [ERROR] No se pudo hacer checkout del PR #%PR_NUMBER%. Verifica el número.
        pause
        exit /b
    )
) else (
    echo [Sincronizando referencias de Git...]
    git fetch origin --prune
    
    echo.
    echo Buscando ramas remotas disponibles...
    git branch -r
    echo.
    
    set /p BRANCH_NAME="Copia y pega el nombre de la rama remota a la que quieres ir (ej. origin/feature-abc): "
    
    if "!BRANCH_NAME!"=="" (
        echo [ERROR] No ingresaste ninguna rama.
        pause
        exit /b
    )
    
    git checkout --track !BRANCH_NAME! 2>nul || git checkout !BRANCH_NAME!
)

:: 5. Guardar PR actual para el paso de Merge/Subida
echo %PR_NUMBER% > .current_pr.tmp

echo.
echo ===================================================
echo  [✓] ENTORNO LISTO
echo  Haz tus cambios en el código. Los commits que hagas
echo  aquí se vincularán directamente al PR original.
echo ===================================================
pause