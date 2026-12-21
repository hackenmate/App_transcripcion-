from __future__ import annotations

import os
import wave
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Callable

from . import config
from .exports import Segment

# No fallback to download: inference uses explicit local file paths.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

Progress = Callable[[int, str], None]


class Cancelled(Exception):
    pass


def check_cancel(cancel: Event) -> None:
    if cancel.is_set():
        raise Cancelled()


@dataclass
class Transcript:
    text: str
    segments: list[Segment]
    language: str
    duration: float


class SpeechEngine:
    def __init__(self):
        self._whisper = None
        self._model_name = None
        self._voice = None
        self._voice_name = None

    def transcribe(self, path: Path, model: str, language: str | None,
                   progress: Progress, cancel: Event) -> Transcript:
        check_cancel(cancel)
        if not Path(path).is_file():
            raise FileNotFoundError("El archivo de audio no existe.")
        if not config.whisper_ready(model):
            raise FileNotFoundError("Modelo no instalado. Abre Configuración para ver cómo instalarlo.")
        progress(-1, "Cargando modelo local de transcripción…")
        if self._model_name != model or self._whisper is None:
            from faster_whisper import WhisperModel
            self._whisper = None
            self._model_name = None
            self._whisper = WhisperModel(str(config.whisper_path(model)), device="cpu",
                                          compute_type="int8", cpu_threads=min(8, max(1, (os.cpu_count() or 4) - 1)),
                                          local_files_only=True)
            self._model_name = model
        check_cancel(cancel)
        progress(-1, "Analizando audio…")
        segments, info = self._whisper.transcribe(str(path), language=language, beam_size=5,
                                                  vad_filter=True, condition_on_previous_text=False)
        result: list[Segment] = []
        duration = max(float(info.duration), 0.0)
        for s in segments:
            check_cancel(cancel)
            content = s.text.strip()
            if content:
                result.append(Segment(float(s.start), float(s.end), content))
            pct = min(99, max(0, int(100 * s.end / duration))) if duration else -1
            progress(pct, f"Transcribiendo · {int(s.end)} s")
        check_cancel(cancel)
        progress(100, "Transcripción lista")
        return Transcript("\n".join(s.text for s in result), result, info.language, duration)

    def synthesize(self, text: str, voice: str, speed: float, output: Path,
                   progress: Progress, cancel: Event) -> Path:
        check_cancel(cancel)
        text = text.strip()
        if not text:
            raise ValueError("Escribe el texto que deseas convertir.")
        if not .5 <= speed <= 2:
            raise ValueError("Velocidad fuera del rango permitido.")
        if not config.voice_ready(voice):
            raise FileNotFoundError("Voz no instalada. Abre Configuración para ver cómo instalarla.")
        from piper_tts import PiperVoice, SynthesisConfig
        progress(-1, "Cargando voz local…")
        if self._voice_name != voice or self._voice is None:
            self._voice = None
            self._voice_name = None
            self._voice = PiperVoice.load(str(config.voice_path(voice)))
            self._voice_name = voice
        check_cancel(cancel)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_suffix(".part.wav")
        progress(-1, "Generando voz…")
        try:
            # Piper yields waveform chunks progressively; cancel between chunks.
            syn_config = SynthesisConfig(length_scale=1.0 / speed)
            with ExitStack() as stack:
                wav = None
                for chunk in self._voice.synthesize(text, syn_config=syn_config):
                    check_cancel(cancel)
                    if wav is None:
                        wav = stack.enter_context(wave.open(str(partial), "wb"))
                        wav.setnchannels(chunk.sample_channels)
                        wav.setsampwidth(chunk.sample_width)
                        wav.setframerate(chunk.sample_rate)
                    else:
                        # Keep a short, natural pause between sentences.
                        wav.writeframes(b"\x00" * (int(chunk.sample_rate * .18) * chunk.sample_width * chunk.sample_channels))
                    wav.writeframes(chunk.audio_int16_bytes)
                if wav is None:
                    raise RuntimeError("La voz no produjo audio. Comprueba el texto.")
            check_cancel(cancel)
            partial.replace(output)
        finally:
            partial.unlink(missing_ok=True)
        progress(100, "Audio listo")
        return output
