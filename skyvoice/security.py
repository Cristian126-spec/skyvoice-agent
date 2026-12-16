"""Manejo seguro de las API keys del usuario (una por proveedor).

Reglas de oro de esta aplicación:
1. Ninguna API key está en el código ni en el repositorio.
2. Cada usuario pone SUS PROPIAS claves (OpenAI, Gemini, Claude, Groq…)
   al abrir la app. Puede guardar varias y cambiar de proveedor cuando quiera.
3. Cada clave se guarda por separado en el llavero seguro del sistema
   operativo (macOS Keychain, Windows Credential Manager o Secret Service
   en Linux) mediante `keyring`. No se escribe en archivos de texto.
4. Como alternativa avanzada, cada proveedor acepta su variable de entorno
   (OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY…), que tiene prioridad
   y tampoco se guarda en disco.
"""
from __future__ import annotations

import os

from .providers import PROVIDERS, get_provider

SERVICE_NAME = "SkyVoiceAgent"
# Compatibilidad con la primera versión (solo OpenAI).
USERNAME = "openai_api_key"
ENV_VAR = "OPENAI_API_KEY"


def _username(provider_id: str) -> str:
    return f"{provider_id}_api_key"


def _keyring():
    try:
        import keyring  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Falta la librería 'keyring'. Instala las dependencias con: "
            "pip install -r requirements.txt"
        ) from exc
    return keyring


def get_api_key(provider_id: str = "openai") -> str | None:
    """Clave del proveedor desde su variable de entorno o el llavero."""
    provider = get_provider(provider_id)
    env_key = os.environ.get(provider.env_var, "").strip()
    if env_key:
        return env_key
    if not provider.needs_key:
        return "local"  # p. ej. Ollama en tu equipo: no necesita clave real
    try:
        value = _keyring().get_password(SERVICE_NAME, _username(provider_id))
    except Exception:
        return None
    return value.strip() if value and value.strip() else None


def save_api_key(api_key: str, provider_id: str = "openai") -> None:
    api_key = api_key.strip()
    if not api_key:
        raise ValueError("La API key está vacía.")
    if len(api_key) < 16 or " " in api_key:
        raise ValueError("Esa no parece una API key válida. Revisa que la copiaste completa.")
    _keyring().set_password(SERVICE_NAME, _username(provider_id), api_key)


def delete_api_key(provider_id: str = "openai") -> bool:
    try:
        _keyring().delete_password(SERVICE_NAME, _username(provider_id))
        return True
    except Exception:
        return False


def has_api_key(provider_id: str = "openai") -> bool:
    provider = get_provider(provider_id)
    if not provider.needs_key:
        return True
    return get_api_key(provider_id) is not None


def providers_with_keys() -> list[str]:
    """IDs de proveedores con clave guardada (sin revelar ninguna clave)."""
    result = []
    for provider_id, provider in PROVIDERS.items():
        if provider.needs_key and get_api_key(provider_id):
            result.append(provider_id)
    return result


def key_source(provider_id: str = "openai") -> str:
    provider = get_provider(provider_id)
    if not provider.needs_key:
        return "sin clave (local)"
    if os.environ.get(provider.env_var, "").strip():
        return "variable de entorno"
    if has_api_key(provider_id):
        return "llavero seguro del sistema"
    return "sin clave"


def mask_key(api_key: str | None) -> str:
    if not api_key or api_key == "local":
        return "(sin clave)"
    if len(api_key) <= 8:
        return "••••"
    return f"{api_key[:3]}••••••••{api_key[-4:]}"


def contains_secret(text: str, api_key: str | None) -> bool:
    """Evita que el agente escriba una clave en pantalla por accidente."""
    return bool(api_key and len(api_key) >= 16 and api_key in (text or ""))


def contains_any_secret(text: str) -> bool:
    """Revisa contra TODAS las claves guardadas, no solo la del proveedor activo."""
    for provider_id in PROVIDERS:
        if contains_secret(text, get_api_key(provider_id)):
            return True
    return False
