# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, copy_metadata
from pathlib import Path

datas, binaries, hiddenimports = [], [], []
for mod in (
    "faster_whisper", "ctranslate2", "piper_tts", "onnxruntime",
    "av", "tokenizers", "huggingface_hub", "sounddevice", "_sounddevice_data",
):
    d, b, h = collect_all(mod)
    datas += d
    binaries += b
    hiddenimports += h
for distribution in ("faster-whisper", "ctranslate2", "piper-tts", "onnxruntime",
                     "av", "tokenizers", "huggingface-hub", "sounddevice"):
    datas += copy_metadata(distribution)

# sounddevice uses an on-disk PortAudio DLL shipped in _sounddevice_data.
import sounddevice
sd_root = Path(sounddevice.__file__).resolve().parent / "_sounddevice_data"
if sd_root.exists():
    for p in sd_root.rglob("*"):
        if p.is_file() and p.suffix.lower() == ".dll":
            binaries.append((str(p), str(Path("_sounddevice_data") / p.parent.relative_to(sd_root))))

a = Analysis(
    ["main.py"], pathex=[], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
    hookspath=[], runtime_hooks=[], excludes=[], noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="VozLocal", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="VozLocal")
