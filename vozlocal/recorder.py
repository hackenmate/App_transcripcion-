from __future__ import annotations

import queue
import threading
import wave
from pathlib import Path


class Recorder:
    """Record raw PCM in a background writer, never storing the whole recording in RAM."""
    def __init__(self):
        self._stream = None
        self._thread = None
        self._queue = queue.Queue(maxsize=300)
        self._failure = None
        self._dropped = False
        self.path = None

    @property
    def active(self):
        return self._stream is not None

    def start(self, path: Path):
        import sounddevice as sd
        if self.active:
            raise RuntimeError("Ya estás grabando.")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._queue = queue.Queue(maxsize=300)
        self._failure = None
        self._dropped = False
        device = sd.query_devices(kind="input")
        rate = int(device["default_samplerate"])
        def callback(indata, frames, time, status):
            if status.input_overflow:
                self._dropped = True
            try:
                self._queue.put_nowait(bytes(indata))
            except queue.Full:
                self._dropped = True
        stream = sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", callback=callback, blocksize=0)
        def writer():
            try:
                with wave.open(str(self.path), "wb") as wav:
                    wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(rate)
                    while True:
                        data = self._queue.get()
                        if data is None:
                            break
                        wav.writeframes(data)
            except Exception as exc:
                self._failure = exc
        self._thread = threading.Thread(target=writer, daemon=True)
        self._thread.start()
        try:
            stream.start()
            self._stream = stream
        except Exception:
            stream.close()
            self._finish_writer()
            self.path.unlink(missing_ok=True)
            raise

    def _finish_writer(self):
        if self._thread:
            while self._thread.is_alive():
                try:
                    self._queue.put(None, timeout=.1)
                    break
                except queue.Full:
                    continue
            self._thread.join()
            self._thread = None

    def stop(self):
        if not self.active:
            raise RuntimeError("No hay grabación activa.")
        stream, self._stream = self._stream, None
        failure = None
        try:
            stream.stop()
        except Exception as exc:
            failure = exc
        finally:
            try:
                stream.close()
            except Exception as exc:
                failure = failure or exc
            self._finish_writer()
        if self._failure or failure:
            raise RuntimeError(f"Error al grabar: {self._failure or failure}")
        if not self.path.is_file() or self.path.stat().st_size <= 44:
            raise RuntimeError("No se capturó audio.")
        return self.path, self._dropped
