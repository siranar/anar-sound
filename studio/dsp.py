"""Audio processing: loading, stem separation, analysis, tempo/pitch changes."""
from __future__ import annotations
from .i18n import tr

import math
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import soundfile as sf

SR = 44100

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Krumhansl-Kessler key profiles.
_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

MODELS = {
    "hybrid4": tr("4 stem (vokal, davul, bas, diğer)"),
    "hybrid6": tr("6 stem (+ gitar, piyano)"),
}

STEM_LABELS = {
    "vocals": tr("Vokal"),
    "lead": tr("Ana vokal"),
    "backing": tr("Arka vokal"),
    "click": tr("Metronom"),
    "drums": tr("Davul"),
    "bass": tr("Bas"),
    "other": tr("Diğer"),
    "guitar": tr("Gitar"),
    "piano": tr("Piyano"),
}


# ---------------------------------------------------------------- I/O

# Read directly by libsndfile; everything else goes through the bundled ffmpeg.
NATIVE_EXT = {".wav", ".flac", ".ogg", ".mp3", ".aiff", ".aif"}
FFMPEG_EXT = {".m4a", ".mp4", ".aac", ".alac", ".wma", ".opus", ".webm", ".mkv", ".mov", ".avi", ".3gp", ".amr", ".ac3"}
AUDIO_EXT = NATIVE_EXT | FFMPEG_EXT


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _load_ffmpeg(path: str) -> np.ndarray:
    """Decode any format ffmpeg knows (AAC/M4A, video files...) to float32 stereo at SR."""
    import subprocess
    import sys

    cmd = [_ffmpeg_exe(), "-v", "error", "-nostdin", "-i", path, "-vn", "-map", "0:a:0",
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "-"]
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW: no console flash
    proc = subprocess.run(cmd, capture_output=True, creationflags=flags)
    if proc.returncode != 0 or not proc.stdout:
        err = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(tr("Dosya okunamadı") + (f": {err[-1]}" if err else tr(". Dosyada ses kanalı olmayabilir.")))
    data = np.frombuffer(proc.stdout, dtype="<f4").reshape(-1, 2).T
    return np.ascontiguousarray(data, dtype=np.float32)


def load_audio(path: str | Path) -> np.ndarray:
    """Load any supported file as float32 stereo (2, n) at SR."""
    path = str(path)
    if Path(path).suffix.lower() in FFMPEG_EXT:
        return _load_ffmpeg(path)
    try:
        data, sr = sf.read(path, dtype="float32", always_2d=True)
        data = data.T
    except Exception:
        return _load_ffmpeg(path)
    if data.shape[0] == 1:
        data = np.repeat(data, 2, axis=0)
    elif data.shape[0] > 2:
        data = data[:2]
    if sr != SR:
        import soxr

        data = soxr.resample(data.T, sr, SR, quality="VHQ").T
    return np.ascontiguousarray(data, dtype=np.float32)


EXPORT_QUALITY = {
    "wav": [("float", tr("En yüksek (32-bit float)")), ("24", tr("Yüksek (24-bit)")), ("16", tr("Standart (16-bit, CD)"))],
    "flac": [("24", tr("Yüksek (24-bit)")), ("16", tr("Standart (16-bit, CD)"))],
    "mp3": [("320", tr("Yüksek (320 kbps)")), ("192", tr("Orta (192 kbps)")), ("128", tr("Küçük dosya (128 kbps)"))],
}


def save_audio(path: str | Path, audio: np.ndarray, sr: int = SR,
               quality: str | None = None, out_sr: int | None = None) -> None:
    """Write (2, n) float audio. Format from the extension; quality from EXPORT_QUALITY."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower().lstrip(".") or "wav"
    if out_sr and out_sr != sr:
        import soxr

        audio = soxr.resample(audio.T, sr, out_sr, quality="VHQ").T
        sr = out_sr
    quality = quality or EXPORT_QUALITY.get(ext, EXPORT_QUALITY["wav"])[1 if ext == "wav" else 0][0]
    data = np.ascontiguousarray(audio.T, dtype=np.float32)
    if ext == "mp3":
        import lameenc

        pcm = (np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2")
        enc = lameenc.Encoder()
        enc.set_bit_rate(int(quality))
        enc.set_in_sample_rate(sr)
        enc.set_channels(2)
        enc.set_quality(2)  # 2 = high quality, slower
        with open(path, "wb") as f:
            f.write(enc.encode(pcm.tobytes()))
            f.write(enc.flush())
        return
    if quality != "float":
        data = np.clip(data, -1.0, 1.0)
    subtype = {"float": "FLOAT", "24": "PCM_24", "16": "PCM_16"}[quality]
    sf.write(str(path), data, sr, format="FLAC" if ext == "flac" else "WAV", subtype=subtype)


# ---------------------------------------------------------------- separation

def device_name() -> str:
    try:
        import torch

        if torch.cuda.is_available():
            return "GPU: " + torch.cuda.get_device_name(0)
    except Exception:
        pass
    return tr("CPU (GPU bulunamadı, ayırma yavaş olacak)")


_model_cache: dict = {}


def get_model(name: str):
    if name not in _model_cache:
        from demucs.pretrained import get_model as _get

        _model_cache.clear()  # keep only one model in memory
        _model_cache[name] = _get(name)
    return _model_cache[name]


def separate(
    audio: np.ndarray,
    model_name: str = "htdemucs",
    progress: Optional[Callable[[float], None]] = None,
    model=None,
) -> dict[str, np.ndarray]:
    """Split a (2, n) mix into stems. Returns {source_name: (2, n) array}."""
    import torch
    from demucs.apply import BagOfModels, apply_model

    if model is None:
        model = get_model(model_name)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    wav = torch.from_numpy(audio)
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    wav = (wav - mean) / std

    n_models = len(model.models) if isinstance(model, BagOfModels) else 1
    segment = float(getattr(model, "segment", None) or 7.8)
    stride = int(0.75 * int(SR * segment))
    total = max(1, n_models * math.ceil(audio.shape[1] / stride))
    done = [0]

    def cb(d: dict) -> None:
        if d.get("state") == "end" and progress:
            done[0] += 1
            progress(min(1.0, done[0] / total))

    with torch.no_grad():
        out = apply_model(
            model, wav[None], device=device, shifts=1, split=True,
            overlap=0.25, progress=False, callback=cb,
        )[0]
    out = out * std + mean
    out = out.cpu().numpy().astype(np.float32)
    if device == "cuda":
        torch.cuda.empty_cache()
    return {name: np.ascontiguousarray(out[i]) for i, name in enumerate(model.sources)}


# ---------------------------------------------------------------- analysis

def detect_bpm(audio: np.ndarray) -> float:
    import librosa

    mono = audio.mean(0)
    # Analyse up to 90 s from the middle part of the track; enough and fast.
    n = len(mono)
    span = min(n, SR * 90)
    start = max(0, (n - span) // 2)
    seg = librosa.resample(mono[start:start + span], orig_sr=SR, target_sr=22050)
    tempo, _ = librosa.beat.beat_track(y=seg, sr=22050)
    bpm = float(np.atleast_1d(tempo)[0])
    if bpm <= 0:
        return 120.0
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return round(bpm, 1)


def detect_key(audio: np.ndarray) -> tuple[int, str]:
    """Return (tonic pitch class 0-11, 'major'|'minor')."""
    import librosa

    mono = audio.mean(0)
    n = len(mono)
    span = min(n, SR * 120)
    start = max(0, (n - span) // 2)
    seg = librosa.resample(mono[start:start + span], orig_sr=SR, target_sr=22050)
    chroma = librosa.feature.chroma_cqt(y=seg, sr=22050).mean(axis=1)
    best = (-2.0, 0, "major")
    for tonic in range(12):
        for mode, prof in (("major", _MAJOR), ("minor", _MINOR)):
            r = np.corrcoef(chroma, np.roll(prof, tonic))[0, 1]
            if r > best[0]:
                best = (r, tonic, mode)
    return best[1], best[2]


NOTE_NAMES_FULL = ["C", "C# / Db", "D", "D# / Eb", "E", "F", "F# / Gb", "G", "G# / Ab", "A", "A# / Bb", "B"]


def key_name(tonic: int, mode: str, shift: int = 0, full: bool = False) -> str:
    names = NOTE_NAMES_FULL if full else NOTE_NAMES
    note = names[(tonic + shift) % 12]
    return f"{note} {tr('majör') if mode == 'major' else tr('minör')}"


def key_short(tonic: int, mode: str, shift: int = 0) -> str:
    """Compact chord-style key name for file names: 'C#m', 'F'."""
    return NOTE_NAMES[(tonic + shift) % 12] + ("m" if mode == "minor" else "")


# ---------------------------------------------------------------- tempo / pitch

def stretch_quality(audio: np.ndarray, stretch: float, semitones: float) -> np.ndarray:
    """Rubber Band R3 (finer engine). Highest quality; releases the GIL so threads run in parallel."""
    if abs(stretch - 1.0) < 1e-4 and abs(semitones) < 1e-4:
        return audio
    import pedalboard

    out = pedalboard.time_stretch(
        np.ascontiguousarray(audio, dtype=np.float32), float(SR),
        stretch_factor=float(stretch), pitch_shift_in_semitones=float(semitones),
        high_quality=True, preserve_formants=True,
    )
    return np.ascontiguousarray(out, dtype=np.float32)


def stretch_fast(audio: np.ndarray, stretch: float, semitones: float) -> np.ndarray:
    """Signalsmith Stretch. About 4x faster than R3 with small quality loss.
    Top-level so a process pool can run it (it holds the GIL)."""
    if abs(stretch - 1.0) < 1e-4 and abs(semitones) < 1e-4:
        return audio
    import python_stretch as ps

    st = ps.Signalsmith.Stretch()
    st.preset(2, float(SR))
    st.setTimeFactor(float(stretch))
    st.setTransposeSemitones(float(semitones))
    out = st.process(np.ascontiguousarray(audio, dtype=np.float32))
    return np.ascontiguousarray(out, dtype=np.float32)


change_tempo_pitch = stretch_quality


def worker_count() -> int:
    import os

    return max(1, (os.cpu_count() or 2) - 2)


_proc_pool = None


def _process_pool():
    global _proc_pool
    if _proc_pool is None:
        from concurrent.futures import ProcessPoolExecutor

        _proc_pool = ProcessPoolExecutor(max_workers=worker_count())
    return _proc_pool


def stretch_many(audios: list[np.ndarray], stretch: float, semitones: float, fast: bool,
                 progress: Optional[Callable[[float], None]] = None) -> list[np.ndarray]:
    """Process all stems at once. Quality: threads (Rubber Band releases the GIL).
    Fast: worker processes (Signalsmith does not)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if abs(stretch - 1.0) < 1e-4 and abs(semitones) < 1e-4:
        if progress:
            progress(1.0)
        return list(audios)
    results: list = [None] * len(audios)
    if fast:
        try:
            pool = _process_pool()
            futs = {pool.submit(stretch_fast, a, stretch, semitones): i for i, a in enumerate(audios)}
        except Exception:
            futs = None
        if futs is None:
            ex = ThreadPoolExecutor(1)
            futs = {ex.submit(stretch_fast, a, stretch, semitones): i for i, a in enumerate(audios)}
    else:
        ex = ThreadPoolExecutor(min(len(audios), worker_count()))
        futs = {ex.submit(stretch_quality, a, stretch, semitones): i for i, a in enumerate(audios)}
    try:
        for n, f in enumerate(as_completed(futs), 1):
            results[futs[f]] = f.result()
            if progress:
                progress(n / len(audios))
    except BaseException:  # cancelled: do not start the stems still waiting
        for f in futs:
            f.cancel()
        raise
    return results


def click_track(beats: np.ndarray, downbeats: np.ndarray, length: int) -> np.ndarray:
    """Metronome: short sine blips, higher pitch on the first beat of each bar."""
    out = np.zeros((2, length), dtype=np.float32)
    n = int(0.035 * SR)
    t = np.arange(n) / SR
    env = np.exp(-t / 0.008).astype(np.float32)
    hi = (np.sin(2 * np.pi * 1760 * t) * env * 0.6).astype(np.float32)
    lo = (np.sin(2 * np.pi * 1175 * t) * env * 0.45).astype(np.float32)
    down = set(np.round(np.asarray(downbeats) * 100).astype(int).tolist())
    for b in beats:
        i = int(b * SR)
        if i >= length:
            break
        blip = hi if int(round(b * 100)) in down else lo
        m = min(n, length - i)
        out[:, i:i + m] += blip[:m]
    return out


def peaks(audio: np.ndarray, buckets_per_sec: int = 100) -> np.ndarray:
    """Max-abs envelope for waveform drawing."""
    mono = np.abs(audio).max(axis=0)
    step = max(1, SR // buckets_per_sec)
    n = len(mono) // step
    if n == 0:
        return np.zeros(1, dtype=np.float32)
    return mono[: n * step].reshape(n, step).max(axis=1).astype(np.float32)
