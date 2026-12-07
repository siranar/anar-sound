"""Hybrid stem separation and vocal tools.

Pipeline (always the highest quality settings):
  1. BS-RoFormer splits the mix into vocals and instrumental. It has the lowest
     instrument bleed into vocals of the public models (SIR 27.4).
  2. HT-Demucs (fine-tuned bag of 4, or the 6-source model) splits the
     instrumental into drums / bass / other (/ guitar / piano). The vocal
     residue Demucs finds in the instrumental is added back to "other" so the
     stems still sum to the original mix.
Vocal tools (de-reverb, cleanup, lead/backing split) run Mel-Band RoFormer
models from the UVR ecosystem through python-audio-separator.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .i18n import tr
from . import dsp
from .dsp import SR

from .appinfo import MODEL_DIR  # noqa: E402

VOCAL_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
DEREVERB_MODEL = "dereverb_mel_band_roformer_anvuew_sdr_19.1729.ckpt"
CLEANUP_MODEL = "denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt"
KARAOKE_MODEL = "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt"
BLEED_MODEL = "mel_band_roformer_bleed_suppressor_v1.ckpt"
DEMUCS_MODEL = {"d4": "htdemucs_ft", "d6": "htdemucs_6s"}

_lock = threading.RLock()  # one GPU model at a time
_separator = None
_loaded = None


def _get_separator(model_file: str):
    """Load an audio-separator model, reusing the instance when possible."""
    global _separator, _loaded
    from audio_separator.separator import Separator

    # We pass NumPy arrays in and out, so ffmpeg (needed only for file output) is not required.
    Separator.check_ffmpeg_installed = lambda self: None
    if _separator is None:
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        _separator = Separator(
            log_level=logging.WARNING, model_file_dir=str(MODEL_DIR),
            output_dir=str(MODEL_DIR / "_out"), use_soundfile=True, sample_rate=SR,
            use_autocast=_has_cuda(),
        )
    if _loaded != model_file:
        _separator.load_model(model_filename=model_file)
        _loaded = model_file
    return _separator


def download_model(model_file: str) -> None:
    """Fetch an audio-separator model file without loading it."""
    from audio_separator.separator import Separator

    Separator.check_ffmpeg_installed = lambda self: None
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    sep = _separator or Separator(log_level=logging.WARNING, model_file_dir=str(MODEL_DIR),
                                  output_dir=str(MODEL_DIR / "_out"), use_soundfile=True)
    sep.download_model_files(model_file)


def _has_cuda() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except Exception:
        return False


class _ProgressTqdm:
    """Stands in for tqdm inside audio-separator so we can report chunk progress."""

    callback: Optional[Callable[[float], None]] = None

    def __init__(self, iterable=None, *a, **k):
        self.iterable = list(iterable) if iterable is not None else []

    def __iter__(self):
        n = max(1, len(self.iterable))
        for i, x in enumerate(self.iterable):
            yield x
            if _ProgressTqdm.callback:
                _ProgressTqdm.callback((i + 1) / n)

    def __len__(self):
        return len(self.iterable)

    def update(self, *a, **k):
        pass

    def close(self):
        pass


def _run_model(model_file: str, audio: np.ndarray, progress=None) -> dict[str, np.ndarray]:
    """Run one audio-separator model. Returns {stem name lower-case: (2, n) array}."""
    from audio_separator.separator.architectures import mdxc_separator

    with _lock:
        sep = _get_separator(model_file)
        old = mdxc_separator.tqdm
        mdxc_separator.tqdm = _ProgressTqdm
        _ProgressTqdm.callback = progress
        try:
            out = sep.separate_numpy(np.ascontiguousarray(audio.T), SR)
        finally:
            mdxc_separator.tqdm = old
            _ProgressTqdm.callback = None
    n = audio.shape[1]
    res = {}
    for name, arr in out.items():
        a = np.ascontiguousarray(np.asarray(arr, dtype=np.float32).T)
        if a.shape[1] < n:
            a = np.pad(a, ((0, 0), (0, n - a.shape[1])))
        res[name.lower()] = a[:, :n]
    return res


def _pick(res: dict[str, np.ndarray], *wanted: str) -> np.ndarray:
    for w in wanted:
        for k, v in res.items():
            if k == w:
                return v
    for w in wanted:
        for k, v in res.items():
            if w in k and not k.startswith("no ") and "other" not in k:
                return v
    raise KeyError(tr("Beklenen çıktı bulunamadı: {0} (model verdi: {1})", wanted, list(res)))


def _stage(progress, start: float, end: float):
    if not progress:
        return None
    return lambda f: progress(start + (end - start) * f)


def separate_vocals(mix: np.ndarray, progress=None, status=None) -> np.ndarray:
    cpu = "" if _has_cuda() else tr(" · İŞLEMCİDE, çok yavaş")
    status and status(tr("Vokal ayrılıyor (BS-RoFormer)") + cpu)
    res = _run_model(VOCAL_MODEL, mix, progress)
    return _pick(res, "vocals")


def separate_instruments(instrumental: np.ndarray, set_name: str, progress=None, status=None) -> dict:
    """Demucs on the instrumental. d4: drums/bass/other, d6: + guitar/piano."""
    cpu = "" if _has_cuda() else tr(" · İŞLEMCİDE, çok yavaş")
    status and status(tr("Enstrümanlar ayrılıyor (HT-Demucs)") + cpu)
    with _lock:
        model = dsp.get_model(DEMUCS_MODEL[set_name])
        inst = dsp.separate(instrumental, progress=progress, model=model)
    residue = inst.pop("vocals", None)
    if residue is not None:
        inst["other"] = inst["other"] + residue
    status and status(tr("Diğer kanalındaki vokal sızıntısı temizleniyor"))
    inst["other"], inst["_bleed"] = suppress_bleed(inst["other"])
    return inst


def suppress_bleed(other: np.ndarray, progress=None) -> tuple[np.ndarray, np.ndarray]:
    """Remove vocal bleed from the 'other' stem (Mel-Band RoFormer Bleed Suppressor).
    Returns (clean other, removed bleed). The bleed is kept on disk so 'recover' can use it."""
    res = _run_model(BLEED_MODEL, other, progress)
    clean = _pick(res, "instrumental")
    return clean, other - clean


def dereverb(vocals: np.ndarray, progress=None) -> np.ndarray:
    res = _run_model(DEREVERB_MODEL, vocals, progress)
    return _pick(res, "noreverb", "no reverb", "dry", "vocals")


def cleanup(vocals: np.ndarray, progress=None) -> np.ndarray:
    res = _run_model(CLEANUP_MODEL, vocals, progress)
    return _pick(res, "dry", "no noise", "vocals")


def recover_vocals(instrumental: np.ndarray, progress=None) -> np.ndarray:
    """Second BS-RoFormer pass over the instrumental: vocal parts the first pass missed."""
    res = _run_model(VOCAL_MODEL, instrumental, progress)
    return _pick(res, "vocals")


def split_lead_backing(vocals: np.ndarray, progress=None) -> tuple[np.ndarray, np.ndarray]:
    res = _run_model(KARAOKE_MODEL, vocals, progress)
    lead = _pick(res, "vocals", "lead", "karaoke")
    return lead, vocals - lead


# ---------------------------------------------------------------- analysis

def detect_beats(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Beat This! (ISMIR 2024). Returns (beats, downbeats) in seconds."""
    from beat_this.inference import Audio2Beats

    device = "cuda" if _has_cuda() else "cpu"
    with _lock:
        a2b = Audio2Beats(checkpoint_path="final0", device=device, dbn=False)
        beats, downbeats = a2b(audio.mean(0).astype(np.float32), SR)
    return np.asarray(beats, dtype=np.float64), np.asarray(downbeats, dtype=np.float64)


def bpm_from_beats(beats: np.ndarray) -> float:
    if len(beats) < 8:
        return 0.0
    ibi = np.diff(beats)
    bpm = 60.0 / float(np.median(ibi))
    return round(bpm, 1)


_whisper = None
LYRICS_VERSION = 2

# Phrases Whisper invents over music or silence (it was trained on subtitled videos).
_HALLUCINATIONS = (
    "altyazı", "m.k.", "izlediğiniz için", "abone ol", "teşekkürler.", "thanks for watching",
    "subscribe", "subtitles by", "amara.org", "www.", ".com", "♪", "müzik",
)

from .separation_langs import LANGUAGES  # noqa: E402,F401


def _vocal_regions(mono16: np.ndarray, sr: int = 16000) -> list[tuple[float, float]]:
    """Where the (already separated) vocal actually has singing. Whisper only listens there."""
    hop = int(0.03 * sr)
    n = len(mono16) // hop
    if n == 0:
        return []
    frames = mono16[: n * hop].reshape(n, hop)
    db = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-10)
    thr = max(-50.0, float(np.percentile(db, 95)) - 32.0)
    active = db > thr
    regions, start = [], None
    for i, a in enumerate(active):
        t = i * hop / sr
        if a and start is None:
            start = t
        elif not a and start is not None:
            regions.append([start, t])
            start = None
    if start is not None:
        regions.append([start, n * hop / sr])
    merged = []
    for r in regions:  # join short pauses inside a phrase
        if merged and r[0] - merged[-1][1] < 1.2:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    total = len(mono16) / sr
    return [(max(0.0, a - 0.35), min(total, b + 0.35)) for a, b in merged if b - a >= 0.4]


def _active_fraction(regions, a: float, b: float) -> float:
    if b <= a:
        return 0.0
    cover = sum(max(0.0, min(b, e) - max(a, s)) for s, e in regions)
    return cover / (b - a)


def transcribe(vocals: np.ndarray, language: str | None = None, progress=None) -> dict:
    """Whisper large-v3-turbo on the vocal stem.

    - listens only where the vocal stem has singing (no invented text over instrumentals)
    - detects the language from the part with the most singing, not from the intro
    - word-level timestamps, so lines start when the singing starts
    """
    global _whisper
    import soxr
    import whisper

    device = "cuda" if _has_cuda() else "cpu"
    mono16 = soxr.resample(vocals.mean(0), SR, 16000).astype(np.float32)
    peak = float(np.abs(mono16).max())
    if peak > 0:
        mono16 = mono16 / peak * 0.9
    regions = _vocal_regions(mono16)
    if not regions:
        return {"lang": language or "", "auto": language is None, "segments": [], "version": LYRICS_VERSION}
    with _lock:
        if _whisper is None:
            _whisper = whisper.load_model("turbo", device=device, download_root=str(MODEL_DIR / "whisper"))
        model = _whisper
        auto = language in (None, "", "auto")
        if auto:
            best, best_cover = 0.0, -1.0
            total = len(mono16) / 16000
            for st in np.arange(0, max(1.0, total - 30), 5.0):
                c = _active_fraction(regions, st, st + 30)
                if c > best_cover:
                    best, best_cover = st, c
            clip = mono16[int(best * 16000): int((best + 30) * 16000)]
            mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(clip), n_mels=model.dims.n_mels).to(model.device)
            _, probs = model.detect_language(mel)
            language = max(probs, key=probs.get)
        clips = [x for r in regions for x in r]
        result = model.transcribe(
            mono16, language=language, task="transcribe", fp16=(device == "cuda"), verbose=None,
            temperature=(0.0, 0.2, 0.4, 0.6), condition_on_previous_text=False,
            compression_ratio_threshold=2.2, logprob_threshold=-1.0, no_speech_threshold=0.55,
            word_timestamps=True, clip_timestamps=clips, hallucination_silence_threshold=1.5,
        )
    segs, last, repeats = [], None, 0
    for sg in result.get("segments", []):
        text = sg["text"].strip()
        words = [w for w in sg.get("words", []) if w.get("word", "").strip()]
        start = float(words[0]["start"]) if words else float(sg["start"])
        end = float(words[-1]["end"]) if words else float(sg["end"])
        low = text.lower()
        if not text or any(h in low for h in _HALLUCINATIONS):
            continue
        if sg.get("no_speech_prob", 0) > 0.6 and sg.get("avg_logprob", 0) < -1.0:
            continue
        if _active_fraction(regions, start, end) < 0.25:
            continue
        repeats = repeats + 1 if low == last else 0
        last = low
        if repeats >= 2:
            continue  # same line a third time in a row: Whisper looping, not the song
        segs.append({"start": round(start, 2), "end": round(end, 2), "text": text})
    if progress:
        progress(1.0)
    return {"lang": language, "auto": auto, "segments": segs, "version": LYRICS_VERSION}
