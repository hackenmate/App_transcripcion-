"""Run only during explicit online setup, not from the desktop app."""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path
from vozlocal import config

# Standard HTTPS transfers are compatible with more proxies.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

def download_whisper(name: str) -> None:
    from huggingface_hub import snapshot_download
    if config.whisper_ready(name):
        print(f"Whisper {name}: ya instalado.")
        return
    folder = config.whisper_path(name)
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Descargando modelo Whisper {name} (puede tardar varios minutos)…", flush=True)
    snapshot_download(repo_id=config.WHISPER_MODELS[name][1], local_dir=str(folder),
                      allow_patterns=["config.json", "model.bin", "tokenizer.json", "vocabulary.*", "preprocessor_config.json", "README.md"])
    if not config.whisper_ready(name):
        raise RuntimeError(f"Descarga incompleta de {name}.")


def download_voice(name: str) -> None:
    from huggingface_hub import hf_hub_download
    target = config.voice_path(name)
    if config.voice_ready(name):
        print(f"Voz {name}: ya instalada.")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    prefix = config.VOICES[name][1]
    print(f"Descargando voz {name}…", flush=True)
    for filename in (target.name, target.name + ".json", "MODEL_CARD"):
        local = hf_hub_download(repo_id="rhasspy/piper-voices", filename=f"{prefix}/{filename}")
        output = target.parent / (f"{name}.MODEL_CARD" if filename == "MODEL_CARD" else filename)
        temp = output.with_suffix(output.suffix + ".part")
        shutil.copy2(local, temp)
        temp.replace(output)
    if not config.voice_ready(name):
        raise RuntimeError(f"Descarga incompleta de {name}.")


def main():
    parser = argparse.ArgumentParser(description="Instalación explícita de modelos locales de VozLocal")
    parser.add_argument("--whisper", nargs="*", choices=config.WHISPER_MODELS, default=[config.DEFAULT_MODEL])
    parser.add_argument("--voices", nargs="*", choices=config.VOICES, default=[config.DEFAULT_VOICE])
    args = parser.parse_args()
    print("Carpeta destino:", config.MODELS_DIR)
    for name in args.whisper:
        download_whisper(name)
    for name in args.voices:
        download_voice(name)
    print("Modelos listos. Ya puedes usar VozLocal sin Internet.")

if __name__ == "__main__":
    main()
