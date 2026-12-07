"""Project data: songs, stems, cache folders and project files.

Cache layout per source file (Documents/ANAR Sound/cache/<name>-<hash>/):
  vocals.wav            BS-RoFormer vocals
  d4/drums|bass|other   HT-Demucs fine-tuned (4-source) split of the instrumental
  d6/drums|bass|guitar|piano|other   HT-Demucs 6-source split of the instrumental
  variants/*.wav        vocal tool results
  meta.json
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .i18n import tr
from . import dsp

from .appinfo import APP_DIR  # noqa: E402
CACHE_DIR = APP_DIR / "cache"

ALL_PARTS = ["vocals", "drums", "bass", "guitar", "piano", "other"]
SET_PARTS = {"d4": ["drums", "bass", "other"], "d6": ["drums", "bass", "guitar", "piano", "other"]}
PRESET_4 = ["vocals", "drums", "bass", "other"]
PRESET_6 = ALL_PARTS[:]

STEM_FILE_LABELS = {
    "vocals": "vocal", "lead": "lead vocal", "backing": "backing vocal", "drums": "drums",
    "bass": "bass", "other": "other", "guitar": "guitar", "piano": "piano", "click": "click",
}
STEM_ORDER = ["vocals", "lead", "backing", "drums", "bass", "guitar", "piano", "other", "click"]


def safe_name(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text).strip().rstrip(".")
    return text or "adsiz"


def _fingerprint(path: Path, salt: str) -> str:
    h = hashlib.sha1()
    h.update(f"{path.stat().st_size}:{salt}".encode())
    with open(path, "rb") as f:
        h.update(f.read(8 * 1024 * 1024))
    return h.hexdigest()[:16]


def cache_dir_for(path: Path) -> Path:
    return CACHE_DIR / f"{safe_name(path.stem)[:40]}-{_fingerprint(path, 'v3')}"


def legacy_cache_dirs(path: Path) -> dict[str, Path]:
    """Caches written by the previous version (one folder per stem count)."""
    out = {}
    for mode, set_name in (("hybrid4", "d4"), ("hybrid6", "d6")):
        d = CACHE_DIR / f"{safe_name(path.stem)[:40]}-{_fingerprint(path, f'{mode}:v2')}"
        if (d / "meta.json").exists():
            out[set_name] = d
    return out


def migrate_legacy(path: Path, new_dir: Path) -> bool:
    """Copy stems separated by the previous version into the new layout, so nothing is redone."""
    old = legacy_cache_dirs(path)
    if not old:
        return False
    new_dir.mkdir(parents=True, exist_ok=True)
    meta = None
    for set_name, d in old.items():
        m = json.loads((d / "meta.json").read_text("utf-8"))
        meta = meta or m
        if not (new_dir / "vocals.wav").exists():
            shutil.copy2(d / "stems" / "vocals.wav", new_dir / "vocals.wav")
        (new_dir / set_name).mkdir(exist_ok=True)
        for part in SET_PARTS[set_name]:
            shutil.copy2(d / "stems" / f"{part}.wav", new_dir / set_name / f"{part}.wav")
        if (d / "variants").exists():
            shutil.copytree(d / "variants", new_dir / "variants", dirs_exist_ok=True)
    meta["sets"] = sorted(old)
    meta.pop("sources", None)
    meta["lyrics"] = {}
    (new_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")
    return True


def compose(parts: dict, selection: list[str]) -> dict:
    """Selected parts as their own stems; everything not selected is summed into 'other'."""
    out, rest = {}, None
    for k, v in parts.items():
        if k in selection:
            out[k] = v
        else:
            rest = v if rest is None else rest + v
    if rest is not None:
        out["other"] = out["other"] + rest if "other" in out else rest
    return out


def needed_set(selection: list[str]) -> str:
    return "d6" if ("guitar" in selection or "piano" in selection) else "d4"


@dataclass
class Stem:
    source: str
    original: np.ndarray  # before tempo/pitch change
    audio: np.ndarray  # what plays
    volume: float = 1.0
    pan: float = 0.0
    muted: bool = False
    solo: bool = False
    rendered: tuple = None  # (bpm, semitones) this audio was made for
    peaks: np.ndarray = field(default=None, repr=False)

    def __post_init__(self):
        if self.peaks is None:
            self.peaks = dsp.peaks(self.audio)

    @property
    def label(self) -> str:
        return dsp.STEM_LABELS.get(self.source, self.source.capitalize())

    @property
    def file_label(self) -> str:
        return STEM_FILE_LABELS.get(self.source, self.source)

    @property
    def color(self) -> str:
        from . import theme

        return theme.stem_ink(self.source)

    @property
    def is_click(self) -> bool:
        return self.source == "click"

    def set_audio(self, audio: np.ndarray, rendered: tuple) -> None:
        self.peaks = dsp.peaks(audio)
        self.audio = audio
        self.rendered = rendered


@dataclass
class Song:
    name: str
    source_path: str
    cache_dir: Path
    bpm: float
    key_tonic: int
    key_mode: str
    selection: list
    parts: dict  # vocals + the parts of the current Demucs set
    part_set: str = "d4"
    sets: list = field(default_factory=list)
    clean_sets: list = field(default_factory=list)  # sets whose 'other' had the bleed suppressor
    beats: np.ndarray = field(default_factory=lambda: np.zeros(0))
    downbeats: np.ndarray = field(default_factory=lambda: np.zeros(0))
    lyrics: dict = field(default_factory=dict)  # {"lang", "auto", "segments", "version"}
    stems: list = field(default_factory=list)
    target_bpm: float = 0.0
    semitones: int = 0
    offset_sec: float = 0.0
    muted: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    applied_bpm: float = 0.0
    applied_semitones: int = 0
    applied_fast: bool = False

    def __post_init__(self):
        if not self.target_bpm:
            self.target_bpm = self.bpm
        if not self.applied_bpm:
            self.applied_bpm = self.bpm
        if not self.stems:
            r = self.applied_key
            self.stems = [Stem(k, v, v, rendered=r) for k, v in self.ordered(self.base)]

    @staticmethod
    def ordered(d: dict):
        return sorted(d.items(), key=lambda kv: STEM_ORDER.index(kv[0]) if kv[0] in STEM_ORDER else 50)

    @property
    def base(self) -> dict:
        return compose(self.parts, self.selection)

    @property
    def applied_key(self) -> tuple:
        return (round(self.applied_bpm, 3), self.applied_semitones)

    def is_stale(self, stem: Stem) -> bool:
        return not stem.is_click and stem.rendered != self.applied_key

    @property
    def mode_label(self) -> str:
        sel = [p for p in ALL_PARTS if p in self.selection]
        if sel == PRESET_4:
            return tr("4 stem")
        if sel == PRESET_6:
            return tr("6 stem")
        return tr("{0} stem (özel)", len(self.base))

    @property
    def key(self) -> str:
        return dsp.key_name(self.key_tonic, self.key_mode)

    @property
    def stretch(self) -> float:
        return self.target_bpm / self.bpm if self.bpm else 1.0

    @property
    def applied_stretch(self) -> float:
        return self.applied_bpm / self.bpm if self.bpm else 1.0

    @property
    def dirty(self) -> bool:
        return abs(self.applied_bpm - self.target_bpm) > 1e-3 or self.applied_semitones != self.semitones

    @property
    def changed(self) -> bool:
        return abs(self.applied_bpm - self.bpm) > 1e-3 or self.applied_semitones != 0

    def tag_parts(self) -> list[str]:
        parts = []
        if abs(self.applied_bpm - self.bpm) > 1e-3:
            parts.append(f"{round(self.applied_bpm, 1):g}BPM")
        if self.applied_semitones:
            parts.append(dsp.key_short(self.key_tonic, self.key_mode, self.applied_semitones))
        return parts

    def export_name(self, label: str | None = None) -> str:
        parts = ([label] if label else []) + self.tag_parts()
        return safe_name(f"{self.name} ({' - '.join(parts)})" if parts else self.name)

    def to_original_time(self, playback_sec: float) -> float:
        return (playback_sec - self.offset_sec) * self.applied_stretch

    def to_playback_time(self, original_sec):
        return np.asarray(original_sec) / self.applied_stretch + self.offset_sec

    def stem(self, source: str) -> Stem | None:
        return next((s for s in self.stems if s.source == source), None)

    # ------------------------------------------------ cache

    def variant_path(self, name: str) -> Path:
        return self.cache_dir / "variants" / f"{name}.wav"

    def save_parts(self, set_name: str, parts: dict, vocals: np.ndarray | None = None) -> None:
        if vocals is not None:
            dsp.save_audio(self.cache_dir / "vocals.wav", vocals, quality="float")
        for k, v in parts.items():
            name = "bleed" if k == "_bleed" else k
            dsp.save_audio(self.cache_dir / set_name / f"{name}.wav", v, quality="float")
        if set_name not in self.sets:
            self.sets.append(set_name)
        if "_bleed" in parts and set_name not in self.clean_sets:
            self.clean_sets.append(set_name)
        self.save_meta()

    def load_set(self, set_name: str) -> None:
        parts = {"vocals": self.parts.get("vocals")}
        if parts["vocals"] is None:
            parts["vocals"] = dsp.load_audio(self.cache_dir / "vocals.wav")
        for k in SET_PARTS[set_name]:
            parts[k] = dsp.load_audio(self.cache_dir / set_name / f"{k}.wav")
        self.parts, self.part_set = parts, set_name

    def instrumental(self) -> np.ndarray:
        """Mix minus the first-pass vocals: all parts of the current set plus the removed bleed."""
        total = sum(v for k, v in self.parts.items() if k != "vocals")
        bleed = self.cache_dir / self.part_set / "bleed.wav"
        if bleed.exists():
            total = total + dsp.load_audio(bleed)
        return total

    def save_meta(self) -> None:
        meta = {
            "name": self.name, "source_path": self.source_path, "bpm": self.bpm,
            "key_tonic": self.key_tonic, "key_mode": self.key_mode, "sets": self.sets,
            "clean_sets": self.clean_sets,
            "beats": [round(float(b), 4) for b in self.beats],
            "downbeats": [round(float(b), 4) for b in self.downbeats], "lyrics": self.lyrics,
        }
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")

    @classmethod
    def from_cache(cls, cache_dir: Path, selection: list[str]) -> "Song":
        meta = json.loads((cache_dir / "meta.json").read_text("utf-8"))
        lyrics = meta.get("lyrics") or {}
        if isinstance(lyrics, list):  # older format
            lyrics = {}
        song = cls(meta["name"], meta["source_path"], cache_dir, meta["bpm"], meta["key_tonic"],
                   meta["key_mode"], list(selection), parts={"vocals": np.zeros((2, 1), np.float32)},
                   sets=list(meta.get("sets", [])), clean_sets=list(meta.get("clean_sets", [])),
                   beats=np.asarray(meta.get("beats", [])),
                   downbeats=np.asarray(meta.get("downbeats", [])), lyrics=lyrics, stems=[None])
        song.parts = {}
        song.load_set(needed_set(selection))
        r = song.applied_key
        song.stems = [Stem(k, v, v, rendered=r) for k, v in song.ordered(song.base)]
        return song

    def to_json(self) -> dict:
        return {
            "cache_dir": str(self.cache_dir), "name": self.name, "selection": self.selection,
            "bpm": self.bpm, "key_tonic": self.key_tonic, "key_mode": self.key_mode,
            "target_bpm": self.target_bpm, "semitones": self.semitones,
            "offset_sec": self.offset_sec, "muted": self.muted,
            "stems": [{"source": s.source, "volume": s.volume, "pan": s.pan,
                       "muted": s.muted, "solo": s.solo} for s in self.stems],
        }


def save_project(path: Path, songs: list[Song], master: float, tools: dict) -> None:
    data = {"version": 3, "master": master, "tools": tools, "songs": [s.to_json() for s in songs]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")


def load_project_file(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


def song_from_project_entry(entry: dict) -> tuple[Song, dict]:
    cdir = Path(entry["cache_dir"])
    if not cdir.exists() and (CACHE_DIR / cdir.name).exists():
        cdir = CACHE_DIR / cdir.name  # data folder was moved (Documents\StemStudio -> Documents\ANAR Sound)
        entry = {**entry, "cache_dir": str(cdir)}
    selection = entry.get("selection")
    if selection is None or not (cdir / "meta.json").exists() or (cdir / "stems").exists():
        # project from the previous version: re-open through the source file
        src = Path(json.loads((cdir / "meta.json").read_text("utf-8"))["source_path"]) if (cdir / "meta.json").exists() else None
        if selection is None:
            sources = [s["source"] for s in entry.get("stems", [])]
            selection = PRESET_6 if ("guitar" in sources or "piano" in sources) else PRESET_4
        if src is not None and src.exists():
            new_dir = cache_dir_for(src)
            if not (new_dir / "meta.json").exists():
                migrate_legacy(src, new_dir)
            cdir = new_dir
    song = Song.from_cache(cdir, selection)
    song.name = entry.get("name", song.name)
    song.bpm = entry.get("bpm", song.bpm)
    song.key_tonic = entry.get("key_tonic", song.key_tonic)
    song.key_mode = entry.get("key_mode", song.key_mode)
    song.applied_bpm = song.bpm
    for st in song.stems:
        st.rendered = song.applied_key
    song.target_bpm = entry.get("target_bpm", song.bpm)
    song.semitones = entry.get("semitones", 0)
    song.offset_sec = entry.get("offset_sec", 0.0)
    song.muted = entry.get("muted", False)
    return song, {s["source"]: s for s in entry.get("stems", [])}
