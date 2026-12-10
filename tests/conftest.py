"""Make robotparts importable for the tests that load an emitted source file with `robotparts.datasheet`.

The extractor itself never imports robotparts: it only writes the text of a `sources/<name>.py`. Its tests load that
text back with robotparts' own loader, so they need robotparts on sys.path. robotparts is not a pip dependency (it is
a private checkout), so: `$ROBOTPARTS_PYTHON`, else /home/bam/robotparts/python. Tests that need it skip or fail
loudly when neither exists.
WHY here (2026-12-10): the free-form Datasheet change removed this lookup from src/ (spec.py's ROBOTPARTS_PYTHON),
where it was only ever needed by tests; a plain `uv run pytest` then could not find robotparts.
"""
from __future__ import annotations

import os
import pathlib
import sys

ROBOTPARTS_PYTHON = pathlib.Path(os.environ.get("ROBOTPARTS_PYTHON", "/home/bam/robotparts/python"))
if ROBOTPARTS_PYTHON.is_dir() and str(ROBOTPARTS_PYTHON) not in sys.path:
    sys.path.append(str(ROBOTPARTS_PYTHON))
