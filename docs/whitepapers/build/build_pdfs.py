"""
Build the sovereign-institutional PDF pack for KoreNet module white papers.

Pipeline (per module):
  1. Read markdown paper from docs/whitepapers/<slug>.md
  2. Generate per-module SVG infographic (saved to infographics/<slug>.svg)
  3. Render branded HTML as two documents — cover (_cover_html) and body
     (_body_html, with abstract hero + infographic + content)
  4. Print each to A4 PDF using Playwright headless Chrome
  5. Stamp watermark onto body pages via pypdf and concatenate with cover

Usage:
    python3 docs/whitepapers/build/build_pdfs.py
    python3 docs/whitepapers/build/build_pdfs.py <slug> [<slug> ...]

Outputs:
    docs/whitepapers/pdf/<slug>.pdf
    docs/whitepapers/infographics/<slug>.svg
"""

from __future__ import annotations

import asyncio
import html
import sys
from pathlib import Path

from playwright.async_api import async_playwright
from pypdf import PdfReader, PdfWriter

ASSETS = Path(__file__).resolve().parent.parent / "assets"

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BUILD_DIR))

from infographic import render_infographic  # type: ignore  # noqa: E402
from modules import MODULES as _MODULES_BASE, ORDER as _ORDER_BASE  # type: ignore  # noqa: E402
from content.extras import MODULES_EXTRA, ORDER_EXTRA  # type: ignore  # noqa: E402
from content.extras_b3 import MODULES_B3, ORDER_B3  # type: ignore  # noqa: E402

# Auto-discover parallel-10 worker extras modules so additional workers
# drop in without per-worker edits here. Each worker exposes
# ``MODULES_<SUFFIX>`` + ``ORDER_<SUFFIX>`` from ``content/extras_w<NN>.py``.
import importlib  # type: ignore  # noqa: E402
import pkgutil  # type: ignore  # noqa: E402
import re  # type: ignore  # noqa: E402

import content as _content_pkg  # type: ignore  # noqa: E402

_WORKER_MODULE_PAIRS: list[tuple[str, dict, list]] = []
_worker_re = re.compile(r"^extras_w\d+$")
for _info in pkgutil.iter_modules(_content_pkg.__path__):
    if _worker_re.match(_info.name):
        _mod = importlib.import_module(f"content.{_info.name}")
        _suffix = _info.name.split("_", 1)[1].upper()
        _modules_attr = f"MODULES_{_suffix}"
        _order_attr = f"ORDER_{_suffix}"
        if hasattr(_mod, _modules_attr) and hasattr(_mod, _order_attr):
            _WORKER_MODULE_PAIRS.append(
                (_info.name, getattr(_mod, _modules_attr), getattr(_mod, _order_attr))
            )
_WORKER_MODULE_PAIRS.sort(key=lambda t: t[0])

_named_modules: list[tuple[str, dict]] = [
    ("base", _MODULES_BASE),
    ("extras", MODULES_EXTRA),
    ("extras_b3", MODULES_B3),
    *[(n, m) for n, m, _ in _WORKER_MODULE_PAIRS],
]
_collisions: dict[str, list[str]] = {}
for _i in range(len(_named_modules)):
    for _j in range(_i + 1, len(_named_modules)):
        _overlap = set(_named_modules[_i][1]) & set(_named_modules[_j][1])
        if _overlap:
            _collisions[f"{_named_modules[_i][0]} ∩ {_named_modules[_j][0]}"] = sorted(
                _overlap
            )
if _collisions:
    raise RuntimeError(
        "MODULES dicts collide across sources: "
        + ", ".join(f"{k}={v}" for k, v in sorted(_collisions.items()))
    )

MODULES = {}
for _, _d in _named_modules:
    MODULES.update(_d)

_order_accumulator: list[str] = list(_ORDER_BASE)
_seen: set[str] = set(_order_accumulator)
for _src in [ORDER_EXTRA, ORDER_B3, *[o for _, _, o in _WORKER_MODULE_PAIRS]]:
    for _slug in _src:
        if _slug not in _seen:
            _order_accumulator.append(_slug)
            _seen.add(_slug)
ORDER = _order_accumulator
from template import (  # type: ignore  # noqa: E402
    build_header_footer,
    extract_title_and_abstract,
    markdown_to_html,
    strip_abstract,
)


def _cover_html(meta: dict, title: str) -> str:
    """Render only the branded cover page (no running header/footer)."""
    from template import CSS, COVER_TEMPLATE, _asset_uri, _split_title  # type: ignore
    import datetime as _dt

    name, sub = _split_title(title, meta["name"])
    # html.escape() every field that lands in an HTML context so the template
    # stays well-formed even if a future paper ever contains <, >, or & in its
    # title, subtitle, tagline, reference, or classification.
    subtitle_block = (
        f'<div class="title-sub">{html.escape(sub.upper())}</div>' if sub else ""
    )
    cover = COVER_TEMPLATE.format(
        wordmark=_asset_uri("wordmark.png"),
        crest=_asset_uri("crest.png"),
        seal=_asset_uri("seal.png"),
        title_name=html.escape(name.upper()),
        subtitle_block=subtitle_block,
        tagline=html.escape(meta["tagline"]),
        reference=html.escape(meta["reference"]),
        classification=html.escape(meta["classification"].upper()),
        date=html.escape(_dt.date.today().strftime("%B %Y").upper()),
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"/>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet"/>
<style>{CSS}</style>
</head><body>{cover}</body></html>"""


def _body_html(
    meta: dict, title: str, abstract: str, body_markdown_html: str, svg: str
) -> str:
    """Render only the body portion (abstract hero + infographic + content).
    No cover — this document carries running header/footer via Chrome print."""
    from template import CSS, _asset_uri  # type: ignore

    abstract_paragraphs = [p.strip() for p in abstract.split("\n\n") if p.strip()] or [
        abstract
    ]
    abstract_html = "\n".join(
        f'<p class="abstract-text">{html.escape(p)}</p>' for p in abstract_paragraphs
    )
    # Watermark is composited onto each body page by pypdf inside render_one()
    # (see the PdfReader/PdfWriter + merge_page(over=False) block below) — Chrome
    # ignores `background-image` inside an @page rule, so we don't set one here.
    # The running header/footer are injected by Chrome's print API.
    return f"""<!doctype html>
<html><head><meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"/>
<style>{CSS}</style>
<style>
@page {{
  size: A4;
  margin: 32mm 18mm 26mm 18mm;
}}
html, body {{ background: transparent; }}
.body {{ page: auto; background: transparent; }}
.watermark {{ display: none; }}
</style>
</head><body>
<div class="body">
  <div class="content">
    <section class="abstract-hero">
      <div class="eyebrow">ABSTRACT · {html.escape(meta["reference"])}</div>
      <h1>{html.escape(title)}</h1>
      <div class="tagline">{html.escape(meta["tagline"])}</div>
      {abstract_html}
    </section>

    <section class="infographic-section">
      {svg}
      <div class="caption">FIGURE 1 — {html.escape(meta["name"].upper())} SOVEREIGN ARCHITECTURE</div>
    </section>

    {body_markdown_html}
  </div>
</div>
</body></html>"""


_WATERMARK_PDF_CACHE: Path | None = None


async def _ensure_watermark_pdf(browser) -> Path:
    """Render a single A4 page containing only the faded seal watermark,
    used to stamp each body page."""
    global _WATERMARK_PDF_CACHE
    if _WATERMARK_PDF_CACHE is not None and _WATERMARK_PDF_CACHE.exists():
        return _WATERMARK_PDF_CACHE
    staging = ROOT / "build" / "_staging"
    staging.mkdir(parents=True, exist_ok=True)
    wm_uri = (ASSETS / "watermark.png").resolve().as_uri()
    wm_html_path = staging / "_watermark.html"
    wm_html_path.write_text(
        f"""<!doctype html><html><head><meta charset='utf-8'/>
<style>
@page {{ size: A4; margin: 0; }}
html, body {{ margin:0; padding:0; width:210mm; height:297mm; background:transparent; }}
.wrap {{ position:relative; width:210mm; height:297mm; }}
img {{
  position:absolute; left:50%; top:50%;
  transform: translate(-50%, -50%);
  width: 140mm; height:auto;
  opacity: 0.18;
}}
</style></head><body><div class='wrap'><img src='{wm_uri}'/></div></body></html>""",
        encoding="utf-8",
    )
    wm_pdf = staging / "_watermark.pdf"
    page = await browser.new_page()
    try:
        await page.goto(wm_html_path.resolve().as_uri(), wait_until="networkidle")
        await page.emulate_media(media="print")
        await page.pdf(
            path=str(wm_pdf),
            format="A4",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
    finally:
        await page.close()
    _WATERMARK_PDF_CACHE = wm_pdf
    return wm_pdf


async def render_one(browser, slug: str) -> Path:
    meta = MODULES[slug]
    md_path = ROOT / f"{slug}.md"
    if not md_path.exists():
        raise FileNotFoundError(md_path)
    md_text = md_path.read_text(encoding="utf-8")

    title, abstract = extract_title_and_abstract(md_text, meta["name"])
    if not abstract:
        abstract = meta["tagline"]

    svg = render_infographic(slug, meta)
    infographic_path = ROOT / "infographics" / f"{slug}.svg"
    infographic_path.parent.mkdir(parents=True, exist_ok=True)
    infographic_path.write_text(svg, encoding="utf-8")

    body_text = strip_abstract(md_text)
    # Resolve relative image paths (e.g. assets/heroes/<slug>.png embedded in
    # the markdown) to absolute file:// URIs so Playwright can load them from
    # the staging HTML location.
    import re as _re

    def _resolve_img(m: "_re.Match[str]") -> str:
        alt, path = m.group(1), m.group(2).strip()
        if path.startswith(("http://", "https://", "file://", "data:")):
            return m.group(0)
        abs_path = (ROOT / path).resolve()
        if abs_path.exists():
            return f"![{alt}]({abs_path.as_uri()})"
        return m.group(0)

    body_text = _re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _resolve_img, body_text)
    body_markdown_html = markdown_to_html(body_text)

    staging = ROOT / "build" / "_staging"
    staging.mkdir(parents=True, exist_ok=True)
    cover_path = staging / f"{slug}.cover.html"
    body_path = staging / f"{slug}.body.html"
    cover_path.write_text(_cover_html(meta, title), encoding="utf-8")
    body_path.write_text(
        _body_html(meta, title, abstract, body_markdown_html, svg), encoding="utf-8"
    )

    cover_pdf = staging / f"{slug}.cover.pdf"
    body_pdf = staging / f"{slug}.body.pdf"
    pdf_path = ROOT / "pdf" / f"{slug}.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    # Render cover — no header/footer, edge-to-edge.
    page = await browser.new_page()
    try:
        await page.goto(cover_path.resolve().as_uri(), wait_until="networkidle")
        await page.wait_for_timeout(500)
        await page.emulate_media(media="print")
        await page.pdf(
            path=str(cover_pdf),
            format="A4",
            print_background=True,
            prefer_css_page_size=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
    finally:
        await page.close()

    # Render body — with running header/footer on every page.
    header_html, footer_html = build_header_footer(meta["name"], meta["reference"])
    page = await browser.new_page()
    try:
        await page.goto(body_path.resolve().as_uri(), wait_until="networkidle")
        await page.wait_for_timeout(500)
        await page.emulate_media(media="print")
        await page.pdf(
            path=str(body_pdf),
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template=header_html,
            footer_template=footer_html,
            margin={"top": "32mm", "right": "0", "bottom": "26mm", "left": "0"},
        )
    finally:
        await page.close()

    # Stamp seal watermark onto each body page (underlay).
    wm_pdf_path = await _ensure_watermark_pdf(browser)
    wm_page = PdfReader(str(wm_pdf_path)).pages[0]

    writer = PdfWriter()
    # Cover: no watermark (cover has its own seal + navy background).
    for p in PdfReader(str(cover_pdf)).pages:
        writer.add_page(p)
    # Body pages: merge_page merges the watermark ON TOP, which is visually
    # fine because the watermark is mostly-transparent. For underlay use
    # merge_page(over=False) available in recent pypdf (>=3.0).
    body_reader = PdfReader(str(body_pdf))
    for p in body_reader.pages:
        try:
            p.merge_page(wm_page, over=False)
        except TypeError:
            # Older pypdf: fall back to overlay (watermark on top).
            p.merge_page(wm_page)
        writer.add_page(p)
    with open(pdf_path, "wb") as fh:
        writer.write(fh)
    return pdf_path


async def main(slugs: list[str]) -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            args=["--no-sandbox", "--font-render-hinting=medium"]
        )
        try:
            for slug in slugs:
                print(f"[build] {slug} ...", flush=True)
                pdf = await render_one(browser, slug)
                size = pdf.stat().st_size
                print(
                    f"[build] {slug} -> {pdf.relative_to(ROOT.parent.parent)} ({size/1024:.1f} KB)",
                    flush=True,
                )
        finally:
            await browser.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    targets = args if args else list(ORDER)
    asyncio.run(main(targets))
