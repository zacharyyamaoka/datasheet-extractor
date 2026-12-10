# Run the Sources app

The Sources app is where datasheets enter: add sources, watch the queue, review each source's values beside the
source, publish one reviewed datasheet per product.

<figure markdown>
<video src="../../assets/sources-app.mp4" poster="../../assets/sources-app-review.png" autoplay loop muted playsinline controls width="100%"></video>
<figcaption>The real <code>extract serve</code> (captured 2026-11-05 by <code>tests/sources_journey_media.py</code>): a
PDF and a URL added as one batch, the queue (minutes of capture, conversion and model calls, sped up and labelled
so), then the review: a model mapped to a product, one value edited, one struck, each change in the version log.</figcaption>
</figure>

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
<figure markdown>
![The review tab: the Mean Well LRS-350 datasheet on the left with the clicked value's cell spotlit, its values on the right, the version log below](../assets/sources-app-review.png)
<figcaption>Review, from the same run: the struck RIPPLE &amp; NOISE row is spotlit on page 2 of the PDF (its
<code>table_cell-53</code>), the edited RATED POWER shows what the AI read, and the 8 models the sheet prints wait to
be mapped to your products. Copy as Spec, added since, sits beside Publish.</figcaption>
</figure>

- **Publish:** one datasheet per assigned product, every value still pointing at its source.
- **Prompt:** any source can hand you a prompt to run in another AI agent instead.

With `--products robotparts:/home/bam/robotparts` the product list holds Zach's own parts (`user/parts`, read only,
listed first) as well as the catalogue. The HTTP API, the state on disk and the review rules:
[contract](../explanation/contract.md) §1–§6.
