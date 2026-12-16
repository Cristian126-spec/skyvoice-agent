"""Cliente multi-proveedor de IA y lógica del agente visual.

Funciona con OpenAI, Google Gemini, Anthropic Claude y cualquier API
compatible con OpenAI (OpenRouter, Groq, xAI, DeepSeek, Ollama local…).
Ninguna clave está en el código: llega desde `security.get_api_key()`
en tiempo de ejecución, desde el llavero del sistema.
"""
from __future__ import annotations

import json
import mimetypes
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .providers import get_provider

VALID_ACTIONS = {
    "click", "double_click", "right_click", "move", "type", "key",
    "hotkey", "scroll", "wait", "done", "ask_user",
}


@dataclass
class AgentAction:
    action: str
    explanation: str = ""
    x: float | None = None          # 0-1000, relativo al ancho de la captura
    y: float | None = None          # 0-1000, relativo al alto de la captura
    text: str = ""
    keys: list[str] = field(default_factory=list)
    scroll_amount: int = 0
    wait_seconds: float = 1.0
    raw: dict = field(default_factory=dict)

    @property
    def is_final(self) -> bool:
        return self.action in {"done", "ask_user"}


def parse_action(content: str) -> AgentAction:
    """Extrae la acción JSON de la respuesta del modelo, con tolerancia a texto extra."""
    if not content:
        raise ValueError("El modelo devolvió una respuesta vacía.")
    match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    if not match:
        raise ValueError(f"El modelo no devolvió JSON válido: {content[:200]}")
    data = json.loads(match.group(0))
    action = str(data.get("action", "")).strip().lower()
    if action not in VALID_ACTIONS:
        raise ValueError(f"Acción no permitida: {action!r}")

    def _coord(value):
        if value is None:
            return None
        number = float(value)
        return max(0.0, min(1000.0, number))

    keys = data.get("keys") or []
    if isinstance(keys, str):
        keys = [k.strip() for k in keys.split("+") if k.strip()]
    return AgentAction(
        action=action,
        explanation=str(data.get("explanation", "")).strip(),
        x=_coord(data.get("x")),
        y=_coord(data.get("y")),
        text=str(data.get("text", "")),
        keys=[str(k).lower() for k in keys],
        scroll_amount=int(data.get("scroll_amount", 0) or 0),
        wait_seconds=max(0.0, min(10.0, float(data.get("wait_seconds", 1) or 1))),
        raw=data,
    )


def to_screen_coords(x1000: float, y1000: float, width: int, height: int) -> tuple[int, int]:
    """Convierte coordenadas 0-1000 del modelo a píxeles reales de pantalla."""
    x = int(round((x1000 / 1000.0) * width))
    y = int(round((y1000 / 1000.0) * height))
    return max(0, min(width - 1, x)), max(0, min(height - 1, y))


SYSTEM_PROMPT = """Eres SkyVoice, un agente que controla la computadora del usuario mirando su pantalla.
Recibes una captura y una tarea. Responde SOLO con un objeto JSON, sin texto adicional, con esta forma:
{"action": "...", "x": 0-1000, "y": 0-1000, "text": "...", "keys": ["ctrl","s"],
 "scroll_amount": 0, "wait_seconds": 1, "explanation": "qué vas a hacer, en español, breve"}

Acciones permitidas:
- click / double_click / right_click / move: usa x,y (0-1000 relativos a la captura).
- type: escribe "text" tal cual.
- key: una tecla en keys, p. ej. ["enter"], ["esc"], ["tab"].
- hotkey: combinación en keys, p. ej. ["ctrl","c"] (en Mac usa "command").
- scroll: scroll_amount positivo = bajar, negativo = subir; opcional x,y.
- wait: esperar wait_seconds a que algo cargue.
- done: la tarea terminó; explanation resume lo logrado.
- ask_user: necesitas información o confirmación del usuario; explanation es tu pregunta.

Reglas:
- Da UN solo paso por respuesta. Después verás una captura nueva.
- Sé preciso con las coordenadas: apunta al centro del elemento.
- Nunca escribas contraseñas ni claves API. Si una tarea lo exige, usa ask_user.
- Antes de acciones irreversibles (borrar, enviar, pagar, publicar) usa ask_user
  salvo que el usuario lo haya pedido explícitamente en la tarea.
- Si la tarea ya está cumplida en la captura, responde done.
- explanation siempre en español, corta y clara, para mostrarla y leerla en voz alta."""


class AIClient:
    """Un cliente para todos los proveedores. La clave la pone el usuario."""

    def __init__(self, provider_id: str = "openai", api_key: str | None = None,
                 base_url: str = "", timeout: int = 90):
        self.provider = get_provider(provider_id)
        self.base_url = (base_url or self.provider.base_url).rstrip("/")
        if not self.base_url:
            raise ValueError("Falta la URL base de tu proveedor personalizado.")
        if self.provider.needs_key and not api_key:
            raise ValueError(
                f"Falta tu API key de {self.provider.name}. "
                "Pégala en la app y guárdala en el llavero seguro.")
        self._api_key = api_key or ""
        self.timeout = timeout

    # -- transporte ------------------------------------------------------
    def _headers(self, content_type: str = "application/json") -> dict:
        headers = {"Content-Type": content_type}
        if self.provider.kind == "gemini":
            headers["x-goog-api-key"] = self._api_key
        elif self.provider.kind == "anthropic":
            headers["x-api-key"] = self._api_key
            headers["anthropic-version"] = "2023-06-01"
        elif self._api_key and self._api_key != "local":
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _request(self, method: str, url: str, payload: dict | None = None,
                 raw_body: bytes | None = None,
                 content_type: str = "application/json") -> dict:
        body = raw_body
        if body is None and payload is not None:
            body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, method=method)
        for name, value in self._headers(content_type).items():
            req.add_header(name, value)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            if exc.code in (401, 403):
                raise RuntimeError(
                    f"Tu clave de {self.provider.name} fue rechazada ({exc.code}). "
                    "Revisa que sea válida y tenga saldo.") from exc
            if exc.code == 429:
                raise RuntimeError(
                    f"Límite de uso de {self.provider.name} alcanzado (429). "
                    "Espera un momento o revisa tu cuota.") from exc
            if exc.code == 404:
                raise RuntimeError(
                    f"{self.provider.name} no encontró ese modelo o ruta (404). "
                    "Revisa el nombre del modelo en los ajustes.") from exc
            raise RuntimeError(f"Error de {self.provider.name} ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Sin conexión con {self.provider.name}: {exc.reason}") from exc

    def test_connection(self) -> str:
        data = self._request("GET", f"{self.base_url}/models")
        models = data.get("data") or data.get("models") or []
        return (f"Conexión correcta con {self.provider.name}. "
                f"Tu clave tiene acceso a {len(models)} modelos.")

    # -- agente visual ---------------------------------------------------
    def _prompts(self, task: str, history: list[str],
                 personal_instructions: str, guide_mode: bool) -> tuple[str, str]:
        system = SYSTEM_PROMPT
        if personal_instructions.strip():
            system += f"\n\nInstrucciones personales del usuario:\n{personal_instructions.strip()}"
        if guide_mode:
            system += ("\n\nMODO GUÍA: no ejecutes por el usuario; tu explanation debe decirle "
                       "exactamente dónde hacer clic o qué tecla pulsar, paso a paso.")
        history_text = "\n".join(f"- {h}" for h in history[-12:]) or "(sin pasos previos)"
        user_text = (f"Tarea: {task}\n\nPasos ya realizados:\n{history_text}\n\n"
                     "Esta es la pantalla actual. ¿Cuál es el siguiente paso?")
        return system, user_text

    def next_action(self, *, model: str, task: str, screenshot_b64: str,
                    history: list[str], personal_instructions: str = "",
                    guide_mode: bool = False) -> AgentAction:
        if not model:
            raise ValueError("Escribe el nombre de un modelo con visión en los ajustes.")
        system, user_text = self._prompts(task, history, personal_instructions, guide_mode)
        if self.provider.kind == "gemini":
            content = self._gemini_vision(model, system, user_text, screenshot_b64)
        elif self.provider.kind == "anthropic":
            content = self._anthropic_vision(model, system, user_text, screenshot_b64)
        else:
            content = self._openai_compatible_vision(model, system, user_text, screenshot_b64)
        return parse_action(content)

    def _openai_compatible_vision(self, model, system, user_text, screenshot_b64) -> str:
        payload = {
            "model": model,
            "temperature": 0.1,
            "max_tokens": 500,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": [
                    {"type": "text", "text": user_text},
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/jpeg;base64,{screenshot_b64}"}},
                ]},
            ],
        }
        try:
            data = self._request("POST", f"{self.base_url}/chat/completions", payload)
        except RuntimeError as exc:
            # Algunos proveedores/modelos no aceptan response_format: reintenta sin él.
            if "(400)" not in str(exc):
                raise
            payload.pop("response_format", None)
            data = self._request("POST", f"{self.base_url}/chat/completions", payload)
        return data["choices"][0]["message"]["content"]

    def _gemini_vision(self, model, system, user_text, screenshot_b64) -> str:
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [
                {"text": user_text},
                {"inline_data": {"mime_type": "image/jpeg", "data": screenshot_b64}},
            ]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 500,
                "responseMimeType": "application/json",
            },
        }
        data = self._request(
            "POST", f"{self.base_url}/models/{model}:generateContent", payload)
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(part.get("text", "") for part in parts)

    def _anthropic_vision(self, model, system, user_text, screenshot_b64) -> str:
        payload = {
            "model": model,
            "max_tokens": 500,
            "temperature": 0.1,
            "system": system,
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": "image/jpeg", "data": screenshot_b64}},
                {"type": "text", "text": user_text},
            ]}],
        }
        data = self._request("POST", f"{self.base_url}/messages", payload)
        return "".join(block.get("text", "") for block in data.get("content", [])
                       if block.get("type") == "text")

    # -- voz -------------------------------------------------------------
    def transcribe(self, audio_path: Path, model: str = "",
                   language: str = "es") -> str:
        model = model or self.provider.transcription_model
        if not model:
            raise RuntimeError(
                f"{self.provider.name} no transcribe voz en esta app. "
                "Guarda también tu clave de OpenAI, Gemini o Groq para dictar, "
                "o escribe la tarea con el teclado.")
        if self.provider.kind == "gemini":
            return self._gemini_transcribe(audio_path, model, language)
        return self._openai_compatible_transcribe(audio_path, model, language)

    def _gemini_transcribe(self, audio_path: Path, model: str, language: str) -> str:
        import base64 as _b64
        payload = {
            "contents": [{"role": "user", "parts": [
                {"text": "Transcribe este audio en español, palabra por palabra. "
                         "Devuelve solo la transcripción, sin comentarios."},
                {"inline_data": {"mime_type": "audio/wav",
                                 "data": _b64.b64encode(audio_path.read_bytes()).decode()}},
            ]}],
            "generationConfig": {"temperature": 0},
        }
        data = self._request(
            "POST", f"{self.base_url}/models/{model}:generateContent", payload)
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(part.get("text", "") for part in parts).strip()

    def _openai_compatible_transcribe(self, audio_path: Path, model: str,
                                      language: str) -> str:
        boundary = f"----skyvoice{uuid.uuid4().hex}"
        mime = mimetypes.guess_type(audio_path.name)[0] or "audio/wav"
        parts: list[bytes] = []

        def field_part(name: str, value: str) -> bytes:
            return (f"--{boundary}\r\nContent-Disposition: form-data; "
                    f"name=\"{name}\"\r\n\r\n{value}\r\n").encode("utf-8")

        parts.append(field_part("model", model))
        parts.append(field_part("language", language))
        parts.append((
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{audio_path.name}\"\r\nContent-Type: {mime}\r\n\r\n"
        ).encode("utf-8") + audio_path.read_bytes() + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        data = self._request(
            "POST", f"{self.base_url}/audio/transcriptions",
            raw_body=b"".join(parts),
            content_type=f"multipart/form-data; boundary={boundary}",
        )
        return str(data.get("text", "")).strip()


# Compatibilidad con la primera versión.
OpenAIClient = AIClient
