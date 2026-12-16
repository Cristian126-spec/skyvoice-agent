#!/usr/bin/env python3
"""Punto de entrada de SkyVoice Agent."""
import sys
import traceback
from pathlib import Path

from skyvoice.gui import main


def selftest(report: str) -> int:
    """Comprueba que el ejecutable lleva todo dentro. No usa claves ni red."""
    try:
        import tkinter

        import keyring
        import mss  # noqa: F401
        import pyautogui  # noqa: F401
        import sounddevice  # noqa: F401
        from PIL import Image, JpegImagePlugin  # noqa: F401
        from pynput import keyboard

        keyboard.Controller()
        root = tkinter.Tk()
        root.destroy()
        backend = type(keyring.get_keyring()).__module__
        keyring.get_password("SkyVoiceAgent-selftest", "nadie")
        if sys.platform == "win32" and "Windows" not in backend:
            raise RuntimeError(f"No se cargo el llavero de Windows: {backend}")
        result, code = f"OK ({backend})", 0
    except Exception:
        result, code = traceback.format_exc(), 1
    Path(report).write_text(result, encoding="utf-8")
    return code


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    main()
