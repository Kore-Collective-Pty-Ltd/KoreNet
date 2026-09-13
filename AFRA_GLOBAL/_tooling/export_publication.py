"""Offline, internal-review publications. Writes only exports/publication and exports/svg."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import html
import shutil
import textwrap
import unicodedata
from tempfile import TemporaryDirectory
from decimal import Decimal
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOLUMES = ("GLOBAL", "AFRICA", "ASIA", "EUROPE", "AMERICAS", "OCEANIA", "MIDDLE_EAST")
DRAFT = "INTERNAL REVIEW DRAFT - RIGHTS NOT CLEARED FOR PUBLICATION"
REQUIRED_SOURCE = ("publisher", "series_id", "vintage", "licence", "attribution")


class EvidenceError(ValueError):
    """A source record cannot safely be used in an empirical graphic."""


def validate_source(payload: dict) -> None:
    for field in REQUIRED_SOURCE:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip() or value.strip().lower() in {
            "unset", "unknown", "none", "null", "pending", "unverified"
        }:
            raise EvidenceError(f"Missing or unresolved provenance: {field}")
    if re.search(r"\b(unset|unknown|unverified|pending)\b", payload["licence"], re.I):
        raise EvidenceError("Unresolved source licence")
    try:
        date.fromisoformat(payload["vintage"])
    except ValueError as error:
        raise EvidenceError("Invalid source vintage") from error
    if not isinstance(payload.get("data"), list):
        raise EvidenceError("Source data must be a list")


def latest_records(payload: dict, countries: set[str]) -> dict[str, dict]:
    validate_source(payload)
    seen = {}
    latest = {}
    for row in payload["data"]:
        if row.get("iso3") not in countries:
            continue
        year, value = row.get("year"), row.get("value")
        if year is None:
            if value is not None:
                raise EvidenceError("A value without an observation year cannot be plotted")
            continue
        if type(year) is not int:
            raise EvidenceError("Observation years must be integers")
        if value is not None and (
            type(value) not in (int, float, Decimal) or not math.isfinite(value)
        ):
            raise EvidenceError("Observation values must be finite numbers or null")
        key = row["iso3"], year
        if key in seen and seen[key] != value:
            raise EvidenceError(f"Conflicting duplicate observation: {key}")
        seen[key] = value
        if value is None:
            continue
        if row["iso3"] not in latest or year > latest[row["iso3"]]["year"]:
            latest[row["iso3"]] = row
    return latest


@dataclass(frozen=True)
class Block:
    kind: str
    text: str = ""
    level: int = 0
    rows: tuple = ()


def parse_markdown(text: str) -> list[Block]:
    blocks = []
    paragraph = []
    rows = []

    def flush():
        if paragraph:
            blocks.append(Block("paragraph", " ".join(paragraph)))
            paragraph.clear()
        if rows:
            blocks.append(Block("table", rows=tuple(rows)))
            rows.clear()

    for line in text.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"[-*_]{3,}", line):
            flush()
        elif line.startswith("|"):
            if paragraph:
                flush()
            cells = tuple(cell.strip() for cell in line.strip("|").split("|"))
            if not all(re.fullmatch(r":?-+:?", cell) for cell in cells):
                rows.append(cells)
        elif heading := re.match(r"^(#{1,6})\s+(.+)$", line):
            flush()
            blocks.append(Block("heading", heading[2], len(heading[1])))
        elif re.match(r"^(?:[-*]|\d+\.)\s", line):
            flush()
            blocks.append(Block("paragraph", line))
        else:
            if rows:
                flush()
            paragraph.append(line.removeprefix("> "))
    flush()
    return blocks


def volume_countries(text: str) -> list[str]:
    section = re.search(r"## 3\. COUNTRY TABLE\s+(.*?)(?=\n## |\Z)", text, re.S)
    if section is None:
        raise EvidenceError("Regional manuscript lacks its country table")
    countries = re.findall(r"^\|.*?\|\s*`([A-Z]{3})`\s*\|", section[1], re.M)
    missing_section = re.search(
        r"### 2\.1 Without population data\s+(.*?)(?=\n---|\n## |\Z)", text, re.S
    )
    if missing_section:
        countries += re.findall(r"`([A-Z]{3})`", missing_section[1])
    if len(countries) != len(set(countries)):
        raise EvidenceError("Duplicate country in a volume")
    return countries


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*`]", "", text)


def normalized(text: str) -> str:
    return "".join(character for character in unicodedata.normalize("NFKC", plain(text)).lower()
                   if character.isalnum())


def inline(text: str) -> str:
    text = html.escape(text, quote=True)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)


def exact_label(value) -> str:
    if value is None:
        return "NO OBSERVATION"
    return format(Decimal(str(value)), ",f")


def chart_rows(payload: dict, countries: list[str], names: dict) -> list[dict]:
    latest = latest_records(payload, set(countries))
    return [
        {
            "iso3": iso, "country": names.get(iso, iso),
            "year": latest[iso]["year"] if iso in latest else None,
            "value": latest[iso]["value"] if iso in latest else None,
            "status": "observed" if iso in latest else "missing",
        }
        for iso in countries
    ]


def publication_inputs(root: Path) -> list[Path]:
    inputs = [root / "18_Atlas" / f"{volume}_ATLAS.md" for volume in VOLUMES]
    inputs += [root / "04_Bible/AFRA_BIBLE.md", root / "_tooling/brand.py",
               root / "_tooling/export_publication.py",
               root / "_tooling/make_bible.py", root / "_tooling/make_plates.py",
               root / "04_Bible/BIBLE_PRODUCTION_SPEC.md",
               root / "00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md",
               root / "18_Atlas/ATLAS_DATA_STANDARD.md", root / "18_Atlas/SOURCE_LICENCE_REGISTER.md",
               root / "34_Data/SOURCE_LICENSING.md"]
    return inputs + sorted((root / "34_Data/licensed").glob("*.json"))


def load_inputs(root: Path, snapshot: dict[str, bytes] | None = None) -> tuple[dict, dict, dict, dict]:
    def text(relative: str) -> str:
        if snapshot is not None:
            return snapshot[relative].decode("utf-8")
        return (root / relative).read_text(encoding="utf-8")

    manuscripts = {
        volume: text(f"18_Atlas/{volume}_ATLAS.md")
        for volume in VOLUMES
    }
    reference = json.loads(text("34_Data/licensed/_countries.json"), parse_float=Decimal)
    validate_source(reference)
    names = {row["iso3"]: row["name"] for row in reference["data"]}
    if len(names) != len(reference["data"]):
        raise EvidenceError("Duplicate country-reference identifier")
    regions = {volume: volume_countries(manuscripts[volume]) for volume in VOLUMES[1:]}
    roster = [iso for countries in regions.values() for iso in countries]
    if len(roster) != len(set(roster)) or set(names) - set(roster):
        raise EvidenceError("Manuscript classification is overlapping or incomplete")
    sources = {}
    paths = (sorted(root / relative for relative in snapshot
                    if Path(relative).parent.as_posix() == "34_Data/licensed")
             if snapshot is not None else sorted((root / "34_Data/licensed").glob("*.json")))
    for path in paths:
        if path.name.startswith("_"):
            continue
        source = json.loads(text(path.relative_to(root).as_posix()), parse_float=Decimal)
        validate_source(source)
        if source["series_id"] != path.stem:
            raise EvidenceError(f"Series identity mismatch: {path.name}")
        for field in ("source_url", "licence_url", "series_name", "retrieved_utc"):
            if not isinstance(source.get(field), str) or not source[field].strip():
                raise EvidenceError(f"{path.name} lacks {field}")
        latest_records(source, set(roster))
        sources[path.stem] = source
    if not sources:
        raise EvidenceError("No licensed local series available")
    return manuscripts, regions, names, sources


def verify_chart_records(records: list[dict], sources: dict) -> None:
    for graphic in records:
        source = sources[graphic["series_id"]]
        for displayed in graphic["rows"]:
            candidates = sorted(
                (row for row in source["data"] if row.get("iso3") == displayed["iso3"]
                 and row.get("year") is not None and row.get("value") is not None),
                key=lambda row: row["year"], reverse=True,
            )
            expected = candidates[0] if candidates else {"value": None, "year": None}
            if (displayed["value"], displayed["year"]) != (expected["value"], expected["year"]):
                raise EvidenceError(f"Independent chart validation failed: {displayed['iso3']}")
            if displayed["status"] != ("missing" if not candidates else "observed"):
                raise EvidenceError("Missing status does not match the source")


def save_figure(figure, name: str, output: Path, svg: Path, description: str) -> Path:
    import matplotlib.pyplot as plt
    figure.canvas.draw()
    bounds = figure.bbox
    from matplotlib.text import Text
    for artist in figure.findobj(Text):
        if artist.get_visible() and artist.get_text().strip():
            box = artist.get_window_extent(figure.canvas.get_renderer())
            if box.x0 < -1 or box.y0 < -1 or box.x1 > bounds.width + 1 or box.y1 > bounds.height + 1:
                plt.close(figure)
                raise EvidenceError(f"Graphic text outside its canvas: {name}: {artist.get_text()}")
    png_path = output / "assets" / f"{name}.png"
    figure.savefig(png_path, dpi=300, bbox_inches=None, facecolor=figure.get_facecolor())
    figure.savefig(svg / f"{name}.svg", bbox_inches=None, facecolor=figure.get_facecolor(),
                   metadata={"Description": description, "Creator": "AFRA Global / KoreNation"})
    plt.close(figure)
    return png_path


def empirical_plate(payload: dict, rows: list[dict], region: str, part: int,
                    output: Path, svg: Path, reference_vintage: str) -> tuple[Path, dict]:
    import brand
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.ticker import MaxNLocator, ScalarFormatter
    validate_source(payload)
    source = brand.Source(payload["publisher"], payload["series_id"], payload["vintage"], payload["licence"])
    title = region.replace("_", " ").title() + " / " + payload["series_name"]
    name = f"atlas_{region.lower()}_{payload['series_id'].lower().replace('.', '_')}_{part:02d}"
    figure, axis = plt.subplots(figsize=(8.5, 7.2))
    figure.subplots_adjust(left=0.345, right=0.735, top=0.83, bottom=0.255)
    figure.patch.set_facecolor(brand.HEX["white"])
    figure.text(0.02, 0.978, textwrap.fill(title, 68), fontsize=13.2,
                fontweight="bold", va="top", color=brand.HEX["forest-deep"])
    figure.text(0.02, 0.89, "Country / territory", fontsize=8, color=brand.HEX["muted"])
    figure.text(0.98, 0.89, "Exact value (observation year)", fontsize=8, ha="right",
                color=brand.HEX["muted"])
    available = [float(row["value"]) for row in rows if row["value"] is not None]
    if available:
        lower, upper = min(0.0, min(available)), max(0.0, max(available))
        axis.set_xlim(lower * 1.1 if lower else 0, upper * 1.1 if upper else 1)
        axis.xaxis.set_major_locator(MaxNLocator(4))
        formatter = ScalarFormatter(useOffset=False)
        formatter.set_powerlimits((-4, 6))
        axis.xaxis.set_major_formatter(formatter)
        axis.tick_params(axis="x", labelsize=7)
    else:
        axis.set_xlim(0, 1)
        axis.set_xticks([])
    axis.set_ylim(len(rows) - 0.4, -0.6)
    axis.set_yticks([])
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)
    axis.axvline(0, color=brand.HEX["line"], linewidth=0.6)
    for index, row in enumerate(rows):
        axis.text(-0.83, index, textwrap.fill(row["country"], 27),
                  transform=axis.get_yaxis_transform(), fontsize=8.1, va="center",
                  linespacing=1.15, color=brand.HEX["ink"])
        if row["value"] is None:
            axis.add_patch(Rectangle((0.01, index - 0.21), 0.1, 0.42,
                                     transform=axis.get_yaxis_transform(),
                                     facecolor=brand.MISSING_FILL, hatch=brand.MISSING_HATCH,
                                     edgecolor=brand.HEX["muted"], linewidth=0.4))
        else:
            axis.barh(index, float(row["value"]), height=0.43,
                      color=brand.HEX["copper"] if row["value"] < 0 else brand.HEX["forest"])
            axis.plot(float(row["value"]), index, "o", markersize=3.2,
                      color=brand.HEX["copper"] if row["value"] < 0 else brand.HEX["forest"])
        label = exact_label(row["value"])
        if row["year"] is not None:
            label += f" ({row['year']})"
        axis.text(1.63, index, label, transform=axis.get_yaxis_transform(),
                  ha="right", va="center", fontsize=7.1,
                  color=brand.HEX["muted"] if row["value"] is None else brand.HEX["ink"])
    provenance = (
        f"{source.caption()}\n{payload['attribution']}\n"
        f"Source: {payload['source_url']}\n"
        f"Terms: {payload['licence_url']}\n"
        f"Names: local country-reference, vintage {reference_vintage}. "
        f"Grouping: {'union of six regional manuscript rosters' if region == 'GLOBAL' else region.replace('_', ' ').title() + ' manuscript'}.\n"
        "Latest non-null per country; mixed years, not a common-period comparison. Bars use a linear scale.\n"
        "Labels retain stored precision. Hatched marker = no observation; a zero is plotted at zero. No imputation.\n"
        "INTERNAL REVIEW DRAFT. O-6 ratification and print/commercial clearance remain outstanding."
    )
    lines = []
    for line in provenance.splitlines():
        lines.extend(textwrap.wrap(line, 121))
    figure.text(0.02, 0.198, "\n".join(lines), fontsize=6.7, va="top", linespacing=1.35,
                color=brand.HEX["muted"])
    record = {
        "id": name, "kind": "empirical", "region": region,
        "series_id": payload["series_id"], "title": title, "source": {
            field: payload[field] for field in REQUIRED_SOURCE + ("source_url", "licence_url", "retrieved_utc")
        }, "rows": rows, "description": provenance,
    }
    return save_figure(figure, name, output, svg, provenance), record


def conceptual_plate(number: int, title: str, chapters: list[str], output: Path,
                     svg: Path) -> tuple[Path, dict]:
    import brand
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch
    figure, axis = plt.subplots(figsize=(8.5, 4.2))
    figure.patch.set_facecolor(brand.HEX["forest-deep"])
    axis.set_facecolor(brand.HEX["forest-deep"])
    axis.set_xlim(0, 10)
    axis.set_ylim(0, 5)
    axis.set_xticks([])
    axis.set_yticks([])
    axis.set_axis_off()
    patterns = (
        [(1.6, 2.8), (5, 2.8), (8.4, 2.8)],
        [(1.6, 3.8), (5, 2.8), (8.4, 1.8)],
        [(1.6, 1.9), (5, 3.7), (8.4, 1.9)],
        [(1.6, 3.7), (5, 1.9), (8.4, 3.7)],
    )
    positions = patterns[(number - 1) % len(patterns)]
    for index, ((horizontal, vertical), chapter) in enumerate(zip(positions, chapters)):
        axis.plot([horizontal - 1.2, horizontal + 1.2], [vertical, vertical],
                  color=brand.HEX["gold" if index == 1 else "copper"], linewidth=3)
        axis.text(horizontal, vertical + 0.35, f"{index + 1:02d}", ha="center",
                  fontsize=21, color=brand.HEX["gold"], fontweight="bold")
        axis.text(horizontal, vertical - 0.3,
                  textwrap.fill(re.sub(r"^\d+\.\s*", "", chapter), 24),
                  fontsize=10.5, ha="center", va="top", linespacing=1.45,
                  color=brand.HEX["white"])
        if index:
            previous = positions[index - 1]
            axis.add_patch(FancyArrowPatch((previous[0] + 1.3, previous[1]),
                                           (horizontal - 1.3, vertical),
                                           arrowstyle="->", mutation_scale=13,
                                           linewidth=1.2, color=brand.HEX["paper-deep"]))
    caption = (
        f"Conceptual reading sequence, not empirical data. {title}. "
        "Source: 04_Bible/AFRA_BIBLE.md, chapter headings. "
        "Arrows show reading order only; lengths and positions encode no measured values or causal relationship."
    )
    figure.text(0.05, 0.04, "CONCEPTUAL / READING ORDER / NOT TO SCALE", fontsize=7.5,
                color=brand.HEX["paper-deep"])
    if len(axis.get_xticks()) or len(axis.get_yticks()):
        raise EvidenceError("A conceptual illustration must not have empirical axes")
    name = f"bible_book_{number:02d}"
    path = save_figure(figure, name, output, svg, caption)
    return path, {"id": name, "kind": "conceptual", "title": title,
                  "chapters": chapters, "description": caption}


def principle_plate(book: int, output: Path, svg: Path) -> tuple[Path, dict]:
    import brand
    import matplotlib.pyplot as plt
    from matplotlib.patches import Ellipse, FancyArrowPatch, Rectangle
    figure, axis = plt.subplots(figsize=(8.5, 7.2))
    figure.subplots_adjust(left=0.04, right=0.96, top=0.89, bottom=0.16)
    axis.set_xlim(0, 10)
    axis.set_ylim(0, 8)
    axis.set_axis_off()
    axis.set_xticks([])
    axis.set_yticks([])
    titles = {3: "The capital is not the distribution", 4: "Nobody marks their own work",
              10: "Access is plural. Authority is bounded.", 12: "The structure is the inheritance"}
    references = {3: "Book III, chapters 7-9", 4: "Book IV, chapters 10-12",
                  10: "Book X, chapters 29-30", 12: "Book XII, chapters 34-36"}

    def label(horizontal, vertical, text, size=12, colour="ink", **kwargs):
        return axis.text(horizontal, vertical, text, fontsize=size, ha="center", va="center",
                         color=brand.HEX[colour], linespacing=1.5, **kwargs)

    def arrow(start, end, colour="muted", style="->"):
        axis.add_patch(FancyArrowPatch(start, end, arrowstyle=style,
                                       mutation_scale=16, linewidth=1.5, color=brand.HEX[colour]))

    if book == 3:
        axis.add_patch(Rectangle((2.0, 1.1), 0.32, 3.6, color=brand.HEX["forest-deep"]))
        for end in ((0.8, 6.0), (2.15, 6.8), (3.5, 6.0)):
            axis.plot([2.16, end[0]], [3.1, end[1]], color=brand.HEX["forest"], linewidth=5)
            axis.add_patch(Ellipse(end, 1.1, 1.75, angle=15 if end[0] > 2 else -15,
                                   facecolor=brand.HEX["forest"], edgecolor="none"))
        axis.plot([0.5, 3.8], [1.0, 1.0], color=brand.HEX["line"], linewidth=1.5)
        label(2.15, 0.4, "CORPUS / PERMANENT", 11, "forest", fontweight="bold")
        arrow((3.8, 5.7), (5.1, 5.7), "gold")
        label(6.9, 6.5, "YIELD", 24, "forest", fontweight="bold")
        label(6.9, 5.5, "The distributable part\nNot the capital", 13)
        arrow((6.9, 4.8), (6.9, 3.6), "gold")
        label(6.9, 2.9, "PAYMENTS", 18, "copper", fontweight="bold")
        label(6.9, 1.7, "Reduce or pause\nwhen yield is insufficient", 12)
    elif book == 4:
        names = ["PLAN", "APPROVE", "EXECUTE", "REVIEW"]
        for index, name in enumerate(names):
            horizontal = 1.1 + index * 2.6
            axis.plot([horizontal, horizontal], [2.1, 5.9], linewidth=12,
                      color=brand.HEX["forest" if index < 3 else "copper"])
            label(horizontal, 6.5, name, 10.5, "forest", fontweight="bold")
            if index < 3:
                arrow((horizontal + 0.4, 4.1), (horizontal + 2.15, 4.1))
        label(5, 1.3, "Separate appointment. Separate budget.\nUnfiltered reporting. Published disagreement.", 13)
        label(5, 7.6, "Separate duties, not a closed loop", 16, "copper")
    elif book == 10:
        label(1.65, 6.9, "DIGITAL PATH", 12, "forest", fontweight="bold")
        label(1.65, 4.9, "NON-DIGITAL PATH", 12, "forest", fontweight="bold")
        arrow((3.0, 6.9), (5.1, 5.9), "forest")
        arrow((3.0, 4.9), (5.1, 5.9), "forest")
        label(7.1, 5.9, "A SERVICE THAT\nPEOPLE CAN REACH", 15, "forest", fontweight="bold")
        axis.plot([0.3, 9.7], [3.7, 3.7], color=brand.HEX["line"], linewidth=1)
        label(2.2, 2.4, "AUTOMATION\nPlan / draft / analyse / propose", 12)
        arrow((4.15, 2.4), (5.2, 2.4), "forest")
        axis.plot([5.4, 5.4], [1.0, 3.3], color=brand.HEX["copper"], linewidth=3)
        label(7.9, 2.4, "HUMAN CONFIRMATION\nFor irreversible action", 12, "copper")
        label(5, 0.4, "No financial execution is implied by this illustration.", 10, "muted")
    else:
        principles = ["Separated\npowers", "Independent\naudit", "Evidence\nin the tooling", "Entrenched\nrefusals"]
        for index, principle in enumerate(principles):
            horizontal = 1.2 + index * 2.5
            axis.plot([horizontal, horizontal], [3.5, 5.8], linewidth=13,
                      color=brand.HEX["forest"])
            label(horizontal, 6.7, principle, 11.5, "forest", fontweight="bold")
        axis.plot([0.5, 9.5], [3.15, 3.15], linewidth=3, color=brand.HEX["gold"])
        label(5, 2.3, "THE SUCCESSOR INHERITS THE STRUCTURE", 14, "forest", fontweight="bold")
        label(5, 1.15, "On winding up, capital passes to a body with the same purpose.\nIt is not distributed to members, staff or funders.", 11.5)
    caption = (f"Conceptual illustration / {references[book]}. Source: 04_Bible/AFRA_BIBLE.md. "
               "Programme principles, not achieved outcomes or empirical data. Geometry and arrows encode "
               "relationships only; no quantities, forecasts or territorial claims.")
    figure.text(0.04, 0.98, titles[book], fontsize=16, fontweight="bold", va="top",
                color=brand.HEX["forest-deep"])
    figure.text(0.04, 0.095, textwrap.fill(caption, 112), fontsize=8,
                va="top", linespacing=1.4, color=brand.HEX["muted"])
    name = f"bible_principle_{book:02d}"
    path = save_figure(figure, name, output, svg, caption)
    return path, {"id": name, "kind": "conceptual", "title": titles[book],
                  "source": "04_Bible/AFRA_BIBLE.md", "section": references[book], "description": caption}


def render_publication(root: Path, kind: str, manuscripts: dict, assets: dict,
                       output: Path, issues: list[str], volume: str | None = None) -> tuple[Path, list[dict]]:
    if kind not in ("bible", "atlas") or (volume is not None and (kind != "atlas" or volume not in VOLUMES)):
        raise EvidenceError("Unsupported publication kind or Atlas volume")
    selected_volumes = (volume,) if volume is not None else VOLUMES
    import brand
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        BaseDocTemplate, Flowable, Frame, Image, KeepTogether, NextPageTemplate,
        PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
    )
    from reportlab.platypus.tableofcontents import TableOfContents

    brand.register_fonts()
    styles = brand.stylesheet()
    styles["Body"].fontSize = 11
    styles["Body"].leading = 17
    styles["Body"].hyphenationLang = None
    styles["Body"].allowWidows = 0
    styles["Body"].allowOrphans = 0
    styles["Body"].leftIndent = 31 * mm
    styles["Body"].rightIndent = 31 * mm
    for style in ("H1", "H2", "H3", "H4"):
        styles[style].keepWithNext = True
    styles["H2"].leftIndent = 31 * mm
    styles["H2"].rightIndent = 20 * mm
    styles["H2"].fontSize = 17
    styles["H2"].leading = 22
    styles["H3"].leftIndent = 31 * mm
    styles["H3"].rightIndent = 20 * mm
    styles["Source"].fontSize = 7.2
    styles["Source"].leading = 10
    styles["Caption"].fontSize = 8.5
    styles["Caption"].leading = 12
    styles.add(ParagraphStyle("OpenerTitle", fontName=brand.SERIF_B,
                              fontSize=39, leading=46, textColor=brand.WHITE))
    styles.add(ParagraphStyle("OpenerNote", fontName=brand.SANS,
                              fontSize=9, leading=14, textColor=brand.PAPER_DEEP))
    styles.add(ParagraphStyle("ContentsLine", fontName=brand.SERIF,
                              fontSize=11, leading=18, textColor=brand.FOREST))
    styles.add(ParagraphStyle("GraphicTitle", fontName=brand.SERIF_B,
                              fontSize=16, leading=20, spaceAfter=6,
                              textColor=brand.FOREST_DEEP))

    title = "The AFRA Bible" if kind == "bible" else "The AFRA Global Atlas"
    path = output / ("AFRA_BIBLE_PUBLICATION.pdf" if kind == "bible" else "AFRA_ATLAS_PUBLICATION.pdf")
    if volume is not None:
        title = "The AFRA " + volume.replace("_", " ").title() + " Atlas"
        path = output / f"AFRA_ATLAS_{volume}_PUBLICATION.pdf"
    width, height = 260 * mm, 260 * mm
    content_width = 216 * mm
    page_index = []

    class PublicationDoc(BaseDocTemplate):
        def __init__(self):
            super().__init__(str(path), pagesize=(width, height),
                             leftMargin=22 * mm, rightMargin=22 * mm,
                             topMargin=24 * mm, bottomMargin=23 * mm,
                             title=title, author="AFRA Global / KoreNation",
                             subject=DRAFT, pageCompression=1)
            self.outline_counter = 0
            frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height,
                          id="main", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
            self.addPageTemplates([
                PageTemplate(id="opener", frames=[frame], onPage=self.dark_page),
                PageTemplate(id="body", frames=[frame], onPage=self.body_page),
            ])

        def beforeDocument(self):
            self.outline_counter = 0
            page_index.clear()

        def dark_page(self, canvas, document):
            canvas.saveState()
            canvas.setFillColor(brand.FOREST_DEEP)
            canvas.rect(0, 0, width, height, stroke=0, fill=1)
            canvas.setFillColor(brand.GOLD)
            canvas.rect(22 * mm, height - 20 * mm, 28 * mm, 1.1 * mm, stroke=0, fill=1)
            self.footer(canvas, dark=True)
            canvas.restoreState()

        def body_page(self, canvas, document):
            canvas.saveState()
            canvas.setFillColor(brand.WHITE)
            canvas.rect(0, 0, width, height, stroke=0, fill=1)
            canvas.setStrokeColor(brand.LINE)
            canvas.line(22 * mm, height - 19 * mm, width - 22 * mm, height - 19 * mm)
            canvas.setFont(brand.SANS, 7)
            canvas.setFillColor(brand.MUTED)
            canvas.drawString(22 * mm, height - 15 * mm, title.upper())
            canvas.drawRightString(width - 22 * mm, height - 15 * mm, "AFRA / KORENATION")
            self.footer(canvas)
            canvas.restoreState()

        def footer(self, canvas, dark=False):
            canvas.setFillColor(brand.PAPER_DEEP if dark else brand.MUTED)
            canvas.setFont(brand.SANS, 6.8)
            canvas.drawString(22 * mm, 13 * mm, DRAFT)
            canvas.drawRightString(width - 22 * mm, 13 * mm, f"{self.page:03d}")

        def afterFlowable(self, flowable):
            bookmark = getattr(flowable, "publication_heading", None)
            if bookmark:
                key = f"section-{self.outline_counter}"
                self.outline_counter += 1
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(bookmark, key, level=0, closed=False)
                page_index.append({"title": bookmark, "page": self.page})
                if getattr(flowable, "in_contents", False):
                    self.notify("TOCEntry", (0, bookmark, self.page, key))

    document = PublicationDoc()

    class Opener(Flowable):
        def __init__(self, heading: str, subtitle: str, image: Path | None = None,
                     number: str = "AFRA GLOBAL", contents=True):
            super().__init__()
            self.width = document.width
            self.height = document.height - 1
            self.heading, self.subtitle, self.image, self.number = heading, subtitle, image, number
            self.publication_heading = f"{number} - {heading}"
            self.in_contents = contents

        def draw(self):
            canvas = self.canv
            canvas.setFillColor(brand.GOLD)
            canvas.setFont(brand.SANS_B, 11)
            canvas.drawString(0, self.height - 47, self.number)
            heading = Paragraph(html.escape(self.heading), styles["OpenerTitle"])
            _, heading_height = heading.wrap(self.width, 170)
            heading.drawOn(canvas, 0, self.height - 74 - heading_height)
            subtitle = Paragraph(inline(self.subtitle), styles["OpenerNote"])
            _, subtitle_height = subtitle.wrap(self.width - 20 * mm, 80)
            subtitle.drawOn(canvas, 0, self.height - 94 - heading_height - subtitle_height)
            if self.image:
                image = Image(str(self.image), width=self.width, height=self.width * 4.2 / 8.5)
                image.drawOn(canvas, 0, 54)
            else:
                canvas.setStrokeColor(brand.GOLD)
                for offset in range(7):
                    canvas.line(0, 155 - offset * 14, self.width * (0.48 + offset * 0.07), 155 - offset * 14)
                canvas.setFont(brand.SERIF_I, 16)
                canvas.setFillColor(brand.WHITE)
                canvas.drawString(0, 198, "Evidence. Restraint. Continuity.")
            canvas.setFont(brand.SANS, 8)
            canvas.setFillColor(brand.PAPER_DEEP)
            canvas.drawString(0, 21, "AFRA GLOBAL / KORENATION / INTERNAL EDITORIAL PROOF")

    def heading_flow(text: str, level=2):
        result = Paragraph(inline(text), styles["H2" if level <= 2 else "H3"])
        result.publication_heading = plain(text)
        return result

    def table_flow(block: Block):
        rows = [list(row) for row in block.rows]
        columns = max(map(len, rows))
        if len(rows[0]) == 7 and columns == 8 and plain(rows[0][0]) == "Country":
            rows[0].insert(2, "Population [export heading]")
        rows = [row + [""] * (columns - len(row)) for row in rows]
        if columns >= 7:
            widths = [content_width * 0.185, content_width * 0.06] + [content_width * 0.755 / (columns - 2)] * (columns - 2)
        elif columns == 2:
            widths = [content_width * 0.28, content_width * 0.72]
        else:
            widths = [content_width / columns] * columns
        body_style = ParagraphStyle("PublicationCell", parent=styles["TableCell"],
                                    fontSize=7.3 if columns >= 7 else 8.3,
                                    leading=10 if columns >= 7 else 12, alignment=TA_LEFT)
        header_style = ParagraphStyle("PublicationHead", parent=styles["TableHead"],
                                      fontSize=7.1, leading=10)
        content = [[Paragraph(inline(cell), header_style if index == 0 else body_style)
                    for cell in row] for index, row in enumerate(rows)]
        result = Table(content, colWidths=widths, repeatRows=1, hAlign="LEFT", splitInRow=1)
        result.setStyle(TableStyle(brand.TABLE_STYLE + [("TOPPADDING", (0, 0), (-1, -1), 6),
                                                       ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        return result

    def manuscript_flow(text: str, bible=False):
        flows = []
        blocks = parse_markdown(text)
        book_number = 0
        for block in blocks:
            if block.kind == "heading":
                match = re.match(r"^(BOOK [IVX]+)\s*\u2014\s*(.+)$", block.text)
                if bible and match:
                    book_number += 1
                    image, info = assets[f"bible_book_{book_number:02d}"]
                    flows += [NextPageTemplate("opener"), PageBreak(),
                              Opener(match[2], "A conceptual reading sequence from this book's chapter headings. "
                                     "No measured quantities; arrows indicate reading order only.", image, match[1]),
                              NextPageTemplate("body"), PageBreak()]
                    principle = assets.get(f"bible_principle_{book_number:02d}")
                    if principle:
                        principle_image, principle_info = principle
                        principle_heading = Paragraph("A principle in view", styles["H1"])
                        principle_heading.publication_heading = principle_info["id"]
                        flows += [KeepTogether([
                            principle_heading,
                            Paragraph("CONCEPTUAL / " + principle_info["section"], styles["Eyebrow"]),
                            Image(str(principle_image), width=content_width, height=content_width * 7.2 / 8.5),
                            Paragraph("Editorial interpretation of the current text. Not empirical data or an assertion of achieved programme status.", styles["Source"]),
                        ]), PageBreak()]
                else:
                    flows.append(heading_flow(block.text, block.level))
            elif block.kind == "table":
                columns = max(map(len, block.rows))
                if len(block.rows[0]) == 7 and columns == 8 and plain(block.rows[0][0]) == "Country":
                    flows.append(Paragraph("Editorial note: the source omits its population heading. "
                                           "This export inserts that heading; all source values and their order are retained. "
                                           "Empirical plates are generated independently from the licensed JSON.", styles["Caption"]))
                flows += [table_flow(block), Spacer(1, 8)]
            else:
                flows.append(Paragraph(inline(block.text), styles["Body"]))
        return flows

    story = [Opener(title, "The complete current manuscript, with conceptual book illustrations."
                    if kind == "bible" else
                    ("The complete source volume. Country indicator plates from the local licensed store."
                     if volume is not None else
                     "Seven complete source volumes. Country indicator plates from the local licensed store."),
                    contents=False), NextPageTemplate("body"), PageBreak()]
    story += [heading_flow("Edition & Evidence", 1), Paragraph(
        "This is an internal editorial review draft, not a public release or a press-ready file. "
        "Source licence statements do not establish that publication rights are cleared. Owner ratification "
        "of World Bank mediation/arbitration terms (O-6), actual-use rights review and publication approval "
        "remain outstanding. No online downloads, third-party emblems, boundary maps or territory claims "
        "are introduced by this exporter.", styles["Body"])]
    story += [Paragraph(
        "The source manuscripts are reproduced in full, including approvals, dependencies, references and "
        "appendices. Source statements remain their authors' statements, not independent verification by "
        "this publication. Editorial findings below require review before external circulation.", styles["Body"])]
    for issue in issues:
        story.append(Paragraph(inline(issue), styles["Caption"]))
    story += [Paragraph(
        "Source of editorial restrictions: 00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md; "
        "04_Bible/BIBLE_PRODUCTION_SPEC.md; 18_Atlas/ATLAS_DATA_STANDARD.md; "
        "18_Atlas/SOURCE_LICENCE_REGISTER.md; 34_Data/SOURCE_LICENSING.md. "
        "This screen proof uses sRGB, embedded fonts and 300 dpi chart images, with SVG companions. "
        "It is not PDF/X-4, CMYK or tagged PDF/UA. See the generated production report for prepress limitations.",
        styles["Source"]), PageBreak(), heading_flow("Contents", 1)]
    contents = TableOfContents()
    contents.levelStyles = [styles["ContentsLine"]]
    story += [contents]
    if kind == "bible":
        story += [PageBreak()] + manuscript_flow(manuscripts["BIBLE"], bible=True)
    else:
        for volume in selected_volumes:
            story += [NextPageTemplate("opener"), PageBreak()]
            story += [Opener(volume.replace("_", " ").title() + " Atlas",
                             "Country and territory groupings are the manuscript's editorial convention. "
                             "They assert neither jurisdiction nor political status.", number="ATLAS / " + volume.replace("_", " ")),
                      NextPageTemplate("body"), PageBreak()]
            for asset_id, (image, info) in assets.items():
                if info.get("region") != volume:
                    continue
                graphic_heading = Paragraph(inline(info["title"]), styles["GraphicTitle"])
                graphic_heading.publication_heading = asset_id
                story += [KeepTogether([graphic_heading,
                          Paragraph(info["series_id"] + " / COUNTRY INDICATORS / " + asset_id.rsplit("_", 1)[-1], styles["Eyebrow"]),
                          Image(str(image), width=190 * mm, height=190 * mm * 7.2 / 8.5),
                          Paragraph(inline(info["description"]), styles["Source"]),
                          Paragraph("Exact observations and text alternatives: chart_data.json / " + asset_id,
                                    styles["Source"])]), PageBreak()]
            story += [heading_flow("Complete Source Manuscript", 1),
                      Paragraph(f"18_Atlas/{volume}_ATLAS.md / Source text retained; export-only notes are explicitly labelled.", styles["Source"])]
            story += manuscript_flow(manuscripts[volume])
    document.multiBuild(story)
    return path, list(page_index)


def inspect_pdf(path: Path, source_texts: list[str], output: Path, index: list[dict]) -> dict:
    import pymupdf
    from PIL import Image, ImageDraw
    document = pymupdf.open(path)
    texts = []
    bounds_errors = []
    blank_pages = []
    for page_number, page in enumerate(document, 1):
        body = page.get_text(clip=pymupdf.Rect(45, 62, page.rect.width - 45, page.rect.height - 55))
        texts.append(body)
        if not normalized(body) and not page.get_images():
            blank_pages.append(page_number)
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    if span["text"].strip() and not page.rect.contains(pymupdf.Rect(span["bbox"])):
                        bounds_errors.append({"page": page_number, "text": span["text"]})
    extracted = normalized("\n".join(texts))
    missing_content = []
    checked = 0
    for text in source_texts:
        for block in parse_markdown(text):
            values = [cell for row in block.rows for cell in row] if block.kind == "table" else [block.text]
            for value in values:
                checked += 1
                if normalized(value) and normalized(value) not in extracted:
                    missing_content.append(value)
    chosen = {1, 2, 3, len(document)}
    for entry in index:
        if entry["title"].startswith(("BOOK ", "ATLAS /")):
            chosen.update({entry["page"], min(entry["page"] + 1, len(document))})
        if entry["title"].startswith("bible_principle_"):
            chosen.add(entry["page"])
    for needle in ("atlas_africa_sp_pop_totl_01", "atlas_asia_ny_gdp_pcap_cd_02",
                   "atlas_middle_east_si_pov_dday_01", "APPENDIX B", "3. COUNTRY TABLE"):
        matches = [entry["page"] for entry in index if needle in entry["title"]]
        chosen.update(matches[:1])
    preview_dir = output / "previews" / path.stem.lower()
    preview_dir.mkdir(parents=True, exist_ok=True)
    for old_preview in preview_dir.glob("page_*.png"):
        old_preview.unlink()
    thumbnails = []
    for page_number in sorted(chosen):
        preview = preview_dir / f"page_{page_number:03d}.png"
        document[page_number - 1].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(preview)
        with Image.open(preview) as picture:
            thumbnail = picture.copy()
            thumbnail.thumbnail((240, 240))
        tile = Image.new("RGB", (260, 272), "#e9e4d8")
        tile.paste(thumbnail, (10, 8))
        ImageDraw.Draw(tile).text((10, 250), f"Page {page_number}", fill="#16201c")
        thumbnails.append(tile)
    columns = 4
    sheet = Image.new("RGB", (columns * 260, math.ceil(len(thumbnails) / columns) * 272), "#e9e4d8")
    for offset, thumbnail in enumerate(thumbnails):
        sheet.paste(thumbnail, ((offset % columns) * 260, (offset // columns) * 272))
    sheet.save(preview_dir / "contact_sheet.png")
    result = {
        "file": path.name, "pages": len(document), "bytes": path.stat().st_size,
        "trim_mm": [round(document[0].rect.width * 25.4 / 72, 3), round(document[0].rect.height * 25.4 / 72, 3)],
        "source_blocks_and_cells_checked": checked, "missing_content": missing_content,
        "blank_pages": blank_pages, "text_outside_page": bounds_errors,
        "rasterized_pages": sorted(chosen), "bookmarks": len(document.get_toc()),
        "page_index": index,
    }
    document.close()
    return result


def build(root: Path = ROOT) -> dict:
    try:
        snapshot = {path.relative_to(root).as_posix(): path.read_bytes()
                    for path in publication_inputs(root)}
    except FileNotFoundError as error:
        raise EvidenceError("Source missing during capture; publication withheld") from error
    with TemporaryDirectory(prefix="afra-publication-") as temporary:
        staged = Path(temporary)
        output, svg = staged / "publication", staged / "svg"
        manifest = build_snapshot(root, snapshot, output, svg)
        current_paths = publication_inputs(root)
        try:
            after = {path.relative_to(root).as_posix(): sha256(path) for path in current_paths}
        except FileNotFoundError as error:
            raise EvidenceError("Source changed during build; publication withheld") from error
        if manifest["source_hashes"] != after:
            raise EvidenceError("Source changed during build; publication withheld")
        destination = root / "exports/publication"
        destination.mkdir(parents=True, exist_ok=True)
        manifest_path = destination / "publication_manifest.json"
        manifest_path.unlink(missing_ok=True)
        for folder, target in ((output, destination), (svg, root / "exports/svg")):
            for path in sorted(folder.rglob("*")):
                if not path.is_file() or path.name == "publication_manifest.json":
                    continue
                published = target / path.relative_to(folder)
                published.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, published)
        for relative, expected in manifest["output_hashes"].items():
            if sha256(root / "exports" / relative) != expected:
                raise EvidenceError(f"Published output hash mismatch: {relative}")
        shutil.copy2(output / "publication_manifest.json", manifest_path)
        return manifest


def build_snapshot(root: Path, snapshot: dict[str, bytes], output: Path, svg: Path) -> dict:
    import brand
    import matplotlib
    matplotlib.use("Agg")
    brand.apply_mpl_theme()
    matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "afra-publication", "savefig.bbox": None})
    (output / "assets").mkdir(parents=True, exist_ok=True)
    svg.mkdir(parents=True, exist_ok=True)
    before = {relative: hashlib.sha256(content).hexdigest() for relative, content in snapshot.items()}
    manuscripts, regions, names, sources = load_inputs(root, snapshot)
    manuscripts["BIBLE"] = snapshot["04_Bible/AFRA_BIBLE.md"].decode("utf-8")
    issues = [
        "SOURCE STATUS CONFLICT: Charter Article 3.5 still records E6 as OPEN, while the licensed store "
        "and subsequent Atlas register record ingested series. This export does not amend the Charter or close E6.",
        "RIGHTS: 34_Data/SOURCE_LICENSING.md section 5 and the Atlas licence register leave O-6 ratification "
        "outstanding; BIBLE_PRODUCTION_SPEC.md leaves actual-use print clearance outstanding. Internal review only.",
        "FACT CHECK: Bible prose, historical statements and institutional claims remain subject to its required "
        "White Paper fact-check. Conceptual illustrations do not verify or strengthen those claims.",
        "SOURCE DIVERGENCE: the Africa manuscript's Stats SA comparison is preserved as source text, not "
        "plotted. It uses different reference periods and unresolved terms; causation cannot be inferred from it.",
    ]
    malformed = [volume for volume, text in manuscripts.items() if any(
        block.kind == "table" and len(block.rows[0]) == 7 and max(map(len, block.rows)) == 8
        and plain(block.rows[0][0]) == "Country" for block in parse_markdown(text))]
    if malformed:
        issues.append("EXPORT-ONLY HEADING REPAIR: missing population column headings in " + ", ".join(malformed) +
                      " are labelled in the export. Source cells, source files and masters are unchanged.")
    assets = {}
    records = []
    reference_vintage = json.loads(snapshot["34_Data/licensed/_countries.json"])["vintage"]
    chart_rosters = {"GLOBAL": [iso for roster in regions.values() for iso in roster], **regions}
    for region, roster in chart_rosters.items():
        ordered = sorted(roster, key=lambda iso: (names.get(iso, iso).casefold(), iso))
        for source in sources.values():
            rows = chart_rows(source, ordered, names)
            for start in range(0, len(rows), 18):
                image, info = empirical_plate(source, rows[start:start + 18], region, start // 18 + 1,
                                              output, svg, reference_vintage)
                assets[info["id"]] = image, info
                records.append(info)
        print(json.dumps({"eventType": "publication.region.rendered", "region": region,
                          "graphics": sum(record["region"] == region for record in records)}), flush=True)
    verify_chart_records(records, sources)
    bible_blocks = parse_markdown(manuscripts["BIBLE"])
    book_starts = [index for index, block in enumerate(bible_blocks) if block.text.startswith("BOOK ")]
    for number, start in enumerate(book_starts, 1):
        end = book_starts[number] if number < len(book_starts) else len(bible_blocks)
        chapters = [block.text for block in bible_blocks[start + 1:end]
                    if block.kind == "heading" and re.match(r"^\d+\.", block.text)]
        if len(chapters) != 3:
            raise EvidenceError("A Bible book must have its three current chapter headings")
        image, info = conceptual_plate(number, bible_blocks[start].text, chapters, output, svg)
        assets[info["id"]] = image, info
        if number in (3, 4, 10, 12):
            image, info = principle_plate(number, output, svg)
            assets[info["id"]] = image, info
    results = []
    editions = [("bible", None), ("atlas", None)] + [("atlas", volume) for volume in VOLUMES]
    for kind, volume in editions:
        path, index = render_publication(root, kind, manuscripts, assets, output, issues, volume)
        included = ["BIBLE"] if kind == "bible" else ([volume] if volume is not None else list(VOLUMES))
        texts = [manuscripts[name] for name in included]
        result = inspect_pdf(path, texts, output, index)
        result["kind"] = kind
        result["volume"] = volume
        result["source_files"] = ["04_Bible/AFRA_BIBLE.md"] if kind == "bible" else [
            f"18_Atlas/{name}_ATLAS.md" for name in included]
        result["sha256"] = sha256(path)
        results.append(result)
        print(json.dumps({"eventType": "publication.pdf.checked", "file": path.name,
                          "pages": result["pages"], "missing_content": len(result["missing_content"]),
                          "bounds_errors": len(result["text_outside_page"])}), flush=True)
    manifest = {
        "status": DRAFT, "source_hashes": before,
        "source_snapshot_sha256": hashlib.sha256(
            json.dumps(before, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
        "source_files_unchanged": True,
        "empirical_graphics": len(records),
        "conceptual_graphics": sum(info["kind"] == "conceptual" for _, info in assets.values()),
        "series": list(sources), "rosters": regions,
        "observations": sum(len(graphic["rows"]) for graphic in records),
        "independent_chart_validation": "PASS", "editorial_issues": issues, "pdfs": results,
        "limitations": [
            "Internal review only; O-6 ratification, actual-use rights, Owner and fact-check approval outstanding.",
            "No cartographic geometry ingested or used; no maps or inferred territorial claims.",
            "sRGB screen PDF, not CMYK/PDF-X-4; no bleed, crop marks, imposition or press output intent.",
            "No tagged PDF/UA or embedded alt-text structure. Exact-value and description JSON companions provided.",
            "SVG text depends on installed fonts; font embedding/subsetting and redistribution rights need prepress review.",
            "Stock, wet colour proof, binding dummy and final pagination/signature must be agreed with printer.",
            "Latest non-null values may be old; mixed observation years are not harmonised or causal evidence.",
            "Source precision is retained in labels and JSON; plot geometry uses floating-point coordinates only.",
        ],
    }
    (output / "chart_data.json").write_text(json.dumps(
        {"status": DRAFT, "empirical": records,
         "conceptual": [info for _, info in assets.values() if info["kind"] == "conceptual"]},
        indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = ["# AFRA Publication Production Report", "", DRAFT, "", "## Outputs", ""]
    for result in results:
        lines.append(f"- [{result['file']}]({result['file']}): {result['pages']} pages; "
                     f"{result['source_blocks_and_cells_checked']} source blocks/cells checked; "
                     f"{len(result['missing_content'])} missing; {len(result['blank_pages'])} blank pages; "
                     f"{len(result['text_outside_page'])} text-bound violations.")
    lines += ["", "## Visual Proofing", "",
              "Representative PyMuPDF raster proofs and contact sheets are under previews/. "
              "Raster generation and automated bounds tests do not alone constitute human visual approval.",
              "", "## Editorial Findings", ""] + ["- " + issue for issue in issues]
    lines += ["", "## Remaining Limitations", ""] + ["- " + item for item in manifest["limitations"]]
    lines += ["", "## Reproduction", "", "Run `_tooling/export_publication.py` with ReportLab, matplotlib, "
              "PyMuPDF and Pillow installed. No network access is used. Source snapshot hashes and exact-value "
              "graphic records are in publication_manifest.json and chart_data.json. "
              "Country rosters come from each manuscript, not guessed region membership.", "",
              "All manuscripts and local JSON are parsed from captured bytes; source_hashes identifies those "
              "exact bytes, not a later file read. source_snapshot_sha256 hashes the UTF-8 canonical JSON "
              "of source_hashes (sorted keys, compact separators). The source inventory and hashes are "
              "rechecked before staged outputs are copied. source_files_unchanged describes that check, "
              "not a lock against later author edits. Run only after source authoring has paused.", "",
              "The combined Atlas and Bible are retained alongside seven standalone illustrated Atlas volumes. "
              "Global plates use the disjoint union of the six manuscript rosters, not estimated global totals. "
              "Each PDF lists its source_files and sha256 in the manifest. output_hashes covers PDFs, assets, "
              "SVGs, chart data, previews and this report; it excludes the manifest itself to avoid self-hashing. "
              "Copied output hashes are verified before the manifest is published last. Publication is not an "
              "atomic directory swap: a copy failure withholds the manifest and requires a rebuild."]
    (output / "PRODUCTION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if any(result["missing_content"] or result["blank_pages"] or result["text_outside_page"] for result in results):
        raise EvidenceError("PDF content or page-bound validation failed; publication withheld")
    manifest["output_hashes"] = {
        f"{folder.name}/{path.relative_to(folder).as_posix()}": sha256(path)
        for folder in (output, svg) for path in sorted(folder.rglob("*")) if path.is_file()
    }
    (output / "publication_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    result = build()
    print(json.dumps({"eventType": "publication.build.completed", "status": result["status"],
                      "empirical_graphics": result["empirical_graphics"],
                      "conceptual_graphics": result["conceptual_graphics"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())