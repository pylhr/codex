"""Create and describe an isolated virtual environment.

This is a tiny, dependency-free helper used in the "Reproducible Python
Environments" study note. It does not install anything by itself; it creates the
environment and prints the exact activation command for the current platform.

Usage:
    python setup_venv.py [--name .venv] [--python python3]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path


def create_environment(destination: Path, base_python: str | None) -> None:
    if destination.exists():
        print(f"Environment already exists at {destination}")
        return
    print(f"Creating environment at {destination} ...")
    venv.create(destination, with_pip=True)


def activation_hint(destination: Path) -> str:
    if os.name == "nt":
        return f"{destination}\\Scripts\\activate"
    return f"source {destination}/bin/activate"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default=".venv", help="environment directory name")
    parser.add_argument("--path", default=".", help="parent directory for the environment")
    args = parser.parse_args(argv)

    destination = (Path(args.path) / args.name).resolve()
    create_environment(destination, sys.executable)
    print("Activate it with:")
    print(f"  {activation_hint(destination)}")
    print("Then install your dependencies, for example:")
    print("  python -m pip install -r requirements.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
