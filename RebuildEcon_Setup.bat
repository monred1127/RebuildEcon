@echo off
rem RebuildEcon setup. Creates .venv here and installs the packages (needs Python 3.10+ and internet).
title RebuildEcon setup
cd /d "%~dp0"
set "BASE=py -3"
py -3 --version >nul 2>nul || set "BASE=python"
%BASE% -c "import sys; sys.exit(sys.version_info < (3,10))" || goto nopython
if not exist ".venv\Scripts\python.exe" %BASE% -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
echo.
echo [RebuildEcon] Setup finished. Double-click RebuildEcon_Start.bat to start.
pause
exit /b 0
:nopython
echo [RebuildEcon] Python 3.10 or newer was not found. Install it from https://www.python.org and try again.
pause
exit /b 1
:failed
echo [RebuildEcon] Setup failed. See the message above.
pause
exit /b 1
