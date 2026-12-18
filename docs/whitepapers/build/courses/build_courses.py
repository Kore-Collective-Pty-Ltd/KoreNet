"""
Build the sovereign-institutional course-material PDF pack for KoreNet
certification programmes.

For every registered Unit (see curriculum.py) and every ARTEFACT type, read
the authored markdown under:

    docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/<artefact>.md

and render a branded A4 PDF to:

    docs/whitepapers/courses_pdf/<programme>/<track-slug>/<level-key>/<artefact>.pdf

The PDF pipeline reuses the existing sovereign white-paper template
(docs/whitepapers/build/template.py) — same crest, wordmark, seal, gold-on-navy
cover, running header/footer, per-page watermark — but with a course-oriented
eyebrow label and classification string derived from the Unit's credential
level and track.

Usage:
    python3 docs/whitepapers/build/courses/build_courses.py
    python3 docs/whitepapers/build/courses/build_courses.py <unit-slug> [...]
    python3 docs/whitepapers/build/courses/build_courses.py --unit <slug> --artefact 02-handbook
"""

from __future__ import annotations

import argparse
import asyncio
import html as _html
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright
from pypdf import PdfReader, PdfWriter

HERE = Path(__file__).resolve().parent
BUILD_DIR = HERE.parent
sys.path.insert(0, str(BUILD_DIR))

from template import (  # type: ignore  # noqa: E402
    CSS,
    COVER_TEMPLATE,
    _asset_uri,
    _split_title,
    build_header_footer,
    extract_title_and_abstract,
    markdown_to_html,
    strip_abstract,
)

from courses.curriculum import ARTEFACTS, UNITS, Unit  # type: ignore  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent  # docs/whitepapers
ASSETS = ROOT / "assets"
COURSES_MD = ROOT / "courses"
COURSES_PDF = ROOT / "courses_pdf"
STAGING = BUILD_DIR / "_courses_staging"


# --------------------------------------------------------------------- metadata
def _artefact_long_name(artefact_id: str) -> str:
    for aid, long_name, _desc in ARTEFACTS:
        if aid == artefact_id:
            return long_name
    raise KeyError(artefact_id)


def _artefact_summary(artefact_id: str) -> str:
    for aid, _long_name, desc in ARTEFACTS:
        if aid == artefact_id:
            return desc
    raise KeyError(artefact_id)


def _unit_dir(unit: Unit, under: Path) -> Path:
    # docs/whitepapers/courses/<programme>/<track-slug>/<level-key>/
    return under / unit.programme / unit.track.slug / unit.level_key


def _md_path(unit: Unit, artefact_id: str) -> Path:
    return _unit_dir(unit, COURSES_MD) / f"{artefact_id}.md"


def _pdf_path(unit: Unit, artefact_id: str) -> Path:
    return _unit_dir(unit, COURSES_PDF) / f"{artefact_id}.pdf"


def _cover_meta(unit: Unit, artefact_id: str) -> dict:
    """Synthesise the per-artefact cover metadata used by the template."""
    artefact_long = _artefact_long_name(artefact_id).upper()
    programme_label = {
        "kore-academy": "KORE ACADEMY",
        "korechain-dlt": "KORECHAIN-DLT",
        "role-family": "ROLE FAMILY",
    }[unit.programme]
    classification = f"{programme_label} · {artefact_long}"
    if unit.level_key == "orientation":
        classification += " · ORIENTATION"
    else:
        lvl = unit.level["name"].upper()
        classification += f" · {lvl}"
    return {
        "name": unit.track.name,
        "tagline": unit.track.tagline,
        "reference": unit.reference,
        "classification": classification,
        "credential": unit.credential_code,
    }


# ------------------------------------------------------------------ html shells
def _cover_html(unit: Unit, artefact_id: str, title: str) -> str:
    import datetime as _dt

    meta = _cover_meta(unit, artefact_id)
    name, sub = _split_title(title, meta["name"])
    subtitle_block = (
        f'<div class="title-sub">{_html.escape(sub.upper())}</div>' if sub else ""
    )
    # Override the eyebrow so the cover reads "KORE NATION COURSE MATERIAL"
    # rather than "KORE NATION WHITE PAPER" and swap the "DATE OF ISSUE" cell
    # for the credential code. We rebuild COVER_TEMPLATE in-place here.
    cover_html = COVER_TEMPLATE.format(
        wordmark=_asset_uri("wordmark.png"),
        crest=_asset_uri("crest.png"),
        seal=_asset_uri("seal.png"),
        title_name=_html.escape(name.upper()),
        subtitle_block=subtitle_block,
        tagline=_html.escape(meta["tagline"]),
        reference=_html.escape(meta["reference"]),
        classification=_html.escape(meta["classification"].upper()),
        date=_html.escape(_dt.date.today().strftime("%B %Y").upper()),
    )
    # Retag the eyebrow + insert credential cell via surgical string replace.
    cover_html = cover_html.replace(
        "KORE NATION WHITE PAPER",
        "KORE NATION · CERTIFICATION COURSE MATERIAL",
        1,
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"/>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet"/>
<style>{CSS}</style>
</head><body>{cover_html}</body></html>"""


def _body_html(
    unit: Unit,
    artefact_id: str,
    title: str,
    abstract: str,
    body_markdown_html: str,
) -> str:
    meta = _cover_meta(unit, artefact_id)
    abstract_paragraphs = [p.strip() for p in abstract.split("\n\n") if p.strip()] or [
        abstract
    ]
    abstract_html = "\n".join(
        f'<p class="abstract-text">{_html.escape(p)}</p>' for p in abstract_paragraphs
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"/>
<title>{_html.escape(title)}</title>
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
      <div class="eyebrow">ABSTRACT · {_html.escape(meta["reference"])} · {_html.escape(meta["credential"])}</div>
      <h1>{_html.escape(title)}</h1>
      <div class="tagline">{_html.escape(meta["tagline"])}</div>
      {abstract_html}
    </section>

    {body_markdown_html}
  </div>
</div>
</body></html>"""


# ----------------------------------------------------------- watermark pipeline
_WATERMARK_PDF_CACHE: Path | None = None


async def _ensure_watermark_pdf(browser) -> Path:
    global _WATERMARK_PDF_CACHE
    if _WATERMARK_PDF_CACHE is not None and _WATERMARK_PDF_CACHE.exists():
        return _WATERMARK_PDF_CACHE
    STAGING.mkdir(parents=True, exist_ok=True)
    wm_uri = (ASSETS / "watermark.png").resolve().as_uri()
    wm_html_path = STAGING / "_watermark.html"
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
    wm_pdf = STAGING / "_watermark.pdf"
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


# ---------------------------------------------------------------- render engine
async def render_artefact(browser, unit: Unit, artefact_id: str) -> Path | None:
    md_path = _md_path(unit, artefact_id)
    if not md_path.exists():
        return None

    md_text = md_path.read_text(encoding="utf-8")
    title, abstract = extract_title_and_abstract(
        md_text, f"{unit.track.name} — {_artefact_long_name(artefact_id)}"
    )
    if not abstract:
        abstract = _artefact_summary(artefact_id)

    body_text = strip_abstract(md_text)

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

    STAGING.mkdir(parents=True, exist_ok=True)
    cover_path = STAGING / f"{unit.slug}-{artefact_id}.cover.html"
    body_path = STAGING / f"{unit.slug}-{artefact_id}.body.html"
    cover_path.write_text(_cover_html(unit, artefact_id, title), encoding="utf-8")
    body_path.write_text(
        _body_html(unit, artefact_id, title, abstract, body_markdown_html),
        encoding="utf-8",
    )

    cover_pdf = STAGING / f"{unit.slug}-{artefact_id}.cover.pdf"
    body_pdf = STAGING / f"{unit.slug}-{artefact_id}.body.pdf"
    pdf_path = _pdf_path(unit, artefact_id)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    # Cover.
    page = await browser.new_page()
    try:
        await page.goto(cover_path.resolve().as_uri(), wait_until="load")
        await page.wait_for_timeout(400)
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

    # Body.
    meta = _cover_meta(unit, artefact_id)
    header_html, footer_html = build_header_footer(meta["name"], meta["reference"])
    page = await browser.new_page()
    try:
        await page.goto(body_path.resolve().as_uri(), wait_until="load")
        await page.wait_for_timeout(400)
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

    # Stamp watermark under each body page + concatenate cover.
    wm_pdf_path = await _ensure_watermark_pdf(browser)
    wm_page = PdfReader(str(wm_pdf_path)).pages[0]

    writer = PdfWriter()
    for p in PdfReader(str(cover_pdf)).pages:
        writer.add_page(p)
    body_reader = PdfReader(str(body_pdf))
    for p in body_reader.pages:
        p.merge_page(wm_page, over=False)
        writer.add_page(p)

    for _attempt in range(5):
        try:
            with open(pdf_path, "wb") as fh:
                writer.write(fh)
            break
        except OSError:
            if _attempt == 4:
                raise
            time.sleep(0.5)

    return pdf_path


# --------------------------------------------------------------------- cli / main
async def _build(unit_slugs: list[str] | None, artefact_ids: list[str] | None) -> None:
    units = [u for u in UNITS if not unit_slugs or u.slug in unit_slugs]
    artefact_list = artefact_ids or [a for a, _, _ in ARTEFACTS]

    rendered = 0
    skipped = 0
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            for unit in units:
                for artefact_id in artefact_list:
                    out = await render_artefact(browser, unit, artefact_id)
                    if out is None:
                        skipped += 1
                        continue
                    rendered += 1
                    print(f"[render] {out.relative_to(ROOT.parent)}")
        finally:
            await browser.close()

    print(f"\nRendered {rendered} PDFs; skipped {skipped} (markdown not present).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "unit_slugs",
        nargs="*",
        help="Optional list of unit slugs; empty = all units.",
    )
    parser.add_argument(
        "--unit",
        action="append",
        default=[],
        help="Alternative way to pass one or more unit slugs.",
    )
    parser.add_argument(
        "--artefact",
        action="append",
        default=[],
        help="Restrict to one or more artefact IDs "
        "(01-syllabus, 02-handbook, 03-lab-runbook, "
        "04-mock-exam, 05-case-scenarios, 06-instructor-guide).",
    )
    args = parser.parse_args(argv)
    unit_slugs = args.unit_slugs + args.unit
    asyncio.run(_build(unit_slugs or None, args.artefact or None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
