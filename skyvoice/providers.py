"""Proveedores de IA compatibles. Cada usuario pone SU clave de cada uno.

Todas las claves se guardan por separado en el llavero del sistema
(ver security.py). Aquí solo hay nombres, URLs públicas y modelos por
defecto editables: ninguna clave vive en este archivo.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    kind: str                 # "openai_compatible" | "gemini" | "anthropic"
    base_url: str
    env_var: str
    default_model: str
    default_model_max: str
    transcription_model: str = ""   # vacío = no transcribe voz
    key_url: str = ""               # dónde consigue el usuario su clave
    needs_key: bool = True
    note: str = ""


PROVIDERS: dict[str, Provider] = {
    "openai": Provider(
        id="openai", name="OpenAI (ChatGPT)", kind="openai_compatible",
        base_url="https://api.openai.com/v1", env_var="OPENAI_API_KEY",
        default_model="gpt-4o-mini", default_model_max="gpt-4o",
        transcription_model="whisper-1",
        key_url="platform.openai.com → API keys",
    ),
    "gemini": Provider(
        id="gemini", name="Google Gemini", kind="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        env_var="GEMINI_API_KEY",
        default_model="gemini-2.5-flash", default_model_max="gemini-2.5-pro",
        transcription_model="gemini-2.5-flash",
        key_url="aistudio.google.com → Get API key",
    ),
    "anthropic": Provider(
        id="anthropic", name="Anthropic Claude", kind="anthropic",
        base_url="https://api.anthropic.com/v1", env_var="ANTHROPIC_API_KEY",
        default_model="claude-sonnet-4-5", default_model_max="claude-opus-4-5",
        transcription_model="",
        key_url="console.anthropic.com → API keys",
        note="Claude ve la pantalla; para la voz usa tu clave de OpenAI, Gemini o Groq si la tienes guardada.",
    ),
    "openrouter": Provider(
        id="openrouter", name="OpenRouter (muchos modelos, una clave)",
        kind="openai_compatible",
        base_url="https://openrouter.ai/api/v1", env_var="OPENROUTER_API_KEY",
        default_model="openai/gpt-4o-mini", default_model_max="anthropic/claude-sonnet-4.5",
        transcription_model="",
        key_url="openrouter.ai → Keys",
        note="Elige un modelo con visión; para la voz usa otra clave guardada.",
    ),
    "groq": Provider(
        id="groq", name="Groq (muy rápido)", kind="openai_compatible",
        base_url="https://api.groq.com/openai/v1", env_var="GROQ_API_KEY",
        default_model="meta-llama/llama-4-scout-17b-16e-instruct",
        default_model_max="meta-llama/llama-4-maverick-17b-128e-instruct",
        transcription_model="whisper-large-v3-turbo",
        key_url="console.groq.com → API Keys",
    ),
    "xai": Provider(
        id="xai", name="xAI Grok", kind="openai_compatible",
        base_url="https://api.x.ai/v1", env_var="XAI_API_KEY",
        default_model="grok-4-fast", default_model_max="grok-4",
        transcription_model="",
        key_url="console.x.ai → API Keys",
        note="Usa un modelo Grok con visión; para la voz usa otra clave guardada.",
    ),
    "deepseek": Provider(
        id="deepseek", name="DeepSeek", kind="openai_compatible",
        base_url="https://api.deepseek.com/v1", env_var="DEEPSEEK_API_KEY",
        default_model="deepseek-chat", default_model_max="deepseek-reasoner",
        transcription_model="",
        key_url="platform.deepseek.com → API keys",
        note="Necesitas un modelo con visión en tu cuenta; si no, úsalo junto a otro proveedor.",
    ),
    "ollama": Provider(
        id="ollama", name="Ollama (local, sin clave)", kind="openai_compatible",
        base_url="http://localhost:11434/v1", env_var="OLLAMA_API_KEY",
        default_model="llama3.2-vision", default_model_max="llava:34b",
        transcription_model="",
        key_url="ollama.com — se instala en tu equipo",
        needs_key=False,
        note="Corre en tu computadora, sin clave y sin costo. Instala Ollama y descarga un modelo con visión.",
    ),
    "custom": Provider(
        id="custom", name="Otro proveedor (compatible con OpenAI)",
        kind="openai_compatible",
        base_url="", env_var="CUSTOM_AI_API_KEY",
        default_model="", default_model_max="",
        transcription_model="",
        key_url="la web de tu proveedor",
        note="Pega la URL base de cualquier API compatible con OpenAI y el nombre del modelo con visión.",
    ),
}

# Orden de preferencia para transcribir voz si el proveedor elegido no puede.
TRANSCRIPTION_FALLBACK = ["openai", "groq", "gemini"]


def get_provider(provider_id: str) -> Provider:
    return PROVIDERS.get(provider_id, PROVIDERS["openai"])


def provider_ids() -> list[str]:
    return list(PROVIDERS.keys())
