# Seguridad de tu API key

SkyVoice Agent está diseñado para que **cada usuario use sus propias API keys**
—de OpenAI, Google Gemini, Anthropic Claude, OpenRouter, Groq, xAI, DeepSeek
o cualquier proveedor compatible— y para que **ninguna** quede en el código
ni en GitHub. Cada clave se guarda por separado en el llavero.

## Cómo se guarda tu clave

1. Descargas la app y la abres. No trae ninguna clave incluida.
2. Eliges el proveedor y pegas **tu** clave (OpenAI: platform.openai.com,
   Gemini: aistudio.google.com, Claude: console.anthropic.com, etc.) y pulsas
   **«Guardar en el llavero seguro»**. Puedes repetir con varios proveedores.
3. La clave se guarda con la librería `keyring` en el almacén de credenciales
   de tu sistema operativo:
   - **macOS:** Keychain
   - **Windows:** Credential Manager
   - **Linux:** Secret Service (GNOME Keyring / KWallet)
4. La app lee cada clave del llavero solo en memoria, para llamar a la API de su proveedor.
   No se escribe en archivos de configuración, registros ni capturas.
5. El campo se vacía tras guardar y la clave se muestra siempre enmascarada.
6. Puedes borrarla cuando quieras con el botón **Borrar**.

## Alternativa avanzada

Cada proveedor acepta su variable de entorno (`OPENAI_API_KEY`,
`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`,
`XAI_API_KEY`, `DEEPSEEK_API_KEY`), que la app usa con prioridad y tampoco
guarda en disco. Nunca pongas la clave real en `.env.example`
ni en ningún archivo del repositorio: `.gitignore` ya bloquea `.env`.

## Protecciones extra

- El agente tiene prohibido escribir contraseñas o claves; si una acción
  intentara teclear tu clave, la app la bloquea localmente.
- Antes de acciones irreversibles (borrar, enviar, pagar) el agente debe
  pedirte confirmación, y puedes activar «Confirmar cada acción».
- **Esc dos veces** detiene al agente al instante desde cualquier app.
- Mover el ratón a una esquina de la pantalla activa el freno de emergencia.
- Las capturas de pantalla se envían a la API del proveedor que elijas para
  que su modelo vea tu pantalla (con Ollama local, no salen de tu equipo). No ejecutes tareas con información que no quieras enviar
  a ese servicio, y revisa sus políticas de privacidad.

## Si tu clave se filtra

Revócala de inmediato en la web de tu proveedor, crea una nueva y
guárdala en la app. Nunca compartas tu clave con nadie.
