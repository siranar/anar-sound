"""Plugin chains run in a child process so a crashing plugin cannot take the app down.

Audio moves through a shared memory block; the pipe carries only short commands.
"""
from __future__ import annotations

import multiprocessing as mp
import os
import threading
import time
from dataclasses import dataclass, field
from multiprocessing import shared_memory

import numpy as np

MAX_CRASHES = 3


@dataclass
class Slot:
    """One effect in a chain. `path` is a .vst3 bundle or "builtin:<ClassName>".
    `name` picks one plugin when a bundle holds several (LSP holds 198)."""
    path: str
    name: str | None = None
    params: dict = field(default_factory=dict)
    state: bytes | None = None
    bypass: bool = False


def _load(slot: Slot):
    import pedalboard
    if slot.path.startswith("builtin:"):
        plugin = getattr(pedalboard, slot.path.split(":", 1)[1])()
    else:
        plugin = pedalboard.load_plugin(plugin_file(slot.path), plugin_name=slot.name)
        if slot.state:
            plugin.preset_data = slot.state
    for name, value in slot.params.items():
        setattr(plugin, name, value)
    return plugin


def plugin_file(path: str) -> str:
    """pedalboard on Windows opens a .vst3 only as a single file. Official installers ship
    bundle folders, so a folder is turned into the plugin binary inside it."""
    path = os.path.abspath(path)
    if os.name == "nt" and os.path.isdir(path):
        inner = os.path.join(path, "Contents", "x86_64-win", os.path.basename(path))
        if os.path.isfile(inner):
            return inner
    return path


def _plain(value):
    """pedalboard wraps parameter values in types that cannot cross a process boundary.
    Some plugins return display text that pedalboard cannot read as a number; that stays text."""
    for kind in (bool, float, str):
        try:
            if isinstance(value, kind):
                return kind(value)
        except (TypeError, ValueError):
            break
    try:
        return str(value)
    except Exception:
        return None


def _params(p) -> dict:
    out = {}
    for k in getattr(p, "parameters", {}):
        try:
            out[k] = _plain(getattr(p, k))
        except (TypeError, ValueError):
            out[k] = None
    return out


def _worker(conn):
    import pedalboard  # noqa: F401  (imported before work arrives, so a spare starts fast)
    msg = conn.recv()
    if msg[0] != "attach":
        return
    _, shm_name, channels, max_frames, sr = msg
    shm = shared_memory.SharedMemory(name=shm_name)
    buf = np.ndarray((channels, max_frames), dtype=np.float32, buffer=shm.buf)
    plugins: list = []
    bypass: list[bool] = []
    mono: list[bool] = []
    carry: list = []
    try:
        while True:
            msg = conn.recv()
            op = msg[0]
            try:
                if op == "quit":
                    conn.send(("ok",))
                    return
                conn.send(_handle(msg, plugins, bypass, mono, carry, buf, channels, sr))
            except Exception as e:  # a Python error is reported; only a dead process counts as a crash
                conn.send(("error", f"{type(e).__name__}: {e}"))
    finally:
        del buf
        shm.close()


def _needs_mono(plugin, channels: int, sr: float) -> bool:
    if channels == 1:
        return False
    try:
        plugin.process(np.zeros((channels, 64), np.float32), sr, reset=True)
        return False
    except ValueError:
        plugin.process(np.zeros((1, 64), np.float32), sr, reset=True)
        return True


def _fit(out: np.ndarray, rest: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """A plugin with look-ahead can return fewer or more frames than it was given.
    Missing frames at the start are silence (that is its latency); extra frames wait for the next block."""
    out = np.concatenate([rest, out], axis=1) if rest.shape[1] else out
    if out.shape[1] < n:
        out = np.concatenate([np.zeros((out.shape[0], n - out.shape[1]), np.float32), out], axis=1)
    return out[:, :n], out[:, n:]


def _handle(msg, plugins, bypass, mono, carry, buf, channels, sr):
    op = msg[0]
    if op == "process":
        n = msg[1]
        audio = np.array(buf[:, :n])
        for i, (plugin, off, one) in enumerate(zip(plugins, bypass, mono)):
            if off:
                continue
            if one:  # a mono plugin on a stereo track gets the sum and feeds both sides
                out = plugin.process(audio.mean(axis=0, keepdims=True), sr, reset=False)
                out = np.repeat(out, channels, axis=0)
            else:
                out = plugin.process(audio, sr, reset=False)
            audio, carry[i] = _fit(out.astype(np.float32, copy=False), carry[i], n)
        buf[:, :n] = audio
        return ("ok",)
    elif op == "load":
        plugins[:] = [_load(s) for s in msg[1]]
        bypass[:] = [s.bypass for s in msg[1]]
        mono[:] = [_needs_mono(p, channels, sr) for p in plugins]
        carry[:] = [np.zeros((channels, 0), np.float32) for _ in plugins]
        for p in plugins:
            p.reset()
        return ("ok", [getattr(p, "latency_samples", 0) or 0 for p in plugins])
    elif op == "set":
        _, index, name, value = msg
        setattr(plugins[index], name, value)
        return ("ok",)
    elif op == "bypass":
        bypass[msg[1]] = bool(msg[2])
        return ("ok",)
    elif op == "set_state":
        _, index, blob = msg
        plugins[index].preset_data = blob
        return ("ok", _params(plugins[index]))
    elif op == "state":
        return ("ok", [getattr(p, "preset_data", None) for p in plugins])
    elif op == "params":
        return ("ok", [_params(p) for p in plugins])
    elif op == "reset":
        for p in plugins:
            p.reset()
        carry[:] = [np.zeros((channels, 0), np.float32) for _ in plugins]
        return ("ok",)
    raise ValueError(f"unknown command {op!r}")


class _Spares:
    """Keeps one worker process started ahead of time. A crashed chain takes it,
    so recovery skips the Python start-up (most of the restart time)."""

    def __init__(self):
        self._ctx = mp.get_context("spawn")
        self._lock = threading.Lock()
        self._spare = None

    def _start(self):
        parent, child = self._ctx.Pipe()
        proc = self._ctx.Process(target=_worker, args=(child,), daemon=True)
        proc.start()
        child.close()
        return proc, parent

    def take(self):
        with self._lock:
            spare, self._spare = self._spare, None
        if spare is None or not spare[0].is_alive():
            spare = self._start()
        threading.Thread(target=self._refill, daemon=True).start()
        return spare

    def _refill(self):
        fresh = self._start()
        with self._lock:
            if self._spare is None:
                self._spare = fresh
                return
        fresh[0].kill()

    def close(self):
        with self._lock:
            spare, self._spare = self._spare, None
        if spare is not None:
            spare[0].kill()


SPARES = _Spares()


class ChainProcess:
    """A plugin chain in its own process. process() never raises: on a crash it returns the input."""

    def __init__(self, slots: list[Slot], sr: float = 44100.0, channels: int = 2,
                 max_frames: int = 8192, on_event=None):
        self.slots = list(slots)
        self.sr = sr
        self.channels = channels
        self.max_frames = max_frames
        self.on_event = on_event or (lambda kind, info: None)
        self.crashes = 0
        self.disabled = False
        self.error: str | None = None
        self._closed = False
        self.latency: list[int] = []
        self._shm = shared_memory.SharedMemory(create=True, size=channels * max_frames * 4)
        self._buf = np.ndarray((channels, max_frames), dtype=np.float32, buffer=self._shm.buf)
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._proc = None
        self._conn = None
        self._spawn()

    # lifecycle

    def _spawn(self) -> None:
        self._proc, self._conn = SPARES.take()
        try:
            self._conn.send(("attach", self._shm.name, self.channels, self.max_frames, self.sr))
        except (OSError, BrokenPipeError):
            self._crashed("start")
            return
        reply = self._call(("load", self.slots), timeout=60.0)
        if reply is None:
            self._crashed("load")
            return
        if reply[0] == "error":  # the plugin refused to load: restarting will not help
            self.disabled = True
            self.error = reply[1]
            self.on_event("failed", {"error": reply[1]})
            return
        self.latency = reply[1]
        self._ready.set()

    def _restart_later(self) -> None:
        def run():
            with self._lock:
                self._kill()
                if not self.disabled and not self._closed:
                    self._spawn()
                    if self._ready.is_set():
                        self.on_event("restored", {"crashes": self.crashes})
        threading.Thread(target=run, daemon=True).start()

    def _kill(self) -> None:
        if self._proc is not None and self._proc.is_alive():
            self._proc.kill()
            self._proc.join(2)
        if self._conn is not None:
            self._conn.close()

    def close(self) -> None:
        self._closed = True
        with self._lock:
            if self._ready.is_set():
                self._call(("quit",), timeout=2.0)
            self._kill()
        del self._buf
        self._shm.close()
        self._shm.unlink()

    # transport

    def _call(self, msg, timeout: float):
        try:
            self._conn.send(msg)
            if not self._conn.poll(timeout):
                return None
            return self._conn.recv()
        except (EOFError, OSError, BrokenPipeError):
            return None

    def _report(self, error: str) -> None:
        """A Python error while processing: the block passes through dry. Reported once per run of errors."""
        if self.error is None:
            self.on_event("error", {"error": error})
        self.error = error

    def _crashed(self, where: str) -> None:
        if self._closed:
            return
        self._ready.clear()
        self.crashes += 1
        if self.crashes >= MAX_CRASHES:
            self.disabled = True
            self.on_event("disabled", {"crashes": self.crashes, "where": where})
            return
        self.on_event("crashed", {"crashes": self.crashes, "where": where})
        self._restart_later()

    def process(self, block: np.ndarray, timeout: float = 0.5) -> np.ndarray:
        """block: float32 (channels, frames). Returns the processed block, or the input unchanged."""
        n = block.shape[1]
        if self.disabled or not self._ready.is_set() or n > self.max_frames:
            return block
        if not self._lock.acquire(blocking=False):
            return block
        try:
            self._buf[:, :n] = block
            reply = self._call(("process", n), timeout)
            if reply is None:
                self._crashed("process")
                return block
            if reply[0] == "error":
                self._report(reply[1])
                return block
            self.error = None
            return np.array(self._buf[:, :n])
        finally:
            self._lock.release()

    def begin(self, block: np.ndarray) -> bool:
        """Starts processing without waiting, so many chains can run on separate cores at once.
        Pair every True with end()."""
        n = block.shape[1]
        if self.disabled or not self._ready.is_set() or n > self.max_frames:
            return False
        if not self._lock.acquire(blocking=False):
            return False
        try:
            self._buf[:, :n] = block
            self._conn.send(("process", n))
        except (OSError, BrokenPipeError):
            self._lock.release()
            self._crashed("process")
            return False
        self._pending = n
        return True

    def end(self, block: np.ndarray, timeout: float = 0.5) -> np.ndarray:
        n = self._pending
        try:
            ok = self._conn.poll(timeout) and self._conn.recv()
        except (EOFError, OSError, BrokenPipeError):
            ok = None
        try:
            if not ok:
                self._crashed("process")
                return block
            if ok[0] == "error":
                self._report(ok[1])
                return block
            self.error = None
            return np.array(self._buf[:, :n])
        finally:
            self._lock.release()

    def command(self, *msg, timeout: float = 5.0):
        with self._lock:
            if not self._ready.is_set():
                return None
            reply = self._call(msg, timeout)
        if reply is None:
            self._crashed(msg[0])
        elif reply[0] == "error":
            self.on_event("error", {"error": reply[1], "command": msg[0]})
            return None
        return reply

    def set_param(self, index: int, name: str, value) -> None:
        self.slots[index].params[name] = value
        self.command("set", index, name, value)

    def set_state(self, index: int, blob: bytes) -> dict | None:
        """Loads a preset blob into one plugin (also how the Airwindows algorithm is picked).
        Returns the plugin's parameters afterwards, since their names can change."""
        self.slots[index].state = blob
        self.slots[index].params.clear()
        reply = self.command("set_state", index, blob)
        return reply[1] if reply else None

    def save_state(self) -> None:
        """Copies each plugin's own preset blob into the slots, so a restart restores it."""
        reply = self.command("state")
        if reply:
            for slot, blob in zip(self.slots, reply[1]):
                if blob:
                    slot.state = blob

    @property
    def pid(self) -> int | None:
        return self._proc.pid if self._proc is not None else None
