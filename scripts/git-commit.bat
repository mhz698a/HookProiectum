@echo off
:: Configura la consola para que acepte acentos y caracteres especiales
chcp 65001 > nul
cls

echo ====================================================
echo      ASISTENTE DE GIT: COMMIT Y PUSH SEGURO
echo ====================================================

:: 1. Detectar la rama actual dinámicamente
for /f "tokens=*" %%i in ('git branch --show-current') do set RAMA_ACTUAL=%%i

if "%RAMA_ACTUAL%"=="" (
    echo [ERROR] No se pudo detectar ninguna rama de Git. 
    echo ¿Estás seguro de que esta carpeta es un repositorio de Git?
    echo [+] Ruta actual de trabajo: %CD%
    echo La fecha actual es: %date% %time%
    goto fin
)


echo [+] Estás parado en la rama: [%RAMA_ACTUAL%]
echo ----------------------------------------------------

:: Verificar si es la rama main y si está protegida en GitHub
if /i "%RAMA_ACTUAL%"=="main" (
    echo [+] Verificando protección de la rama 'main' en GitHub...
    gh api repos/{owner}/{repo}/branches/main/protection --silent >nul 2>&1
    if not errorlevel 1 (
        echo [ERROR] La rama 'main' está PROTEGIDA en GitHub.
        echo Se prohíbe realizar commits o push directos en esta rama.
        echo Por favor, cambia a otra rama antes de continuar.
        goto fin
    )
)

:: 2. Verificar si hay cambios para guardar
git status --porcelain | findstr /R "^" > nul
if errorlevel 1 (
    echo [INFO] No hay cambios nuevos para guardar en esta rama.
    goto fin
)

:: 3. Pedir el mensaje del commit al usuario
echo Escribe el mensaje para tu commit y presiona ENTER:
set /p MENSAJE=^> 

if "%MENSAJE%"=="" (
    echo [ERROR] El mensaje del commit no puede estar vacío. Abortando.
    goto fin
)

:: 4. Ejecutar el proceso de Git de forma segura
echo ----------------------------------------------------
echo [+] Preparando todos los archivos modificados...
git add .

echo [+] Creando el commit en [%RAMA_ACTUAL%]...
git commit -m "%MENSAJE%"

echo [+] Subiendo cambios a GitHub en la rama [%RAMA_ACTUAL%]...
git push origin %RAMA_ACTUAL%

echo ----------------------------------------------------
echo [ÉXITO] ¡Proceso completado! Tus cambios ya están en GitHub.

:fin
echo ====================================================
pause
