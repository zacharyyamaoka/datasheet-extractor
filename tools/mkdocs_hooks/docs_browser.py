"""MkDocs hook: make sure the headless browser the gallery draws with is there before the examples run.

examples/plot_04_a_web_page.py draws a saved web page, which source-highlighter lays out with Playwright's headless
browser. `playwright install` is a no-op when this Playwright's build is already in its cache.

WHY a hook, not a step in .github/workflows/docs.yml (2026-12-12): that file is package_template's, byte for byte
(package-standard PS102). The install step lived there once, adopting the template dropped it, and the docs build went
red. Only this package needs the browser, so this package's own docs build fetches it.
"""

from __future__ import annotations

import subprocess
import sys

from mkdocs.exceptions import PluginError

INSTALL = [sys.executable, "-m", "playwright", "install", "chromium-headless-shell"]


def on_startup(command, dirty, **kwargs):
    """Before every other event, so also before mkdocs-gallery runs the examples (its on_pre_build)."""
    done = subprocess.run(INSTALL, capture_output=True, text=True)
    if done.returncode:
        raise PluginError(f"docs_browser: `{' '.join(INSTALL[1:])}` failed:\n{done.stdout}{done.stderr}")
