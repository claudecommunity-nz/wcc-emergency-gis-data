"""Lets the examples import wcc_gis from the repo root without installing anything.

In your own project you would just drop wcc_gis.py and catalogue.json next to
your code and `import wcc_gis` directly — this shim only exists because the
examples live in a subfolder.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
