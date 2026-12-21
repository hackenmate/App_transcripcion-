from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "VozLocal"
APP_HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
MODELS_DIR = Path(os.environ.get("VOZLOCAL_MODELS", str(APP_HOME / "models"))).expanduser().resolve()
DATA_DIR = Path(os.environ.get("VOZLOCAL_DATA", str(Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / APP_NAME))).expanduser().resolve()
AUDIO_DIR = DATA_DIR / "audio"
WHISPER_MODELS = {
    "tiny": ("Rápido", "Systran/faster-whisper-tiny"),
    "base": ("Equilibrado", "Systran/faster-whisper-base"),
    "small": ("Mayor precisión", "Systran/faster-whisper-small"),
}
VOICES = {
    "es_MX-ald-medium": ("Español latino · México · Ald", "es/es_MX/ald/medium"),
    "es_ES-davefx-medium": ("Español · España · Davefx", "es/es_ES/davefx/medium"),
    "en_US-lessac-medium": ("English · US · Lessac", "en/en_US/lessac/medium"),
}
DEFAULT_MODEL = "base"
DEFAULT_VOICE = "es_MX-ald-medium"


def whisper_path(model: str) -> Path:
    if model not in WHISPER_MODELS:
        raise ValueError("Modelo de transcripción desconocido.")
    return MODELS_DIR / "whisper" / model


def voice_path(voice: str) -> Path:
    if voice not in VOICES:
        raise ValueError("Voz desconocida.")
    return MODELS_DIR / "piper" / f"{voice}.onnx"


def is_present(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def whisper_ready(model: str) -> bool:
    folder = whisper_path(model)
    return all(is_present(folder / name) for name in ("model.bin", "config.json", "tokenizer.json"))


def voice_ready(voice: str) -> bool:
    model = voice_path(voice)
    return is_present(model) and is_present(model.with_suffix(".onnx.json"))


def prepare_data() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
