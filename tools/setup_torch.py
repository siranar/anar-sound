"""Install the PyTorch build that matches this GPU and pin it (used by install.bat)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio.components import ensure_torch  # noqa: E402

if __name__ == "__main__":
    ensure_torch(lambda m: print("        " + m))
