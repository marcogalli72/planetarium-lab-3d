@echo off
cd /d "%~dp0"
title Planetarium Lab 3D - disinstallazione
echo.
echo Questa operazione toglie Planetarium Lab 3D da Docker:
echo il programma, i suoi dati e i risultati delle verifiche.
echo Docker Desktop e questa cartella, con la cartella dati_aggiuntivi, restano.
echo.
choice /c SN /m "Procedere? S = si, N = no"
if errorlevel 2 exit /b 0
docker compose down -v
docker image rm planetarium-pro:1.0.0
echo.
echo Disinstallazione completata. Si puo' reinstallare con "1 - Installa Planetarium.bat".
echo.
pause
