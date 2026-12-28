#!/usr/bin/env python3
"""Stage only approved public Garnished assets for Cloudflare Workers."""
from pathlib import Path
import html
import re
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
dist = root / "dist"
required = [
    "index.html",
    "404.html",
    "_headers",
    "manifest.webmanifest",
    "assets/garnished-logo.svg",
    "assets/garnished-circle-transparent.png",
    "assets/garnished-invoice-pdf.mjs",
    "assets/garnished-home-icon.jpg",
    "assets/garnished-favicon.ico",
    "assets/fonts/libre-baskerville-400.woff2",
    "assets/fonts/montserrat-var.woff2",
    "assets/fonts/LICENSE.txt",
    "assets/food-smoked-ribs.jpg",
    "assets/food-pulled-pork.jpg",
    "assets/food-smoked-wings.jpg",
    "assets/food-seafood-tray.jpg",
    "assets/food-hot-buffet.jpg",
    "assets/food-party-board.jpg",
    "assets/food-grazing-table.jpg",
    "assets/justin-buffet.jpg",
    "assets/fonts/cormorant-300.woff2",
    "assets/fonts/cormorant-400-italic.woff2",
    "assets/fonts/cormorant-400.woff2",
    "assets/public/grazing-table-360.webp",
    "assets/public/grazing-table-576.webp",
    "assets/public/greens-left-s.webp",
    "assets/public/greens-left.webp",
    "assets/public/greens-right-s.webp",
    "assets/public/greens-right.webp",
    "assets/public/greens-sprig.webp",
    "assets/public/hero-board-360.webp",
    "assets/public/hero-board-524.webp",
    "assets/public/hero-sliders-300.webp",
    "assets/public/hot-buffet-360.webp",
    "assets/public/hot-buffet-576.webp",
    "assets/public/justin-480.webp",
    "assets/public/justin-960.webp",
    "assets/public/party-board-360.webp",
    "assets/public/party-board-576.webp",
    "assets/public/pulled-pork-360.webp",
    "assets/public/pulled-pork-576.webp",
    "assets/public/seafood-tray-360.webp",
    "assets/public/seafood-tray-576.webp",
    "assets/public/smoked-ribs-360.webp",
    "assets/public/smoked-ribs-576.webp",
    "assets/public/smoked-wings-360.webp",
    "assets/public/smoked-wings-576.webp",
    "assets/pay-venmo.png",
    "assets/pay-cashapp.png",
    "assets/pay-zelle.png",
]
if dist.exists():
    shutil.rmtree(dist)
for rel in required:
    source = root / rel
    if not source.is_file():
        raise SystemExit(f"Missing public asset: {rel}")
    target = dist / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)

source_html = (dist / "index.html").read_text(encoding="utf-8")
version = re.search(r'<meta name="garnished-build" content="([^"]+)"', source_html)
if not version:
    raise SystemExit("Missing Garnished build marker in index.html")
if 'create_garnished_invoice_with_items' not in source_html:
    raise SystemExit("Invoice save flow missing from build")
sha = subprocess.check_output(["git", "rev-parse", "--short=8", "HEAD"], cwd=root, text=True).strip()
updated = version.group(1) + "+" + sha
source_html = source_html.replace(
    f'<meta name="garnished-build" content="{version.group(1)}"',
    f'<meta name="garnished-build" content="{updated}"', 1
).replace(
    f"const GARNISHED_BUILD='{version.group(1)}'",
    f"const GARNISHED_BUILD='{updated}'", 1
)
(dist / "index.html").write_text(source_html, encoding="utf-8")
# The app shows the request form at /contact. Every other unknown address gets 404.html.
(dist / "contact.html").write_text(source_html, encoding="utf-8")
print(f"Garnished build {updated}; staged {len(required)} public files")
for rel in required:
    assert (dist / rel).is_file()
assert not (dist / "supabase").exists()
assert not any(dist.rglob("*.zip"))
