# Run the bridge demo

The bridge, end to end on recorded bundles, no model call: each case's recorded Option 1 reply goes through today's
checker, into a scratch Sources home, out through Copy as Spec's own code path (`App.as_spec`); the source file is
printed, saved beside its raw file and loaded with robot_models; then every `where` box is drawn on its page render
and checked against the PDF's own text layer (or, for an image, its twin PDF; for a scanned sheet, the page's ink).

```mermaid
flowchart LR
  rec["recorded Option 1 reply"] --> chk["today's checker"] --> home["scratch Sources home"] --> spec["Copy as Spec (App.as_spec)"]
  spec --> file(["source file, saved beside its raw file"])
  file --> load["loaded with robot_models"]
  file --> draw["every where drawn on its page<br/>and checked against the text layer"]
```

```bash
uv run python scripts/bridge_demo.py --out DIR [--shots DIR]
```

Where robot_models is not importable the load step says so and the rest runs. Cases: the synthetic KM45-10 spec table as a PDF and as an
image, the KM60-6 spec list as an image, a prose paragraph (`tests/fixtures/bundles/`), and, when this machine still
has the 2026-10-29 eval cache, DEEP Robotics' real J60 Joint PDF (its crops stay local, never committed).
