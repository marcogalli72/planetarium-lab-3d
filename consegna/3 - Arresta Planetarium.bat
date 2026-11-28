@echo off
cd /d "%~dp0"
title Planetarium Lab 3D - arresto
echo Arresto di Planetarium Lab 3D in corso...
docker compose stop
echo Fatto. Il programma si riapre con "2 - Avvia Planetarium.bat".
ping -n 4 127.0.0.1 >nul
