@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run the shop launcher first to prepare dependencies.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\ensure_mysql_service.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" scripts\verify_mysql.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo MySQL validation failed. Check the project verification output.
pause
exit /b 1
