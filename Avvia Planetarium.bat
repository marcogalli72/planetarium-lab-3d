@echo off
cd /d "%~dp0"
rem porta letta dal file .env (PORTA=...), 1250 se manca
set PORTA=1250
if exist .env for /f "usebackq tokens=1,2 delims==" %%a in (".env") do if /i "%%a"=="PORTA" set PORTA=%%b
echo Avvio di Planetarium Lab 3D (versione distribuibile) sulla porta %PORTA% in corso...
docker compose up -d --build
if errorlevel 1 (
  echo.
  echo Docker non risponde, oppure la porta %PORTA% e' occupata.
  echo Aprire Docker Desktop e riprovare; se la porta e' occupata, cambiarla nel file .env.
  pause
  exit /b 1
)
timeout /t 3 >nul
start "" http://localhost:%PORTA%
