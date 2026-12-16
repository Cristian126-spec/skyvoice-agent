"""Pruebas sin red ni pantalla: parsing, coordenadas y seguridad de la clave."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from skyvoice import security
from skyvoice.agent import AgentAction, parse_action, requires_confirmation, to_screen_coords
from skyvoice.config import AppConfig, load_config, save_config


class TestParseAction(unittest.TestCase):
    def test_click(self):
        a = parse_action('{"action":"click","x":500,"y":250,"explanation":"Pulso Guardar"}')
        self.assertEqual(a.action, "click")
        self.assertEqual((a.x, a.y), (500, 250))

    def test_tolerates_extra_text_and_clamps(self):
        a = parse_action('Claro: {"action":"move","x":1500,"y":-5,"explanation":"x"} listo')
        self.assertEqual((a.x, a.y), (1000, 0))

    def test_rejects_unknown_action(self):
        with self.assertRaises(ValueError):
            parse_action('{"action":"format_disk","explanation":"no"}')

    def test_hotkey_string(self):
        a = parse_action('{"action":"hotkey","keys":"ctrl+s","explanation":"Guardar"}')
        self.assertEqual(a.keys, ["ctrl", "s"])


    def test_rejects_pointer_action_without_coordinates(self):
        with self.assertRaises(ValueError):
            parse_action('{"action":"click","explanation":"clic"}')

    def test_rejects_non_finite_coordinates(self):
        with self.assertRaises(ValueError):
            parse_action('{"action":"click","x":NaN,"y":20}')

    def test_clamps_scroll_and_wait(self):
        a = parse_action('{"action":"scroll","scroll_amount":99999,"wait_seconds":99}')
        self.assertEqual(a.scroll_amount, 1000)
        self.assertEqual(a.wait_seconds, 10.0)

    def test_rejects_oversized_text(self):
        with self.assertRaises(ValueError):
            parse_action('{"action":"type","text":"' + ("x" * 2001) + '"}')

    def test_sensitive_keyboard_actions_always_need_confirmation(self):
        self.assertTrue(requires_confirmation(AgentAction("hotkey", keys=["ctrl", "s"])))
        self.assertTrue(requires_confirmation(AgentAction("type", text="hola")))

    def test_irreversible_click_needs_confirmation(self):
        action = AgentAction("click", explanation="Pulso el botón Enviar")
        self.assertTrue(requires_confirmation(action, "envía el correo"))
        self.assertFalse(requires_confirmation(AgentAction("click", explanation="Abrir menú"), "abre menú"))


class TestCoords(unittest.TestCase):
    def test_center(self):
        self.assertEqual(to_screen_coords(500, 500, 1920, 1080), (960, 540))

    def test_edges_clamped(self):
        self.assertEqual(to_screen_coords(1000, 1000, 800, 600), (799, 599))


class TestConfigNeverStoresKey(unittest.TestCase):
    def test_save_strips_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            save_config(AppConfig(model="gpt-x"), path)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("api_key", data)
            self.assertEqual(load_config(path).model, "gpt-x")

    def test_load_ignores_injected_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"model": "m", "api_key": "clave-secreta"}), encoding="utf-8")
            cfg = load_config(path)
            self.assertEqual(cfg.model, "m")
            self.assertFalse(hasattr(cfg, "api_key"))


class TestSecurity(unittest.TestCase):
    def test_env_var_wins_and_is_not_written(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "clave-de-prueba-1234567890"}):
            self.assertEqual(security.get_api_key(), "clave-de-prueba-1234567890")
            self.assertEqual(security.key_source(), "variable de entorno")

    def test_save_uses_keyring_not_files(self):
        fake = MagicMock()
        with patch.object(security, "_keyring", return_value=fake), \
                patch.dict(os.environ, {}, clear=True):
            security.save_api_key("clave-del-usuario-123456")
        fake.set_password.assert_called_once_with(
            security.SERVICE_NAME, security.USERNAME, "clave-del-usuario-123456")

    def test_rejects_bad_key(self):
        with self.assertRaises(ValueError):
            security.save_api_key("corta")

    def test_mask_and_secret_guard(self):
        self.assertNotIn("secreta", security.mask_key("clave-secreta-1234"))
        self.assertTrue(security.contains_secret("escribe clave12345678901234567890",
                                                 "clave12345678901234567890"))


if __name__ == "__main__":
    unittest.main()


class TestMultiProvider(unittest.TestCase):
    def test_each_provider_key_is_separate_in_keyring(self):
        fake = MagicMock()
        fake.get_password.return_value = None
        with patch.object(security, "_keyring", return_value=fake), \
                patch.dict(os.environ, {}, clear=True):
            security.save_api_key("clave-gemini-del-usuario-123", "gemini")
            security.save_api_key("clave-claude-del-usuario-123", "anthropic")
        calls = [c.args[1] for c in fake.set_password.call_args_list]
        self.assertEqual(calls, ["gemini_api_key", "anthropic_api_key"])

    def test_gemini_env_var(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "clave-gemini-123456789"}):
            self.assertEqual(security.get_api_key("gemini"), "clave-gemini-123456789")

    def test_ollama_needs_no_key(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(security.has_api_key("ollama"))

    def test_all_providers_have_defaults(self):
        from skyvoice.providers import PROVIDERS
        self.assertIn("gemini", PROVIDERS)
        for pid, provider in PROVIDERS.items():
            if pid != "custom":
                self.assertTrue(provider.default_model, pid)
                self.assertTrue(provider.base_url, pid)

    def test_config_models_per_provider(self):
        cfg = AppConfig(provider="gemini")
        self.assertEqual(cfg.active_model(), "gemini-3.5-flash-lite")
        cfg.models["gemini"] = "mi-modelo"
        self.assertEqual(cfg.active_model(), "mi-modelo")
        cfg.speed = "max"
        self.assertEqual(cfg.active_model(), "gemini-3.8-flash")

    def test_client_requires_key_except_local(self):
        from skyvoice.agent import AIClient
        with self.assertRaises(ValueError):
            AIClient("gemini", None)
        client = AIClient("ollama", None)
        self.assertEqual(client.base_url, "http://localhost:11434/v1")
