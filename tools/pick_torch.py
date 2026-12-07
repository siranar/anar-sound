"""Print the PyTorch wheel index that fits this machine's NVIDIA GPU."""
import subprocess

BASE = "https://download.pytorch.org/whl/"


def main() -> str:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip().splitlines()
        cap = float(out[0])
    except Exception:
        return BASE + "cpu"
    # CUDA 12.8 builds cover Volta (7.0) up to RTX 50 series (12.0).
    # Older cards (GTX 10 series and earlier) need the CUDA 12.6 builds.
    return BASE + ("cu128" if cap >= 7.0 else "cu126")


if __name__ == "__main__":
    print(main())
