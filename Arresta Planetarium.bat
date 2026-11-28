@echo off
cd /d "%~dp0"
echo Arresto di Planetarium Lab 3D (versione distribuibile) in corso...
docker compose down
timeout /t 2 >nul
