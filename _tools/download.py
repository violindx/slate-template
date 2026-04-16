"""
Slate Framer - full offline mirror.

Downloads:
  - all 13 HTML pages
  - all .mjs JS chunks (crawled recursively from imports)
  - all .woff2 fonts
  - all images

Rewrites ALL framerusercontent.com URLs to local relative paths so the
site works fully offline (no CDN dependency).

Local layout:
  slate-template/
    index.html
    pricing/index.html   ...
    _cdn/
      js/        <- all .mjs files (flat)
      fonts/     <- all .woff2 files
      images/    <- all images
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import os
import re
import time
import urllib.request
import urllib.parse
from pathlib import Path
from collections import deque

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

BASE_URL = "https://slate.framer.website"
CDN_BASE = "https://framerusercontent.com"

PAGES = [
    "/",
    "/product",
    "/pricing",
    "/blog",
    "/blog/the-best-no-code-platforms-for-2023",
    "/blog/ultimate-guide-to-seo-for-beginners",
    "/blog/why-framer-is-the-best-website-development-platform",
    "/company",
    "/contact",
    "/customer",
    "/customer-single",
    "/log-in",
    "/register",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

OUT_DIR = Path(__file__).parent
JS_DIR = OUT_DIR / "_cdn" / "js"
FONT_DIR = OUT_DIR / "_cdn" / "fonts"
IMG_DIR = OUT_DIR / "_cdn" / "images"

for d in [JS_DIR, FONT_DIR, IMG_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------

def fetch_bytes(url: str, retries: int = 3) -> bytes | None:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1.5)
            else:
                print(f"  [FAIL] {url}: {e}")
                return None


def cdn_filename(url: str) -> str:
    """Stable local filename from a CDN URL (path + query fingerprint)."""
    parsed = urllib.parse.urlparse(url)
    name = parsed.path.split("/")[-1]
    qs = parsed.query[:16] if parsed.query else ""
    safe = re.sub(r"[^a-zA-Z0-9._-]", "_", name + ("_" + qs if qs else ""))
    return safe


# ---------------------------------------------------------------------------
# Asset trackers (url -> local filename, populated as we download)
# ---------------------------------------------------------------------------

js_map: dict[str, str] = {}       # cdn url -> local filename in _cdn/js/
font_map: dict[str, str] = {}     # cdn url -> local filename in _cdn/fonts/
img_map: dict[str, str] = {}      # cdn url -> local filename in _cdn/images/

js_queue: deque[str] = deque()    # js urls still to download


# ---------------------------------------------------------------------------
# URL classification
# ---------------------------------------------------------------------------

def classify_cdn_url(url: str) -> str:
    """Return 'js', 'font', 'image', or 'other'."""
    path = urllib.parse.urlparse(url).path.lower()
    if path.endswith(".mjs") or path.endswith(".js"):
        return "js"
    if path.endswith(".woff2") or path.endswith(".woff") or path.endswith(".ttf"):
        return "font"
    if "/images/" in path or re.search(r"\.(png|jpg|jpeg|gif|svg|webp|avif|ico)$", path):
        return "image"
    return "other"


# ---------------------------------------------------------------------------
# JS crawling
# ---------------------------------------------------------------------------

JS_IMPORT_RE = re.compile(
    r'(?:import\s*[^"\']*|from\s*|import\s*\()'
    r'[\s]*'
    r'["\']'
    r'(https://framerusercontent\.com/[^"\']+\.m?js[^"\']*)'
    r'["\']'
)

def extract_js_imports(source: str) -> list[str]:
    return JS_IMPORT_RE.findall(source)


def download_js(url: str) -> str | None:
    """Download a JS file, queue its imports, return local filename."""
    if url in js_map:
        return js_map[url]

    filename = cdn_filename(url)
    dest = JS_DIR / filename

    data = fetch_bytes(url)
    if data is None:
        return None

    source = data.decode("utf-8", errors="replace")

    # Find and queue any new imports
    imports = extract_js_imports(source)
    for imp_url in imports:
        imp_url_clean = imp_url.split("?")[0] + ("?" + imp_url.split("?")[1] if "?" in imp_url else "")
        if imp_url not in js_map and imp_url not in js_queue:
            js_queue.append(imp_url)

    js_map[url] = filename
    dest.write_bytes(data)  # save raw first; we'll rewrite later
    print(f"  [js ] {filename}  ({len(data)//1024}KB, {len(imports)} imports)")
    return filename


def process_js_queue():
    """Drain the JS download queue."""
    while js_queue:
        url = js_queue.popleft()
        if url not in js_map:
            download_js(url)


# ---------------------------------------------------------------------------
# Font + image download
# ---------------------------------------------------------------------------

def download_font(url: str) -> str | None:
    if url in font_map:
        return font_map[url]
    filename = cdn_filename(url)
    dest = FONT_DIR / filename
    if not dest.exists():
        data = fetch_bytes(url)
        if data is None:
            return None
        dest.write_bytes(data)
        print(f"  [fnt] {filename}")
    font_map[url] = filename
    return filename


def download_image(url: str) -> str | None:
    if url in img_map:
        return img_map[url]
    filename = cdn_filename(url)
    dest = IMG_DIR / filename
    if not dest.exists():
        data = fetch_bytes(url)
        if data is None:
            return None
        dest.write_bytes(data)
        print(f"  [img] {filename}")
    img_map[url] = filename
    return filename


def download_cdn_asset(url: str) -> str | None:
    kind = classify_cdn_url(url)
    if kind == "js":
        if url not in js_map and url not in js_queue:
            js_queue.append(url)
        return None  # will be processed later
    elif kind == "font":
        return download_font(url)
    elif kind == "image":
        return download_image(url)
    return None


# ---------------------------------------------------------------------------
# URL extraction from HTML
# ---------------------------------------------------------------------------

CDN_URL_RE = re.compile(r'https://framerusercontent\.com/[^\s"\')\]]+')

def extract_cdn_urls(text: str) -> list[str]:
    return CDN_URL_RE.findall(text)


# ---------------------------------------------------------------------------
# URL rewriting
# ---------------------------------------------------------------------------

def local_path_for_cdn(url: str, depth: int) -> str | None:
    """
    Return a relative path from an HTML file at `depth` to the local asset.
    depth=0 = root index.html, depth=1 = pricing/index.html, etc.
    """
    kind = classify_cdn_url(url)
    prefix = "../" * depth

    if kind == "js":
        filename = js_map.get(url)
        if filename:
            return f"{prefix}_cdn/js/{filename}"
    elif kind == "font":
        filename = font_map.get(url)
        if filename:
            return f"{prefix}_cdn/fonts/{filename}"
    elif kind == "image":
        filename = img_map.get(url)
        if filename:
            return f"{prefix}_cdn/images/{filename}"
    return None


def rewrite_html(html: str, depth: int) -> str:
    """Replace all CDN URLs in HTML with local relative paths."""
    def replacer(m: re.Match) -> str:
        url = m.group(0)
        local = local_path_for_cdn(url, depth)
        return local if local else url

    return CDN_URL_RE.sub(replacer, html)


def rewrite_js(source: str) -> str:
    """Replace all CDN framerusercontent.com URLs inside a JS file.
    All JS lives in _cdn/js/, so prefix is always '../../'
    But for same-dir JS files, use './' instead.
    """
    def replacer(m: re.Match) -> str:
        url = m.group(0)
        kind = classify_cdn_url(url)
        if kind == "js":
            filename = js_map.get(url)
            if filename:
                return f"./{filename}"
        elif kind == "font":
            filename = font_map.get(url)
            if filename:
                return f"../../_cdn/fonts/{filename}"
        elif kind == "image":
            filename = img_map.get(url)
            if filename:
                return f"../../_cdn/images/{filename}"
        return url

    return CDN_URL_RE.sub(replacer, source)


# ---------------------------------------------------------------------------
# Page processing
# ---------------------------------------------------------------------------

def page_depth(page: str) -> int:
    if page == "/":
        return 0
    return len(page.strip("/").split("/"))


def page_html_path(page: str) -> Path:
    if page == "/":
        return OUT_DIR / "index.html"
    return OUT_DIR / page.strip("/") / "index.html"


raw_pages: dict[str, str] = {}   # page -> raw HTML (before rewrite)


def download_page(page: str):
    url = BASE_URL + page
    print(f"\n  Fetching {url}")
    data = fetch_bytes(url)
    if data is None:
        return
    html = data.decode("utf-8", errors="replace")

    # Collect all CDN URLs and kick off downloads
    cdn_urls = extract_cdn_urls(html)
    for u in set(cdn_urls):
        download_cdn_asset(u)

    raw_pages[page] = html


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print("Slate Framer - full offline mirror")
    print("=" * 60)

    # Phase 1: Download all pages (collect asset URLs)
    print("\n[1/4] Downloading HTML pages...")
    for page in PAGES:
        download_page(page)

    # Phase 2: Process JS queue recursively
    print("\n[2/4] Downloading JS modules (recursive)...")
    process_js_queue()

    # Phase 3: Rewrite JS files (now that all js_map / font_map / img_map are known)
    print("\n[3/4] Rewriting JS files...")
    for url, filename in js_map.items():
        path = JS_DIR / filename
        if path.exists():
            original = path.read_text(encoding="utf-8", errors="replace")
            rewritten = rewrite_js(original)
            if rewritten != original:
                path.write_text(rewritten, encoding="utf-8")
                print(f"  [rw ] {filename}")

    # Phase 4: Rewrite HTML pages and save
    print("\n[4/4] Rewriting HTML pages and saving...")
    for page, html in raw_pages.items():
        depth = page_depth(page)
        rewritten = rewrite_html(html, depth)
        dest = page_html_path(page)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rewritten, encoding="utf-8")
        print(f"  -> {dest.relative_to(OUT_DIR)}")

    # Summary
    print("\n" + "=" * 60)
    print(f"Pages   : {len(raw_pages)}")
    print(f"JS files: {len(js_map)}")
    print(f"Fonts   : {len(font_map)}")
    print(f"Images  : {len(img_map)}")
    print("=" * 60)
    print("Open slate-template/index.html in a browser.")
    print("Should work fully offline.")


if __name__ == "__main__":
    main()
