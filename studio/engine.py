"""Real-time multitrack playback and offline mixdown."""
from __future__ import annotations

import threading

import numpy as np

from .dsp import SR


def _gains(volume: float, pan: float) -> tuple[float, float]:
    left = volume * min(1.0, 1.0 - pan)
    right = volume * min(1.0, 1.0 + pan)
    return left, right


def wants_audible(song, stem) -> bool:
    """What the user asked for: song mute, then solo inside this song only, then mute and volume."""
    if song.muted or stem.volume <= 0:
        return False
    any_solo = any(st.solo for st in song.stems)
    return stem.solo if any_solo else not stem.muted


def is_audible(song, stem) -> bool:
    """Actually played: wanted, and its audio matches the song's current tempo/key."""
    return wants_audible(song, stem) and not song.is_stale(stem)


def build_voices(songs, override: dict | None = None, audible=None) -> list[tuple[np.ndarray, int, float, float]]:
    """(audio, start_sample, gain_left, gain_right) for every audible stem."""
    override = override or {}
    audible = audible or is_audible
    voices = []
    for song in songs:
        start = int(round(song.offset_sec * SR))
        for st in song.stems:
            if audible(song, st):
                gl, gr = _gains(st.volume, st.pan)
                voices.append((override.get(id(st), st.audio), start, gl, gr))
    return voices


def total_length(songs) -> int:
    n = 0
    for song in songs:
        start = int(round(song.offset_sec * SR))
        for st in song.stems:
            if not song.is_stale(st):
                n = max(n, start + st.audio.shape[1])
    return n


def mix_block(voices, pos: int, frames: int) -> np.ndarray:
    out = np.zeros((2, frames), dtype=np.float32)
    for audio, start, gl, gr in voices:
        s = pos - start
        n = audio.shape[1]
        if s + frames <= 0 or s >= n:
            continue
        a0, a1 = max(0, s), min(n, s + frames)
        o0 = a0 - s
        seg = audio[:, a0:a1]
        out[0, o0:o0 + a1 - a0] += seg[0] * gl
        out[1, o0:o0 + a1 - a0] += seg[1] * gr
    return out


def render_mix(songs, master: float = 1.0, audible=None, override: dict | None = None) -> np.ndarray:
    voices = build_voices(songs, override, audible)
    n = max([start + a.shape[1] for a, start, _, _ in voices] or [0])
    out = np.zeros((2, n), dtype=np.float32)
    block = SR * 10
    for p in range(0, n, block):
        frames = min(block, n - p)
        out[:, p:p + frames] = mix_block(voices, p, frames)
    out *= master
    peak = float(np.abs(out).max()) if n else 0.0
    if peak > 0.999:  # avoid clipping in the exported file
        out *= 0.999 / peak
    return out


class Engine:
    def __init__(self):
        self.voices: list = []
        self.length = 0
        self.pos = 0
        self.playing = False
        self.master = 1.0
        self.error: str | None = None
        self.callback_error: str | None = None
        self.callbacks = 0  # counts audio callbacks, so the UI can see a stalled stream
        self._lock = threading.Lock()
        self._stream = None
        self.open_stream()

    def open_stream(self) -> bool:
        """(Re)open the output on the current default device."""
        try:
            import sounddevice as sd

            if self._stream is not None:
                try:
                    self._stream.abort()
                    self._stream.close()
                except Exception:
                    pass
            sd._terminate()  # forget the device list, so a newly plugged headset is found
            sd._initialize()
            self._stream = sd.OutputStream(
                samplerate=SR, channels=2, dtype="float32",
                blocksize=1024, callback=self._callback,
            )
            self._stream.start()
            dev = sd.query_devices(sd.default.device[1])
            print(f"[ses] çıkış: {dev['name']} ({dev['default_samplerate']:.0f} Hz)", flush=True)
            self.error = None
            return True
        except Exception as exc:  # no audio device / driver problem
            self.error = str(exc)
            print(f"[ses] açılamadı: {exc}", flush=True)
            return False

    def stream_alive(self) -> bool:
        return self._stream is not None and self._stream.active

    def update(self, songs) -> None:
        voices = build_voices(songs)
        length = total_length(songs)
        with self._lock:
            self.voices = voices
            self.length = length
            if self.pos > length:
                self.pos = length

    def play(self):
        if self.pos >= self.length:
            self.pos = 0
        self.playing = True

    def pause(self):
        self.playing = False

    def stop(self):
        self.playing = False
        self.pos = 0

    def seek(self, sample: int):
        with self._lock:
            self.pos = max(0, min(int(sample), self.length))

    def _callback(self, outdata, frames, _time, _status):
        self.callbacks += 1
        if not self.playing:
            outdata.fill(0)
            return
        try:
            with self._lock:
                block = mix_block(self.voices, self.pos, frames)
                self.pos += frames
                if self.pos >= self.length:
                    self.playing = False
            np.clip(block.T * float(self.master), -1.0, 1.0, out=outdata)
        except Exception:  # never let an exception kill the audio stream
            import traceback

            outdata.fill(0)
            self.pos += frames
            if self.callback_error is None:
                self.callback_error = traceback.format_exc()
                print("[ses] çalma hatası:\n" + self.callback_error, flush=True)

    def close(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
