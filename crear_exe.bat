@echo off
REM Crea dist\SkyVoiceAgent.exe en tu PC (necesita Python 3.10 o superior)
cd /d "%~dp0"
py -3 -m venv .venv
if not exist .venv\Scripts\activate.bat python -m venv .venv
if not exist .venv\Scripts\activate.bat goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SkyVoiceAgent --collect-submodules pynput --collect-submodules keyring.backends --copy-metadata keyring main.py
if errorlevel 1 goto error
start /wait "" dist\SkyVoiceAgent.exe --selftest dist\prueba.txt
if errorlevel 1 goto fallo_prueba
echo.
echo Listo. Tu ejecutable esta en la carpeta dist: SkyVoiceAgent.exe
pause
exit /b 0

:fallo_prueba
type dist\prueba.txt

:error
echo.
echo No se pudo crear el ejecutable. Lee el error de arriba.
pause
exit /b 1
