@echo off
cd /d "%~dp0"
title Planetarium Lab 3D - installazione
echo.
echo Installazione di Planetarium Lab 3D
echo ===================================
echo.
docker version >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop non e' in funzione.
  echo Aprire Docker Desktop dal menu Start, attendere che sia pronto
  echo e fare di nuovo doppio clic su questo file.
  echo.
  pause
  exit /b 1
)
if not exist "planetarium-pro-1.0.0.tar.gz" (
  echo Manca il file planetarium-pro-1.0.0.tar.gz in questa cartella.
  echo Copiare la cartella completa, senza togliere nessun file.
  echo.
  pause
  exit /b 1
)
echo Caricamento del programma in Docker: richiede da uno a cinque minuti.
echo Non chiudere questa finestra.
echo.
docker load -i "planetarium-pro-1.0.0.tar.gz"
if errorlevel 1 (
  echo.
  echo Caricamento non riuscito. Controllare che sul disco ci siano almeno 5 GB liberi e riprovare.
  echo.
  pause
  exit /b 1
)
echo.
echo Installazione completata.
echo Per aprire il programma: doppio clic su "2 - Avvia Planetarium.bat".
echo.
pause
