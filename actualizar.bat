@echo off
cd /d "%~dp0"
echo Actualizando agenda EventJach v3 desde fuentes web...
python pipeline\run_pipeline.py
echo.
echo Actualizacion finalizada. Si la app ya esta abierta, toca "Fuentes -> Recargar events.json".
pause
