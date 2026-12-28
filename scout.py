"""Kurulum gerektirmeyen başlatıcı: ilk çalıştırmada .venv oluşturup paketleri kurar, sonra komutu çalıştırır.

    python3 scout.py search "surface EMG"

API anahtarı gerekmez. Yalnızca Python 3.11+ ister (yoksa uv ile indirir).
"""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STAMP = VENV / ".dataset-scout"


def run(*command) -> None:
    # Kurulum çıktısı stderr'e gider; stdout yalnızca komutun sonucudur.
    result = subprocess.run([str(c) for c in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        sys.exit(f"Kurulum başarısız: {' '.join(map(str, command))}\n{result.stdout[-2000:]}")


def install(stamp: str) -> None:
    print("· ilk kurulum yapılıyor (.venv)", file=sys.stderr, flush=True)
    uv = shutil.which("uv")
    if uv:
        run(uv, "venv", "--clear", "--python", ">=3.11", VENV)
        run(uv, "pip", "install", "--python", PYTHON, "-e", ROOT)
    elif sys.version_info >= (3, 11):
        run(sys.executable, "-m", "venv", "--clear", VENV)
        run(PYTHON, "-m", "pip", "install", "--disable-pip-version-check", "-e", ROOT)
    else:
        sys.exit("Python 3.11 veya üstü gerekiyor (https://www.python.org/downloads/) ya da uv (https://docs.astral.sh/uv/).")
    STAMP.write_text(stamp)


def main() -> int:
    stamp = hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()
    if not (PYTHON.exists() and STAMP.exists() and STAMP.read_text() == stamp):
        install(stamp)
    env = os.environ | {"PYTHONUTF8": "1"}
    return subprocess.run([str(PYTHON), "-m", "dataset_scout.cli", *sys.argv[1:]], cwd=ROOT, env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
