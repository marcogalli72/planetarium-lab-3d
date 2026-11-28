@echo off
cd /d "%~dp0"
title Planetarium Lab 3D - avvio
rem porta letta dal file .env (PORTA=...), 1250 se manca
set PORTA=1250
if exist .env for /f "usebackq eol=# tokens=1,2 delims==" %%a in (".env") do if /i "%%a"=="PORTA" set PORTA=%%b
docker version >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop non e' in funzione.
  echo Aprire Docker Desktop dal menu Start, attendere che sia pronto
  echo e fare di nuovo doppio clic su questo file.
  echo.
  pause
  exit /b 1
)
docker image inspect planetarium-pro:1.0.0 >nul 2>&1
if errorlevel 1 (
  echo Il programma non e' ancora installato.
  echo Fare prima doppio clic su "1 - Installa Planetarium.bat".
  echo.
  pause
  exit /b 1
)
echo Avvio di Planetarium Lab 3D sulla porta %PORTA% in corso...
docker compose up -d
if errorlevel 1 (
  echo.
  echo Avvio non riuscito. Se un altro programma usa gia' la porta %PORTA%,
  echo aprire il file .env con il Blocco note, scrivere per esempio PORTA=1260,
  echo salvare e fare di nuovo doppio clic su questo file.
  echo.
  pause
  exit /b 1
)
rem attesa che il programma risponda, al massimo 60 secondi
set /a ATTESA=0
:attendi
curl -s -o nul http://localhost:%PORTA%/ && goto pronto
set /a ATTESA+=1
if %ATTESA% geq 60 goto pronto
ping -n 2 127.0.0.1 >nul
goto attendi
:pronto
start "" http://localhost:%PORTA%
