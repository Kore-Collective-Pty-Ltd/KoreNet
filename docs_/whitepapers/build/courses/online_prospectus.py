"""
KoreNation Sovereign Academy -- Online (HTML) Prospectus.

Single self-contained HTML prospectus rendered to:

    docs/whitepapers/prospectus/online/index.html

This is the online equivalent of the PDF prospectus generator
(docs/whitepapers/build/prospectus.py) and is driven off the same canonical
65-unit certification matrix declared in
docs/whitepapers/build/courses/curriculum.py.

The page is fully self-contained -- inline CSS, inline (vanilla) JavaScript,
no external assets or CDNs -- so it can be opened directly from disk or served
behind any static host. The theme is the sovereign dark palette (navy ground,
antique gold, sovereign teal) and the layout is print-friendly.

Sections:

  * Hero header -- programme title, generated date, headline totals, the
    5-level credential ladder + Sovereign Validator Charter.
  * Credential ladder table -- Associate to Sovereign Auditor plus the
    Sovereign Validator Charter, with weeks / contact hours / pass +
    distinction thresholds taken from LEVELS.
  * One section per programme (Kore Academy, KoreChain-DLT, Role Family),
    grouped by track, one card per unit.
  * A client-side search/filter box that filters unit cards by free text.

Public entry points:

  * ``render_html()`` -> ``str`` -- builds the full HTML document as a string.
  * ``main()``        -> ``int`` -- writes the document and prints a JSON line
    ``{"path": ..., "bytes": ..., "units": 65}``.
"""

from __future__ import annotations

import datetime as _dt
import html
import json
import sys
from pathlib import Path

BUILD_COURSES = Path(__file__).resolve().parent
BUILD = BUILD_COURSES.parent
ROOT = BUILD.parent
OUTPUT_DIR = ROOT / "prospectus" / "online"
OUTPUT_PATH = OUTPUT_DIR / "index.html"

# Import the canonical curriculum by putting its directory on sys.path.
sys.path.insert(0, str(BUILD_COURSES))
from curriculum import (  # type: ignore  # noqa: E402
    LEVELS,
    UNITS,
    Track,
    Unit,
)

# ----------------------------------------------------------------- Palette
NAVY_BG = "#0a0f1e"
NAVY_PANEL = "#111a30"
NAVY_CARD = "#162038"
NAVY_LINE = "#243355"
GOLD = "#ffd166"
GOLD_DIM = "#c9a64f"
TEAL = "#00d2a8"
TEAL_DIM = "#0a9e82"
INK = "#e6ecf7"
INK_DIM = "#9fb0cc"

# Typographic glyphs emitted as HTML entities so the source stays pure ASCII.
MDASH = "&mdash;"
MIDDOT = "&middot;"
HELLIP = "&hellip;"
RARR = "&rarr;"

# Programme display order + headings.
PROGRAMME_ORDER: list[tuple[str, str, str]] = [
    (
        "kore-academy",
        "Kore Academy",
        "The core sovereign banking-platform programme: seven institutional "
        "tracks across the full five-level credential ladder.",
    ),
    (
        "korechain-dlt",
        "KoreChain-DLT",
        "The distributed-ledger programme: five DLT tracks plus the "
        "Sovereign Validator Charter institutional credential.",
    ),
    (
        "role-family",
        "Role Family",
        "Institutional role-family orientations: Technical, Administrative, "
        "Governance, and Operative onboarding doctrine.",
    ),
]

# The credential ladder rendered in the hero + ladder table (in LEVELS order).
LADDER_KEYS: list[str] = [
    "associate",
    "practitioner",
    "engineer",
    "architect",
    "sovereign-auditor",
    "svc-charter",
]


def _e(value: object) -> str:
    """HTML-escape any value."""
    return html.escape(str(value), quote=True)


def _level_name(unit: Unit) -> str:
    if unit.level_key == "orientation":
        return "Orientation"
    return str(LEVELS[unit.level_key]["name"])


def _duration_text(unit: Unit) -> str:
    lvl = unit.level
    if not lvl:
        return "Orientation module &mdash; institutional onboarding cadence."
    return (
        f"{lvl['duration_weeks']} weeks {MIDDOT} {lvl['contact_hours']} contact "
        f"hours {MIDDOT} {lvl['self_study_hours']} self-study hours"
    )


def _prerequisites(unit: Unit) -> list[str]:
    lvl = unit.level
    if not lvl:
        return [
            "KoreID enrolment (CitizenOnly or higher)",
            "No prior credential required -- institutional onboarding module.",
        ]
    return list(lvl.get("prerequisites", []))


def _card_tagline(unit: Unit) -> str:
    lvl = unit.level
    if lvl and lvl.get("tagline"):
        return str(lvl["tagline"])
    return unit.track.tagline


def _search_blob(unit: Unit) -> str:
    """Lower-cased free-text haystack used by the client-side filter."""
    track = unit.track
    parts: list[str] = [
        unit.credential_code,
        unit.title,
        unit.reference,
        unit.programme,
        unit.programme_code,
        _level_name(unit),
        track.name,
        track.code,
        track.tagline,
        _card_tagline(unit),
        *track.anchor_modules,
        *track.regulatory_anchors,
        *(name for name, _ in track.concepts),
    ]
    return " ".join(parts).lower()


# ----------------------------------------------------------------- CSS
def _css() -> str:
    return f"""
:root {{
  --navy-bg: {NAVY_BG};
  --navy-panel: {NAVY_PANEL};
  --navy-card: {NAVY_CARD};
  --navy-line: {NAVY_LINE};
  --gold: {GOLD};
  --gold-dim: {GOLD_DIM};
  --teal: {TEAL};
  --teal-dim: {TEAL_DIM};
  --ink: {INK};
  --ink-dim: {INK_DIM};
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{
  background: var(--navy-bg);
  color: var(--ink);
  font-family: "Segoe UI", "Helvetica Neue", Arial, system-ui, sans-serif;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}
a {{ color: var(--teal); text-decoration: none; }}
.wrap {{ max-width: 1180px; margin: 0 auto; padding: 0 24px 96px; }}

/* ---- Hero ---- */
.hero {{
  background:
    radial-gradient(1100px 460px at 12% -10%, rgba(0,210,168,0.18), transparent 60%),
    radial-gradient(900px 420px at 90% -20%, rgba(255,209,102,0.16), transparent 60%),
    linear-gradient(180deg, #0b1430 0%, var(--navy-bg) 100%);
  border-bottom: 1px solid var(--navy-line);
  padding: 64px 24px 48px;
}}
.hero-inner {{ max-width: 1180px; margin: 0 auto; }}
.eyebrow {{
  letter-spacing: 0.34em; text-transform: uppercase; font-size: 12px;
  color: var(--teal); font-weight: 700; margin: 0 0 14px;
}}
.hero h1 {{
  margin: 0; font-size: clamp(30px, 5vw, 52px); line-height: 1.05;
  color: #fff; font-weight: 800; letter-spacing: 0.01em;
}}
.hero h1 .accent {{ color: var(--gold); }}
.hero .lede {{
  margin: 18px 0 0; max-width: 760px; font-size: 18px; color: var(--ink-dim);
}}
.hero .meta {{ margin-top: 18px; font-size: 13px; color: var(--ink-dim); letter-spacing: 0.04em; }}

.stat-row {{
  display: flex; flex-wrap: wrap; gap: 16px; margin-top: 34px;
}}
.stat {{
  background: rgba(22,32,56,0.7); border: 1px solid var(--navy-line);
  border-radius: 14px; padding: 16px 22px; min-width: 150px;
}}
.stat .n {{ font-size: 30px; font-weight: 800; color: var(--gold); line-height: 1; }}
.stat .l {{ margin-top: 6px; font-size: 12px; text-transform: uppercase;
  letter-spacing: 0.16em; color: var(--ink-dim); }}

.ladder-chips {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 28px; }}
.chip {{
  display: inline-flex; align-items: center; gap: 8px;
  background: rgba(0,210,168,0.08); border: 1px solid var(--teal-dim);
  color: var(--ink); border-radius: 999px; padding: 7px 14px; font-size: 13px;
}}
.chip b {{ color: var(--teal); }}
.chip.charter {{ background: rgba(255,209,102,0.10); border-color: var(--gold-dim); }}
.chip.charter b {{ color: var(--gold); }}

/* ---- Section scaffolding ---- */
section.block {{ margin-top: 56px; }}
h2.section-title {{
  font-size: 26px; color: #fff; margin: 0 0 6px; font-weight: 800;
  border-left: 4px solid var(--gold); padding-left: 14px;
}}
.section-sub {{ color: var(--ink-dim); margin: 0 0 22px; padding-left: 18px; max-width: 820px; }}

/* ---- Ladder table ---- */
.ladder-wrap {{ overflow-x: auto; border: 1px solid var(--navy-line); border-radius: 14px; }}
table.ladder {{ width: 100%; border-collapse: collapse; min-width: 760px; }}
table.ladder th, table.ladder td {{
  padding: 13px 16px; text-align: left; border-bottom: 1px solid var(--navy-line);
  font-size: 14px;
}}
table.ladder thead th {{
  background: var(--navy-panel); color: var(--gold); text-transform: uppercase;
  letter-spacing: 0.1em; font-size: 11.5px; position: sticky; top: 0;
}}
table.ladder tbody tr:nth-child(even) {{ background: rgba(255,255,255,0.015); }}
table.ladder tbody tr.charter td {{ background: rgba(255,209,102,0.05); }}
table.ladder .code-pill {{
  display: inline-block; background: var(--teal-dim); color: #04140f;
  font-weight: 800; border-radius: 6px; padding: 2px 9px; font-size: 12px;
}}
table.ladder tr.charter .code-pill {{ background: var(--gold); }}
table.ladder .lvl-name {{ font-weight: 700; color: #fff; }}
table.ladder .num {{ font-variant-numeric: tabular-nums; }}

/* ---- Search ---- */
.search-bar {{
  position: sticky; top: 0; z-index: 20; background: rgba(10,15,30,0.94);
  backdrop-filter: blur(6px); border-bottom: 1px solid var(--navy-line);
  padding: 14px 0; margin-top: 8px;
}}
.search-bar .wrap {{ padding-bottom: 0; }}
.search-inner {{ display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }}
#prospectus-search {{
  flex: 1 1 320px; background: var(--navy-card); border: 1px solid var(--navy-line);
  color: var(--ink); border-radius: 10px; padding: 12px 16px; font-size: 15px;
}}
#prospectus-search:focus {{ outline: none; border-color: var(--teal); box-shadow: 0 0 0 3px rgba(0,210,168,0.18); }}
#search-count {{ color: var(--ink-dim); font-size: 13px; white-space: nowrap; }}

/* ---- Track group ---- */
.track-group {{ margin-top: 30px; }}
.track-head {{
  display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap;
  border-bottom: 1px dashed var(--navy-line); padding-bottom: 8px; margin-bottom: 18px;
}}
.track-head h3 {{ margin: 0; font-size: 19px; color: var(--teal); font-weight: 700; }}
.track-head .tcode {{
  background: var(--navy-panel); border: 1px solid var(--navy-line);
  border-radius: 6px; padding: 2px 8px; font-size: 12px; color: var(--gold);
  letter-spacing: 0.08em;
}}
.track-head .ttag {{ color: var(--ink-dim); font-size: 13px; }}

/* ---- Cards ---- */
.card-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 18px; }}
.unit-card {{
  background: var(--navy-card); border: 1px solid var(--navy-line);
  border-radius: 14px; padding: 18px 18px 16px; display: flex; flex-direction: column;
}}
.unit-card .uc-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }}
.unit-card .cred {{
  font-weight: 800; color: var(--gold); font-size: 13px; letter-spacing: 0.04em;
  background: rgba(255,209,102,0.10); border: 1px solid var(--gold-dim);
  border-radius: 6px; padding: 3px 9px;
}}
.unit-card .lvl-tag {{
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.12em;
  color: var(--teal); border: 1px solid var(--teal-dim); border-radius: 999px;
  padding: 3px 10px; white-space: nowrap;
}}
.unit-card h4 {{ margin: 12px 0 4px; font-size: 16px; color: #fff; line-height: 1.3; }}
.unit-card .ref {{ font-size: 12px; color: var(--ink-dim); font-variant-numeric: tabular-nums; }}
.unit-card .tagline {{ margin: 10px 0 0; color: var(--ink-dim); font-size: 13.5px; font-style: italic; }}
.uc-field {{ margin-top: 12px; }}
.uc-field .lbl {{
  font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.14em;
  color: var(--gold-dim); font-weight: 700; margin-bottom: 4px;
}}
.uc-field .val {{ font-size: 13px; color: var(--ink); }}
.uc-field ul {{ margin: 4px 0 0; padding-left: 18px; }}
.uc-field li {{ font-size: 12.5px; color: var(--ink-dim); margin-bottom: 2px; }}
.tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.tag {{
  background: rgba(0,210,168,0.07); border: 1px solid var(--navy-line);
  border-radius: 6px; padding: 2px 8px; font-size: 11.5px; color: var(--ink-dim);
}}
.tag.reg {{ background: rgba(255,209,102,0.06); }}
.concepts {{ margin-top: 6px; }}
.concepts details {{ border-top: 1px solid var(--navy-line); padding-top: 8px; }}
.concepts summary {{ cursor: pointer; color: var(--teal); font-size: 12.5px; font-weight: 600; }}
.concepts dl {{ margin: 8px 0 0; }}
.concepts dt {{ color: var(--gold); font-size: 12.5px; font-weight: 700; margin-top: 6px; }}
.concepts dd {{ margin: 1px 0 0; padding: 0; color: var(--ink-dim); font-size: 12px; }}

.no-results {{
  display: none; text-align: center; color: var(--ink-dim); padding: 60px 0; font-size: 16px;
}}
.foot {{ margin-top: 64px; padding-top: 22px; border-top: 1px solid var(--navy-line);
  color: var(--ink-dim); font-size: 12.5px; }}

/* ---- Print ---- */
@media print {{
  body {{ background: #fff; color: #111; }}
  .hero {{ background: #fff; border-bottom: 2px solid #000; padding: 18px 0; }}
  .hero h1, .hero h1 .accent {{ color: #000; }}
  .hero .lede, .hero .meta {{ color: #333; }}
  .stat, .chip, .chip.charter {{ background: #fff; border-color: #999; color: #111; }}
  .stat .n, .chip b, .chip.charter b {{ color: #000; }}
  .search-bar {{ display: none; }}
  h2.section-title {{ color: #000; border-left-color: #000; }}
  .section-sub, .track-head .ttag, .unit-card .tagline, .unit-card .ref,
  .uc-field li, .tag, .concepts dd {{ color: #333; }}
  .track-head h3 {{ color: #000; }}
  .ladder-wrap, table.ladder th, table.ladder td, .unit-card, .track-head .tcode,
  .tag {{ border-color: #999 !important; }}
  table.ladder thead th {{ background: #eee; color: #000; }}
  .unit-card .cred {{ color: #000; background: #f3eccd; }}
  .unit-card h4 {{ color: #000; }}
  .uc-field .lbl {{ color: #444; }}
  .unit-card {{ background: #fff; break-inside: avoid; page-break-inside: avoid; }}
  .concepts details {{ display: block; }}
  .concepts summary {{ display: none; }}
  section.block {{ break-inside: avoid-page; }}
}}
""".strip()


# ----------------------------------------------------------------- HTML fragments
def _hero(generated: str, n_units: int) -> str:
    chips: list[str] = []
    for key in LADDER_KEYS:
        lvl = LEVELS[key]
        cls = "chip charter" if key == "svc-charter" else "chip"
        chips.append(
            f'<span class="{cls}"><b>{_e(lvl["code"])}</b> {_e(lvl["name"])}</span>'
        )
    chips_html = "\n        ".join(chips)
    return f"""
  <header class="hero">
    <div class="hero-inner">
      <p class="eyebrow">KoreNation Sovereign Academy</p>
      <h1>Online <span class="accent">Prospectus</span><br>Courses &amp; Sovereign Credentials</h1>
      <p class="lede">
        The complete certification curriculum of the Kore Nation {MDASH} every course,
        track, and credential across the sovereign banking platform, the
        distributed-ledger programme, and the institutional role families.
      </p>
      <p class="meta">Generated {_e(generated)} {MIDDOT} Self-contained {MIDDOT} Print-ready</p>
      <div class="stat-row">
        <div class="stat"><div class="n">{n_units}</div><div class="l">Course Units</div></div>
        <div class="stat"><div class="n">3</div><div class="l">Programmes</div></div>
        <div class="stat"><div class="n">5</div><div class="l">Level Ladder</div></div>
        <div class="stat"><div class="n">+1</div><div class="l">Validator Charter</div></div>
      </div>
      <div class="ladder-chips">
        {chips_html}
      </div>
    </div>
  </header>""".rstrip()


def _ladder_table() -> str:
    rows: list[str] = []
    for key in LADDER_KEYS:
        lvl = LEVELS[key]
        cls = ' class="charter"' if key == "svc-charter" else ""
        rows.append(f"""        <tr{cls}>
          <td><span class="code-pill">{_e(lvl["code"])}</span></td>
          <td class="lvl-name">{_e(lvl["name"])}</td>
          <td>{_e(lvl["tagline"])}</td>
          <td class="num">{_e(lvl["duration_weeks"])}</td>
          <td class="num">{_e(lvl["contact_hours"])}</td>
          <td class="num">{_e(lvl["bloom_ceiling"])}</td>
          <td class="num">{_e(lvl["pass_threshold"])}%</td>
          <td class="num">{_e(lvl["distinction_threshold"])}%</td>
        </tr>""")
    body = "\n".join(rows)
    return f"""
  <section class="block" id="ladder">
    <h2 class="section-title">The Sovereign Credential Ladder</h2>
    <p class="section-sub">
      Five progressive tiers from Associate to Sovereign Auditor, plus the
      stand-alone Sovereign Validator Charter gated on the DLT Architect tier.
    </p>
    <div class="ladder-wrap">
      <table class="ladder">
        <thead>
          <tr>
            <th>Code</th><th>Level</th><th>Charter</th>
            <th>Weeks</th><th>Contact hrs</th><th>Bloom ceiling</th>
            <th>Pass</th><th>Distinction</th>
          </tr>
        </thead>
        <tbody>
{body}
        </tbody>
      </table>
    </div>
  </section>""".rstrip()


def _unit_card(unit: Unit) -> str:
    track = unit.track
    prereqs = "".join(f"<li>{_e(p)}</li>" for p in _prerequisites(unit))
    modules = "".join(f'<span class="tag">{_e(m)}</span>' for m in track.anchor_modules)
    regs = "".join(
        f'<span class="tag reg">{_e(r)}</span>' for r in track.regulatory_anchors[:3]
    )
    concept_items = "".join(
        f"<dt>{_e(name)}</dt><dd>{_e(desc)}</dd>" for name, desc in track.concepts
    )
    blob = _e(_search_blob(unit))
    return f"""
        <article class="unit-card" data-search="{blob}">
          <div class="uc-top">
            <span class="cred">{_e(unit.credential_code)}</span>
            <span class="lvl-tag">{_e(_level_name(unit))}</span>
          </div>
          <h4>{_e(unit.title)}</h4>
          <div class="ref">{_e(unit.reference)}</div>
          <p class="tagline">{_e(_card_tagline(unit))}</p>
          <div class="uc-field">
            <div class="lbl">Duration</div>
            <div class="val">{_duration_text(unit)}</div>
          </div>
          <div class="uc-field">
            <div class="lbl">Prerequisites</div>
            <ul>{prereqs}</ul>
          </div>
          <div class="uc-field">
            <div class="lbl">Anchor modules</div>
            <div class="tags">{modules}</div>
          </div>
          <div class="uc-field">
            <div class="lbl">Regulatory anchors</div>
            <div class="tags">{regs}</div>
          </div>
          <div class="uc-field concepts">
            <details>
              <summary>Core concept catalogue ({len(track.concepts)})</summary>
              <dl>{concept_items}</dl>
            </details>
          </div>
        </article>""".rstrip()


def _programme_section(programme: str, title: str, sub: str) -> str:
    prog_units = [u for u in UNITS if u.programme == programme]
    # Group by track, preserving first-seen track order.
    groups: dict[str, tuple[Track, list[Unit]]] = {}
    for u in prog_units:
        key = u.track.code
        if key not in groups:
            groups[key] = (u.track, [])
        groups[key][1].append(u)

    group_html: list[str] = []
    for track, units in groups.values():
        cards = "\n".join(_unit_card(u) for u in units)
        group_html.append(f"""
      <div class="track-group" data-track="{_e(track.code)}">
        <div class="track-head">
          <h3>{_e(track.name)}</h3>
          <span class="tcode">{_e(track.code)}</span>
          <span class="ttag">{_e(track.tagline)}</span>
        </div>
        <div class="card-grid">
{cards}
        </div>
      </div>""".rstrip())
    groups_joined = "\n".join(group_html)
    return f"""
  <section class="block programme" data-programme="{_e(programme)}">
    <h2 class="section-title">{_e(title)}</h2>
    <p class="section-sub">{_e(sub)}</p>
{groups_joined}
  </section>""".rstrip()


def _search_script() -> str:
    return r"""
  <script>
  (function () {
    var input = document.getElementById('prospectus-search');
    var countEl = document.getElementById('search-count');
    var cards = Array.prototype.slice.call(document.querySelectorAll('.unit-card'));
    var groups = Array.prototype.slice.call(document.querySelectorAll('.track-group'));
    var sections = Array.prototype.slice.call(document.querySelectorAll('.programme'));
    var noResults = document.getElementById('no-results');
    var total = cards.length;

    function apply() {
      var q = (input.value || '').trim().toLowerCase();
      var terms = q.split(/\s+/).filter(Boolean);
      var visible = 0;
      cards.forEach(function (card) {
        var hay = card.getAttribute('data-search') || '';
        var match = terms.every(function (t) { return hay.indexOf(t) !== -1; });
        card.style.display = match ? '' : 'none';
        if (match) { visible++; }
      });
      groups.forEach(function (g) {
        var any = g.querySelector('.unit-card:not([style*="display: none"])');
        g.style.display = any ? '' : 'none';
      });
      sections.forEach(function (s) {
        var any = s.querySelector('.unit-card:not([style*="display: none"])');
        s.style.display = any ? '' : 'none';
      });
      if (noResults) { noResults.style.display = visible === 0 ? 'block' : 'none'; }
      if (countEl) {
        countEl.textContent = q
          ? (visible + ' of ' + total + ' units')
          : (total + ' units');
      }
    }

    input.addEventListener('input', apply);
    apply();
  })();
  </script>""".rstrip()


def render_html() -> str:
    """Build the complete self-contained HTML prospectus as a string."""
    generated = _dt.datetime.now().strftime("%d %B %Y")
    n_units = len(UNITS)

    sections = "\n".join(
        _programme_section(prog, title, sub) for prog, title, sub in PROGRAMME_ORDER
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>KoreNation Sovereign Academy {MDASH} Online Prospectus</title>
  <meta name="description" content="The complete {n_units}-unit certification curriculum of the KoreNation Sovereign Academy.">
  <style>
{_css()}
  </style>
</head>
<body>
{_hero(generated, n_units)}

  <div class="search-bar">
    <div class="wrap">
      <div class="search-inner">
        <input type="search" id="prospectus-search" placeholder="Filter units {MDASH} search by credential, track, module, concept, regulator{HELLIP}" autocomplete="off">
        <span id="search-count">{n_units} units</span>
      </div>
    </div>
  </div>

  <main class="wrap">
{_ladder_table()}

{sections}

    <p class="no-results" id="no-results">No units match your search.</p>

    <footer class="foot">
      KoreNation Sovereign Academy {MIDDOT} Online Prospectus {MIDDOT} {n_units} course
      units across 3 programmes {MIDDOT} Generated {_e(generated)}. Self-contained
      document {MDASH} no external assets. Driven from the canonical curriculum matrix.
    </footer>
  </main>
{_search_script()}
</body>
</html>
"""


def main() -> int:
    """Render the prospectus to disk and print a JSON summary line."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    html_doc = render_html()
    OUTPUT_PATH.write_text(html_doc, encoding="utf-8")
    summary = {
        "path": str(OUTPUT_PATH),
        "bytes": OUTPUT_PATH.stat().st_size,
        "units": len(UNITS),
    }
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
