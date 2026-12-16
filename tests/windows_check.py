"""Comprobaciones con pantalla real (sin red ni claves): voz, tildes y clics.

Se ejecuta aparte de las pruebas normales porque mueve el raton y escribe:
    python tests/windows_check.py
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TARGET = """
import sys, tkinter as tk
r = tk.Tk()
r.geometry("200x120+780+560")
r.attributes("-topmost", True)
f = tk.Frame(r, bg="green")
f.pack(fill="both", expand=True)
f.bind("<Button-1>", lambda e: open(sys.argv[1], "a").write("clic"))
r.mainloop()
"""


def check_wav() -> bool:
    from skyvoice.voice import VoiceRecorder

    recorder = VoiceRecorder()
    recorder._frames = [bytes(32000)]
    path = recorder.stop()
    try:
        path.unlink()
    except OSError as exc:
        print("  no se pudo borrar el audio:", exc)
        return False
    return True


def check_typing() -> bool:
    from skyvoice.agent import AgentAction
    from skyvoice.screen import execute_action

    wanted = "mañana ¿qué? á é í ó ú"
    root = tk.Tk()
    root.geometry("420x80+40+40")
    root.attributes("-topmost", True)
    entry = tk.Entry(root)
    entry.pack(fill="both", expand=True)
    got = []

    def type_it(x, y, width, height):
        execute_action(AgentAction("click", x=x / width * 1000, y=y / height * 1000), width, height)
        time.sleep(0.5)
        execute_action(AgentAction("type", text=wanted), width, height)

    def start():
        args = (entry.winfo_rootx() + 30, entry.winfo_rooty() + 20,
                root.winfo_screenwidth(), root.winfo_screenheight())
        threading.Thread(target=type_it, args=args, daemon=True).start()

    def finish():
        got.append(entry.get())
        root.destroy()

    root.after(1000, start)
    root.after(7000, finish)
    root.mainloop()
    print("  escrito:", got[0].encode("unicode_escape").decode())
    return got[0] == wanted


def check_click() -> bool:
    from skyvoice import agent, gui

    hits = Path(tempfile.mkdtemp()) / "clics.txt"
    target = subprocess.Popen([sys.executable, "-c", TARGET, str(hits)])
    time.sleep(3)
    root = tk.Tk()
    width, height = root.winfo_screenwidth(), root.winfo_screenheight()
    steps = iter([
        agent.AgentAction("click", "clic de prueba", x=880 / width * 1000, y=620 / height * 1000),
        agent.AgentAction("done", "listo"),
    ])

    class FakeModel:
        def next_action(self, **_):
            return next(steps)

    gui.SkyVoiceApp._client = lambda self, provider_id=None: FakeModel()
    app = gui.SkyVoiceApp(root)
    app.confirm_var.set(False)
    app.task_entry.insert(0, "prueba")
    root.after(1000, app._run_task)
    root.after(8000, root.destroy)
    root.mainloop()
    target.kill()
    return hits.exists() and "clic" in hits.read_text()


def main() -> int:
    # La app guarda ajustes en la carpeta del usuario: usar una temporal.
    home = tempfile.mkdtemp()
    os.environ["HOME"] = os.environ["USERPROFILE"] = home
    failed = 0
    for name, check in (("voz", check_wav), ("tildes", check_typing), ("clics", check_click)):
        ok = check()
        print(f"{'OK   ' if ok else 'FALLA'} {name}")
        failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
