#!/usr/bin/env bash
# Instala SkyVoice Agent en macOS/Linux (sin ninguna API key: la pones tú en la app)
set -e
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
echo
echo "Instalación lista. Ejecuta ./run.sh y pega TU propia API key en la app."
echo "En macOS recuerda dar permisos de Accesibilidad y Grabación de pantalla."
