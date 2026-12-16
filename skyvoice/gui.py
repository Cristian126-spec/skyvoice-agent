"""Interfaz gráfica de SkyVoice Agent.

Flujo pensado para cualquier usuario que descargue la app:
1. Elige proveedor (OpenAI, Gemini, Claude, Groq…) y pega SU PROPIA API key.
   La clave va al llavero del sistema operativo, nunca a un archivo.
2. Escribe o dicta por voz la tarea («abre el navegador y busca…»).
3. El agente mira la pantalla, actúa paso a paso y explica cada paso.
   - Ctrl+Espacio: empezar a hablar desde cualquier aplicación.
   - Esc dos veces seguidas: detener al agente al instante.
"""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import security
from .agent import AgentAction, AIClient, requires_confirmation
from .providers import PROVIDERS, TRANSCRIPTION_FALLBACK, get_provider
from .config import AppConfig, load_config, save_config
from .screen import capture_screenshot, execute_action
from .voice import VoiceRecorder

ACCENT = "#0ea5a4"
BG = "#0b1220"
PANEL = "#111a2e"
FG = "#e5eefc"
MUTED = "#93a4c3"


class Overlay:
    """Marca visual sobre la pantalla: dónde va a hacer clic / dónde debes hacerlo tú."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.win: tk.Toplevel | None = None

    def show(self, x: int, y: int, text: str, seconds: float = 1.6) -> None:
        self.hide()
        win = tk.Toplevel(self.root)
        self.win = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-alpha", 0.92)
        except tk.TclError:
            pass
        size = 90
        win.geometry(f"{size}x{size}+{max(0, x - size // 2)}+{max(0, y - size // 2)}")
        canvas = tk.Canvas(win, width=size, height=size, bg=BG, highlightthickness=0)
        canvas.pack()
        canvas.create_oval(8, 8, size - 8, size - 8, outline=ACCENT, width=4)
        canvas.create_oval(size // 2 - 5, size // 2 - 5, size // 2 + 5, size // 2 + 5,
                           fill="#f43f5e", outline="")
        if text:
            label = tk.Label(win, text=text[:90], bg=BG, fg=FG, wraplength=260,
                             font=("Segoe UI", 10, "bold"), padx=8, pady=4)
            label.place(x=0, y=size - 28)
        win.after(int(seconds * 1000), self.hide)

    def hide(self) -> None:
        if self.win is not None:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
            self.win = None


class SkyVoiceApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.config: AppConfig = load_config()
        self.recorder = VoiceRecorder()
        self.overlay = Overlay(root)
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.events: queue.Queue = queue.Queue()
        self._last_esc = 0.0
        self._current_pid = self.config.provider

        root.title("SkyVoice Agent — tu computadora por voz")
        root.geometry("780x760")
        root.minsize(680, 640)
        root.configure(bg=BG)
        self._build_ui()
        self._refresh_key_status()
        self._start_hotkeys()
        self.root.after(120, self._poll_events)
        saved = security.providers_with_keys()
        if not saved:
            self.log("👋 Bienvenido. Elige tu proveedor de IA (OpenAI, Gemini, Claude, Groq…), "
                     "pega TU propia API key arriba y guárdala en el llavero seguro para empezar. "
                     "Puedes guardar varias claves y cambiar de proveedor cuando quieras.")
        else:
            names = ", ".join(get_provider(pid).name for pid in saved)
            self.log(f"🔐 Claves guardadas en el llavero para: {names}. "
                     f"Proveedor activo: {get_provider(self.config.provider).name}.")

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=FG,
                        font=("Segoe UI", 18, "bold"))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("Accent.TButton", background=ACCENT, foreground="white")
        style.configure("TEntry", padding=6)
        style.configure("TCheckbutton", background=BG, foreground=FG)
        style.configure("TRadiobutton", background=BG, foreground=FG)

        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="🎙️ SkyVoice Agent", style="Title.TLabel").pack(anchor="w")
        ttk.Label(main, text="Háblale a tu computadora: ve tu pantalla, mueve el cursor, "
                             "hace clic y navega entre aplicaciones por ti.",
                  style="Muted.TLabel", wraplength=720).pack(anchor="w", pady=(2, 12))

        # --- Proveedor + API key segura ---
        key_box = ttk.LabelFrame(main, text="🔐 Tu proveedor de IA y tu API key (solo tuya, en el llavero del sistema)")
        key_box.pack(fill="x", pady=(0, 10))
        prow = ttk.Frame(key_box, padding=(10, 10, 10, 0))
        prow.pack(fill="x")
        ttk.Label(prow, text="Proveedor:").pack(side="left")
        self.provider_var = tk.StringVar(value=get_provider(self.config.provider).name)
        self.provider_combo = ttk.Combobox(
            prow, textvariable=self.provider_var, state="readonly", width=42,
            values=[p.name for p in PROVIDERS.values()])
        self.provider_combo.pack(side="left", padx=6)
        self.provider_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_provider_change())
        self.provider_note = ttk.Label(prow, text="", style="Muted.TLabel", wraplength=330)
        self.provider_note.pack(side="left", padx=6)
        urow = ttk.Frame(key_box, padding=(10, 6, 10, 0))
        urow.pack(fill="x")
        ttk.Label(urow, text="URL base (solo proveedor personalizado):").pack(side="left")
        self.base_url_entry = ttk.Entry(urow)
        self.base_url_entry.insert(0, self.config.custom_base_url)
        self.base_url_entry.pack(side="left", fill="x", expand=True, padx=6)
        row = ttk.Frame(key_box, padding=10)
        row.pack(fill="x")
        self.key_entry = ttk.Entry(row, show="•")
        self.key_entry.pack(side="left", fill="x", expand=True)
        self.show_key_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Ver", variable=self.show_key_var,
                        command=self._toggle_key_visibility).pack(side="left", padx=6)
        ttk.Button(row, text="Guardar en el llavero seguro", style="Accent.TButton",
                   command=self._save_key).pack(side="left", padx=2)
        ttk.Button(row, text="Probar", command=self._test_key).pack(side="left", padx=2)
        ttk.Button(row, text="Borrar", command=self._delete_key).pack(side="left", padx=2)
        self.key_status = ttk.Label(key_box, text="", style="Muted.TLabel")
        self.key_status.pack(anchor="w", padx=10, pady=(0, 8))
        self.key_help = ttk.Label(key_box, text="", style="Muted.TLabel", wraplength=700)
        self.key_help.pack(anchor="w", padx=10, pady=(0, 10))

        # --- Tarea ---
        task_box = ttk.LabelFrame(main, text="🗣️ ¿Qué quieres que haga?")
        task_box.pack(fill="x", pady=(0, 10))
        trow = ttk.Frame(task_box, padding=10)
        trow.pack(fill="x")
        self.task_entry = ttk.Entry(trow)
        self.task_entry.pack(side="left", fill="x", expand=True)
        self.task_entry.bind("<Return>", lambda _e: self._run_task())
        self.mic_button = ttk.Button(trow, text="🎤 Hablar", command=self._toggle_recording)
        self.mic_button.pack(side="left", padx=6)
        self.run_button = ttk.Button(trow, text="▶ Ejecutar", style="Accent.TButton",
                                     command=self._run_task)
        self.run_button.pack(side="left", padx=2)
        self.stop_button = ttk.Button(trow, text="⏹ Detener", command=self._stop,
                                      state="disabled")
        self.stop_button.pack(side="left", padx=2)
        ttk.Label(task_box, text="Atajos globales: Ctrl+Espacio para hablar desde cualquier app · "
                                 "Esc dos veces para detener al instante · ratón a una esquina = freno de emergencia.",
                  style="Muted.TLabel", wraplength=700).pack(anchor="w", padx=10, pady=(0, 10))

        # --- Opciones ---
        opt = ttk.LabelFrame(main, text="⚙️ Modo, velocidad y personalización")
        opt.pack(fill="x", pady=(0, 10))
        orow = ttk.Frame(opt, padding=10)
        orow.pack(fill="x")
        ttk.Label(orow, text="Modo:").pack(side="left")
        self.mode_var = tk.StringVar(value=self.config.mode)
        ttk.Radiobutton(orow, text="Ejecutar por mí", value="execute",
                        variable=self.mode_var).pack(side="left", padx=4)
        ttk.Radiobutton(orow, text="Guiarme paso a paso", value="guide",
                        variable=self.mode_var).pack(side="left", padx=4)
        ttk.Label(orow, text="  Velocidad:").pack(side="left")
        self.speed_var = tk.StringVar(value=self.config.speed)
        ttk.Radiobutton(orow, text="Estándar", value="standard",
                        variable=self.speed_var).pack(side="left", padx=4)
        ttk.Radiobutton(orow, text="Máxima", value="max",
                        variable=self.speed_var).pack(side="left", padx=4)
        self.confirm_var = tk.BooleanVar(value=self.config.confirm_each_action)
        ttk.Checkbutton(orow, text="Confirmar cada acción", variable=self.confirm_var).pack(side="left", padx=10)

        mrow = ttk.Frame(opt, padding=10)
        mrow.pack(fill="x")
        ttk.Label(mrow, text="Modelo estándar:").pack(side="left")
        self.model_entry = ttk.Entry(mrow, width=30)
        self.model_entry.pack(side="left", padx=4)
        ttk.Label(mrow, text="Modelo máxima:").pack(side="left")
        self.model_max_entry = ttk.Entry(mrow, width=30)
        self.model_max_entry.pack(side="left", padx=4)
        ttk.Label(mrow, text="(puedes cambiarlos por modelos más nuevos de tu cuenta)",
                  style="Muted.TLabel").pack(side="left")

        ttk.Label(opt, text="Instrucciones personales (cómo quieres que trabaje, qué apps usar…):",
                  style="Muted.TLabel").pack(anchor="w", padx=10)
        self.personal_text = tk.Text(opt, height=3, bg=PANEL, fg=FG, insertbackground=FG,
                                     relief="flat", font=("Segoe UI", 10))
        self.personal_text.pack(fill="x", padx=10, pady=(2, 6))
        self.personal_text.insert("1.0", self.config.personal_instructions)
        ttk.Button(opt, text="Guardar ajustes", command=self._save_settings).pack(
            anchor="e", padx=10, pady=(0, 10))

        # --- Registro ---
        ttk.Label(main, text="Registro de acciones").pack(anchor="w")
        self.log_text = tk.Text(main, height=12, bg=PANEL, fg=FG, insertbackground=FG,
                                relief="flat", font=("Consolas", 10), state="disabled")
        self.log_text.pack(fill="both", expand=True, pady=(4, 0))
        self._apply_provider_to_ui()

    # ------------------------------------------------------------- helpers
    def log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self.log(payload)
                elif kind == "overlay":
                    x, y, text = payload
                    self.overlay.show(x, y, text)
                elif kind == "overlay_hide":
                    self.overlay.hide()
                    self.root.update_idletasks()
                    payload.set()
                elif kind == "task_text":
                    self.task_entry.delete(0, "end")
                    self.task_entry.insert(0, payload)
                elif kind == "finished":
                    self.run_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
                    self.mic_button.configure(text="🎤 Hablar", state="normal")
        except queue.Empty:
            pass
        self.root.after(120, self._poll_events)

    def _toggle_key_visibility(self) -> None:
        self.key_entry.configure(show="" if self.show_key_var.get() else "•")

    def _provider_id(self) -> str:
        name = self.provider_var.get()
        for pid, provider in PROVIDERS.items():
            if provider.name == name:
                return pid
        return "openai"

    def _apply_provider_to_ui(self) -> None:
        pid = self._provider_id()
        self._current_pid = pid
        provider = get_provider(pid)
        self.config.provider = pid
        self.provider_note.configure(text=provider.note)
        self.key_help.configure(
            text=f"Consigue tu clave de {provider.name} en {provider.key_url}. "
                 "Nunca la compartas ni la subas a GitHub: esta app no la escribe "
                 "en ningún archivo, la guarda el llavero de tu sistema operativo. "
                 "Puedes guardar claves de varios proveedores y cambiar cuando quieras.")
        self.key_entry.delete(0, "end")
        self.key_entry.configure(state="normal" if provider.needs_key else "disabled")
        for entry, saved, default in (
            (self.model_entry, self.config.models.get(pid), provider.default_model),
            (self.model_max_entry, self.config.models_max.get(pid), provider.default_model_max),
        ):
            entry.delete(0, "end")
            entry.insert(0, saved or default)
        self._refresh_key_status()

    def _on_provider_change(self) -> None:
        self._save_settings()
        self._apply_provider_to_ui()
        self.log(f"🤖 Proveedor activo: {get_provider(self._provider_id()).name}")

    def _refresh_key_status(self) -> None:
        pid = self._provider_id()
        provider = get_provider(pid)
        saved = security.providers_with_keys()
        saved_names = ", ".join(get_provider(p).name for p in saved) or "ninguna todavía"
        if not provider.needs_key:
            self.key_status.configure(
                text=f"✅ {provider.name} no necesita clave. Claves guardadas: {saved_names}.")
            return
        key = security.get_api_key(pid)
        if key:
            self.key_status.configure(
                text=f"✅ Clave de {provider.name} guardada ({security.mask_key(key)}) · "
                     f"origen: {security.key_source(pid)} · Claves guardadas: {saved_names}.")
        else:
            self.key_status.configure(
                text=f"⚠️ Aún no hay clave de {provider.name}. Pega la tuya y guárdala. "
                     f"Claves guardadas: {saved_names}.")

    def _save_key(self) -> None:
        pid = self._provider_id()
        try:
            security.save_api_key(self.key_entry.get(), pid)
        except Exception as exc:
            messagebox.showerror("No se pudo guardar", str(exc))
            return
        self.key_entry.delete(0, "end")   # no dejar la clave visible en pantalla
        self._refresh_key_status()
        self.log(f"🔐 Clave de {get_provider(pid).name} guardada en el llavero seguro. "
                 "No quedó en ningún archivo.")
        messagebox.showinfo("Listo", "Tu API key quedó guardada en el llavero seguro de tu sistema.")

    def _delete_key(self) -> None:
        pid = self._provider_id()
        if messagebox.askyesno("Borrar clave",
                               f"¿Borrar tu clave de {get_provider(pid).name} del llavero?"):
            security.delete_api_key(pid)
            self._refresh_key_status()
            self.log(f"🗑️ Clave de {get_provider(pid).name} borrada del llavero.")

    def _client(self, provider_id: str | None = None) -> AIClient:
        pid = provider_id or self._provider_id()
        typed = self.key_entry.get().strip() if pid == self._provider_id() else ""
        key = typed or security.get_api_key(pid)
        base_url = self.base_url_entry.get().strip() if pid == "custom" else ""
        return AIClient(pid, key, base_url=base_url)

    def _transcription_client(self) -> AIClient:
        """Usa el proveedor activo si transcribe; si no, otra clave guardada."""
        active = self._provider_id()
        if get_provider(active).transcription_model:
            return self._client(active)
        for pid in TRANSCRIPTION_FALLBACK:
            if security.has_api_key(pid):
                self.log(f"🎤 Para la voz usaré tu clave de {get_provider(pid).name}.")
                return self._client(pid)
        return self._client(active)  # lanzará un error claro explicando qué falta

    def _test_key(self) -> None:
        def work():
            try:
                self.events.put(("log", "🔎 " + self._client().test_connection()))
            except Exception as exc:
                self.events.put(("log", f"❌ {exc}"))
        threading.Thread(target=work, daemon=True).start()

    def _save_settings(self) -> None:
        self.config.mode = self.mode_var.get()
        self.config.speed = self.speed_var.get()
        self.config.confirm_each_action = bool(self.confirm_var.get())
        pid = getattr(self, "_current_pid", self._provider_id())
        self.config.provider = self._provider_id()
        self.config.custom_base_url = self.base_url_entry.get().strip()
        if self.model_entry.get().strip():
            self.config.models[pid] = self.model_entry.get().strip()
        if self.model_max_entry.get().strip():
            self.config.models_max[pid] = self.model_max_entry.get().strip()
        self.config.personal_instructions = self.personal_text.get("1.0", "end").strip()
        save_config(self.config)   # este archivo jamás contiene la API key
        self.log("⚙️ Ajustes guardados (sin la clave: esa vive solo en el llavero).")

    # ---------------------------------------------------------------- voz
    def _toggle_recording(self) -> None:
        if self.recorder.recording:
            self.mic_button.configure(text="⏳ Transcribiendo…", state="disabled")
            threading.Thread(target=self._finish_recording, daemon=True).start()
            return
        try:
            self.recorder.start()
        except Exception as exc:
            messagebox.showerror("Micrófono", str(exc))
            return
        self.mic_button.configure(text="⏺ Grabando… pulsa para parar")
        self.log("🎤 Escuchando… habla y pulsa el botón otra vez (o Ctrl+Espacio).")

    def _finish_recording(self) -> None:
        try:
            audio = self.recorder.stop()
            text = self._transcription_client().transcribe(audio)
            audio.unlink(missing_ok=True)
            if not text:
                raise RuntimeError("No entendí nada. Inténtalo de nuevo, más cerca del micrófono.")
            self.events.put(("task_text", text))
            self.events.put(("log", f"🗣️ Escuché: «{text}»"))
            self.events.put(("finished", None))
            self.root.after(300, self._run_task)   # hablar = ejecutar, como en el video
        except Exception as exc:
            self.events.put(("log", f"❌ {exc}"))
            self.events.put(("finished", None))

    # -------------------------------------------------------------- agente
    def _run_task(self) -> None:
        task = self.task_entry.get().strip()
        if not task:
            messagebox.showinfo("SkyVoice", "Escribe o dicta una tarea primero.")
            return
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("SkyVoice", "Ya hay una tarea en curso. Detenla con Esc dos veces.")
            return
        self._save_settings()
        self.stop_event.clear()
        self.run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.log(f"🚀 Tarea: {task}")
        self.worker = threading.Thread(target=self._agent_loop, args=(task,), daemon=True)
        self.worker.start()

    def _stop(self) -> None:
        self.stop_event.set()
        self.log("⏹ Deteniendo al agente…")

    def _agent_loop(self, task: str) -> None:
        history: list[str] = []
        try:
            client = self._client()
            guide = self.config.mode == "guide"
            for step in range(1, self.config.max_steps + 1):
                if self.stop_event.is_set():
                    self.events.put(("log", "⏹ Tarea detenida por ti."))
                    return
                shot_b64, screen_w, screen_h = capture_screenshot(self.config.screenshot_width())
                action: AgentAction = client.next_action(
                    model=self.config.active_model(), task=task, screenshot_b64=shot_b64,
                    history=history, personal_instructions=self.config.personal_instructions,
                    guide_mode=guide,
                )
                if security.contains_any_secret(action.text):
                    self.events.put(("log", "🛡️ Bloqueé una acción que intentaba escribir tu clave."))
                    return
                self.events.put(("log", f"[{step}] {action.action} — {action.explanation}"))

                if action.action == "done":
                    self.events.put(("log", f"✅ Listo: {action.explanation}"))
                    return
                if action.action == "ask_user":
                    self.events.put(("log", f"❓ Necesito tu ayuda: {action.explanation}"))
                    return

                if action.x is not None and action.y is not None:
                    from .agent import to_screen_coords
                    px, py = to_screen_coords(action.x, action.y, screen_w, screen_h)
                    self.events.put(("overlay", (px, py, action.explanation)))
                    time.sleep(0.7 if guide else 0.35)

                if guide:
                    history.append(f"Guía paso {step}: {action.explanation}")
                    # En modo guía esperamos a que tú hagas el paso.
                    for _ in range(60):
                        if self.stop_event.is_set():
                            return
                        time.sleep(0.25)
                    continue

                if self.config.confirm_each_action or requires_confirmation(action, task):
                    approved = self._confirm(action)
                    if not approved:
                        self.events.put(("log", "⏹ Acción cancelada por ti."))
                        return
                # La marca queda encima del punto y se tragaria el clic: quitarla antes.
                hidden = threading.Event()
                self.events.put(("overlay_hide", hidden))
                hidden.wait(timeout=2)
                time.sleep(0.15)
                if self.stop_event.is_set():
                    return
                result = execute_action(action, screen_w, screen_h)
                history.append(result)
                time.sleep(self.config.step_delay())
            self.events.put(("log", "⚠️ Alcancé el máximo de pasos. Divide la tarea en partes más pequeñas."))
        except Exception as exc:
            self.events.put(("log", f"❌ {exc}"))
        finally:
            self.events.put(("finished", None))

    def _confirm(self, action: AgentAction) -> bool:
        result: dict[str, bool] = {}
        done = threading.Event()

        def ask():
            result["ok"] = messagebox.askyesno(
                "Confirmar acción",
                f"El agente quiere hacer:\n\n{action.action} — {action.explanation}\n\n¿Lo permito?")
            done.set()

        self.root.after(0, ask)
        done.wait(timeout=120)
        return bool(result.get("ok"))

    # ------------------------------------------------------------- atajos
    def _start_hotkeys(self) -> None:
        """Ctrl+Espacio = hablar · Esc dos veces = detener. En todo el sistema."""
        try:
            from pynput import keyboard  # type: ignore
        except ImportError:
            self.log("ℹ️ Instala las dependencias para activar los atajos globales Ctrl+Espacio y Esc×2.")
            return

        def on_activate_voice():
            self.root.after(0, self._toggle_recording)

        def on_press(key):
            try:
                if key == keyboard.Key.esc:
                    now = time.time()
                    if now - self._last_esc < 0.6:
                        self.root.after(0, self._stop)
                    self._last_esc = now
            except Exception:
                pass

        try:
            hotkeys = keyboard.GlobalHotKeys({"<ctrl>+<space>": on_activate_voice})
            hotkeys.daemon = True
            hotkeys.start()
            listener = keyboard.Listener(on_press=on_press)
            listener.daemon = True
            listener.start()
        except Exception as exc:
            self.log(f"ℹ️ Atajos globales no disponibles en este sistema: {exc}")


def main() -> None:
    root = tk.Tk()
    SkyVoiceApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
