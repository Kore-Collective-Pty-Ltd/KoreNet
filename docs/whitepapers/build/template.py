"""
Sovereign-institutional HTML/CSS template for KoreNet white papers.

Rendered for each module and then printed to A4 PDF by Playwright headless
Chrome. The template embeds:
  - cover page with Kore Nation crest, wordmark and seal
  - per-paper infographic as inlined SVG
  - running header (crest icon + module + reference)
  - running footer (seal icon + entity + page number)
  - faded seal watermark centred on every content page
  - sovereign typography (Cinzel / Playfair Display for titles,
    Source Serif Pro / Georgia for body)
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import markdown as md

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _asset_uri(name: str) -> str:
    return (ASSETS_DIR / name).resolve().as_uri()


def markdown_to_html(text: str) -> str:
    # Strip the H1 (it becomes the cover) and render the rest.
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
        # drop any leading blank lines that remain after the H1
        while lines and not lines[0].strip():
            lines.pop(0)
    body_md = "\n".join(lines)
    # Local name avoids shadowing the module-level `html` import (used by
    # build_header_footer() below for html.escape()) within this function's
    # scope.
    rendered = md.markdown(
        body_md, extensions=["tables", "fenced_code", "toc", "attr_list", "sane_lists"]
    )
    return _wrap_sections(rendered)


def _wrap_sections(rendered_html: str) -> str:
    """Wrap each H2-delimited block in a .paper-section container so the
    print engine tries to keep the section on a single page (break-inside:
    avoid). Sections that exceed one page overflow naturally; that is the
    intended "where possible" behaviour. H3 sub-sections inside are wrapped
    in .paper-subsection for finer-grained cohesion — h3 + its immediate
    following paragraph / list / table will stay glued together where the
    engine can satisfy it.
    """
    # Split at H2 boundaries, preserving the H2 tag with its trailing block.
    parts = re.split(r"(?=<h2[\s>])", rendered_html)
    out: list[str] = []
    for part in parts:
        if not part.strip():
            continue
        if not part.lstrip().startswith("<h2"):
            # Preamble (anything before the first h2) — leave as-is.
            out.append(part)
            continue
        wrapped = _wrap_subsections(part)
        out.append(f'<section class="paper-section">{wrapped}</section>')
    return "".join(out)


def _wrap_subsections(section_html: str) -> str:
    """Within a section, wrap h3-delimited blocks in .paper-subsection so
    each sub-heading stays attached to at least its first content block."""
    # Find the end of the opening h2 so we don't wrap the h2 itself.
    h2_match = re.match(r"(?is)\s*<h2[^>]*>.*?</h2>\s*", section_html)
    if not h2_match:
        return section_html
    head = section_html[: h2_match.end()]
    tail = section_html[h2_match.end() :]
    if "<h3" not in tail:
        return head + tail
    parts = re.split(r"(?=<h3[\s>])", tail)
    out: list[str] = [head]
    for part in parts:
        if not part.strip():
            continue
        if part.lstrip().startswith("<h3"):
            out.append(f'<div class="paper-subsection">{part}</div>')
        else:
            out.append(part)
    return "".join(out)


def extract_title_and_abstract(text: str, fallback_name: str) -> tuple[str, str]:
    # First H1 is the title; first paragraph under the abstract heading is
    # picked up as the hero abstract. Support "## Abstract", "## 1. Abstract"
    # and any numbered variant.
    lines = text.splitlines()
    title = fallback_name
    if lines and lines[0].startswith("# "):
        # strict prefix strip — lstrip("# ") would treat "# " as a char set and
        # accidentally eat additional leading "#" / space characters.
        title = lines[0].removeprefix("# ").strip()
    abstract = ""
    m = re.search(r"^##\s+(?:\d+\.\s+)?Abstract\s*$", text, flags=re.MULTILINE)
    if m:
        start = m.end()
        rest = text[start:]
        nxt = re.search(r"^##\s+", rest, flags=re.MULTILINE)
        block = rest[: nxt.start()] if nxt else rest
        # Keep paragraphs separate; merge lines within a paragraph.
        paragraphs: list[str] = []
        buf: list[str] = []
        for line in block.splitlines():
            if line.strip():
                buf.append(line.strip())
            else:
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
        if buf:
            paragraphs.append(" ".join(buf))
        abstract = "\n\n".join(paragraphs).strip()
        # Strip the abstract out of the body so it doesn't render twice —
        # the hero block is the canonical presentation.
    return title, abstract


def strip_abstract(text: str) -> str:
    """Remove the `## … Abstract` section (it's promoted to the hero block)."""
    pattern = re.compile(
        r"^##\s+(?:\d+\.\s+)?Abstract\s*$.*?(?=^##\s+|\Z)",
        flags=re.MULTILINE | re.DOTALL,
    )
    return pattern.sub("", text, count=1)


CSS = r"""
@page { size: A4; }
@page cover { size: A4; margin: 0; }
@page content { size: A4; margin: 32mm 18mm 26mm 18mm; }

:root {
  --navy-deep:#061633;
  --navy:#0a2250;
  --navy-mid:#12306a;
  --gold-dark:#8c6a1d;
  --gold:#c8a24c;
  --gold-light:#eccb6c;
  --ivory:#f7f0d8;
  --paper:#fbf9f2;
  --ink:#14213d;
  --muted:#4a5678;
}

* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #ffffff; color: var(--ink); }
body {
  font-family: 'Source Serif Pro', 'EB Garamond', Georgia, 'Times New Roman', serif;
  font-size: 10.5pt;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}

h1,h2,h3,h4 {
  font-family: 'Cinzel', 'Playfair Display', 'EB Garamond', Georgia, serif;
  color: var(--navy-deep);
  letter-spacing: 0.04em;
  font-weight: 700;
  margin-top: 0;
}

/* ========================================================== Cover Page === */
.cover {
  position: relative;
  page: cover;
  page-break-after: always;
  break-after: page;
  width: 210mm;
  height: 297mm;
  color: var(--ivory);
  overflow: hidden;
  background:
    radial-gradient(ellipse at 50% 18%, rgba(200,162,76,0.22) 0%, rgba(10,34,80,0) 55%),
    linear-gradient(180deg, var(--navy-mid) 0%, var(--navy) 42%, var(--navy-deep) 100%);
}
.cover::before {
  content: "";
  position: absolute; inset: 10mm;
  border: 1.2pt solid var(--gold);
  pointer-events: none;
}
.cover::after {
  content: "";
  position: absolute; inset: 12mm;
  border: 0.3pt solid var(--gold-light);
  opacity: 0.55;
  pointer-events: none;
}
.cover .corners span {
  position: absolute; width: 6mm; height: 6mm; border: 1.2pt solid var(--gold);
}
.cover .corners .tl { top: 8mm;  left: 8mm;  border-right: none; border-bottom: none; }
.cover .corners .tr { top: 8mm;  right: 8mm; border-left:  none; border-bottom: none; }
.cover .corners .bl { bottom: 8mm; left: 8mm;  border-right: none; border-top: none; }
.cover .corners .br { bottom: 8mm; right: 8mm; border-left:  none; border-top: none; }

.cover .wordmark {
  position: absolute;
  top: 20mm; left: 0; right: 0;
  text-align: center;
}
.cover .wordmark img { height: 20mm; }
.cover .wordmark .sub {
  font-family: 'Cinzel', serif;
  font-size: 9.5pt;
  letter-spacing: 0.45em;
  color: var(--gold-light);
  margin-top: 2mm;
}

.cover .crest {
  position: absolute;
  top: 52mm; left: 0; right: 0;
  text-align: center;
}
.cover .crest img { height: 74mm; }

.cover .title-block {
  position: absolute;
  bottom: 82mm; left: 18mm; right: 18mm;
  text-align: center;
}
.cover .title-name {
  font-family: 'Cinzel', 'Playfair Display', serif;
  color: var(--ivory);
  font-weight: 700;
  font-size: 30pt;
  letter-spacing: 0.22em;
  margin: 0 0 4mm 0;
  text-transform: uppercase;
}
.cover .title-sub {
  font-family: 'Cinzel', 'Playfair Display', serif;
  color: var(--ivory);
  font-weight: 500;
  font-size: 15pt;
  letter-spacing: 0.08em;
  line-height: 1.25;
  margin: 0 auto 4mm auto;
  max-width: 160mm;
  text-transform: uppercase;
  opacity: 0.95;
}
.cover .eyebrow {
  font-family: 'Cinzel', serif;
  color: var(--gold);
  letter-spacing: 0.55em;
  font-size: 10pt;
  margin-bottom: 6mm;
}
.cover .title {
  font-family: 'Cinzel', 'Playfair Display', serif;
  color: var(--ivory);
  font-weight: 700;
  font-size: 26pt;
  letter-spacing: 0.10em;
  line-height: 1.14;
  margin: 0 0 5mm 0;
  text-transform: uppercase;
}
.cover .tagline {
  font-family: 'Source Serif Pro', Georgia, serif;
  font-style: italic;
  color: var(--gold-light);
  font-size: 12pt;
  line-height: 1.45;
  letter-spacing: 0.02em;
  max-width: 150mm;
  margin: 0 auto;
}
.cover .rule {
  width: 70mm; height: 0;
  border-top: 0.8pt solid var(--gold);
  margin: 6mm auto 6mm auto;
  position: relative;
}
.cover .rule::before, .cover .rule::after {
  content: "";
  position: absolute;
  top: -2pt; width: 4pt; height: 4pt;
  background: var(--gold);
  transform: rotate(45deg);
}
.cover .rule::before { left: -8pt; }
.cover .rule::after  { right: -8pt; }

.cover .meta-grid {
  position: absolute;
  left: 18mm; right: 18mm;
  bottom: 44mm;
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 6mm;
  color: var(--ivory);
  font-family: 'Cinzel', serif;
  font-size: 9pt;
  letter-spacing: 0.18em;
}
.cover .meta-grid .cell {
  border-top: 0.6pt solid var(--gold);
  border-bottom: 0.6pt solid var(--gold);
  padding: 3mm 0;
  text-align: center;
}
.cover .meta-grid .k {
  color: var(--gold);
  font-size: 8pt;
  letter-spacing: 0.35em;
  margin-bottom: 2mm;
}
.cover .meta-grid .v {
  font-weight: 700;
  font-size: 11pt;
  letter-spacing: 0.12em;
}

.cover .seal {
  position: absolute;
  left: 0; right: 0; bottom: 16mm;
  text-align: center;
}
.cover .seal img { height: 22mm; }

.cover .footline {
  position: absolute;
  left: 18mm; right: 18mm; bottom: 8mm;
  color: var(--gold-light);
  font-family: 'Cinzel', serif;
  font-size: 8pt;
  letter-spacing: 0.4em;
  text-align: center;
  opacity: 0.85;
}

/* ==================================================== Inner Body Pages === */
.body {
  position: relative;
  page: content;
}

.watermark {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 140mm;
  height: auto;
  opacity: 0.07;
  z-index: -10;
  pointer-events: none;
}

.content {
  position: relative;
  z-index: 1;
}

/* Paper body typography */
.content h2 {
  font-size: 14pt;
  color: var(--navy-deep);
  letter-spacing: 0.14em;
  text-transform: uppercase;
  border-bottom: 0.8pt solid var(--gold);
  padding-bottom: 2mm;
  margin: 10mm 0 4mm 0;
  page-break-after: avoid;
  break-after: avoid;
}
.content h2::before {
  content: "";
  display: inline-block;
  width: 6pt; height: 6pt;
  background: var(--gold);
  transform: rotate(45deg);
  margin-right: 6pt;
  margin-bottom: 2pt;
  vertical-align: middle;
}
.content h3 {
  font-size: 11pt;
  letter-spacing: 0.08em;
  color: var(--navy);
  margin: 6mm 0 2mm 0;
  page-break-after: avoid;
  break-after: avoid;
}
.content p { margin: 0 0 3mm 0; text-align: justify; orphans: 3; widows: 3; }
.content ul, .content ol { margin: 0 0 3mm 6mm; }
.content li { margin-bottom: 1.2mm; }
.content strong { color: var(--navy-deep); }
.content a { color: var(--navy-mid); text-decoration: none; border-bottom: 0.5pt dotted var(--navy-mid); }

.content blockquote {
  border-left: 1.8pt solid var(--gold);
  padding: 2mm 0 2mm 5mm;
  color: var(--muted);
  font-style: italic;
  margin: 3mm 0;
  page-break-inside: avoid;
}

.content pre, .content code {
  font-family: 'JetBrains Mono', 'Source Code Pro', 'Courier New', monospace;
  font-size: 9pt;
  background: #f4f1e6;
  border: 0.4pt solid rgba(140,106,29,0.25);
}
.content pre {
  padding: 3mm 4mm;
  border-radius: 1.2mm;
  overflow-x: hidden;
  white-space: pre-wrap;
  word-break: break-word;
  page-break-inside: avoid;
}
.content code { padding: 0.3mm 1.4mm; border-radius: 0.8mm; }
.content pre code { background: transparent; border: none; padding: 0; }

.content table {
  width: 100%;
  border-collapse: collapse;
  margin: 3mm 0 5mm 0;
  page-break-inside: avoid;
  font-size: 9.5pt;
}
.content table th, .content table td {
  border: 0.4pt solid rgba(140,106,29,0.45);
  padding: 1.6mm 2mm;
  vertical-align: top;
  word-wrap: break-word;
  overflow-wrap: break-word;
}
.content table th {
  background: var(--navy-deep);
  color: var(--ivory);
  font-family: 'Cinzel', serif;
  font-weight: 700;
  letter-spacing: 0.08em;
  font-size: 9pt;
  text-align: left;
}
.content table tbody tr:nth-child(even) td { background: rgba(200,162,76,0.06); }

/* ====================================== Abstract hero + infographic  === */
.page-break { page-break-before: always; break-before: page; }

.abstract-hero {
  margin: 0 0 6mm 0;
  padding: 6mm 8mm;
  background: linear-gradient(90deg, var(--navy-deep) 0%, var(--navy) 100%);
  color: var(--ivory);
  border: 0.8pt solid var(--gold);
  position: relative;
  page-break-inside: avoid;
  break-inside: avoid;
}
.abstract-hero::before {
  content: "";
  position: absolute; inset: 2mm;
  border: 0.3pt solid var(--gold-light);
  opacity: 0.55;
  pointer-events: none;
}
.abstract-hero .eyebrow {
  font-family: 'Cinzel', serif;
  color: var(--gold-light);
  letter-spacing: 0.55em;
  font-size: 8.5pt;
  margin-bottom: 3mm;
}
.abstract-hero h1 {
  font-family: 'Cinzel', 'Playfair Display', serif;
  color: var(--ivory);
  font-size: 20pt;
  letter-spacing: 0.12em;
  margin: 0 0 4mm 0;
  text-transform: uppercase;
}
.abstract-hero .tagline {
  color: var(--gold-light);
  font-style: italic;
  font-size: 11pt;
  margin-bottom: 5mm;
}
.abstract-hero .abstract-text {
  font-size: 10.5pt;
  line-height: 1.65;
  color: var(--ivory);
  text-align: justify;
}

.infographic-section {
  page-break-inside: avoid;
  break-inside: avoid;
  margin: 6mm 0 6mm 0;
}
.infographic-section .caption {
  font-family: 'Cinzel', serif;
  color: var(--navy-deep);
  font-size: 9pt;
  letter-spacing: 0.3em;
  text-align: center;
  margin-top: 3mm;
  text-transform: uppercase;
}
.infographic-section svg {
  width: 100%;
  height: auto;
  display: block;
  border: 0.4pt solid var(--gold);
}

/* Section panels to prevent page breaks within */
.content > h2 { break-before: auto; }
.content > h2 + p,
.content > h2 + ul,
.content > h2 + ol,
.content > h2 + table,
.content > h2 + pre,
.content > h2 + blockquote {
  break-before: avoid;
}

/* ------------------------------------------------------------------
 * Section-cohesion.
 *
 * Every H2-delimited section is wrapped in .paper-section by
 * markdown_to_html(), and every H3-delimited sub-section is wrapped
 * in .paper-subsection. The print engine tries to keep each wrapper
 * on a single page (break-inside: avoid). Sections that genuinely
 * exceed one page break naturally — that is the intended
 * "where possible" behaviour.
 *
 * `orphans` and `widows` are set high to prevent 1-2 line stragglers.
 * ------------------------------------------------------------------ */
.paper-section {
  page-break-inside: avoid;
  break-inside: avoid;
  /* Give the engine a bit of air between sections. */
  margin: 0 0 4mm 0;
}
.paper-section > h2 {
  /* Never leave the H2 dangling at the bottom of a page. */
  page-break-after: avoid;
  break-after: avoid;
  page-break-before: auto;
  break-before: auto;
}
.paper-subsection {
  page-break-inside: avoid;
  break-inside: avoid;
}
.paper-subsection > h3 {
  page-break-after: avoid;
  break-after: avoid;
}
.content p,
.content li {
  orphans: 3;
  widows: 3;
}
"""


def _split_title(full_title: str, module_name: str) -> tuple[str, str]:
    """Split title into a short name + subtitle for 2-level cover layout.
    The H1 is typically 'ModuleName — Descriptive Subtitle'. If no em-dash,
    fall back to whole title as name and no subtitle."""
    for sep in (" — ", " – ", " - ", ": "):
        if sep in full_title:
            left, right = full_title.split(sep, 1)
            return left.strip(), right.strip()
    return full_title.strip(), ""


COVER_TEMPLATE = """
<section class="cover">
  <div class="corners"><span class="tl"></span><span class="tr"></span><span class="bl"></span><span class="br"></span></div>
  <div class="wordmark">
    <img src="{wordmark}" alt="KoreNation"/>
    <div class="sub">SOVEREIGN · AUTHORITY · ESTABLISHED 2020</div>
  </div>
  <div class="crest"><img src="{crest}" alt="KoreNation Crest"/></div>
  <div class="title-block">
    <div class="eyebrow">KORE NATION WHITE PAPER</div>
    <h1 class="title-name">{title_name}</h1>
    {subtitle_block}
    <div class="rule"></div>
    <div class="tagline">{tagline}</div>
  </div>
  <div class="meta-grid">
    <div class="cell"><div class="k">REFERENCE</div><div class="v">{reference}</div></div>
    <div class="cell"><div class="k">CLASSIFICATION</div><div class="v">{classification}</div></div>
    <div class="cell"><div class="k">DATE OF ISSUE</div><div class="v">{date}</div></div>
  </div>
  <div class="seal"><img src="{seal}" alt="KoreNation Seal"/></div>
  <div class="footline">KORE COLLECTIVE (PTY) LTD · REG. 2020/118214/07 · KORENATION.ORG</div>
</section>
"""


def build_header_footer(module_name: str, reference: str) -> tuple[str, str]:
    """Return (header_html, footer_html) strings for Playwright's
    displayHeaderFooter print feature.

    Suppression of the header/footer on the cover page is NOT done via CSS
    here — Chrome's displayHeaderFooter renders the same header/footer HTML
    on every page and largely ignores CSS inside the header/footer template.
    Instead, the cover is rendered as an entirely separate PDF (in
    build_pdfs.render_one() via a distinct `page.pdf()` call with
    displayHeaderFooter=False) and then concatenated ahead of the body PDF.
    That's why the cover page in the final PDF has no running header/footer.
    """
    # Escape both fields so the running header stays well-formed even if a
    # future module name or reference ever contains <, >, or &. Consistent
    # with the _cover_html() / _body_html() escaping policy in build_pdfs.py.
    module_name_escaped = html.escape(module_name.upper())
    reference_escaped = html.escape(reference)
    header = f"""
    <div style="font-family: 'Cinzel', 'EB Garamond', Georgia, serif; width:100%; padding: 0 18mm; margin:0;
                font-size: 8pt; color:#061633; letter-spacing: 0.28em;
                border-bottom: 0.6pt solid #c8a24c;">
      <div style="display:flex; justify-content:space-between; align-items:center; height: 16mm; padding-top: 6mm;">
        <span style="font-weight:700;">{module_name_escaped}</span>
        <span style="letter-spacing: 0.32em; color:#8c6a1d;">{reference_escaped}</span>
      </div>
    </div>
    """
    footer = """
    <div style="font-family: 'Cinzel', 'EB Garamond', Georgia, serif; width:100%; padding: 0 18mm; margin:0;
                font-size: 7.5pt; color:#0a2250; letter-spacing: 0.28em;
                border-top: 0.6pt solid #c8a24c;">
      <div style="display:flex; justify-content:space-between; align-items:center; height: 14mm; padding-bottom: 5mm;">
        <span>KORE COLLECTIVE (PTY) LTD &middot; REG. 2020/118214/07</span>
        <span>PAGE <span class="pageNumber"></span> OF <span class="totalPages"></span></span>
      </div>
    </div>
    """
    return header, footer
