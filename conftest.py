"""Ensures the repo root is always importable, regardless of how pytest is
invoked (e.g. `pytest`, `python -m pytest`, or from a different cwd)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
