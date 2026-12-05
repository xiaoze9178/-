@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv --without-pip .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import flask, sqlalchemy, pymysql, waitress" >nul 2>&1
if not errorlevel 1 goto run
python -m pip --python ".venv\Scripts\python.exe" install -r requirements.lock.txt
if errorlevel 1 goto failed
:run
".venv\Scripts\python.exe" scripts\ensure_mysql_service.py
if errorlevel 1 goto failed
echo.
echo Paper ^& Days - http://127.0.0.1:5188
echo Keep this window open. Press Ctrl+C to stop.
echo.
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Startup failed. Please check Python 3.11+, pip, port and README.md.
pause
exit /b 1
