"""`python -m datasheet_extractor.fields [name]`: a field list as fields.json text on stdout (default `actuator`).

    uv run python -m datasheet_extractor.fields actuator > fields/actuator.json
"""

import importlib
import sys

from . import to_json

name = sys.argv[1] if len(sys.argv) > 1 else "actuator"
sys.stdout.write(to_json(getattr(importlib.import_module(f"{__package__}.{name}"), name.upper())))
