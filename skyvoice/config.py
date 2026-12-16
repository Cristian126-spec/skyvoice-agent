"""Configuración local. NUNCA guarda API keys: eso va al llavero del sistema."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .providers import get_provider

APP_DIR = Path.home() / ".skyvoice-agent"
CONFIG_PATH = APP_DIR / "config.json"

# Claves que jamás deben escribirse en el archivo de configuración.
FORBIDDEN_KEYS = {"api_key", "openai_api_key", "gemini_api_key", "anthropic_api_key",
                  "key", "token", "password", "secret"}


@dataclass
class AppConfig:
    provider: str = "openai"                 # openai | gemini | anthropic | groq | ...
    custom_base_url: str = ""                # solo para proveedor "custom"
    models: dict = field(default_factory=dict)       # proveedor -> modelo estándar
    models_max: dict = field(default_factory=dict)   # proveedor -> modelo máxima
    mode: str = "execute"                    # "execute" | "guide"
    speed: str = "standard"                  # "standard" | "max"
    confirm_each_action: bool = False
    max_steps: int = 25
    personal_instructions: str = ""

    # Compatibilidad con la v1 (solo OpenAI).
    model: str = ""
    model_max: str = ""

    def active_model(self) -> str:
        provider = get_provider(self.provider)
        if self.speed == "max":
            return (self.models_max.get(self.provider)
                    or (self.model_max if self.provider == "openai" else "")
                    or provider.default_model_max)
        return (self.models.get(self.provider)
                or (self.model if self.provider == "openai" else "")
                or provider.default_model)

    def base_url(self) -> str:
        provider = get_provider(self.provider)
        if self.provider == "custom":
            return self.custom_base_url.strip().rstrip("/")
        return provider.base_url

    def screenshot_width(self) -> int:
        return 1600 if self.speed == "max" else 1280

    def step_delay(self) -> float:
        return 0.4 if self.speed == "max" else 0.9


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    if not path.exists():
        return AppConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return AppConfig()
    if not isinstance(data, dict):
        return AppConfig()
    clean = {k: v for k, v in data.items() if k not in FORBIDDEN_KEYS}
    known = set(AppConfig.__dataclass_fields__)  # type: ignore[attr-defined]
    return AppConfig(**{k: v for k, v in clean.items() if k in known})


def save_config(config: AppConfig, path: Path = CONFIG_PATH) -> Path:
    data = {k: v for k, v in asdict(config).items() if k not in FORBIDDEN_KEYS}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path
