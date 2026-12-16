@echo off
REM Instala SkyVoice Agent en Windows (sin ninguna API key: la pones tu en la app)
py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Instalacion lista. Ejecuta run.bat y pega TU propia API key en la app.
pause
