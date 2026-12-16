@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat goto falta
call .venv\Scripts\activate.bat
python main.py
if errorlevel 1 pause
exit /b

:falta
echo Primero ejecuta install.bat
pause
exit /b 1
