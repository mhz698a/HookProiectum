@echo off
setlocal enabledelayedexpansion

set "PR_FILE=.current_pr.tmp"
set "OUT_DIR=%CD%\Output"

if not exist "%PR_FILE%" (
    echo [ERROR] No se encontro %PR_FILE%.
    exit /b 1
)

set /p PR_NUM=<"%PR_FILE%"
for /f "tokens=* delims= " %%a in ("!PR_NUM!") do set "PR_NUM=%%a"

if "!PR_NUM!"=="" (
    echo [ERROR] %PR_FILE% esta vacio.
    exit /b 1
)

echo PR detectado: #!PR_NUM!

:: 1. Obtener la rama (headRefName) y el ultimo commit (headRefOid) por separado
set "BRANCH="
for /f "usebackq delims=" %%b in (`gh pr view "!PR_NUM!" --json headRefName --jq ".headRefName"`) do (
    set "BRANCH=%%b"
)

if "!BRANCH!"=="" (
    echo [ERROR] No se pudo obtener la rama del PR #!PR_NUM!.
    exit /b 1
)

set "HEAD_SHA="
for /f "usebackq delims=" %%h in (`gh pr view "!PR_NUM!" --json headRefOid --jq ".headRefOid"`) do (
    set "HEAD_SHA=%%h"
)

echo Rama del PR: !BRANCH!
echo Commit actual del PR: !HEAD_SHA:~0,7!

:: 2. Buscar el workflow run que pertenece EXACTAMENTE a este commit (HEAD_SHA)
:BUSCAR_RUN
set "RUN_ID="
for /f "usebackq delims=" %%r in (`gh run list --branch "!BRANCH!" --commit "!HEAD_SHA!" --limit 1 --json databaseId --jq ".[0].databaseId" 2^>nul`) do (
    set "RUN_ID=%%r"
)

:: Si GitHub todavia no registra el run de este commit, reintentar sin usar el anterior
if "!RUN_ID!"=="" (
    echo [ESPERANDO] GitHub aun esta iniciando el workflow para el commit !HEAD_SHA:~0,7!. Reintentando...
    timeout /t 2 /nobreak >nul
    goto :BUSCAR_RUN
)

:: Obtener el estado y el nombre del workflow detectado
set "RUN_STATUS="
for /f "usebackq delims=" %%s in (`gh run view "!RUN_ID!" --json status --jq ".status"`) do (
    set "RUN_STATUS=%%s"
)

set "WORKFLOW_NAME="
for /f "usebackq delims=" %%w in (`gh run view "!RUN_ID!" --json workflowName --jq ".workflowName"`) do (
    set "WORKFLOW_NAME=%%w"
)

echo Workflow detectado: "!WORKFLOW_NAME!" (ID: !RUN_ID! - Estado: !RUN_STATUS!)

:: 3. Si el workflow sigue en ejecucion o en cola, avisar y esperar a que termine
if /i not "!RUN_STATUS!"=="completed" (
    echo.
    echo =========================================================================
    echo  [ATENCION] EL ARTEFACTO NUEVO AUN SE ESTA ELABORANDO
    echo =========================================================================
    echo  Workflow en curso : !WORKFLOW_NAME! ^(#!RUN_ID!^)
    echo  Commit            : !HEAD_SHA:~0,7!
    echo.
    echo  - NO tomes ni uses ningun artefacto anterior, esta desactualizado.
    echo  - Espera a que esta ventana termine la descarga automaticamente.
    echo =========================================================================
    echo.
    
    gh run watch "!RUN_ID!" --exit-status
    if errorlevel 1 (
        echo.
        echo [ERROR] El workflow "!WORKFLOW_NAME!" ^(!RUN_ID!^) fallo. No se descargo nada.
        exit /b 1
    )
    echo.
    echo [OK] El workflow "!WORKFLOW_NAME!" termino correctamente.
) else (
    :: Si ya habia terminado, validar que haya sido exitoso
    set "RUN_CONCLUSION="
    for /f "usebackq delims=" %%c in (`gh run view "!RUN_ID!" --json conclusion --jq ".conclusion"`) do (
        set "RUN_CONCLUSION=%%c"
    )
    if /i not "!RUN_CONCLUSION!"=="success" (
        echo [ERROR] El workflow "!WORKFLOW_NAME!" ^(!RUN_ID!^) termino con estado: !RUN_CONCLUSION!.
        exit /b 1
    )
)

:: 4. Obtener el nombre del artefacto mas reciente generado por ese run
set "ART_NAME="
for /f "usebackq delims=" %%a in (`gh api "repos/{owner}/{repo}/actions/runs/!RUN_ID!/artifacts" --jq "[.artifacts[] | select(.expired == false)] | sort_by(.created_at) | reverse | .[0].name"`) do (
    set "ART_NAME=%%a"
)

if "!ART_NAME!"=="" (
    echo [ERROR] No se encontraron artefactos en el workflow !RUN_ID!.
    exit /b 1
)

echo Limpiando carpeta "!OUT_DIR!" y descargando: !ART_NAME! ...
if exist "!OUT_DIR!" rmdir /s /q "!OUT_DIR!"
mkdir "!OUT_DIR!"

gh run download "!RUN_ID!" -n "!ART_NAME!" -D "!OUT_DIR!"
if errorlevel 1 (
    echo [ERROR] Fallo la descarga del artefacto.
    exit /b 1
)

echo.
echo [OK] Descarga completada del artefacto mas reciente en "!OUT_DIR!".
endlocal
pause