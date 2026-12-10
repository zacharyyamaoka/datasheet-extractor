# Run the Sources app

The Sources app is where datasheets enter: add sources, watch the queue, review each source's values beside the
source, publish one reviewed datasheet per product.

```bash
uv run extract serve --port 0 [--home DIR] [--products robotparts:/home/bam/robotparts | file:DIR/products.json]
```

It serves on 127.0.0.1, prints the URL and opens no window. State lives in `--home` (default
`$DATASHEET_EXTRACTOR_HOME` or `~/.local/share/datasheet-extractor/`), never in the checkout.

- **Add:** drop any number of files and URLs, pick the products and the category (a category with no
  `fields/<category>.json` runs open mode: every specification the source states). One upload is one batch.
- **Queue:** `added → captured → converted → extracted → published`, or `failed` with its error.
- **Review:** the source on the left (the [source-highlighter](https://github.com/zacharyyamaoka/source-highlighter)
  module, vendored), its values on the right; click a row and its words light up. Edit in place, `x` strikes,
  `a` adds, `p` assigns products; untouched means accepted.
- **Publish:** one datasheet per assigned product, every value still pointing at its source.
- **Prompt:** any source can hand you a prompt to run in another AI agent instead.

With `--products robotparts:/home/bam/robotparts` the product list holds Zach's own parts (`user/parts`, read only,
listed first) as well as the catalogue. The HTTP API, the state on disk and the review rules:
[contract](../explanation/contract.md) §1–§6.
