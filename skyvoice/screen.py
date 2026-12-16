"""Captura de pantalla y ejecución de acciones (clic, teclado, scroll)."""
from __future__ import annotations

import base64
import io
import time

from .agent import AgentAction, to_screen_coords


def capture_screenshot(max_width: int = 1280) -> tuple[str, int, int]:
    """Devuelve (jpeg_base64, ancho_real, alto_real) del monitor principal."""
    try:
        import mss  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Faltan dependencias de pantalla. Ejecuta: pip install -r requirements.txt"
        ) from exc
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # monitor principal
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    real_w, real_h = image.size
    if real_w > max_width:
        ratio = max_width / real_w
        image = image.resize((max_width, int(real_h * ratio)))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=72)
    return base64.b64encode(buffer.getvalue()).decode("ascii"), real_w, real_h


def _pyautogui():
    try:
        import pyautogui  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Falta pyautogui. Ejecuta: pip install -r requirements.txt"
        ) from exc
    pyautogui.FAILSAFE = True   # mover el ratón a una esquina detiene todo
    pyautogui.PAUSE = 0.05
    return pyautogui


def _type_text(gui, text: str) -> None:
    """pyautogui.write omite tildes, enie y signos de apertura; pynput si los escribe."""
    from pynput.keyboard import Controller  # type: ignore
    keyboard = Controller()
    for char in text:
        gui.failSafeCheck()   # la esquina sigue funcionando como freno
        keyboard.type(char)
        time.sleep(0.05)


def execute_action(action: AgentAction, screen_w: int, screen_h: int) -> str:
    """Ejecuta una acción y devuelve una descripción para el historial."""
    if action.is_final:
        return action.explanation
    if action.action == "wait":
        time.sleep(action.wait_seconds)
        return f"Esperé {action.wait_seconds:.0f}s. {action.explanation}"

    gui = _pyautogui()
    point = None
    if action.x is not None and action.y is not None:
        point = to_screen_coords(action.x, action.y, screen_w, screen_h)

    if action.action == "move" and point:
        gui.moveTo(*point, duration=0.25)
    elif action.action == "click" and point:
        gui.click(*point)
    elif action.action == "double_click" and point:
        gui.doubleClick(*point)
    elif action.action == "right_click" and point:
        gui.rightClick(*point)
    elif action.action == "type":
        _type_text(gui, action.text)
    elif action.action == "key" and action.keys:
        gui.press(action.keys[0])
    elif action.action == "hotkey" and action.keys:
        gui.hotkey(*action.keys)
    elif action.action == "scroll":
        if point:
            gui.moveTo(*point, duration=0.2)
        gui.scroll(action.scroll_amount or -500)
    else:
        raise ValueError(f"No se pudo ejecutar la acción: {action.action}")
    return f"{action.action}: {action.explanation}".strip()
