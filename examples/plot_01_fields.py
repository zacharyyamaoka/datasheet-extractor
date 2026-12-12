"""
01 · A field list
=================

What to read is a list of `Field`s you import, not a file you open. Each names a key, the words a sheet may print it
under — in any language or spelling ("peak torque", "Max. torque", "峰值扭矩") — its units and its kind.
`ACTUATOR` is the list for robot actuators; `fields.json` is only the interchange form for tools that are not Python.
"""

from pathlib import Path

from PIL import Image
from source_capture import Source

from datasheet_extractor import show
from datasheet_extractor.fields import ACTUATOR, Field, label_found

print(len(ACTUATOR), "fields:", ", ".join(field.key for field in ACTUATOR))
print(ACTUATOR[0])

# %%
# Your own list is a few lines of Python. A label matches whatever the case, spacing or hyphens, and a Latin label
# only at the start of a word.
PSU = (Field("rated_power", ["rated power", "output power", "额定功率"], units=["W"]),
       Field("efficiency", ["efficiency", "效率"], units=["%"]))
for text in ("额定功率 Rated Power: 350W", "OUTPUT-POWER 350 W", "Power 350 W"):
    print(f"{text!r:<28} names rated_power: {label_found(PSU[0], text)}")

# %%
# The actuator list's labels, found on a real sheet: every place one is printed, boxed by source-highlighter.
CASE = Path("../tests/fixtures/bundles/12-full-datasheet-pdf")      # run from examples/, as the gallery does
labels = show.labels(Source.from_file(CASE / "source.pdf"), ACTUATOR, CASE, "box")

# %%
# The picture above as a PIL image (the PNG the gallery shows, cropped to its marks): its size in pixels.
page: Image.Image = show.image(labels)
print(page.size)
