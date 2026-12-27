"""Run the SeekNote CLI from the repository root without changing the working directory."""

import runpy
import sys
from pathlib import Path


if __name__ == "__main__":
    project = Path(__file__).resolve().parent / "experiment2"
    sys.path.insert(0, str(project))
    runpy.run_path(str(project / "main.py"), run_name="__main__")
