@echo off
cd /d "%~dp0\web"
echo Iniciando EventJach v3 en http://localhost:8080 ...
start "" http://localhost:8080
python -m http.server 8080
