@echo off
rem RebuildEcon launcher. Keep this file ASCII-only with CRLF line endings.
title RebuildEcon
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\GreenLCC\.venv\Scripts\python.exe"
if not exist "%PY%" goto notinstalled
powershell -NoProfile -Command "try{$null=Invoke-WebRequest 'http://127.0.0.1:8511/_stcore/health' -UseBasicParsing -TimeoutSec 2; exit 0}catch{exit 1}"
if %errorlevel%==0 goto running
cd /d "%~dp0"
echo Starting RebuildEcon ... close this window to stop the program.
echo If the browser does not open, type http://localhost:8511 in the address bar.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 90;$i++){try{$null=Invoke-WebRequest 'http://127.0.0.1:8511/_stcore/health' -UseBasicParsing -TimeoutSec 2; Start-Process 'http://localhost:8511'; break}catch{Start-Sleep -Seconds 1}}"
"%PY%" -m streamlit run app.py --server.port 8511 --server.address localhost --server.headless true
echo.
echo [RebuildEcon] The program has stopped.
pause
exit /b 0
:running
start "" http://localhost:8511
exit /b 0
:notinstalled
echo [RebuildEcon] Not installed yet. Please run RebuildEcon_Setup.bat first.
pause
exit /b 1
