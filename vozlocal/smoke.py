"""Integration check using actual installed local models; requires no network."""
import tempfile
from pathlib import Path
from threading import Event
from .config import DEFAULT_MODEL, DEFAULT_VOICE
from .engines import SpeechEngine

def run():
    engine = SpeechEngine()
    phrase = "Hola, esta es una prueba del programa de voz local."
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "prueba.wav"
        log = lambda p, msg: print(p, msg, flush=True)
        engine.synthesize(phrase, DEFAULT_VOICE, 1.0, wav, log, Event())
        result = engine.transcribe(wav, DEFAULT_MODEL, "es", log, Event())
        print("Transcripción:", result.text)
        if not result.text.strip() or not wav.stat().st_size > 44:
            raise RuntimeError("La prueba no produjo voz o texto.")
    print("Prueba de integración completada.")
    return 0
