"""Datasheet Extractor: a source and a field list in, checked values out (Markdownify CONTRACT §7), and the
robotparts source file they make (`extract_datasheet`)."""

TOOL = "datasheet-extractor"
VERSION = "0.3.0"

# WHY after TOOL / VERSION: values.py imports them from here, and datasheet.py imports values.py.
from .compare import Comparison, compare_datasheets  # noqa: E402
from .datasheet import ExtractedDatasheet, extract_datasheet  # noqa: E402

__all__ = ["TOOL", "VERSION", "Comparison", "ExtractedDatasheet", "compare_datasheets", "extract_datasheet"]
