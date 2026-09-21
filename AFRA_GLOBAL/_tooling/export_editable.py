#!/usr/bin/env python3
"""Reproducible, local-only AFRA Global editable document exports.

Run with Python 3.13+ and python-docx, python-pptx, markdown-it-py,
reportlab and Pillow installed. Only exports/{docx,pptx,html,json,csv}
are written. Source documents and shared generators are never changed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import os
import re
import sys
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[1]
EXPORT_VERSION = "1.1.0"
FIXED_TIME = datetime(2000, 1, 1, tzinfo=timezone.utc)
NOTICE = "INTERNAL DOCUMENT EXPORT | No approval, legal readiness or independent verification implied."
DECK_NAMES = (
    "ATLAS_DECK", "BRAND_DECK", "EDUCATION_DECK", "ENDOWMENT_DECK",
    "GLOBAL_LAUNCH_DECK", "GOVERNMENT_DECK", "HEALTHCARE_DECK", "INVESTOR_DECK",
)


@dataclass(frozen=True)
class ManuscriptSlide:
    number: str
    title: str
    copy: str
    notes: str
    visual: str
    evidence: str


def source_documents(root: Path) -> list[Path]:
    return sorted(
        (path for path in root.rglob("*.md")
         if not any(part.startswith(".") or part in {"exports", "_tooling"}
                    for part in path.relative_to(root).parts)
         and not path.is_symlink()),
        key=lambda path: path.relative_to(root).as_posix(),
    )


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def parse_slides(text: str) -> list[ManuscriptSlide]:
    headings = list(re.finditer(r"(?m)^## Slide (\d+)\s+[-\u2013\u2014]\s+(.+)$", text))
    slides = []
    seen = set()
    fields = ("On-slide copy", "Speaker notes", "Visual specification", "Evidence and slide footer")
    for position, heading in enumerate(headings):
        number, title = heading.groups()
        if int(number) in seen:
            raise ValueError(f"Duplicate manuscript slide {number}")
        seen.add(int(number))
        end = headings[position + 1].start() if position + 1 < len(headings) else len(text)
        body = re.split(r"(?m)^#{2,3} Appendix\b", text[heading.end():end])[0]
        markers = list(re.finditer(
            r"(?m)^\*\*(On-slide copy|Speaker notes|Visual specification|Evidence and slide footer):\*\*\s*", body))
        if tuple(marker.group(1) for marker in markers) != fields:
            raise ValueError(f"Slide {number}: missing, duplicate or out-of-order manuscript fields")
        values = [body[marker.end():markers[index + 1].start() if index + 1 < len(markers)
                       else len(body)].strip() for index, marker in enumerate(markers)]
        if not all(values):
            raise ValueError(f"Slide {number}: empty required field")
        slides.append(ManuscriptSlide(number, title.strip(), *values))
    if not slides:
        raise ValueError("No slide manuscripts found")
    if [int(slide.number) for slide in slides] != list(range(1, len(slides) + 1)):
        raise ValueError("Manuscript slide numbering must be contiguous from 1")
    return slides


def safe_link(target: str, source: Path, output: Path, root: Path) -> str | None:
    decoded = unquote(target)
    if any(ord(character) < 32 for character in decoded) or "\\" in decoded:
        return None
    parts = urlsplit(target)
    if parts.scheme:
        return target if parts.scheme.lower() in {"https", "http", "mailto"} else None
    if parts.netloc or decoded.startswith("/"):
        return None
    if not parts.path:
        return target
    resolved = (source.parent / unquote(parts.path)).resolve()
    boundary = root.parent if root.name == "AFRA_GLOBAL" and (root.parent / "AGENTS.md").is_file() else root
    if not resolved.is_relative_to(boundary.resolve()):
        return None
    if output.suffix == ".html" and resolved.suffix.lower() == ".md" and resolved.is_relative_to(root):
        resolved = root / "exports" / "html" / resolved.relative_to(root).with_suffix(".html")
    relative = quote(Path(os.path.relpath(resolved, output.parent)).as_posix(), safe="/.-_")
    return urlunsplit(("", "", relative, parts.query, parts.fragment))


def canonical_zip(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0o600 << 16
            archive.writestr(info, members[name])


def csv_text(rows: list[dict[str, object]], fields: list[str]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        values = {}
        for key in fields:
            value = row.get(key)
            text = "" if value is None else str(value)
            values[key] = "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text
        writer.writerow(values)
    return stream.getvalue()


@dataclass
class Block:
    kind: str
    tag: str = ""
    content: str = ""
    attrs: dict = field(default_factory=dict)
    inline: list = field(default_factory=list)
    children: list[Block] = field(default_factory=list)


def parser():
    from markdown_it import MarkdownIt

    return MarkdownIt("commonmark", {"html": False, "breaks": True}).enable(["table", "strikethrough"])


def blocks(text: str) -> list[Block]:
    root = Block("root")
    stack = [root]
    for token in parser().parse(text):
        if token.nesting == -1:
            stack.pop()
        elif token.type == "inline":
            stack[-1].inline = token.children or []
            stack[-1].content = token.content
        else:
            node = Block(token.type.removesuffix("_open"), token.tag, token.content,
                         dict(token.attrs), token.children or [])
            stack[-1].children.append(node)
            if token.nesting == 1:
                stack.append(node)
    return root.children


def plain_inline(tokens: list) -> str:
    result = []
    for token in tokens:
        if token.type in {"text", "code_inline", "html_inline"}:
            result.append(token.content)
        elif token.type in {"softbreak", "hardbreak"}:
            result.append("\n")
        elif token.type == "image":
            result.append(token.content)
    return "".join(result)


def plain(node: Block) -> str:
    return plain_inline(node.inline) if node.inline else node.content


def walk(nodes: list[Block]):
    for node in nodes:
        yield node
        yield from walk(node.children)


def table_rows(node: Block) -> list[list[Block]]:
    return [child.children for child in walk(node.children) if child.kind == "tr"]


def metadata(nodes: list[Block]) -> dict[str, str]:
    values = {}
    for node in nodes:
        if node.kind == "heading" and node.tag != "h1":
            break
        if node.kind == "table":
            rows = table_rows(node)
            if rows and len(rows[0]) == 2 and plain(rows[0][0]).lower() == "field":
                values.update({plain(row[0]): plain(row[1]) for row in rows[1:] if len(row) == 2})
    return values


def heading_id(text: str) -> str:
    return re.sub(r"[^\w -]", "", text.lower()).strip().replace(" ", "-") or "section"


def assign_headings(nodes: list[Block]) -> None:
    used = {}
    for node in walk(nodes):
        if node.kind == "heading":
            base = heading_id(plain(node))
            occurrence = used.get(base, 0)
            node.attrs["id"] = f"{base}-{occurrence}" if occurrence else base
            used[base] = occurrence + 1


def document_title(nodes: list[Block], source: Path) -> str:
    return next((plain(node) for node in nodes if node.kind == "heading" and node.tag == "h1"), source.stem)


def html_inline(tokens: list, source: Path, output: Path, root: Path) -> str:
    pieces = []
    links = []
    for token in tokens:
        if token.type == "link_open":
            target = safe_link(token.attrGet("href") or "", source, output, root)
            links.append(bool(target))
            pieces.append(f'<a href="{html.escape(target, quote=True)}">' if target else "<span>")
        elif token.type == "link_close":
            pieces.append("</a>" if links.pop() else "</span>")
        elif token.type == "image":
            target = safe_link(token.attrGet("src") or "", source, output, root)
            label = html.escape(token.content or "Source image")
            pieces.append(f'<a href="{html.escape(target, quote=True)}">[Image: {label}]</a>'
                          if target else f"[Image: {label}; unsafe target omitted]")
        elif token.type in {"softbreak", "hardbreak"}:
            pieces.append("<br>\n")
        elif token.type == "code_inline":
            pieces.append(f"<code>{html.escape(token.content)}</code>")
        elif token.type in {"strong_open", "strong_close", "em_open", "em_close", "s_open", "s_close"}:
            pieces.append(f"<{'/' if token.nesting == -1 else ''}{token.tag}>")
        else:
            pieces.append(html.escape(token.content))
    return "".join(pieces)


def render_html(nodes: list[Block], source: Path, output: Path, root: Path, sha256: str) -> None:
    import brand

    def render(node: Block) -> str:
        content = html_inline(node.inline, source, output, root)
        children = "".join(render(child) for child in node.children)
        if node.kind in {"fence", "code_block"}:
            return f"<pre><code>{html.escape(node.content)}</code></pre>"
        if node.kind == "hr":
            return "<hr>"
        tags = {"paragraph": "p", "heading": node.tag, "bullet_list": "ul", "ordered_list": "ol",
                "list_item": "li", "blockquote": "blockquote", "table": "table", "thead": "thead",
                "tbody": "tbody", "tr": "tr", "th": "th", "td": "td"}
        tag = tags.get(node.kind)
        if not tag:
            raise ValueError(f"Unsupported Markdown block: {node.kind}")
        attributes = ""
        if node.kind == "heading":
            attributes = f' id="{html.escape(node.attrs["id"], quote=True)}"'
        elif node.kind == "ordered_list":
            attributes = f' start="{int(node.attrs.get("start", 1))}"'
        elif tag == "th":
            attributes = ' scope="col"'
        rendered = f"<{tag}{attributes}>{content}{children}</{tag}>\n"
        return '<div class="table-scroll" tabindex="0" role="region" aria-label="Document table">' + rendered + "</div>" if tag == "table" else rendered

    title = document_title(nodes, source)
    status = metadata(nodes).get("Status", "Source status not recorded")
    source_href = quote(Path(os.path.relpath(source, output.parent)).as_posix(), safe="/.-_")
    palette = brand.HEX
    css = f"""body{{margin:0;background:{palette['paper']};color:{palette['ink']};font:17px/1.65 Arial,sans-serif}}
header,main,footer{{max-width:1000px;margin:auto;padding:24px}}header{{border-bottom:3px solid {palette['gold']}}}
h1,h2,h3,h4,h5,h6{{font-family:Georgia,serif;color:{palette['forest-deep']};line-height:1.25;overflow-wrap:anywhere}}
h1{{font-size:32px}}h2{{font-size:25px}}h3{{font-size:21px}}a{{color:{palette['forest']};overflow-wrap:anywhere}}
a:focus-visible,[tabindex]:focus-visible{{outline:3px solid {palette['copper']};outline-offset:3px}}
.table-scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:15px;margin:16px 0}}
th{{background:{palette['forest']};color:{palette['white']};text-align:left}}td,th{{padding:9px;border:1px solid {palette['line']};vertical-align:top;overflow-wrap:anywhere}}
blockquote{{border-left:3px solid {palette['forest']};margin-left:0;padding-left:18px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:{palette['paper-deep']};padding:16px}}
code{{font-family:Arial,sans-serif}}p,li,footer{{overflow-wrap:anywhere}}.identity{{font-family:Georgia,serif;font-size:24px}}
@media(max-width:600px){{header,main,footer{{padding:16px}}h1{{font-size:28px}}}}
@media print{{body{{background:white}}.table-scroll{{overflow:visible}}thead{{display:table-header-group}}tr{{break-inside:avoid}}}}
"""
    page = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            f"<title>{html.escape(title)}</title><style>{css}</style></head><body>"
            '<header><div class="identity">AFRA Global</div><div>KoreNation</div>'
            f"<p>{html.escape(NOTICE)}</p><p>Source status: {html.escape(status)}</p>"
            f'<a href="{html.escape(source_href, quote=True)}">Source manuscript: {html.escape(source.relative_to(root).as_posix())}</a></header>'
            f"<main>{''.join(render(node) for node in nodes)}</main>"
            f"<footer>Source SHA-256: {sha256}<br>Export format version: {EXPORT_VERSION}. "
            "Images are linked, not fetched; diagram code is preserved, not executed. "
            "Source records retain their own evidence classifications.</footer></body></html>\n")
    output.write_text(page, encoding="utf-8", newline="\n")


def render_docx(nodes: list[Block], source: Path, output: Path, root: Path, sha256: str) -> None:
    import brand
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    from docx.opc.constants import RELATIONSHIP_TYPE

    document = Document()
    for section in document.sections:
        section.page_width, section.page_height = Inches(8.27), Inches(11.69)
        section.left_margin = section.right_margin = Inches(0.8)
        section.top_margin = section.bottom_margin = Inches(0.75)
        section.header.paragraphs[0].text = "AFRA Global | KoreNation"
        section.footer.paragraphs[0].text = "INTERNAL DOCUMENT EXPORT | No release approval implied"
    for style in document.styles:
        if style.type == 1:
            style.font.name = "Georgia" if style.name.startswith(("Heading", "Title")) else "Arial"
            style.font.color.rgb = RGBColor.from_string(brand.HEX["ink"][1:])
    document.styles["Normal"].font.size = Pt(10)
    document.styles["Normal"].paragraph_format.space_after = Pt(6)
    language = OxmlElement("w:lang")
    language.set(qn("w:val"), "en-GB")
    document.styles["Normal"].element.get_or_add_rPr().append(language)
    properties = document.core_properties
    properties.title = document_title(nodes, source)
    properties.subject = NOTICE
    properties.author = "AFRA Global / KoreNation"
    properties.created = properties.modified = FIXED_TIME
    properties.revision = 1
    properties.comments = f"Source: {source.relative_to(root).as_posix()}; SHA-256: {sha256}; exporter {EXPORT_VERSION}"
    document.add_paragraph(NOTICE)
    document.add_paragraph("Source status: " + metadata(nodes).get("Status", "Not recorded"))

    def add_link(paragraph, label: str, target: str, bold=False, italic=False):
        hyperlink = OxmlElement("w:hyperlink")
        if target.startswith("#"):
            hyperlink.set(qn("w:anchor"), "h_" + digest(unquote(target[1:]).encode())[:30])
        else:
            hyperlink.set(qn("r:id"), document.part.relate_to(target, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        run = OxmlElement("w:r")
        props = OxmlElement("w:rPr")
        for tag, value in (("w:color", brand.HEX["forest"][1:]), ("w:u", "single")):
            element = OxmlElement(tag)
            element.set(qn("w:val"), value)
            props.append(element)
        for enabled, tag in ((bold, "w:b"), (italic, "w:i")):
            if enabled:
                props.append(OxmlElement(tag))
        run.append(props)
        text = OxmlElement("w:t")
        text.set(qn("xml:space"), "preserve")
        text.text = label
        run.append(text)
        hyperlink.append(run)
        paragraph._p.append(hyperlink)

    provenance = document.add_paragraph()
    source_href = quote(Path(os.path.relpath(source, output.parent)).as_posix(), safe="/.-_")
    add_link(provenance, "Source: " + source.relative_to(root).as_posix(), source_href)
    document.add_paragraph("Source SHA-256: " + sha256)

    def inline(paragraph, tokens):
        bold = italic = strike = False
        target = None
        for token in tokens:
            if token.type.startswith("strong_"):
                bold = token.nesting == 1
            elif token.type.startswith("em_"):
                italic = token.nesting == 1
            elif token.type.startswith("s_"):
                strike = token.nesting == 1
            elif token.type == "link_open":
                target = safe_link(token.attrGet("href") or "", source, output, root)
            elif token.type == "link_close":
                target = None
            elif token.type in {"softbreak", "hardbreak"}:
                paragraph.add_run().add_break()
            else:
                text = token.content
                if token.type == "image":
                    text = f"[Image: {text}]"
                    image_target = safe_link(token.attrGet("src") or "", source, output, root)
                    if image_target:
                        add_link(paragraph, text, image_target)
                        continue
                if target:
                    add_link(paragraph, text, target, bold, italic)
                else:
                    run = paragraph.add_run(text)
                    run.bold, run.italic, run.font.strike = bold, italic, strike

    numbering = document.part.numbering_part.element
    next_number = max(int(item.get(qn("w:numId"))) for item in numbering.findall(qn("w:num"))) + 1
    next_abstract = max(int(item.get(qn("w:abstractNumId"))) for item in numbering.findall(qn("w:abstractNum"))) + 1
    bookmark = 0

    def list_number(ordered: bool, start: int) -> int:
        nonlocal next_number, next_abstract
        abstract = OxmlElement("w:abstractNum")
        abstract.set(qn("w:abstractNumId"), str(next_abstract))
        for level in range(9):
            entry = OxmlElement("w:lvl")
            entry.set(qn("w:ilvl"), str(level))
            for tag, value in (("w:start", str(start)), ("w:numFmt", "decimal" if ordered else "bullet"),
                               ("w:lvlText", f"%{level + 1}." if ordered else "\u2022")):
                element = OxmlElement(tag)
                element.set(qn("w:val"), value)
                entry.append(element)
            abstract.append(entry)
        numbering.append(abstract)
        number = OxmlElement("w:num")
        number.set(qn("w:numId"), str(next_number))
        reference = OxmlElement("w:abstractNumId")
        reference.set(qn("w:val"), str(next_abstract))
        number.append(reference)
        numbering.append(number)
        next_number += 1
        next_abstract += 1
        return next_number - 1

    def render(node: Block, container, lists=(), quoted=False, number_item=False):
        nonlocal bookmark
        if node.kind == "table":
            rows = table_rows(node)
            if not rows:
                return
            table = container.add_table(rows=0, cols=max(len(row) for row in rows))
            table.style = "Table Grid"
            for index, row in enumerate(rows):
                cells = table.add_row().cells
                if index == 0:
                    header = OxmlElement("w:tblHeader")
                    table.rows[-1]._tr.get_or_add_trPr().append(header)
                for cell, item in zip(cells, row):
                    inline(cell.paragraphs[0], item.inline)
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = Pt(9)
                            if index == 0:
                                run.bold = True
                                run.font.color.rgb = RGBColor.from_string(brand.HEX["white"][1:])
                    if index == 0:
                        shade = OxmlElement("w:shd")
                        shade.set(qn("w:fill"), brand.HEX["forest"][1:])
                        cell._tc.get_or_add_tcPr().append(shade)
            return
        if node.kind in {"bullet_list", "ordered_list"}:
            number = list_number(node.kind == "ordered_list", int(node.attrs.get("start", 1)))
            for child in node.children:
                render(child, container, lists + (number,), quoted)
            return
        if node.kind == "list_item":
            first = True
            for child in node.children:
                render(child, container, lists, quoted, first)
                if child.kind == "paragraph":
                    first = False
            return
        if node.kind == "blockquote":
            for child in node.children:
                render(child, container, lists, True)
            return
        if node.kind == "hr":
            paragraph = container.add_paragraph()
            border = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            for key, value in (("val", "single"), ("sz", "6"), ("color", brand.HEX["gold"][1:])):
                bottom.set(qn("w:" + key), value)
            border.append(bottom)
            paragraph._p.get_or_add_pPr().append(border)
            return
        if node.kind not in {"heading", "paragraph", "fence", "code_block"}:
            raise ValueError(f"Unsupported Markdown block: {node.kind}")
        style = f"Heading {node.tag[1:]}" if node.kind == "heading" else "Quote" if quoted else "Normal"
        paragraph = container.add_paragraph(style=style)
        if node.kind == "heading":
            bookmark += 1
            begin, end = OxmlElement("w:bookmarkStart"), OxmlElement("w:bookmarkEnd")
            begin.set(qn("w:id"), str(bookmark))
            end.set(qn("w:id"), str(bookmark))
            begin.set(qn("w:name"), "h_" + digest(node.attrs["id"].encode())[:30])
            paragraph._p.append(begin)
            paragraph._p.append(end)
        if lists:
            paragraph.paragraph_format.left_indent = Inches(0.25 * len(lists))
            if number_item:
                props = paragraph._p.get_or_add_pPr().get_or_add_numPr()
                props.get_or_add_numId().val = lists[-1]
                props.get_or_add_ilvl().val = min(len(lists) - 1, 8)
        if node.inline:
            inline(paragraph, node.inline)
        else:
            paragraph.add_run(node.content)
    for node in nodes:
        render(node, document)
    document.save(output)
    canonical_zip(output)


def references(nodes: list[Block], source: Path, root: Path) -> list[dict]:
    records = []
    in_references = False
    for node in nodes:
        if node.kind == "heading":
            in_references = plain(node).strip().upper() == "REFERENCES"
        elif in_references and node.kind == "table":
            for row in table_rows(node)[1:]:
                links = [token.attrGet("href") for cell in row for token in cell.inline if token.type == "link_open"]
                target = links[0] if links else None
                record = {"key": plain(row[0]), "description": " | ".join(plain(cell) for cell in row[1:]),
                          "href": target, "source_path": None, "source_sha256": None,
                          "evidence_use": "Source attribution only; not independent verification"}
                if target and not urlsplit(target).scheme:
                    path = (source.parent / unquote(urlsplit(target).path)).resolve()
                    if path.is_relative_to(root) and path.is_file():
                        record["source_path"] = path.relative_to(root).as_posix()
                        record["source_sha256"] = digest(path.read_bytes())
                records.append(record)
    return records


def wrapped_lines(text: str, width: float, size: float, font: str = "Arial") -> list[str]:
    import brand
    from reportlab.pdfbase.pdfmetrics import stringWidth

    if not getattr(wrapped_lines, "registered", False):
        brand.register_fonts()
        wrapped_lines.registered = True
    face = brand.SERIF if font == "Georgia" else brand.SANS
    lines = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if stringWidth(candidate, face, size) * 1.10 <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            line = ""
            for character in word:
                if line and stringWidth(line + character, face, size) * 1.10 > width:
                    lines.append(line)
                    line = ""
                line += character
        if line:
            lines.append(line)
    return lines or [""]


def projected_paragraphs(text: str) -> list[str]:
    result = []
    for node in walk(blocks(text)):
        if node.kind in {"paragraph", "heading", "fence", "code_block"}:
            result.append(plain(node).strip())
    return [paragraph for paragraph in result if paragraph]


def paginate(paragraphs: list[str], width: float, size: float, max_lines: int) -> list[list[str]]:
    pages, current = [], []
    for paragraph in paragraphs:
        lines = wrapped_lines(paragraph, width, size)
        if current and len(current) + len(lines) + 1 > max_lines:
            pages.append(current)
            current = []
        if current:
            current.append("")
        while len(lines) > max_lines:
            if current:
                pages.append(current)
                current = []
            pages.append(lines[:max_lines])
            lines = lines[max_lines:]
        current.extend(lines)
    if current:
        pages.append(current)
    return pages


@dataclass(frozen=True)
class VisualPlan:
    kind: str
    labels: tuple[str, ...]
    caption: str = ""
    details: tuple[str, ...] = ()
    extra: tuple[str, ...] = ()
    stop: str = ""
    stop_at: tuple[int, ...] = ()


def visual_plan(item: ManuscriptSlide, deck: str) -> VisualPlan | None:
    """Curated categorical layouts, transcribed from the eight manuscript briefs."""
    plans = {
        "ATLAS_DECK": (
            VisualPlan("radial", ("Claim", "Publisher", "Series", "Time", "Geography", "Rights"),
                       "Evidence model, not geographic reach"),
            VisualPlan("fields", ("Publisher", "Series", "Observation time", "Retrieval vintage", "Licence and recorded obligations"),
                       "Required provenance fields", ("Who issued the data", "What was measured", "When the measurement applies", "The version obtained", "Govern the intended use")),
            VisualPlan("branch", ("Shared record", "Programme volume convention", "Publisher region"),
                       "Different grouping labels without a territorial claim"),
            VisualPlan("missing", ("Observed zero: valid measurement", "Missing value: unavailable", "Entity absent: no record"),
                       "Missing is not zero; no number plotted"),
            VisualPlan("meaning", ("Observation period", "Retrieval vintage", "Publication date"), "Different meanings"),
            VisualPlan("boundaries", ("National context", "Provincial baseline", "Programme reach"), "No automatic inference"),
            VisualPlan("checklist", ("Boundary source", "Version", "CRS", "Dispute legend", "Rights", "No jurisdiction implication"),
                       "Required evidence, not a cleared map asset"),
            VisualPlan("reconcile", ("C/W: 2026-09-07 drafting position", "G/L: 2026-09-08 generated records"),
                       "Status reconciliation required", extra=("O-6 Owner ratification and counsel review outstanding",)),
            VisualPlan("sequence", ("Source record", "Recalculation", "Independent check", "Rendered review", "Release decision"),
                       "Proposed publication workflow; no stage marked passed", stop="Fail: withhold", stop_at=(0, 1, 2, 3, 4)),
            VisualPlan("questions", (), "Interpretation review now; data release separately"),
        ),
        "BRAND_DECK": (
            VisualPlan("branded-cover", ("AFRA Global", "KoreNation"), "Draft application; no recognition implied"),
            VisualPlan("identities", ("AFRA", "AFRA Global", "KoreNation", "MASS"), "INTERNAL: recorded roles only",
                       ("African Financial Regulatory Authority", "Development-programme design", "Recorded governance layer",
                        "Multi-Agent Surveillance System: observes and correlates. Benjii Prime's role is separate.")),
            VisualPlan("palette", (), "Source tokens; no contrast certification"),
            VisualPlan("specimen", ("Programme design", "Evidence remains attributable", "DRAFT / INTERNAL"),
                       "Typography specimen, not institutional approval"),
            VisualPlan("definitions", (), "Formal styling does not turn INTERNAL into VERIFIED"),
            VisualPlan("sequence", ("Source", "Review", "Decision"),
                       "Editorial specification based on the evidence workflow", extra=("Unresolved: withhold",)),
            VisualPlan("columns", ("Original asset", "Permission record", "Accurate context"), "Text-only evidence requirements"),
            VisualPlan("meaning", ("Source-faithful design", "Approved public release"), "Different review questions"),
            VisualPlan("columns", ("Evidence fidelity", "Rendered accessibility"), "Review required",
                       ("Source labels, material limitations, expanded references", "Reading order, contrast, text wrapping, accessible descriptions")),
            VisualPlan("questions", (), "Clarity before authority"),
        ),
        "EDUCATION_DECK": (
            VisualPlan("relationship", ("Safe participation", "Evidence of learning"), "Both required in the design"),
            VisualPlan("converge", ("Policy and vetting", "Reporting and referral", "Before child enrolment"),
                       "Preconditions have not been certified here"),
            VisualPlan("columns", ("Curriculum alignment", "Staff registration", "Award recognition"), "Different evidence; none implied by brand"),
            VisualPlan("converge", ("Digital", "Assisted / non-digital", "Same participation protections"),
                       "Proposed access design", extra=("Language and accessibility review",)),
            VisualPlan("columns", ("Access", "Attendance", "Progression", "Learning", "Accreditation"), "Record types, not quantities",
                       ("Enrolment", "Attendance", "Longitudinal", "Assessment", "Awarding-body records")),
            VisualPlan("branch", ("Defined cohort", "Assessed", "Withdrawn", "Assessment unavailable"), "Widths do not encode counts or rates"),
            VisualPlan("columns", ("Learning evidence", "Safeguarding evidence"), "No learner identifiers in public reporting",
                       ("Source / limitation / review", "Source / limitation / review")),
            VisualPlan("disclosure", ("Source status: draft record", "Current operations: not established here")),
            VisualPlan("checklist", ("Evidenced safeguarding and staff checks", "Curriculum alignment", "Accurate award language", "Lawful learner-data handling", "Funded delivery responsibilities", "Baseline and cohort measurement", "Accessible participant communication"),
                       "Proposed evidence review", extra=("MASS: Advisory observation",)),
            VisualPlan("questions", (), "Review / Revise / Do not advance", extra=("Possible review outcomes; no decision recorded",)),
        ),
        "ENDOWMENT_DECK": (
            VisualPlan("cover", ("Preserve", "Evidence", "Account"), "Stewardship principles, not performance measures"),
            VisualPlan("columns", ("Corpus", "Yield", "Restricted funds"), "Separate reporting"),
            VisualPlan("protected", ("Corpus", "Inflation", "Fees", "Risk"), "Factors to assess; not calculated"),
            VisualPlan("columns", ("UBI-01/02 and CAP-01..04", "CAP-05"), "Read with Article 10; no authority created here"),
            VisualPlan("fields", ("Funding", "Investment", "Spending", "Inflation"), "Inputs, not a model result",
                       ("Approved input required",) * 4),
            VisualPlan("converge", ("Counterparty-issued records", "Programme records", "Independent reconciliation"),
                       "No balances or appointed parties depicted", stop="Difference retained for review"),
            VisualPlan("branch", ("Sustainability review", "Conditions met: consider funded commitment", "Conditions fail: pause intake and review commitments"),
                       "Conditional design; no outcome predicted", extra=("Where yield is insufficient, payments reduce or pause under the yield-only rule.",)),
            VisualPlan("roles", ("Propose", "Approve", "Execute", "Verify"), "Separate responsibilities; implementation not certified",
                       extra=("Advisory evidence", "Related-party disclosure")),
            VisualPlan("columns", ("Documented design rules", "Financial position not established here"), "Unavailable is not zero"),
            VisualPlan("questions", (), "Review / Revise / Withhold progression"),
        ),
        "GLOBAL_LAUNCH_DECK": (
            VisualPlan("cover", ("Permanent capital", "Accountable decisions", "Checkable evidence"), "Three design commitments; no implementation status depicted"),
            VisualPlan("sequence", ("Statement", "Source", "Classification", "Limit"), "Source and limits remain visible",
                       extra=("Evidence absent: no factual claim",)),
            VisualPlan("yield", ("Corpus: protected", "Yield: assess availability", "Funding and approval checks", "Permitted programme support"), "No distribution path from corpus"),
            VisualPlan("boundaries", ("Recorded regulatory function", "Proposed development function"), "Subject to national law",
                       extra=("Separate documentation, governance and staffing",)),
            VisualPlan("columns", ("Choose", "Understand", "Correct or withdraw", "Challenge a decision"), "No entry fee or recruitment reward"),
            VisualPlan("columns", ("Care", "Learning", "Housing"), "Domain-specific preconditions; no named sites or partners",
                       ("Licensed practitioners", "National curricula; safeguarding; accreditation", "Lawful title; permissions; habitability; funded maintenance")),
            VisualPlan("roles", ("Propose", "Approve", "Execute", "Verify"), "Distinct actor lanes; no implementation certification", extra=("Evidence",)),
            VisualPlan("fields", ("Institutional evidence", "Financial evidence", "Delivery evidence", "Data evidence"),
                       "Not established by this briefing", ("Not established by this briefing",) * 4),
            VisualPlan("sequence", ("Establish evidence", "Independent review", "Approve exact wording", "Consider permitted publication"),
                       "Conditional progression; no schedule", stop="Unresolved: withhold claim", stop_at=(0, 1, 2, 3)),
            VisualPlan("questions", (), "Review / Revise / Do not advance"),
        ),
        "GOVERNMENT_DECK": (
            VisualPlan("cover", ("National law governs activity", "Programme design for review"), "No government participation shown"),
            VisualPlan("columns", ("Recorded financial-regulatory mandate", "Proposed development administration"),
                       "Mandate separation required; implementation not certified"),
            VisualPlan("register", (), "Evidence required for a named country"),
            VisualPlan("gates", ("Country criteria evidenced", "Local criteria evidenced", "Consider scoped proposal"), "Dependencies, not geographic coverage"),
            VisualPlan("converge", ("Digital", "Assisted / non-digital", "Same protections and review rights"), "Access design, not deployed channels"),
            VisualPlan("privacy", ("Public statistical context", "Protected participant records", "Lawful purpose and residency review"),
                       "No automatic data-sharing path between these categories"),
            VisualPlan("columns", ("Healthcare: national clinical accountability", "Education: national learning and safeguarding standards", "Programme coordination"),
                       "Support does not displace professional authority", ("", "", "Separate support lane")),
            VisualPlan("columns", ("Discussion", "Instrument", "Permission", "Delivery evidence"), "One does not establish the next"),
            VisualPlan("worksheet", ("Question", "Programme evidence owner", "Competent review route"),
                       "Responsibilities to be agreed; no appointment recorded",
                       ("Legal review", "Funding evidence", "Delivery design", "Data protection", "Independent assurance")),
            VisualPlan("questions", (), "Further review / Revision required / No further discussion"),
        ),
        "HEALTHCARE_DECK": (
            VisualPlan("relationship", ("Programme: funding and coordination", "Licensed practitioner: clinical care"), "Accountable arrangement required"),
            VisualPlan("converge", ("Eligibility", "Provider", "Accountability", "Funding", "Defined service commitment"), "All prerequisites need evidence"),
            VisualPlan("sequence", ("Referral", "Provider acceptance", "Care", "Follow-up", "Documented closure"),
                       "Proposed coordination view, not clinical protocol", stop="Unresolved: retain for review", stop_at=(3,)),
            VisualPlan("boundaries", ("Participant choice", "Clinical record", "Permitted programme information"), "Reviewed purpose and lawful basis"),
            VisualPlan("columns", ("Access", "Utilisation", "Quality", "Continuity", "Outcome"), "Measurement categories, not measured performance",
                       extra=("Experience and equity across domains",)),
            VisualPlan("branch", ("Adverse-event record", "National reporting route", "Independent assurance"), "No observed safety result",
                       extra=("Reported zero: verify", "Missing: unavailable")),
            VisualPlan("columns", ("Service records: what happened", "Evaluation design: what can be attributed"), "Observed change alone does not establish causation"),
            VisualPlan("disclosure", ("Framework: draft", "Current delivery: not established here")),
            VisualPlan("sequence", ("Confirm lawful provider responsibility", "Define the funded service and eligibility", "Establish patient-information safeguards", "Test referral and safety-reporting arrangements", "Approve the measurement and communication plan"),
                       "Proposed readiness review", extra=("Evidence incomplete: no service promise",)),
            VisualPlan("questions", (), "Review the design; do not imply commissioned care"),
        ),
        "INVESTOR_DECK": (
            VisualPlan("columns", ("Available: design documents", "Not established: investable proposition"), "Restricted purpose; no investment terms"),
            VisualPlan("radial", ("Diligence, not performance", "Lawful capacity", "Custody", "Spending discipline", "Evidence"), "Review dimensions, not achieved controls"),
            VisualPlan("register", (), "UNSET in C"),
            VisualPlan("sequence", ("Approved inputs", "Reproducible model", "Independent check"), "Calculation path not executed", details=("Not supplied here",)),
            VisualPlan("columns", ("Health", "Education", "Housing", "Food security", "Income support"), "Eligibility, restrictions and funded horizon first"),
            VisualPlan("converge", ("Custody records", "Programme accounts", "Reconciliation review"), "Designed roles; no deployed integration implied",
                       extra=("MASS: advisory observation",)),
            VisualPlan("columns", ("Financial uncertainty", "Conditions that can stop activity"), "Unknown control state: treat as failed",
                       ("Market, credit, liquidity, currency, concentration, counterparty, operational and model risk", "Legal capacity, sanctions, safeguarding and misrepresentation")),
            VisualPlan("disclosure", ("No subscription route or transfer instructions",)),
            VisualPlan("checklist", ("Entity evidence", "Bank-confirmed receipts", "Custody mandates", "Investment-policy approvals", "Restricted-fund records", "Model validation", "Independent assurance"),
                       "Required record / Review required"),
            VisualPlan("questions", (), "Review further / Revise / Stop", extra=("Not a funding decision",)),
        ),
    }
    if deck not in plans:
        return None
    number = int(item.number)
    if not 1 <= number <= len(plans[deck]):
        raise ValueError(f"Visual plan requires editorial review: {deck} slide {item.number}")
    plan = plans[deck][number - 1]
    source_words = " ".join((item.copy + " " + item.visual).casefold().split())
    for label in plan.labels:
        if " ".join(label.casefold().split()) not in source_words:
            raise ValueError(f"Visual label no longer matches manuscript: {deck} {item.number}: {label}")
    return plan


class VisualCanvas:
    """Native, source-described PowerPoint geometry in the visual continuation area."""

    def __init__(self, slide, textbox, description, foreground="ink"):
        self.slide = slide
        self.textbox = textbox
        self.description = description
        self.foreground = foreground

    def shape(self, name, left, top, width, height, *, fill="white", hatch=False, gate=False):
        import brand
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.enum.dml import MSO_PATTERN
        from pptx.util import Pt

        if min(width, height) <= 0:
            raise ValueError(f"Non-positive visual geometry: {name}")
        shape = self.slide.shapes.add_shape(
            MSO_SHAPE.FLOWCHART_PREDEFINED_PROCESS if gate else MSO_SHAPE.RECTANGLE,
            Pt(left), Pt(top), Pt(width), Pt(height))
        shape.name = name
        shape._element.nvSpPr.cNvPr.set("descr", self.description)
        if hatch:
            shape.fill.patterned()
            shape.fill.pattern = MSO_PATTERN.LIGHT_DOWNWARD_DIAGONAL
            shape.fill.fore_color.rgb = RGBColor.from_string(brand.HEX["muted"][1:])
            shape.fill.back_color.rgb = RGBColor.from_string(brand.HEX["paper"][1:])
        else:
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string(fill.lstrip("#") if fill.startswith("#") else brand.HEX[fill][1:])
        shape.line.color.rgb = RGBColor.from_string(brand.HEX["line"][1:])
        shape.line.width = Pt(1)
        return shape

    def text(self, name, text, left, top, width, height, size=20, *, font="Arial", colour=None):
        for candidate in range(size, 15, -1):
            lines = wrapped_lines(text, width, candidate, font)
            if len(lines) * candidate * 1.25 <= height:
                return self.textbox(self.slide, name, lines, left, top, width, height,
                                    candidate, font, colour or self.foreground)
        raise ValueError(f"Visual text requires pagination: {name}: {text}")

    def panel(self, name, text, left, top, width, height, *, gate=False):
        shape = self.shape(name, left, top, width, height, gate=gate)
        inset = 24 if gate else 12
        self.text(name + "-text", text, left + inset, top + 12,
                  width - inset * 2, height - 24)
        return shape

    def connect(self, name, source, target, *, directed=True, vertical=False):
        import brand
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_CONNECTOR
        from pptx.oxml.xmlchemy import OxmlElement
        from pptx.util import Pt

        if vertical:
            downward = target.top >= source.top
            start = (source.left + source.width // 2, source.top + (source.height if downward else 0))
            end = (target.left + target.width // 2, target.top + (0 if downward else target.height))
            sites = (2, 0) if downward else (0, 2)
        else:
            rightward = target.left >= source.left
            start = (source.left + (source.width if rightward else 0), source.top + source.height // 2)
            end = (target.left + (0 if rightward else target.width), target.top + target.height // 2)
            sites = (3, 1) if rightward else (1, 3)
        connector = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *start, *end)
        connector.name = name
        connector.begin_connect(source, sites[0])
        connector.end_connect(target, sites[1])
        connector.line.width = Pt(1.5)
        connector.line.color.rgb = RGBColor.from_string(brand.HEX["forest"][1:])
        if directed:
            arrow = OxmlElement("a:tailEnd")
            arrow.set("type", "triangle")
            connector._element.spPr.get_or_add_ln().append(arrow)
        connector._element.nvCxnSpPr.cNvPr.set("descr", self.description)
        source._element.addprevious(connector._element)
        return connector

    def rule(self, name, left, top, width, height=1):
        return self.shape(name, left, top, width, height, fill="gold")

    def band(self, name, text, top=348, *, hatch=False):
        if hatch:
            self.shape(name + "-hatch", 42, top, 44, 44, hatch=True)
        else:
            self.rule(name + "-rule", 42, top, 876)
        self.text(name, text, 98 if hatch else 42, top + 6,
                  820 if hatch else 876, 392 - top - 6, 18)


def draw_visual(plan: VisualPlan, item: ManuscriptSlide, new_slide, textbox):
    """Execute a categorical brief; all repeated areas and arrow widths are unscaled."""
    def page(suffix=""):
        slide, foreground = new_slide(f"visual {plan.kind}" + suffix)
        canvas = VisualCanvas(slide, textbox, item.visual, foreground)
        caption = plan.extra[0] if plan.kind == "questions" and plan.extra else plan.caption
        canvas.text("visual-caption", caption or "Programme design; not measured results",
                    42, 143, 876, 44, 18)
        return canvas

    labels = plan.labels
    if plan.kind in {"register", "fields", "definitions", "checklist", "worksheet"}:
        if plan.kind == "register":
            rows = [tuple(line.split(":", 1)) for line in item.copy.splitlines()
                    if re.match(r"(?:CE|FUND)-\d+:", line)]
            rows = [(key, value.strip(), plan.caption) for key, value in rows]
            headers, widths = ("Parameter", "Required record", "Status"), (100, 448, 328)
        elif plan.kind == "worksheet":
            rows = [(label, "", "") for label in plan.details]
            headers, widths = labels, (292, 292, 292)
        elif plan.kind == "definitions":
            rows = [tuple(line.split(":", 1)) for line in item.copy.splitlines()
                    if re.match(r"(?:VERIFIED|INTERNAL|ASSUMPTION|UNSET|DISPUTED):", line)]
            headers, widths = ("Label", "Definition"), (160, 716)
        elif plan.kind == "fields":
            rows = list(zip(labels, plan.details))
            headers, widths = ("Field", "Meaning / required evidence"), (284, 592)
        else:
            rows = [(label, plan.caption if plan.caption == "Required record / Review required" else "") for label in labels]
            headers, widths = ("Review item", "Review status"), (548, 328)
        if not rows:
            raise ValueError(f"Visual register has no source rows: {item.title}")
        if plan.extra:
            widths = tuple(width * 0.74 for width in widths)
        for offset in range(0, len(rows), 3):
            canvas = page(f" {offset // 3 + 1}/{(len(rows) + 2) // 3}")
            left = 42
            for column, (header, width) in enumerate(zip(headers, widths)):
                canvas.text(f"visual-column-{column}", header, left + 8, 188, width - 16, 46, 18)
                left += width
            for row_index, row in enumerate(rows[offset:offset + 3]):
                top, left = 236 + row_index * 50, 42
                canvas.rule(f"visual-row-{offset + row_index}-rule", 42, top - 2, sum(widths))
                for column, (value, width) in enumerate(zip(row, widths)):
                    if value:
                        canvas.text(f"visual-cell-{offset + row_index}-{column}", value,
                                    left + 8, top, width - 16, 48, 16)
                    elif plan.kind == "worksheet":
                        canvas.shape(f"visual-unassigned-{offset + row_index}-{column}",
                                     left + 8, top + 3, width - 16, 27, hatch=True)
                    left += width
            if plan.extra:
                canvas.rule("visual-advisory-boundary", 710, 236, 2, 148)
                canvas.text("visual-advisory", " | ".join(plan.extra), 730, 236, 188, 148, 20)
        return
    if plan.kind == "disclosure":
        pages = paginate(projected_paragraphs(item.copy), 876, 20, 6)
        for index, lines in enumerate(pages):
            slide, _ = new_slide(f"visual disclosure {index + 1}/{len(pages)}")
            canvas = VisualCanvas(slide, textbox, item.visual)
            textbox(slide, "visual-disclosure", lines, 42, 153, 876, 160, 20)
            canvas.band("visual-disclosure-boundary", " | ".join(labels), 326)
        return
    if plan.kind == "questions":
        canvas = page()
        questions = [line.strip() for line in item.copy.splitlines() if line.strip().endswith("?")]
        if not 1 <= len(questions) <= 4:
            raise ValueError(f"Closing visual requires source questions: {item.title}")
        for index, question in enumerate(questions):
            canvas.rule(f"visual-question-rule-{index}", 42, 192 + index * 38, 4, 30)
            canvas.text(f"visual-question-{index}", question, 60, 192 + index * 38, 858, 36, 18)
        canvas.band("visual-review-options", plan.caption, 350)
        return
    canvas = page()
    if plan.kind in {"cover", "branded-cover"}:
        width = (876 - 36 * (len(labels) - 1)) / len(labels)
        for index, label in enumerate(labels):
            left = 42 + index * (width + 36)
            canvas.text(f"visual-cover-{index}", label, left, 222, width, 102, 30, font="Georgia")
            canvas.rule(f"visual-cover-rule-{index}", left, 338, width)
    elif plan.kind == "identities":
        for index, (label, detail) in enumerate(zip(labels, plan.details)):
            top = 192 + index * 47
            canvas.rule(f"visual-identity-rule-{index}", 42, top, 876)
            canvas.text(f"visual-identity-{index}", label, 42, top + 6, 190, 40, 22)
            canvas.text(f"visual-subtitle-{index}", detail, 250, top + 6, 668, 40, 18)
    elif plan.kind == "specimen":
        for index, (label, top, size, font) in enumerate(zip(labels, (195, 273, 349), (36, 24, 18), ("Georgia", "Arial", "Arial"))):
            canvas.text(f"visual-type-{index}", label, 42, top, 876, min(58, 392 - top), size, font=font)
        canvas.rule("visual-type-rule", 42, 337, 876)
    elif plan.kind in {"columns", "boundaries", "protected"}:
        width = (876 - 24 * (len(labels) - 1)) / len(labels)
        for index, label in enumerate(labels):
            left = 42 + index * (width + 24)
            canvas.shape(f"visual-panel-{index}", left, 192, width, 148 if plan.details else 120)
            canvas.text(f"visual-label-{index}", label, left + 12, 204, width - 24,
                        64 if plan.details else 96, 22)
            if plan.details and plan.details[index]:
                canvas.text(f"visual-detail-{index}", plan.details[index], left + 12, 276, width - 24, 64, 18)
            if plan.kind in {"boundaries", "protected"} and index:
                canvas.rule(f"visual-boundary-{index}", left - 13, 192, 2, 144)
        if plan.extra:
            canvas.band("visual-common-requirement", " | ".join(plan.extra), 344)
        elif not plan.details:
            canvas.band("visual-category-boundary", plan.caption, 344)
    elif plan.kind in {"sequence", "gates"}:
        width = (876 - 24 * (len(labels) - 1)) / len(labels)
        shapes = []
        for index, label in enumerate(labels):
            if plan.details and index == 0:
                label += "\n" + plan.details[0]
            shapes.append(canvas.panel(f"visual-node-{index}", label,
                                       42 + index * (width + 24), 192, width, 126,
                                       gate=plan.kind == "gates" and index < 2))
        for index in range(len(shapes) - 1):
            canvas.connect(f"visual-edge-{index}-{index + 1}", shapes[index], shapes[index + 1])
        for index in plan.stop_at:
            stop_width = 300 if len(plan.stop_at) == 1 else width
            stop_left = min(918 - stop_width, 42 + index * (width + 24))
            stop = canvas.shape(f"visual-stop-{index}", stop_left, 334, stop_width, 58, fill="paper-deep")
            canvas.text(f"visual-stop-{index}-text", plan.stop,
                        stop_left + 8, 338, stop_width - 16, 50, 16)
            canvas.connect(f"visual-stop-edge-{index}", shapes[index], stop, vertical=True)
        if plan.extra:
            canvas.band("visual-unconnected-note", " | ".join(plan.extra), 340,
                        hatch="Evidence absent" in plan.extra[0])
    elif plan.kind in {"branch", "converge"}:
        if plan.kind == "converge" and len(labels) == 5:
            sources = [canvas.panel(f"visual-node-{index}", label, 42 + index * 225, 192, 201, 70)
                       for index, label in enumerate(labels[:-1])]
            target = canvas.panel("visual-node-4", labels[-1], 318, 320, 324, 72, gate=True)
            for index, source in enumerate(sources):
                canvas.connect(f"visual-edge-{index}-4", source, target, vertical=True)
        else:
            branching = plan.kind == "branch"
            many = labels[1:] if branching else labels[:-1]
            top, spacing, height = (188, 70, 62) if len(many) == 3 else (192, 100, 84)
            if plan.extra or plan.stop:
                top, spacing, height = 190, 76, 70
            single_index = 0 if branching else len(labels) - 1
            single = canvas.panel(f"visual-node-{single_index}", labels[single_index],
                                  42 if branching else 610, 226 if not plan.stop else 198,
                                  270 if branching else 308, 102,
                                  gate=not branching)
            for index, label in enumerate(many):
                node_index = index + 1 if branching else index
                node = canvas.panel(f"visual-node-{node_index}", label, 470 if branching else 42,
                                    top + index * spacing, 448 if branching else 308, height)
                source, target = (single, node) if branching else (node, single)
                canvas.connect(f"visual-edge-{source.name}-{target.name}", source, target)
            if plan.stop:
                stop = canvas.panel("visual-stop", plan.stop, 610, 316, 308, 76)
                canvas.connect("visual-stop-edge", single, stop, vertical=True)
            if plan.extra:
                if len(plan.extra) == 2 and plan.extra[1].startswith("Missing:"):
                    for index, label in enumerate(plan.extra):
                        left = 42 + index * 450
                        canvas.shape(f"visual-status-swatch-{index}", left, 350, 36, 36,
                                     fill="forest" if index == 0 else "paper", hatch=index == 1)
                        canvas.text(f"visual-status-label-{index}", label, left + 48, 356, 378, 36, 18)
                else:
                    canvas.band("visual-independent-note", " | ".join(plan.extra), 346)
    elif plan.kind == "radial":
        centre = canvas.panel("visual-centre", labels[0], 342, 244, 276, 68)
        positions = ((42, 188), (660, 188), (42, 310), (660, 310), (342, 322))
        for index, (label, (left, top)) in enumerate(zip(labels[1:], positions)):
            node = canvas.panel(f"visual-node-{index}", label, left, top, 258, 62)
            canvas.connect(f"visual-relation-{index}", centre, node, directed=False, vertical=index == 4)
    elif plan.kind in {"meaning", "relationship", "reconcile"}:
        if plan.kind == "meaning":
            shapes = [canvas.panel(f"visual-node-{index}", label, 42, 190 + index * 66, 420, 58)
                      for index, label in enumerate(labels)]
            relation = canvas.panel("visual-meaning", plan.caption, 600, 234, 318, 100)
            for index, shape in enumerate(shapes):
                canvas.connect(f"visual-relation-{index}", shape, relation, directed=False)
        else:
            first = canvas.panel("visual-node-0", labels[0], 42, 214, 270, 122)
            last = canvas.panel("visual-node-1", labels[1], 648, 214, 270, 122)
            if plan.kind == "relationship":
                canvas.connect("visual-required-arrangement", first, last, directed=False)
            canvas.text("visual-between", plan.caption, 336, 194, 288, 76, 20)
            if plan.extra:
                canvas.band("visual-source-limitation", " | ".join(plan.extra), 348)
    elif plan.kind in {"missing", "palette"}:
        swatches = (list(zip(labels, ("forest", "paper", "paper"))) if plan.kind == "missing"
                    else re.findall(r"([A-Za-z][A-Za-z-]*)\s+(#[0-9a-fA-F]{6})", item.copy))
        expected = 3 if plan.kind == "missing" else 10
        if len(swatches) != expected:
            raise ValueError(f"Expected {expected} source swatches: {item.title}")
        columns = 3 if plan.kind == "missing" else 5
        width = (876 - 24 * (columns - 1)) / columns
        for index, (label, colour) in enumerate(swatches):
            left, top = 42 + index % columns * (width + 24), 188 + index // columns * 106
            swatch_height = 90 if plan.kind == "missing" else 36
            canvas.shape(f"visual-swatch-{index}", left, top, width, swatch_height,
                         fill=colour, hatch=plan.kind == "missing" and index > 0)
            canvas.text(f"visual-swatch-label-{index}", label if plan.kind == "missing" else label + "\n" + colour,
                        left, top + swatch_height + 8, width, 88 if plan.kind == "missing" else 56, 20)
    elif plan.kind in {"yield", "privacy"}:
        canvas.panel("visual-isolated", labels[0], 42, 192, 240, 116)
        canvas.rule("visual-separation", 294, 192, 2, 200)
        active = labels[1:]
        width = (606 - 24 * (len(active) - 1)) / len(active)
        chain = [canvas.panel(f"visual-node-{index + 1}", label, 312 + index * (width + 24),
                              192, width, 116, gate=index == 1)
                 for index, label in enumerate(active)]
        for index in range(len(chain) - 1):
            canvas.connect(f"visual-edge-{index + 1}-{index + 2}", chain[index], chain[index + 1])
        canvas.band("visual-no-inference", plan.caption, 344)
    elif plan.kind == "roles":
        for index, label in enumerate(labels):
            left = 42 + index * 225
            canvas.rule(f"visual-actor-lane-{index}", left, 192, 201, 4)
            canvas.panel(f"visual-role-{index}", label, left, 208, 201, 80)
        observer = canvas.panel("visual-observer", "MASS", 42, 320, 201, 72)
        evidence = canvas.panel("visual-evidence", plan.extra[0], 312, 320, 252, 72)
        canvas.connect("visual-read-only-evidence", observer, evidence)
        if len(plan.extra) > 1:
            canvas.panel("visual-related-party", plan.extra[1], 618, 320, 300, 72)
        else:
            canvas.text("visual-observer-limit", "Read-only; no arrow to execution", 618, 330, 300, 54, 18)
    else:
        raise ValueError(f"Unsupported visual layout: {plan.kind}")


def render_pptx(text: str, nodes: list[Block], source: Path, output: Path, root: Path, sha256: str) -> dict:
    import brand
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_AUTO_SIZE, MSO_ANCHOR
    from pptx.util import Inches, Pt

    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = Inches(13.333333), Inches(7.5)
    props = presentation.core_properties
    props.title = document_title(nodes, source)
    props.author = "AFRA Global / KoreNation"
    props.subject = NOTICE
    props.created = props.modified = FIXED_TIME
    props.revision = 1
    props.comments = f"Source SHA-256: {sha256}; export layout {EXPORT_VERSION}; original manuscript unchanged"
    manuscript = parse_slides(text)
    refs = references(nodes, source, root)
    if not refs or any(not record["href"] for record in refs):
        raise ValueError(f"{source.name}: deck REFERENCES must contain linked source records")
    source_path = source.relative_to(root).as_posix()
    source_url = quote(Path(os.path.relpath(source, output.parent)).as_posix(), safe="/.-_")
    source_metadata = metadata(nodes)
    reference_text = "\n\n".join(
        f"{record['key']}: {record['description']}\nSource: {record['source_path'] or record['href']}\n"
        f"SHA-256: {record['source_sha256'] or 'Unavailable; external or unresolved source'}"
        for record in refs)
    layout_records = []

    def textbox(slide, name, lines, left, top, width, height, size, font="Arial", colour="ink", url=None):
        if len(lines) * size * 1.25 > height:
            raise ValueError(f"Text height exceeds fixed box: {name}")
        shape = slide.shapes.add_textbox(Pt(left), Pt(top), Pt(width), Pt(height))
        shape.name = name
        shape.text_frame.margin_left = shape.text_frame.margin_right = 0
        shape.text_frame.margin_top = shape.text_frame.margin_bottom = 0
        shape.text_frame.word_wrap = False
        shape.text_frame.auto_size = MSO_AUTO_SIZE.NONE
        shape.text_frame.vertical_anchor = MSO_ANCHOR.TOP
        shape._element.nvSpPr.cNvPr.set("descr", "\n".join(lines))
        for index, line in enumerate(lines):
            paragraph = shape.text_frame.paragraphs[0] if index == 0 else shape.text_frame.add_paragraph()
            paragraph.space_before = paragraph.space_after = Pt(0)
            paragraph.line_spacing = Pt(size * 1.25)
            run = paragraph.add_run()
            run.text = line
            run.font.name = font
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor.from_string(brand.HEX[colour][1:])
            if url:
                run.hyperlink.address = url
        return shape

    def new_slide(title, evidence, note_text, descriptor, source_number=None, dark=False):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string(brand.HEX["forest-deep" if dark else "paper"][1:])
        foreground = "white" if dark else "ink"
        textbox(slide, "identity-afra", ["AFRA Global"], 42, 15, 400, 25, 16, "Georgia", foreground)
        textbox(slide, "identity-korenation", ["KoreNation"], 770, 15, 150, 25, 16, colour=foreground)
        title_lines = wrapped_lines(title, 876, 32, "Georgia")
        if len(title_lines) > 2:
            raise ValueError(f"Title needs editorial review: {title}")
        textbox(slide, "title", title_lines, 42, 54, 876, 84, 32, "Georgia", foreground)
        textbox(slide, "draft-status", ["DRAFT / INTERNAL DESIGN / NOT AN OFFER | " + descriptor],
                42, 406, 876, 23, 14, colour=foreground)
        footer_lines = wrapped_lines(evidence, 876, 16)
        if len(footer_lines) > 4:
            raise ValueError(f"Evidence footer exceeds four readable lines: {title}")
        textbox(slide, "evidence-footer", footer_lines, 42, 437, 876, 82, 16, colour=foreground)
        slide.notes_slide.notes_text_frame.text = (
            f"AFRA Global | KoreNation\n{NOTICE}\nExport layout version {EXPORT_VERSION}; "
            "production continuation counts are recorded separately from manuscript numbering.\n"
            f"Source: {source_path}\nSource SHA-256: {sha256}\n"
            f"Source metadata: {json.dumps(source_metadata, ensure_ascii=False, sort_keys=True)}\n\n"
            f"{note_text}\n\nEXPANDED SOURCE REFERENCES\n{reference_text}\n\n"
            "Sources are attributed as supplied; generated governance is not empirical evidence. "
            "Rendering is not independent verification, legal advice or release approval.")
        layout_records.append({"slide": len(presentation.slides), "manuscript_slide": source_number,
                               "kind": descriptor, "title": title})
        return slide, foreground

    def draw_copy(title, paragraphs, evidence, notes, descriptor, source_number=None, dark=False, url=None):
        pages = paginate(paragraphs, 876, 24, 8)
        for index, lines in enumerate(pages):
            label = f"{descriptor} {index + 1}/{len(pages)}"
            slide, foreground = new_slide(title, evidence, notes, label, source_number, dark)
            textbox(slide, "body", lines, 42, 153, 876, 240, 24, colour=foreground, url=url)

    for item in manuscript:
        used_refs = [record for record in refs if re.search(r"\b" + re.escape(record["key"]) + r"\b", item.evidence)]
        versions = "; ".join(f"{record['key']} " + record["description"].split(" | ")[-1] for record in used_refs)
        evidence = item.evidence + (" | " + versions if versions else "")
        notes = (f"MANUSCRIPT SLIDE {item.number}: {item.title}\n\nSPEAKER NOTES\n{item.notes}\n\n"
                 f"COMPLETE ON-SLIDE COPY (all continuations)\n{item.copy}\n\n"
                 f"VISUAL SPECIFICATION / ACCESSIBLE DESCRIPTION\n{item.visual}\n\n"
                 f"EVIDENCE\n{item.evidence}")
        draw_copy(item.title, projected_paragraphs(item.copy), evidence, notes,
                  f"Manuscript {item.number}; copy", item.number, dark=item.number == "01")
        plan = visual_plan(item, source.stem)
        if plan is not None:
            draw_visual(plan, item, lambda descriptor: new_slide(
                item.title, evidence, notes, f"Manuscript {item.number}; {descriptor}", item.number,
                dark=plan.kind == "branded-cover"), textbox)
        else:
            draw_copy(item.title, projected_paragraphs(item.visual), evidence, notes,
                      f"Manuscript {item.number}; unexecuted visual brief", item.number)

    draw_copy("Export Record and Source Manuscript", [
        "Source version: " + source_metadata.get("Version", "not recorded"),
        "Source status: " + source_metadata.get("Status", "not recorded"),
        "Manuscript: " + source_path,
        "Export layout version: " + EXPORT_VERSION + ". Readable continuations and categorical diagram pages are production adaptations, not source amendments.",
        "Approval and external-use conditions remain exactly as recorded in the manuscript."],
        "INTERNAL / DOCUMENT PROVENANCE | Source hash and complete source references are retained in notes.",
        text, "Export record", url=source_url)
    for record in refs:
        target = safe_link(record["href"], source, output, root)
        draw_copy("Source Reference: " + record["key"], [record["description"],
                  "Source: " + (record["source_path"] or record["href"]),
                  "Attribution only. The source retains its own evidence classification and limitations."],
                  "INTERNAL / SOURCE APPENDIX | Selectable references; source hash retained in notes. No approval implied.",
                  reference_text, "Source appendix", url=target)
    presentation.save(output)
    canonical_zip(output)
    return {"manuscript_slides": len(manuscript), "rendered_slides": len(presentation.slides),
            "layout_version": EXPORT_VERSION, "slide_map": layout_records,
            "visual_adaptation": "Source-specific native editable shapes, attached connectors, categorical panels and hatch legends for the eight manuscripts; full briefs retained in notes. Unmapped briefs are explicitly unexecuted. No quantitative encoding.",
            "references": refs}


def validate_pptx(path: Path) -> dict:
    from PIL import ImageFont
    from pptx import Presentation

    presentation = Presentation(path)
    font_paths = {"Arial": Path("C:/Windows/Fonts/arial.ttf"), "Georgia": Path("C:/Windows/Fonts/georgia.ttf")}
    if not all(font_path.is_file() for font_path in font_paths.values()):
        raise RuntimeError("Independent text-bound validation requires installed Georgia and Arial TTF files")
    measured = 0
    for index, slide in enumerate(presentation.slides, 1):
        bounds = []
        for shape in slide.shapes:
            if shape.width < 0 or shape.height < 0 or shape.left < 0 or shape.top < 0 or shape.left + shape.width > presentation.slide_width or shape.top + shape.height > presentation.slide_height:
                raise ValueError(f"Slide {index}, {shape.name}: shape outside canvas")
            if not shape.has_text_frame or not shape.text.strip():
                continue
            for left, top, right, bottom in bounds:
                if min(right, shape.left + shape.width) - max(left, shape.left) > 1 and min(bottom, shape.top + shape.height) - max(top, shape.top) > 1:
                    raise ValueError(f"Slide {index}, {shape.name}: overlapping text boxes")
            bounds.append((shape.left, shape.top, shape.left + shape.width, shape.top + shape.height))
            height = 0
            for paragraph in shape.text_frame.paragraphs:
                max_size, width = 0, 0
                for run in paragraph.runs:
                    size = run.font.size.pt
                    max_size = max(max_size, size)
                    font = ImageFont.truetype(str(font_paths[run.font.name]), round(size * 4))
                    width += font.getlength(run.text) / 4
                    measured += 1
                if width > shape.width.pt - shape.text_frame.margin_left.pt - shape.text_frame.margin_right.pt:
                    raise ValueError(f"Slide {index}, {shape.name}: measured horizontal text overflow")
                height += max_size * 1.25
            if height > shape.height.pt + 0.1:
                raise ValueError(f"Slide {index}, {shape.name}: measured vertical text overflow")
        notes = slide.notes_slide.notes_text_frame.text
        if "Source SHA-256:" not in notes or "EXPANDED SOURCE REFERENCES" not in notes:
            raise ValueError(f"Slide {index}: missing notes provenance")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f"Corrupt PPTX ZIP: {path}")
        if "[Content_Types].xml" not in archive.namelist() or "ppt/presentation.xml" not in archive.namelist():
            raise ValueError(f"Missing PPTX package parts: {path}")
    return {"slides": len(presentation.slides), "measured_text_runs": measured,
            "zip_integrity": "PASS", "shape_overlap": "PASS", "text_bounds": "PASS",
            "notes_provenance": "PASS", "method": "Pillow TrueType widths (independent of reportlab wrapping), fixed line heights, canvas and pairwise text-box geometry"}


def verify_office_render(root: Path, executable: Path) -> dict:
    import fitz
    from pptx import Presentation

    def normalise(text: str) -> str:
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))

    inventory = json.loads((root / "exports/json/document_inventory.json").read_text(encoding="utf-8"))
    results = []
    with tempfile.TemporaryDirectory(prefix="afra-editable-render-") as directory:
        temporary = Path(directory)
        profile = (temporary / "profile").as_uri()
        for record in inventory["documents"]:
            if "pptx" not in record["outputs"]:
                continue
            source = root / record["outputs"]["pptx"]["path"]
            if digest(source.read_bytes()) != record["outputs"]["pptx"]["sha256"]:
                raise ValueError(f"PPTX no longer matches inventory: {source.name}")
            completed = subprocess.run([str(executable), f"-env:UserInstallation={profile}",
                "--headless", "--convert-to", "pdf", "--outdir", str(temporary), str(source)],
                capture_output=True, text=True, timeout=150, check=True)
            pdf = temporary / source.with_suffix(".pdf").name
            if not pdf.is_file():
                raise RuntimeError(f"Office render produced no PDF: {source.name}: {completed.stdout} {completed.stderr}")
            presentation = Presentation(source)
            with fitz.open(pdf) as rendered:
                if len(rendered) != len(presentation.slides):
                    raise ValueError(f"Office render page count differs: {source.name}")
                checked = 0
                for index, (page, slide) in enumerate(zip(rendered, presentation.slides), 1):
                    page_text = normalise(page.get_text())
                    for shape in slide.shapes:
                        if shape.has_text_frame and shape.text.strip():
                            if normalise(shape.text) not in page_text:
                                raise ValueError(f"Office render lost text: {source.name} slide {index}, {shape.name}")
                            checked += 1
                    for block in page.get_text("dict")["blocks"]:
                        for line in block.get("lines", []):
                            for span in line["spans"]:
                                rectangle = fitz.Rect(span["bbox"])
                                if not (page.rect + (-1, -1, 1, 1)).contains(rectangle):
                                    raise ValueError(f"Office render text outside canvas: {source.name} slide {index}")
                results.append({"source_path": record["source_path"], "pptx_path": record["outputs"]["pptx"]["path"],
                                "pptx_sha256": record["outputs"]["pptx"]["sha256"],
                                "rendered_pages": len(rendered), "visible_text_boxes_checked": checked,
                                "page_count": "PASS", "visible_text_retention": "PASS", "canvas_bounds": "PASS"})
    report = {"exporter_version": EXPORT_VERSION, "source_set_sha256": inventory["source_set_sha256"],
              "method": "LibreOffice isolated-profile PDF render; PyMuPDF page counts, text retention and span canvas bounds",
              "temporary_render_files_retained": False, "decks": results,
              "limitations": "Automated rendering checks do not certify accessibility, source claims or external release. Fonts are not embedded in PPTX."}
    (root / "exports/json/office_render_validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return {"decks": len(results), "rendered_pages": sum(result["rendered_pages"] for result in results),
            "visible_text_boxes_checked": sum(result["visible_text_boxes_checked"] for result in results)}


class HTMLAudit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = 0
        self.headings = 0
        self.paragraphs = 0
        self.links = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "iframe", "object", "embed", "form", "base"}:
            raise ValueError(f"Unsafe HTML element: {tag}")
        if any(key.lower().startswith("on") for key in attributes):
            raise ValueError("Unsafe HTML event handler")
        if "id" in attributes:
            self.ids.append(attributes["id"])
        if "href" in attributes:
            target = attributes["href"]
            if urlsplit(target).scheme.lower() not in {"", "https", "http", "mailto"}:
                raise ValueError("Unsafe HTML link scheme")
            self.links.append(target)
        self.tables += tag == "table"
        self.headings += tag in {"h1", "h2", "h3", "h4", "h5", "h6"}
        self.paragraphs += tag == "p"


def validate_document(nodes: list[Block], docx_path: Path, html_path: Path) -> dict:
    from docx import Document
    from lxml import etree

    expected_tables = [node for node in walk(nodes) if node.kind == "table"]
    expected_headings = sum(node.kind == "heading" for node in walk(nodes))
    document = Document(docx_path)
    if len(document.tables) != len(expected_tables):
        raise ValueError(f"DOCX table count differs: {docx_path}")
    for actual, expected in zip(document.tables, expected_tables):
        rows = table_rows(expected)
        if len(actual.rows) != len(rows):
            raise ValueError(f"DOCX table row count differs: {docx_path}")
        for actual_row, expected_row in zip(actual.rows, rows):
            for cell, expected_cell in zip(actual_row.cells, expected_row):
                normalised = " ".join(plain(expected_cell).split())
                if normalised and normalised not in " ".join(cell.text.split()):
                    xml_text = "".join(cell._tc.xpath(".//w:t/text()"))
                    if normalised not in " ".join(xml_text.split()):
                        raise ValueError(f"DOCX table content differs: {docx_path}: {normalised[:80]}")
    actual_headings = sum(paragraph.style.name.startswith("Heading ") for paragraph in document.paragraphs)
    if actual_headings != expected_headings:
        raise ValueError(f"DOCX heading count differs: {docx_path}")
    with zipfile.ZipFile(docx_path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f"Corrupt DOCX: {docx_path}")
        for member in archive.namelist():
            if member.endswith((".xml", ".rels")):
                etree.fromstring(archive.read(member))
    audit = HTMLAudit()
    audit.feed(html_path.read_text(encoding="utf-8"))
    if audit.tables != len(expected_tables) or audit.headings != expected_headings:
        raise ValueError(f"HTML structure differs: {html_path}")
    if len(audit.ids) != len(set(audit.ids)):
        raise ValueError(f"Duplicate HTML heading anchors: {html_path}")
    return {"docx_zip": "PASS", "xml_parse": "PASS", "table_content": "PASS",
            "headings": expected_headings, "tables": len(expected_tables),
            "docx_paragraphs": len(document.paragraphs), "html_paragraphs": audit.paragraphs,
            "html_safety": "PASS"}


def exported_links(nodes: list[Block], source: Path, root: Path) -> list[dict]:
    records = []
    for node in walk(nodes):
        for token in node.inline:
            if token.type not in {"link_open", "image"}:
                continue
            target = token.attrGet("href" if token.type == "link_open" else "src") or ""
            permitted = safe_link(target, source, root / "exports/html" / source.relative_to(root).with_suffix(".html"), root)
            parts = urlsplit(target)
            local = (source.parent / unquote(parts.path)).resolve() if not parts.scheme and parts.path else None
            records.append({"target": target, "export_href": permitted,
                            "state": "unsafe-target-blocked" if permitted is None else
                            "external-not-fetched" if parts.scheme else
                            "local-present" if local and local.exists() else
                            "local-missing" if local else "fragment-only"})
    return records


def export_all(root: Path, require_eight_decks: bool = True) -> dict:
    import brand
    from importlib.metadata import version

    root = root.resolve()
    sources = source_documents(root)
    if not sources:
        raise ValueError("No programme Markdown documents found")
    snapshot = {source: source.read_bytes() for source in sources}
    deck_paths = [root / "24_Presentations" / (name + ".md") for name in DECK_NAMES]
    if require_eight_decks and any(path not in snapshot for path in deck_paths):
        raise ValueError("All eight declared slide manuscripts are required")
    for directory in ("docx", "pptx", "html", "json", "csv"):
        target = root / "exports" / directory
        if target.exists() and (target.is_symlink() or not target.resolve().is_relative_to(root)):
            raise ValueError(f"Export directory escapes programme root: {directory}")
        target.mkdir(parents=True, exist_ok=True)
    records = []
    validations = []
    for source, content in snapshot.items():
        relative = source.relative_to(root)
        text = content.decode("utf-8-sig")
        nodes = blocks(text)
        assign_headings(nodes)
        sha256 = digest(content)
        paths = {kind: root / "exports" / kind / relative.with_suffix("." + kind)
                 for kind in ("docx", "html")}
        for path in paths.values():
            if not path.resolve().is_relative_to(root / "exports" / path.suffix[1:]):
                raise ValueError(f"Output path escapes export root: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
        render_docx(nodes, source, paths["docx"], root, sha256)
        render_html(nodes, source, paths["html"], root, sha256)
        validation = validate_document(nodes, paths["docx"], paths["html"])
        record = {"source_path": relative.as_posix(), "source_sha256": sha256, "source_bytes": len(content),
                  "title": document_title(nodes, source), "metadata": metadata(nodes),
                  "evidence_role": "Document inventory only; no source classification elevated to empirical evidence",
                  "links": exported_links(nodes, source, root), "outputs": {}}
        if source in deck_paths:
            path = root / "exports/pptx" / relative.with_suffix(".pptx")
            if not path.resolve().is_relative_to(root / "exports/pptx"):
                raise ValueError(f"PPTX output path escapes owned directory: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            record["presentation"] = render_pptx(text, nodes, source, path, root, sha256)
            validation["pptx"] = validate_pptx(path)
            paths["pptx"] = path
        for kind, path in paths.items():
            output_bytes = path.read_bytes()
            record["outputs"][kind] = {"path": path.relative_to(root).as_posix(),
                                       "sha256": digest(output_bytes), "bytes": len(output_bytes)}
        records.append(record)
        validations.append({"source_path": relative.as_posix(), **validation})
    if source_documents(root) != sources or any(source.read_bytes() != content for source, content in snapshot.items()):
        raise RuntimeError("Programme source set changed during export; rerun against a stable snapshot")
    for record in records:
        for reference in record.get("presentation", {}).get("references", []):
            if reference["source_path"] and digest((root / reference["source_path"]).read_bytes()) != reference["source_sha256"]:
                raise RuntimeError("Presentation reference changed during export; rerun")
    source_set_hash = digest(json.dumps([(record["source_path"], record["source_sha256"]) for record in records],
                                        ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    summary = {"documents": len(records), "docx": len(records), "html": len(records),
               "pptx": sum("presentation" in record for record in records),
               "manuscript_slides": sum(record.get("presentation", {}).get("manuscript_slides", 0) for record in records),
               "rendered_slides": sum(record.get("presentation", {}).get("rendered_slides", 0) for record in records),
               "tables": sum(record["tables"] for record in validations),
               "source_link_issues": sum(link["state"] in {"unsafe-target-blocked", "local-missing"}
                                          for record in records for link in record["links"])}
    limitations = [
        "No source claims, approvals, legal standing, licensing or operational readiness are independently verified.",
        "Generated governance and master documents are exported as documents, never imported as empirical datasets.",
        "HTML is script-free, offline text; images are linked and fenced diagrams remain escaped source code.",
        "PPTX visual briefs use editable equal-weight typography; full briefs remain in notes. No inferred quantitative graphics or connectors.",
        "PPTX fonts are specified, not embedded. Automated TrueType measurements are not PowerPoint/LibreOffice render certification.",
        "Source manuscript versions are unchanged; export layout version and continuation slide maps identify production adaptations.",
        "Relative links require the AFRA_GLOBAL directory structure and enclosing repository for repository citations; external links are not fetched or authenticated.",
        "CSV formula-leading fields are prefixed with an apostrophe; JSON retains exact metadata values.",
        "A source changing during generation aborts the inventory; individual exports may need a rerun.",
    ]
    inventory = {"schema_version": "1.0", "exporter_version": EXPORT_VERSION,
                 "source_set_sha256": source_set_hash, "scope": "All programme Markdown except exports, _tooling and hidden directories",
                 "package_epoch": "2000-01-01T00:00:00Z (fixed reproducibility epoch, not authorship or approval time)",
                 "brand": {"source_path": "_tooling/brand.py", "source_sha256": digest(Path(brand.__file__).read_bytes()),
                           "palette": brand.HEX, "fonts": ["Georgia", "Arial"]},
                 "dependencies": {name: version(name) for name in ("python-docx", "python-pptx", "markdown-it-py", "reportlab", "Pillow")},
                 "summary": summary, "limitations": limitations, "documents": records}
    report = {"schema_version": "1.0", "exporter_version": EXPORT_VERSION, "source_set_sha256": source_set_hash,
              "summary": summary, "source_snapshot_unchanged": True, "documents": validations,
              "limitations": limitations}
    for name, payload in (("document_inventory.json", inventory), ("editable_validation.json", report)):
        (root / "exports/json" / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    fields = ["source_path", "source_sha256", "source_bytes", "title", "version", "status", "metadata_json",
              "docx_path", "docx_sha256", "html_path", "html_sha256", "pptx_path", "pptx_sha256", "manuscript_slides", "rendered_slides"]
    rows = []
    for record in records:
        row = {key: record[key] for key in ("source_path", "source_sha256", "source_bytes", "title")}
        row.update({"version": record["metadata"].get("Version"), "status": record["metadata"].get("Status"),
                    "metadata_json": json.dumps(record["metadata"], ensure_ascii=False, sort_keys=True)})
        for kind in ("docx", "html", "pptx"):
            for attribute in ("path", "sha256"):
                row[kind + "_" + attribute] = record["outputs"].get(kind, {}).get(attribute)
        row.update({key: record.get("presentation", {}).get(key) for key in ("manuscript_slides", "rendered_slides")})
        rows.append(row)
    (root / "exports/csv/document_inventory.csv").write_text(csv_text(rows, fields), encoding="utf-8", newline="\n")
    return {"source_set_sha256": source_set_hash, **summary}


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--root", type=Path, default=ROOT, help="Programme root; defaults to AFRA_GLOBAL")
    arguments.add_argument("--verify-office-render", type=Path, metavar="SOFFICE",
                           help="Validate existing PPTX exports using LibreOffice and PyMuPDF; temporary PDFs only")
    args = arguments.parse_args()
    try:
        result = (verify_office_render(args.root.resolve(), args.verify_office_render)
                  if args.verify_office_render else export_all(args.root))
    except Exception as error:
        print(json.dumps({"eventType": "editable.export.failed", "severity": "ERROR",
                          "timestampUtc": datetime.now(timezone.utc).isoformat(),
                          "source": "export_editable", "error_type": type(error).__name__,
                          "correlationId": "editable-export-" + EXPORT_VERSION, "causationId": "local-cli-invocation",
                          "error": str(error)}, ensure_ascii=True), file=sys.stderr)
        return 1
    print(json.dumps({"eventType": "editable.export.completed", "severity": "INFO",
                      "timestampUtc": datetime.now(timezone.utc).isoformat(), "source": "export_editable",
                      "correlationId": result.get("source_set_sha256", "editable-office-render-" + EXPORT_VERSION), "causationId": "programme-markdown-snapshot",
                      **result}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())