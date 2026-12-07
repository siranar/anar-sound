"""Work that runs in background threads. No Qt here."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from .i18n import tr
from . import dsp, model
from .dsp import SR
from .model import Song, needed_set

VOCAL_TOOLS = ("recover", "dereverb", "cleanup", "karaoke")


def _stage(progress, a, b):
    return (lambda f: progress(a + (b - a) * f)) if progress else None


def detect_beats(mix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Beat This! with a librosa fallback (package missing, or no internet for the first download)."""
    try:
        from . import separation

        beats, downbeats = separation.detect_beats(mix)
        if len(beats) >= 8:
            return beats, downbeats
    except Exception:
        pass
    import librosa

    mono = librosa.resample(mix.mean(0), orig_sr=SR, target_sr=22050)
    _, frames = librosa.beat.beat_track(y=mono, sr=22050)
    beats = librosa.frames_to_time(frames, sr=22050)
    return beats, beats[::4]


def _make_set(song: Song, set_name: str, mix: np.ndarray | None, progress, status):
    """Run the Demucs set this selection needs (and the vocal model if not done yet)."""
    from . import separation

    vocals_path = song.cache_dir / "vocals.wav"
    if mix is None:
        status(tr("Dosya okunuyor"))
        mix = dsp.load_audio(song.source_path)
    if vocals_path.exists():
        vocals = dsp.load_audio(vocals_path)
        p_inst = progress
    else:
        vocals = separation.separate_vocals(mix, _stage(progress, 0.0, 0.45), status)
        p_inst = _stage(progress, 0.45, 1.0)
    parts = separation.separate_instruments(mix - vocals, set_name, p_inst, status)
    song.save_parts(set_name, parts, None if vocals_path.exists() else vocals)


def separate(path: str, selection: list[str], progress, status) -> Song:
    from . import separation

    path = Path(path)
    cdir = model.cache_dir_for(path)
    set_name = needed_set(selection)
    if not (cdir / "meta.json").exists() and model.migrate_legacy(path, cdir):
        status(tr("Önceki sürümde ayrılmış stemler aktarıldı"))
    if (cdir / "meta.json").exists():
        import json

        sets = json.loads((cdir / "meta.json").read_text("utf-8")).get("sets", [])
        if set_name in sets:
            status(tr("Daha önce ayrılmış, kayıttan yükleniyor"))
            song = Song.from_cache(cdir, selection)
            ensure_clean(song, status)
            return Song.from_cache(cdir, selection)
        status(tr("Eksik parçalar ayrılıyor"))
        song = Song.from_cache(cdir, ["vocals", "drums", "bass", "other"] if "d4" in sets else model.PRESET_6)
        _make_set(song, set_name, None, _stage(progress, 0.0, 0.98), status)
        return Song.from_cache(cdir, selection)

    status(tr("Dosya okunuyor"))
    mix = dsp.load_audio(path)
    t0 = time.time()
    vocals = separation.separate_vocals(mix, _stage(progress, 0.0, 0.45), status)
    parts = separation.separate_instruments(mix - vocals, set_name, _stage(progress, 0.45, 0.93), status)
    status(tr("Vuruşlar ve tempo bulunuyor (Beat This!)"))
    beats, downbeats = detect_beats(mix)
    bpm = separation.bpm_from_beats(beats) or dsp.detect_bpm(parts.get("drums", mix))
    status(tr("Ton bulunuyor"))
    tonic, mode = dsp.detect_key(mix - parts["drums"])
    bleed = parts.pop("_bleed", None)
    song = Song(path.stem, str(path), cdir, bpm, tonic, mode, list(selection),
                parts={"vocals": vocals, **parts}, part_set=set_name, beats=beats, downbeats=downbeats)
    status(tr("Kaydediliyor"))
    song.save_parts(set_name, {**parts, **({"_bleed": bleed} if bleed is not None else {})}, vocals)
    print(f"[ayırma] {path.name}: {time.time() - t0:.0f} sn ({set_name})")
    progress(1.0)
    return song


def ensure_clean(song: Song, status=None) -> None:
    """Older separations: run the bleed suppressor on 'other' once and keep the result."""
    from . import separation

    if song.part_set in song.clean_sets:
        return
    status and status(tr("Diğer kanalındaki vokal sızıntısı temizleniyor (bir kez)"))
    clean, bleed = separation.suppress_bleed(song.parts["other"])
    d = song.cache_dir / song.part_set
    dsp.save_audio(d / "other.wav", clean, quality="float")
    dsp.save_audio(d / "bleed.wav", bleed, quality="float")
    song.parts["other"] = clean
    song.clean_sets.append(song.part_set)
    song.save_meta()


def change_selection(song: Song, selection: list[str], progress, status) -> tuple[Song, list[str]]:
    """Make sure the Demucs set for the new selection exists and is loaded."""
    set_name = needed_set(selection)
    if set_name not in song.sets:
        _make_set(song, set_name, None, _stage(progress, 0.0, 0.95), status)
    status(tr("Yükleniyor"))
    song.load_set(set_name)
    ensure_clean(song, status)
    progress(1.0)
    return song, list(selection)


def _variant(song: Song, name: str, make) -> np.ndarray:
    p = song.variant_path(name)
    if p.exists():
        return dsp.load_audio(p)
    audio = make()
    dsp.save_audio(p, audio, quality="float")
    return audio


def build_originals(song: Song, tools: dict, selection: list[str], progress=None, status=None) -> dict:
    """Stems before tempo/pitch, with the vocal tools applied."""
    from . import separation

    steps = [t for t in VOCAL_TOOLS if tools.get(t)]
    done = 0

    def sub():
        return _stage(progress, done / max(1, len(steps)), (done + 1) / max(1, len(steps)))

    out = model.compose(song.parts, selection)
    if "vocals" not in out:
        return dict(Song.ordered(out))
    vocals = out["vocals"]
    tag = ""
    if tools.get("recover"):
        tag += f"_rc{song.part_set}"
        status and status(tr("Kaçan vokal geri alınıyor (ikinci BS-RoFormer geçişi)"))
        base_v = vocals
        vocals = _variant(song, "vocals" + tag, lambda: base_v + separation.recover_vocals(song.instrumental(), sub()))
        done += 1

    if tools.get("dereverb"):
        tag += "_dr"
        status and status(tr("Yankı siliniyor"))
        src = vocals
        vocals = _variant(song, "vocals" + tag, lambda: separation.dereverb(src, sub()))
        done += 1
    if tools.get("cleanup"):
        tag += "_cl"
        status and status(tr("Vokal temizleniyor"))
        src = vocals
        vocals = _variant(song, "vocals" + tag, lambda: separation.cleanup(src, sub()))
        done += 1
    if tools.get("karaoke"):
        status and status(tr("Ana ve arka vokal ayrılıyor"))
        lead_p, back_p = song.variant_path("lead" + tag), song.variant_path("backing" + tag)
        if lead_p.exists() and back_p.exists():
            lead, back = dsp.load_audio(lead_p), dsp.load_audio(back_p)
        else:
            lead, back = separation.split_lead_backing(vocals, sub())
            dsp.save_audio(lead_p, lead, quality="float")
            dsp.save_audio(back_p, back, quality="float")
        out.pop("vocals")
        out["lead"], out["backing"] = lead, back
    else:
        out["vocals"] = vocals
    return dict(Song.ordered(out))


def render(song: Song, tools: dict, selection: list[str], bpm: float, semitones: int, fast: bool,
           rebuild: bool, sources: list[str] | None, progress, status):
    """Stems for playback.

    rebuild: re-read selection and vocal tools; otherwise reuse the current originals.
    sources: only these stems get the tempo/key change (the audible ones); the rest are
    left for later and marked stale. None = all.
    """
    if rebuild:
        originals = build_originals(song, tools, selection, _stage(progress, 0.0, 0.5), status)
    else:
        originals = {s.source: s.original for s in song.stems if not s.is_click}
    todo = [k for k in originals if sources is None or k in sources]
    stretch = bpm / song.bpm if song.bpm else 1.0
    if todo and (abs(stretch - 1) > 1e-4 or semitones):
        engine = tr("hızlı motor") if fast else tr("yüksek kalite")
        status(tr("Tempo/ton ({0}): {1} stem aynı anda işleniyor", engine, len(todo)))
    t0 = time.time()
    done = dsp.stretch_many([originals[k] for k in todo], stretch, semitones, fast,
                            _stage(progress, 0.5 if rebuild else 0.0, 0.98))
    if todo:
        print(f"[tempo] {song.name}: {len(todo)} stem, {time.time() - t0:.1f} sn, hızlı={fast}")
    audios = dict(zip(todo, done))
    if tools.get("metronome") and len(song.beats):
        length = int(max(a.shape[1] for a in originals.values()) / stretch) + SR
        click = dsp.click_track(np.asarray(song.beats) / stretch, np.asarray(song.downbeats) / stretch, length)
        originals["click"] = click
        audios["click"] = click
    progress(1.0)
    return song, originals, audios, selection, bpm, semitones, fast


def lyrics(song: Song, language: str | None, vocals_hint: str | None, progress, status) -> tuple[Song, dict]:
    from . import separation

    want = None if language in (None, "", "auto") else language
    cur = song.lyrics or {}
    if (cur.get("version") == separation.LYRICS_VERSION and cur.get("segments") is not None
            and (cur.get("auto") if want is None else cur.get("lang") == want)):
        return song, cur
    status(tr("Şarkı sözleri yazılıyor (Whisper; ilk seferde model indirilir)"))
    vocals = None
    for name in ([vocals_hint] if vocals_hint else []) + ["vocals_dr_cl", "vocals_dr", "vocals_cl"]:
        p = song.variant_path(name)
        if p.exists():
            vocals = dsp.load_audio(p)
            break
    if vocals is None:
        vocals = song.parts.get("vocals")
        if vocals is None or vocals.shape[1] < 2:
            vocals = dsp.load_audio(song.cache_dir / "vocals.wav")
    res = separation.transcribe(vocals, want, progress)
    song.lyrics = res
    song.save_meta()
    return song, res


def _hq(song: Song, stem) -> bool:
    """Audio for export must be rendered again with Rubber Band R3."""
    if stem.is_click:
        return False
    return song.is_stale(stem) or (song.applied_fast and song.changed)


def export(items: list, quality: str, rate: int, progress, status):
    """items: (path, song, stem). Stale or fast-engine audio is rendered with R3 first."""
    from concurrent.futures import ThreadPoolExecutor

    total = len(items)
    hq = sum(1 for _, s, st in items if _hq(s, st))
    if hq:
        status(tr("%0 · Yüksek kalitede işleniyor ({0} stem)", hq))
    done = [0]

    def work(item):
        path, song, stem = item
        audio = stem.audio
        if _hq(song, stem):
            audio = dsp.stretch_quality(stem.original, song.applied_stretch, song.applied_semitones)
        dsp.save_audio(path, audio, quality=quality, out_sr=rate)
        done[0] += 1
        progress(done[0] / total)
        return path

    status(tr("{0} dosya hazırlanıyor ve kaydediliyor", total))
    with ThreadPoolExecutor(min(total, dsp.worker_count())) as ex:
        return list(ex.map(work, items))


def export_mix(songs: list[Song], master: float, path: Path, quality: str, rate: int,
               audible, progress, status):
    from concurrent.futures import ThreadPoolExecutor

    from .engine import render_mix

    need = [(s, st) for s in songs for st in s.stems if audible(s, st) and _hq(s, st)]
    replaced = {}
    if need:
        status(tr("Yüksek kalitede işleniyor ({0} stem)", len(need)))

        def work(pair):
            s, st = pair
            return st, dsp.stretch_quality(st.original, s.applied_stretch, s.applied_semitones)

        with ThreadPoolExecutor(min(len(need), dsp.worker_count())) as ex:
            for i, (st, a) in enumerate(ex.map(work, need), 1):
                replaced[id(st)] = a
                progress(0.8 * i / len(need))
    status(tr("Mix hazırlanıyor"))
    audio = render_mix(songs, master, audible=audible, override=replaced)
    progress(0.9)
    status(tr("Mix kaydediliyor"))
    dsp.save_audio(path, audio, quality=quality, out_sr=rate)
    progress(1.0)
    return path
