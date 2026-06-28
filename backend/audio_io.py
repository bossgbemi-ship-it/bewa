"""Audio + ZIP I/O. WAV in, WAV out. No ffmpeg, fully offline."""
import io
import os
import re
import zipfile

import numpy as np
import soundfile as sf
from scipy.signal import resample as _resample

WAV_EXTS = (".wav", ".wave")


def extract_wavs(zip_bytes: bytes, dest_dir: str):
    """Extract every WAV from a ZIP into dest_dir (flattened, collision-safe).
    Skips mac resource forks, hidden files, and non-WAV entries.
    Returns list of absolute paths in archive order."""
    os.makedirs(dest_dir, exist_ok=True)
    files = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = os.path.basename(info.filename)
            if not name or name.startswith(".") or "__MACOSX" in info.filename:
                continue
            if not name.lower().endswith(WAV_EXTS):
                continue
            base, ext = os.path.splitext(name)
            target = os.path.join(dest_dir, name)
            i = 1
            while os.path.exists(target):
                target = os.path.join(dest_dir, f"{base}_{i}{ext}")
                i += 1
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
            files.append(target)
    return files


def load_audio(path: str):
    """Return (data float64 [n, ch] in [-1,1], samplerate)."""
    data, sr = sf.read(path, always_2d=True, dtype="float64")
    return data, int(sr)


def load_mono(path: str):
    """Return (mono float64, samplerate, n_channels)."""
    data, sr = load_audio(path)
    mono = data.mean(axis=1).astype(np.float64)
    return mono, sr, data.shape[1]


def resample_to(data: np.ndarray, src_sr: int, dst_sr: int):
    """Resample a [n, ch] (or [n]) array to dst_sr. FFT-based, quality fine for v0."""
    if src_sr == dst_sr:
        return data
    n_out = int(round(data.shape[0] * dst_sr / src_sr))
    if n_out < 1:
        n_out = 1
    return _resample(data, n_out, axis=0)


def save_wav(path: str, data: np.ndarray, sr: int):
    """Write float audio as 24-bit WAV. Accepts [n] or [n, ch]."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if data.ndim == 1:
        data = data[:, None]
    sf.write(path, data.astype(np.float32), sr, subtype="PCM_24")


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(lin: float) -> float:
    return float(20.0 * np.log10(max(lin, 1e-12)))
