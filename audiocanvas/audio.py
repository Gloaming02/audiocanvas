"""Audio decoding and input discovery (everything goes through ffmpeg)."""
import os
import re
import shutil
import subprocess

import numpy as np

AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma", ".aiff", ".aif"}


def require_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg was not found on PATH. Install it first: https://ffmpeg.org/download.html")


def _natural_key(s):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s)]


def expand_inputs(paths):
    """Files stay as given; folders expand to the audio files inside, in natural order."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            names = sorted((n for n in os.listdir(p) if os.path.splitext(n)[1].lower() in AUDIO_EXT), key=_natural_key)
            out += [os.path.join(p, n) for n in names]
        elif os.path.isfile(p):
            out.append(p)
        else:
            raise SystemExit(f"Not found: {p}")
    if not out:
        raise SystemExit("No audio files found.")
    return out


def decode_mono(path, sr):
    """Decode any audio file to mono float32 at `sr` Hz."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.float32)
