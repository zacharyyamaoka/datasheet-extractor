# Write a field list

A field list (`fields/<category>.json`, Markdownify CONTRACT §7 `fields.json`) is what to read. The extractor knows
nothing about robot parts; the consumer supplies it. Each entry:

- `key`; `labels` — plain words in English and Chinese, compiled into tolerant patterns (`fields.py`), so you hand
  over words, not regexes; `units`, in order (the first is the SI-nearest);
- `kind` — `number`, `range` or `text` (`integer: true` for counts like pole pairs); `per_model` — true when a
  comparison table prints it once per model;
- `guidance`, `definition` — what the model must check before giving the key; `marks` — signs in a cell that name the
  key (`Φ98*61.7mm` is a diameter).

`fields/actuator.json` is generated from robotparts' Ingestor vocabulary, so both pipelines ask for exactly the same
keys, labels and units:

```bash
uv run python scripts/make_fields.py --robotparts /home/bam/robotparts --out-dir fields
```

robotparts is read, never written.
