"""Checks the effect host on this machine and writes a report.

usage: python tools/fx_selftest.py <folder with .vst3 bundles> [report.txt]

1. Every plugin in every bundle is opened in the sandbox and runs one block.
2. A vocal chain and a master chain are timed against the real-time budget.
3. The chain process is killed during playback to check recovery.
4. 16 vocal chains run at once.
"""
import glob
import os
import signal
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from studio.fx import airwindows  # noqa: E402
from studio.fx.host import SPARES, ChainProcess, Slot, plugin_file  # noqa: E402

SR = 44100
BLOCK = 2048
BUDGET_MS = BLOCK / SR * 1000
KILL = getattr(signal, "SIGKILL", signal.SIGTERM)  # SIGTERM on Windows calls TerminateProcess

lines: list[str] = []


def say(text: str) -> None:
    print(text, flush=True)
    lines.append(text)


def tone(seconds: float) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    x = 0.3 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 0.5 * t) > 0)
    noise = 0.01 * np.random.default_rng(1).standard_normal((2, n))
    return (np.stack([x, x]) + noise).astype(np.float32)


def rss_mb(pid: int) -> float | None:
    try:
        import psutil
        return psutil.Process(pid).memory_info().rss / 2**20
    except Exception:
        return None


def find(bundles: dict, name: str) -> Slot:
    for path, names in bundles.items():
        if name in names:
            return Slot(path, name)
    raise LookupError(name)


def dll_check(bundle: str) -> str:
    """Loads the plugin binary directly, so Windows names the real reason it cannot load."""
    name = os.path.basename(bundle)
    dll = bundle if os.path.isfile(bundle) else os.path.join(bundle, "Contents", "x86_64-win", name)
    if not os.path.isfile(dll):
        return f"dosya yok: {dll}"
    try:
        import ctypes
        lib = ctypes.WinDLL(dll) if os.name == "nt" else ctypes.CDLL(dll)
        return "yüklendi, GetPluginFactory " + ("var" if hasattr(lib, "GetPluginFactory") else "YOK")
    except OSError as e:
        return f"yüklenemedi: {e}"


def scan(folder: str) -> dict:
    import pedalboard
    found = {}
    # JUCE only opens absolute paths; a relative one fails as "unsupported plugin format".
    paths = sorted(glob.glob(os.path.join(os.path.abspath(folder), "**", "*.vst3"), recursive=True))
    # A bundle folder and the binary inside it both end in .vst3; keep only the outer name.
    paths = [p for p in paths if not any(p != q and p.startswith(q + os.sep) for q in paths)]
    for path in paths:
        t0 = time.perf_counter()
        try:
            names = pedalboard.VST3Plugin.get_plugin_names_for_file(plugin_file(path))
        except ImportError as e:
            say(f"{os.path.basename(path)}: tarama başarısız: {e}")
            say(f"  DLL testi: {dll_check(path)}")
            continue
        say(f"{os.path.basename(path)}: {len(names)} eklenti, tarama {time.perf_counter() - t0:.2f} s")
        found[path] = names
    return found


def test_each(bundles: dict) -> None:
    blk = tone(1)[:, :BLOCK]
    failed = []
    costs = []
    total = 0
    for path, names in bundles.items():
        for name in names:
            if name.startswith("Sidechain"):  # pedalboard has no sidechain input; these crash on load
                continue
            total += 1
            events = []
            t0 = time.perf_counter()
            ch = ChainProcess([Slot(path, name)], sr=SR, on_event=lambda k, i, ev=events: ev.append(k))
            load_s = time.perf_counter() - t0
            y = ch.process(blk, timeout=5.0)
            ok = ch._ready.is_set() and not events and np.isfinite(y).all()
            ms = run_ms(ch, blk) if ok else None
            ch.close()
            if not ok:
                failed.append(f"{name} ({os.path.basename(path)}) olaylar={events}")
                continue
            costs.append((ms, name))
            if load_s > 2.0:
                say(f"  yavaş açılış: {name} {load_s:.1f} s")
    say(f"[tek tek] {total} eklenti denendi, {len(failed)} sorunlu")
    for f in failed:
        say(f"  sorunlu: {f}")
    report_costs(costs, "eklenti")


def run_ms(ch: ChainProcess, blk: np.ndarray, n: int = 20) -> float:
    """Average time per block over n blocks: the basis of the light / medium / heavy label."""
    t0 = time.perf_counter()
    for _ in range(n):
        ch.process(blk, timeout=5.0)
    return (time.perf_counter() - t0) * 1000 / n


def report_costs(costs: list, what: str) -> None:
    if not costs:
        return
    costs.sort(reverse=True)
    heavy = [c for c in costs if c[0] > 5.0]
    medium = [c for c in costs if 1.0 < c[0] <= 5.0]
    say(f"[yük] {what}: {len(costs) - len(heavy) - len(medium)} hafif (<1 ms), "
        f"{len(medium)} orta (1-5 ms), {len(heavy)} ağır (>5 ms) blok başına")
    for ms, name in costs[:10]:
        say(f"  en ağır: {name} {ms:.2f} ms")


def test_airwindows(path: str) -> None:
    """Runs every Airwindows algorithm for 20 blocks. A crash starts a fresh process."""
    blk = tone(1)[:, :BLOCK]
    names = list(airwindows.catalog())
    events: list = []
    ch = None
    failed, costs = [], []
    for name in names:
        if ch is None or ch.disabled or not ch._ready.is_set():
            if ch is not None:
                ch.close()
            events.clear()
            ch = ChainProcess([Slot(path)], sr=SR, on_event=lambda k, i, ev=events: ev.append(k))
            ch.save_state()
            base = ch.slots[0].state
        events.clear()
        ch.set_state(0, airwindows.select(base, name))
        y = ch.process(blk, timeout=5.0)
        if events or not ch._ready.is_set() or not np.isfinite(y).all():
            failed.append(f"{name} olaylar={list(events)}")
            ch.close()
            ch = None
            continue
        costs.append((run_ms(ch, blk), f"Airwindows {name}"))
    if ch is not None:
        ch.close()
    say(f"[Airwindows] {len(names)} algoritma denendi, {len(failed)} sorunlu")
    for f in failed:
        say(f"  sorunlu: {f}")
    report_costs(costs, "Airwindows algoritması")


def time_chain(slots: list[Slot], label: str) -> None:
    ch = ChainProcess(slots, sr=SR)
    x = tone(20)
    ms = []
    for p in range(0, x.shape[1] - BLOCK, BLOCK):
        t0 = time.perf_counter()
        ch.process(x[:, p:p + BLOCK])
        ms.append((time.perf_counter() - t0) * 1000)
    mem = rss_mb(ch.pid)
    ch.close()
    say(f"[{label}] ort {np.mean(ms):.2f} ms, p99 {np.percentile(ms, 99):.2f} ms, "
        f"bütçe {BUDGET_MS:.1f} ms" + (f", bellek {mem:.0f} MB" if mem else ""))


def test_crash(slots: list[Slot]) -> None:
    events = []
    t_start = time.perf_counter()
    ch = ChainProcess(slots, sr=SR,
                      on_event=lambda k, i: events.append((round(time.perf_counter() - t_start, 2), k)))
    x = tone(10)
    dry = wet = 0
    for i in range(x.shape[1] // BLOCK):
        blk = x[:, i * BLOCK:(i + 1) * BLOCK]
        if i == 40:
            os.kill(ch.pid, KILL)
        y = ch.process(blk)
        if i >= 40:
            if np.array_equal(y, blk):
                dry += 1
            else:
                wet += 1
        time.sleep(BUDGET_MS / 1000)
    ch.close()
    say(f"[çökme] efektsiz geçen: {dry} blok (~{dry * BUDGET_MS / 1000:.2f} s), "
        f"sonra efektli: {wet} blok, olaylar: {events}")


def test_parallel(n: int, make) -> None:
    chains = [ChainProcess(make(), sr=SR) for _ in range(n)]
    x = tone(10)
    ms = []
    for p in range(0, x.shape[1] - BLOCK, BLOCK):
        blk = x[:, p:p + BLOCK]
        t0 = time.perf_counter()
        started = [c.begin(blk) for c in chains]
        for c, s in zip(chains, started):
            if s:
                c.end(blk)
        ms.append((time.perf_counter() - t0) * 1000)
    for c in chains:
        c.close()
    p99 = np.percentile(ms, 99)
    say(f"[{n} kanal aynı anda] ort {np.mean(ms):.1f} ms, p99 {p99:.1f} ms, bütçe {BUDGET_MS:.1f} ms: "
        f"{'yetişiyor' if p99 < BUDGET_MS else 'yetişmiyor'} (çekirdek: {os.cpu_count()})")


def main() -> None:
    folder = sys.argv[1]
    report = sys.argv[2] if len(sys.argv) > 2 else "fx_selftest_report.txt"
    import pedalboard
    import platform
    say(f"{platform.platform()} | Python {platform.python_version()} | pedalboard {pedalboard.__version__}")
    bundles = scan(folder)
    if not bundles:
        say("hiç paket taranamadı, test durdu")
        with open(report, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return

    def vocal():
        return [find(bundles, "Parametric Equalizer x8 Stereo"), find(bundles, "Compressor Stereo"),
                find(bundles, "Deesser Stereo"), Slot("builtin:Reverb", {"room_size": 0.5}),
                find(bundles, "Limiter Stereo")]

    def master():
        return [find(bundles, "Multiband Compressor Stereo x8"), find(bundles, "Limiter Stereo")]

    try:
        try:
            vocal()
            has_lsp = True
        except LookupError:
            has_lsp = False
        if has_lsp:
            time_chain(vocal(), "vokal zinciri, 5 efekt")
            time_chain(master(), "master zinciri, 2 efekt")
            test_crash(vocal())
            test_parallel(16, vocal)
        test_each(bundles)
        for path in bundles:
            if os.path.basename(path).startswith("Airwindows Consolidated"):
                test_airwindows(path)
    finally:
        SPARES.close()
        with open(report, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"rapor: {os.path.abspath(report)}")


if __name__ == "__main__":
    main()
