@echo off
echo ==========================================
echo Actualizando repositorio desde GitHub...
echo ==========================================
echo.

:: Cambia a la rama main por seguridad
git checkout main

:: Descarga y fusiona los cambios mas recientes
git pull origin main

:: Borrar el archivo indicador de la pull request (si existe)
if exist .current_pr.tmp del .current_pr.tmp

echo.
echo ==========================================
echo Proceso finalizado.
echo ==========================================
pause
