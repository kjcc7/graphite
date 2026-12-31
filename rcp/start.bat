@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto error
.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe -m app
if errorlevel 1 goto error
exit /b 0
:error
echo.
echo Uruchomienie nie powiodlo sie - szczegoly powyzej.
pause
exit /b 1
