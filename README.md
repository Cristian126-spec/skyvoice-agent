# 🎙️ SkyVoice Agent

![SkyVoice Agent — Controla tu computadora hablándole](assets/banner.svg)

Controla tu computadora **hablándole**. SkyVoice ve tu pantalla, mueve el
cursor, hace clic, escribe y navega entre aplicaciones por ti, explicando
cada paso. Inspirado en la nueva generación de agentes de escritorio por voz.

> 🔐 **Tus API keys son solo tuyas.** La app se descarga **sin ninguna clave**.
> Al abrirla, cada usuario elige su proveedor —**OpenAI, Google Gemini,
> Anthropic Claude, OpenRouter, Groq, xAI Grok, DeepSeek, Ollama local o
> cualquier API compatible con OpenAI**—, pega **su propia** clave y se guarda
> en el **llavero seguro del sistema operativo** (Keychain en Mac, Credential
> Manager en Windows). Puedes guardar varias claves y cambiar de proveedor
> cuando quieras. Ninguna queda en el código ni en GitHub.
> Detalles en [SECURITY.md](SECURITY.md).

## ✨ Funciones

1. **Control por voz** — Pulsa 🎤 (o **Ctrl+Espacio** desde cualquier app),
   di qué quieres y el agente empieza a trabajar. Puedes interrumpirlo y
   cambiar las instrucciones sobre la marcha.
2. **Ve tu pantalla en tiempo real** — Captura y analiza la pantalla en cada
   paso para decidir dónde hacer clic, qué escribir y cómo navegar entre apps.
3. **Velocidad de respuesta** — Modo **Estándar** (económico) y modo
   **Máxima** (modelo más capaz y pasos más rápidos). Los modelos son
   editables para usar los más nuevos de tu cuenta.
4. **Asistencia visual** — Modo «Guiarme paso a paso»: no hace clic por ti;
   te marca en pantalla, con un círculo y una explicación, dónde pulsar.
5. **Ajustes a tu medida** — Instrucciones personales guardadas: cómo quieres
   que trabaje, qué aplicaciones usar y a qué ritmo.
6. **Seguridad** — **Esc dos veces** detiene todo al instante; ratón a una
   esquina = freno de emergencia; confirmación opcional antes de cada acción;
   bloqueo local si intentara escribir tu clave.

## 🚀 Instalación

Requiere **Python 3.10+** (en Mac: `brew install python-tk` si falta Tkinter).

### Windows

```bat
git clone https://github.com/Cristian126-spec/skyvoice-agent.git
cd skyvoice-agent
install.bat
run.bat
```

### macOS / Linux

```bash
git clone https://github.com/Cristian126-spec/skyvoice-agent.git
cd skyvoice-agent
chmod +x install.sh run.sh
./install.sh
./run.sh
```

> En macOS concede permisos de **Accesibilidad** y **Grabación de pantalla**
> a tu terminal/Python en Ajustes → Privacidad y seguridad, o el agente no
> podrá ver la pantalla ni hacer clic.

También puedes compilar un ejecutable con PyInstaller:

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name SkyVoiceAgent main.py
```

El zip descargable incluye además un workflow de GitHub Actions
(`.github/workflows/build.yml`) que puedes subir a tu repositorio para
generar ejecutables de Windows, macOS y Linux desde la pestaña Actions.

## 🤖 Proveedores compatibles

| Proveedor | Clave | Ve la pantalla | Transcribe tu voz |
|---|---|---|---|
| OpenAI (ChatGPT) | platform.openai.com | ✅ | ✅ Whisper |
| **Google Gemini** | aistudio.google.com | ✅ | ✅ |
| Anthropic Claude | console.anthropic.com | ✅ | usa otra clave guardada |
| OpenRouter | openrouter.ai | ✅ (modelo con visión) | usa otra clave guardada |
| Groq | console.groq.com | ✅ | ✅ Whisper |
| xAI Grok | console.x.ai | ✅ (modelo con visión) | usa otra clave guardada |
| DeepSeek | platform.deepseek.com | según tu modelo | usa otra clave guardada |
| Ollama (local) | sin clave | ✅ (modelo local con visión) | — |
| Otro compatible con OpenAI | tu proveedor | ✅ (modelo con visión) | según el proveedor |

## 🔑 Primer uso (tu propia API key)

1. Crea tu clave en el proveedor que prefieras (tabla de arriba) y añade saldo.
2. Abre SkyVoice Agent, elige el proveedor, pega tu clave y pulsa
   **«Guardar en el llavero seguro»**. Repite con otros proveedores si quieres
   tener varias claves guardadas.
3. Pulsa **Probar** para verificar la conexión.
4. Escribe o dicta una tarea, por ejemplo:
   - «Abre el navegador y busca el clima de mañana»
   - «Abre la calculadora y suma 248 + 379»
   - «Guíame para cambiar el fondo de esta foto en Photoshop» (modo guía)

Cada persona que descargue la app pone **su** clave y paga **su** consumo.
Nadie comparte claves y ninguna queda en el repositorio.

## 🧪 Pruebas

```bash
python -m unittest discover -s tests -v
```

## ⚠️ Aviso

Este es un proyecto independiente, sin afiliación con OpenAI, Google,
Anthropic ni ningún proveedor. Las capturas de pantalla se envían a la API
del proveedor que elijas para que su modelo pueda actuar (con Ollama, todo
queda en tu equipo).
Supervisa al agente, sobre todo al principio, y no lo uses para tareas con
contraseñas, pagos o datos sensibles sin confirmación paso a paso.

## Licencia

MIT — ver [LICENSE](LICENSE).
