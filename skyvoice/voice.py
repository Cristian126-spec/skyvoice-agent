"""Grabación de micrófono para hablarle al agente (control por voz)."""
from __future__ import annotations

import os
import tempfile
import threading
import wave
from pathlib import Path

SAMPLE_RATE = 16000


class VoiceRecorder:
    """Graba hasta que se llama stop(); guarda un WAV temporal."""

    def __init__(self) -> None:
        self._frames: list[bytes] = []
        self._stream = None
        self._lock = threading.Lock()
        self.recording = False

    def start(self) -> None:
        try:
            import sounddevice as sd  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Falta sounddevice para el micrófono. Ejecuta: pip install -r requirements.txt"
            ) from exc
        self._frames = []

        def callback(indata, frames, time_info, status):  # noqa: ANN001
            with self._lock:
                self._frames.append(bytes(indata))

        self._stream = sd.RawInputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=callback
        )
        self._stream.start()
        self.recording = True

    def stop(self) -> Path:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self.recording = False
        with self._lock:
            audio = b"".join(self._frames)
        if len(audio) < SAMPLE_RATE // 2:  # menos de ~0.25 s
            raise RuntimeError("La grabación fue demasiado corta. Habla un poco más.")
        fd, name = tempfile.mkstemp(prefix="skyvoice-", suffix=".wav")
        os.close(fd)
        tmp = Path(name)
        with wave.open(str(tmp), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(audio)
        return tmp
