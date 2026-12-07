"""Checks that a .nam model loads into Neural Amp Modeler through the effect host.

usage: python tools/nam_test.py <NeuralAmpModeler.vst3> <model.nam> [cabinet.wav]
"""
import os
import signal
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from studio.fx import nam  # noqa: E402
from studio.fx.host import SPARES, ChainProcess, Slot  # noqa: E402

SR = 48000  # most models are trained at 48 kHz
BLOCK = 2048
KILL = getattr(signal, "SIGKILL", signal.SIGTERM)


def guitar_like(seconds: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    env = np.exp(-3 * (t % 0.5))
    x = 0.2 * env * (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 220 * t))
    return np.stack([x, x]).astype(np.float32)


def run(ch: ChainProcess, x: np.ndarray) -> tuple[np.ndarray, float]:
    out, ms = [], []
    for p in range(0, x.shape[1] - BLOCK + 1, BLOCK):
        t0 = time.perf_counter()
        out.append(ch.process(x[:, p:p + BLOCK], timeout=5.0))
        ms.append((time.perf_counter() - t0) * 1000)
    return np.concatenate(out, axis=1), float(np.mean(ms[2:]))


def rms_db(x: np.ndarray) -> float:
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def main():
    plugin, model = sys.argv[1], os.path.abspath(sys.argv[2])
    ir = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
    events = []
    ch = ChainProcess([Slot(plugin)], sr=SR, on_event=lambda k, i: events.append((k, i)))
    x = guitar_like(4)
    try:
        dry, _ = run(ch, x)
        dry2, _ = run(ch, x)  # the plugin's own processing without a model, for comparison
        ch.save_state()
        t0 = time.perf_counter()
        params = ch.set_state(0, nam.set_files(ch.slots[0].state, model=model, ir=ir))
        print(f"model yüklendi: {time.perf_counter() - t0:.2f} s, parametreler: {list(params or {})[:6]}")
        time.sleep(1.0)  # the plugin swaps the model in on its audio thread
        wet, ms = run(ch, x)
        ch.save_state()
        print(f"durumdaki dosyalar: {nam.paths(ch.slots[0].state)}")
        # An amp model changes the sound far more than two runs without a model differ.
        noise = float(np.sqrt(np.mean((dry2 - dry) ** 2))) + 1e-9
        change = float(np.sqrt(np.mean((wet - dry2) ** 2)))
        print(f"modelsiz seviye {rms_db(dry2):.1f} dB, modelli {rms_db(wet):.1f} dB, "
              f"değişim modelsiz farkın {change / noise:.0f} katı")
        print(f"blok başına {ms:.2f} ms (bütçe {BLOCK / SR * 1000:.1f} ms)")
        loaded = abs(rms_db(wet) - rms_db(dry2)) > 1.0 or change > 10 * noise
        print("model çalışıyor" if loaded else "UYARI: model sesi değiştirmedi, model yüklenmemiş")

        os.kill(ch.pid, KILL)
        ch.process(x[:, :BLOCK])
        for _ in range(100):
            if ch._ready.is_set():
                break
            time.sleep(0.1)
        time.sleep(1.0)
        again, _ = run(ch, x)
        gap = abs(rms_db(again) - rms_db(wet))
        print(f"çökmeden sonra model geri geldi mi: {'evet' if gap < 1.0 else 'hayır'} "
              f"(seviye farkı {gap:.2f} dB)")
        print(f"olaylar: {[k for k, _ in events]}")
    finally:
        ch.close()
        SPARES.close()


if __name__ == "__main__":
    main()
