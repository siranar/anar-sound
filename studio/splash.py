"""Start-up window, run as its own small process (python -m studio.splash light|dark <language>).

It is a separate process so it can appear at once, before PyTorch and Qt load (which takes several
seconds). The main process writes the step number (1-4) to stdin; 0 or a closed stdin ends it.
The pictures are pre-rendered (tools/make_assets.py), so no fonts are needed here.
"""
from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path

HERE = Path(__file__).parent / "splash"


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("light", "dark") else "light"
    lang = sys.argv[2] if len(sys.argv) > 2 else "tr"
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    import tkinter as tk

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    scale = 2 if root.winfo_fpixels("1i") > 120 else 1
    images = {}
    for step in range(1, 5):
        f = HERE / f"{lang}-{mode}-{step}@{scale}x.png"
        if not f.exists():
            f = HERE / f"en-{mode}-{step}@{scale}x.png"
        if f.exists():
            images[step] = tk.PhotoImage(file=str(f))
    if not images:
        return
    first = images[min(images)]
    w, h = first.width(), first.height()
    x = (root.winfo_screenwidth() - w) // 2
    y = (root.winfo_screenheight() - h) // 2
    root.geometry(f"{w}x{h}+{x}+{y}")
    lbl = tk.Label(root, image=first, borderwidth=0, highlightthickness=0)
    lbl.pack()

    q: queue.Queue = queue.Queue()

    def reader():
        for line in sys.stdin:
            q.put(line.strip())
        q.put("0")

    threading.Thread(target=reader, daemon=True).start()

    def poll():
        try:
            while True:
                msg = q.get_nowait()
                if msg in ("0", ""):
                    root.destroy()
                    return
                step = int(msg) if msg.isdigit() else 0
                if step in images:
                    lbl.configure(image=images[step])
        except queue.Empty:
            pass
        root.after(50, poll)

    root.after(50, poll)
    root.after(120_000, root.destroy)  # never outlive a stuck start
    root.mainloop()


if __name__ == "__main__":
    main()
