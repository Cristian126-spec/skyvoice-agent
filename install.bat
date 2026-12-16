@echo off
REM Instala SkyVoice Agent en Windows (sin ninguna API key: la pones tu en la app)
cd /d "%~dp0"
py -3 -m venv .venv
if not exist .venv\Scripts\activate.bat python -m venv .venv
if not exist .venv\Scripts\activate.bat goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Instalacion lista. Ejecuta run.bat y pega TU propia API key en la app.
pause
exit /b 0

:error
echo.
echo La instalacion FALLO. Revisa que Python 3.10 o superior este instalado y lee el error de arriba.
pause
exit /b 1
