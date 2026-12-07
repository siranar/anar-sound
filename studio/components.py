"""Optional parts of the program: what each needs, whether it is installed, how to install it.

Used by the installer (studio.setup_cli) and by the app (Araç Paneli > Kur).
Runs without Qt and without the heavy packages, so it works before they exist.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"
CONSTRAINTS = TOOLS_DIR / "constraints.txt"
from .i18n import tr
from .appinfo import MODEL_DIR  # noqa: E402

CORE_PACKAGES = [
    "demucs==4.1.0", "audio-separator[cpu]==0.49.1", "audioread>=3.0", "pedalboard>=0.9.16",
    "python-stretch>=0.3.1", "librosa>=0.10.2", "soundfile>=0.12.1", "sounddevice>=0.4.6",
    "soxr>=0.3", "lameenc>=1.7", "PySide6-Essentials>=6.6", "numpy>=2", "imageio-ffmpeg>=0.5",
]


@dataclass
class Component:
    id: str
    title: str
    packages: list = field(default_factory=list)
    modules: list = field(default_factory=list)  # import names that prove it is installed
    size: str = ""


COMPONENTS = {
    "core": Component("core", tr("ANAR Sound (ayırma, tempo/ton, arayüz)"), CORE_PACKAGES,
                      ["demucs", "audio_separator", "pedalboard", "PySide6"], "~4 GB"),
    "beats": Component("beats", tr("Vuruş ve tempo tespiti (Beat This!)"), ["beat-this==1.1.0"], ["beat_this"], "~100 MB"),
    "vocal_tools": Component("vocal_tools", tr("Vokal araçları (yankı silme, temizleme, ana/arka vokal)"), [], [], tr("~1 GB model")),
    "lyrics": Component("lyrics", tr("Şarkı sözleri (Whisper)"), ["openai-whisper>=20250625"], ["whisper"], "~1.8 GB"),
}

# tools that cannot work without a component
TOOL_NEEDS = {"lyrics": "lyrics"}


def installed(cid: str) -> bool:
    comp = COMPONENTS[cid]
    return all(importlib.util.find_spec(m) is not None for m in comp.modules)


def _uv() -> str | None:
    exe = TOOLS_DIR / ("uv.exe" if os.name == "nt" else "uv")
    return str(exe) if exe.exists() else None


def _run(cmd: list[str], log) -> None:
    flags = 0x08000000 if os.name == "nt" and log is not print else 0  # no console window inside the app
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=flags)
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log(line)
    if proc.wait() != 0:
        raise RuntimeError(tr("Komut başarısız oldu: {0} ...", ' '.join(cmd[:4])))


def _torch_backend() -> str:
    sys.path.insert(0, str(TOOLS_DIR))
    from pick_torch import main as pick_index

    return pick_index().rstrip("/").rsplit("/", 1)[-1]  # cu128 / cu126 / cpu


def pip(args: list[str], log=print) -> None:
    uv = _uv()
    if uv:
        extra = []
        if args[0] == "install":
            # uv sends torch packages to the PyTorch index for this GPU, everything else to PyPI
            extra = ["--torch-backend", _torch_backend()]
        _run([uv, "pip", args[0], "--python", sys.executable, *extra, *args[1:]], log)
    else:
        _run([sys.executable, "-m", "pip", *args], log)


def _version(pkg: str):
    import importlib.metadata as md

    try:
        return md.version(pkg)
    except md.PackageNotFoundError:
        return None


def ensure_torch(log=print) -> None:
    """CUDA build of PyTorch that fits this GPU, pinned so later installs cannot swap it for the CPU build."""
    sys.path.insert(0, str(TOOLS_DIR))
    from pick_torch import main as pick_index

    index = pick_index()
    want_cuda = not index.endswith("/cpu")
    log(tr("PyTorch kaynağı: {0}", index))
    pkgs = ("torch", "torchvision", "torchaudio")
    vers = {p: _version(p) for p in pkgs}
    good = all(vers.values()) and all(("+cu" in v) == want_cuda for v in vers.values())
    if not good:
        have = [p for p, v in vers.items() if v]
        if have:
            log(tr("Uyumsuz PyTorch kaldırılıyor: ") + ", ".join(f"{p} {vers[p]}" for p in have))
            pip(["uninstall", *have] if _uv() else ["uninstall", "-y", *have], log)
        pip(["install", *pkgs] if _uv() else ["install", *pkgs, "--index-url", index], log)
    importlib.invalidate_caches()
    pins = [f"{p}=={_version(p)}" for p in pkgs]
    CONSTRAINTS.write_text("\n".join(pins) + "\n", "utf-8")
    log(tr("Sabitlendi: ") + ", ".join(pins))


def install(cid: str, log=print) -> None:
    comp = COMPONENTS[cid]
    if cid == "core":
        ensure_torch(log)
    if comp.packages:
        args = ["install", *comp.packages]
        if CONSTRAINTS.exists():
            args += ["-c", str(CONSTRAINTS)]
        pip(args, log)
    importlib.invalidate_caches()


def download_models(cid: str, log=print) -> None:
    """Fetch model weights now instead of at first use."""
    sys.path.insert(0, str(ROOT))
    if cid == "core":
        from studio import dsp, separation

        log(tr("Model indiriliyor: BS-RoFormer vokal modeli (~640 MB)"))
        separation.download_model(separation.VOCAL_MODEL)
        log(tr("Model indiriliyor: vokal sızıntısı temizleyici"))
        separation.download_model(separation.BLEED_MODEL)
        for name in ("htdemucs_ft", "htdemucs_6s"):
            log(tr("Model indiriliyor: {0}", name))
            dsp.get_model(name)
    elif cid == "vocal_tools":
        from studio import separation

        for m in (separation.DEREVERB_MODEL, separation.CLEANUP_MODEL, separation.KARAOKE_MODEL):
            log(tr("Model indiriliyor: {0}", m))
            separation.download_model(m)
    elif cid == "beats":
        from beat_this.inference import Audio2Beats

        log(tr("Model indiriliyor: Beat This! final0"))
        Audio2Beats(checkpoint_path="final0", device="cpu")
    elif cid == "lyrics":
        import whisper

        log(tr("Model indiriliyor: Whisper large-v3-turbo (~1.6 GB)"))
        whisper._download(whisper._MODELS["turbo"], str(MODEL_DIR / "whisper"), False)
