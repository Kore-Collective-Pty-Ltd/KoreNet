"""
KoreNation Atlas — sovereign institutional coffee-table companion.

Produces a single large-format (A3 portrait) PDF at:

    docs/whitepapers/atlas/korenation-atlas.pdf

Composition:
  1. Sovereign Cover          — crest + wordmark + seal + AI hero
  2. Foreword & Charter       — constitutional mandate, operator quorum
  3. Ecosystem Constellation  — all 21 modules in one heraldic map
  4. Per-module Plates (×21)  — one editorial plate per module
  5. Operational Flows        — end-to-end corridor walk-through
  6. Jurisdictional Reach     — regulatory anchors by region
  7. Governance Tree          — sovereign operator quorum model
  8. Appendices               — glossary, references

Page size: ISO A3 portrait (297mm × 420mm) with generous full-bleed and
editorial whitespace. Typography: Cinzel / Playfair Display for display,
Source Serif Pro for running text, JetBrains Mono for code lines.
"""

from __future__ import annotations

import asyncio
import html
import math
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parent
ASSETS = ROOT / "assets"
HEROES = ASSETS / "heroes"
ATLAS_DIR = ROOT / "atlas"
ATLAS_DIR.mkdir(parents=True, exist_ok=True)
STAGING = BUILD / "_atlas_staging"
STAGING.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BUILD))
from modules import MODULES, ORDER  # type: ignore  # noqa: E402

NAVY_DEEP = "#061633"
NAVY = "#0a2250"
NAVY_MID = "#12306a"
GOLD_DARK = "#8c6a1d"
GOLD = "#c8a24c"
GOLD_LIGHT = "#eccb6c"
IVORY = "#f7f0d8"
PAPER = "#fbf9f2"
INK = "#14213d"


def _uri(path: Path) -> str:
    return path.resolve().as_uri()


# ---------------------------------------------------------------------------
# Shared CSS
# ---------------------------------------------------------------------------

CSS = r"""
@page { size: A3 portrait; margin: 0; }
:root {
  --navy-deep:#061633; --navy:#0a2250; --navy-mid:#12306a;
  --gold-dark:#8c6a1d; --gold:#c8a24c; --gold-light:#eccb6c;
  --ivory:#f7f0d8; --paper:#fbf9f2; --ink:#14213d;
}
* { box-sizing: border-box; }
html, body { margin:0; padding:0; color:var(--ink); background:#fff; }
body {
  font-family:'Source Serif Pro','EB Garamond',Georgia,serif;
  font-size:12.5pt; line-height:1.6;
  -webkit-font-smoothing:antialiased; text-rendering:geometricPrecision;
}
h1,h2,h3,h4,.display,.eyebrow {
  font-family:'Cinzel','Playfair Display',Georgia,serif;
  letter-spacing:0.04em; color:var(--navy-deep); font-weight:700;
}
h1 { font-size:48pt; line-height:1.05; margin:0 0 12mm 0; }
h2 { font-size:28pt; line-height:1.15; margin:0 0 8mm 0; }
h3 { font-size:16pt; line-height:1.2; margin:0 0 4mm 0; }
.eyebrow {
  font-size:9pt; letter-spacing:0.28em; color:var(--gold-dark);
  text-transform:uppercase; margin-bottom:6mm;
}
.page {
  position:relative; width:297mm; height:420mm;
  page-break-after:always; break-after:page;
  overflow:hidden;
}
.page.last { page-break-after:auto; break-after:auto; }
.frame-gold {
  position:absolute; inset:14mm;
  border:1.2pt solid var(--gold);
  pointer-events:none;
}
.frame-gold::after {
  content:""; position:absolute; inset:3mm;
  border:0.3pt solid var(--gold-light); opacity:0.55;
}
.corners span {
  position:absolute; width:6mm; height:6mm; border:1.2pt solid var(--gold);
}
.corners .tl { top:10mm; left:10mm; border-right:none; border-bottom:none; }
.corners .tr { top:10mm; right:10mm; border-left:none; border-bottom:none; }
.corners .bl { bottom:10mm; left:10mm; border-right:none; border-top:none; }
.corners .br { bottom:10mm; right:10mm; border-left:none; border-top:none; }

/* ---------- Cover ---------- */
.cover {
  color:var(--ivory);
  background:
    radial-gradient(ellipse at 50% 22%, rgba(200,162,76,0.28) 0%, rgba(10,34,80,0) 55%),
    linear-gradient(180deg, var(--navy-mid) 0%, var(--navy) 42%, var(--navy-deep) 100%);
}
.cover .frame-gold { border-color: var(--gold-light); }
.cover .corners span { border-color: var(--gold-light); }
.cover h1, .cover h2, .cover h3 { color: var(--ivory); }
.cover .crest {
  position:absolute; top:38mm; left:50%; transform:translateX(-50%);
  width:64mm; height:auto;
}
.cover .title {
  position:absolute; top:122mm; left:0; right:0; text-align:center;
}
.cover .title .display {
  font-size:56pt; letter-spacing:0.10em; color:var(--ivory);
  font-weight:500; line-height:1.05;
}
.cover .title .sub {
  font-size:14pt; letter-spacing:0.32em; color:var(--gold-light);
  margin-top:6mm; text-transform:uppercase;
}
.cover .hero {
  position:absolute; left:50%; top:178mm; transform:translateX(-50%);
  width:228mm; height:auto; border:1pt solid var(--gold-light);
  box-shadow:0 0 30mm rgba(0,0,0,0.35);
}
.cover .footer {
  position:absolute; bottom:24mm; left:0; right:0; text-align:center;
  color:var(--ivory); letter-spacing:0.28em; font-size:10pt;
}
.cover .seal {
  position:absolute; bottom:34mm; right:28mm; width:34mm; height:auto;
  opacity:0.9;
}

/* ---------- Interior page chrome ---------- */
.page.interior {
  background: var(--paper);
  padding: 32mm 28mm 28mm 28mm;
}
.page.interior header.run {
  position:absolute; top:14mm; left:28mm; right:28mm;
  display:flex; justify-content:space-between; align-items:center;
  color:var(--navy); font-size:9pt; letter-spacing:0.28em;
  text-transform:uppercase;
  border-bottom:0.3pt solid var(--gold);
  padding-bottom:4mm;
}
.page.interior footer.run {
  position:absolute; bottom:14mm; left:28mm; right:28mm;
  display:flex; justify-content:space-between; align-items:center;
  color:var(--navy); font-size:9pt; letter-spacing:0.28em;
  text-transform:uppercase;
  border-top:0.3pt solid var(--gold);
  padding-top:4mm;
}
.page.interior .content { position:relative; z-index:2; }
.page.interior .bg-seal {
  position:absolute; bottom:40mm; right:-40mm;
  width:320mm; height:auto; opacity:0.06; pointer-events:none;
  z-index:0;
}

/* ---------- Typography blocks ---------- */
.pull {
  font-family:'Playfair Display',Georgia,serif; font-style:italic;
  font-size:18pt; line-height:1.35; color:var(--navy);
  border-left:2pt solid var(--gold); padding:4mm 0 4mm 8mm;
  margin:8mm 0;
}
.lede {
  font-family:'Source Serif Pro',Georgia,serif;
  font-size:14pt; line-height:1.55; color:var(--navy-deep);
  margin:0 0 6mm 0;
}
p { margin: 0 0 4mm 0; }
ul { margin: 0 0 4mm 6mm; }
li { margin: 0 0 2mm 0; }

.two-col { column-count:2; column-gap:10mm; }
.three-col { column-count:3; column-gap:8mm; }

.kicker {
  display:inline-block; padding:2mm 5mm;
  background:var(--navy); color:var(--gold-light);
  letter-spacing:0.28em; font-size:9pt; text-transform:uppercase;
  margin-bottom:6mm;
}

/* ---------- Tables ---------- */
table {
  width:100%; border-collapse:collapse; margin:4mm 0 8mm 0;
  font-size:11pt;
}
th, td {
  text-align:left; padding:3mm 4mm; border-bottom:0.3pt solid var(--gold);
  vertical-align:top;
}
th {
  background:var(--navy); color:var(--gold-light);
  font-family:'Cinzel',serif; letter-spacing:0.12em;
  font-size:9pt; text-transform:uppercase;
}

/* ---------- Plates ---------- */
.plate {
  display:grid; grid-template-columns: 120mm 1fr; gap:12mm;
  margin: 6mm 0 10mm 0;
}
.plate img {
  width:120mm; height:120mm; object-fit:cover;
  border:0.5pt solid var(--gold); box-shadow:0 0 6mm rgba(0,0,0,0.15);
}
.plate .meta .name {
  font-family:'Cinzel',serif; font-size:22pt; letter-spacing:0.06em;
  color:var(--navy-deep); margin:0 0 2mm 0;
}
.plate .meta .tagline {
  font-family:'Playfair Display',serif; font-style:italic;
  font-size:13pt; color:var(--navy); margin:0 0 4mm 0;
}
.plate .meta .ref {
  font-size:9pt; letter-spacing:0.28em; color:var(--gold-dark);
  text-transform:uppercase; margin-bottom:4mm;
}
.plate .meta p { font-size:11pt; line-height:1.55; }

/* ---------- Constellation ---------- */
.constellation {
  position:relative; width:100%; height:250mm; margin:8mm 0;
}

/* ---------- Small plates grid ---------- */
.mini-grid {
  display:grid; grid-template-columns: repeat(3, 1fr); gap:6mm;
  margin:6mm 0;
}
.mini-plate {
  border:0.5pt solid var(--gold); padding:4mm;
  background:#fff;
}
.mini-plate img {
  width:100%; height:55mm; object-fit:cover;
  margin-bottom:3mm;
}
.mini-plate .n {
  font-family:'Cinzel',serif; font-size:12pt; color:var(--navy-deep);
  letter-spacing:0.06em; margin-bottom:1mm;
}
.mini-plate .t {
  font-size:9.5pt; font-style:italic; color:var(--navy);
}
"""


# ---------------------------------------------------------------------------
# Page builders
# ---------------------------------------------------------------------------


def _page(
    interior: bool,
    inner_html: str,
    running: str | None = None,
    pageno: str | None = None,
) -> str:
    seal_uri = _uri(ASSETS / "seal.png")
    if not interior:
        return f'<section class="page">{inner_html}</section>'
    header = (
        f'<header class="run"><span>KoreNation Atlas</span><span>{html.escape(running or "")}</span></header>'
        if running
        else ""
    )
    footer = (
        f'<footer class="run">'
        f"<span>Kore Collective (Pty) Ltd · Reg. 2020/118214/07</span>"
        f'<span>{html.escape(pageno or "")}</span>'
        f"</footer>"
    )
    return (
        f'<section class="page interior">'
        f'<img class="bg-seal" src="{seal_uri}"/>'
        f"{header}"
        f'<div class="content">{inner_html}</div>'
        f"{footer}"
        f"</section>"
    )


def cover_page() -> str:
    crest = _uri(ASSETS / "crest.png")
    seal = _uri(ASSETS / "seal.png")
    hero = _uri(HEROES / "atlas-cover.png")
    inner = f"""
      <div class="cover" style="position:absolute; inset:0;">
        <div class="frame-gold"></div>
        <div class="corners">
          <span class="tl"></span><span class="tr"></span>
          <span class="bl"></span><span class="br"></span>
        </div>
        <img class="crest" src="{crest}"/>
        <div class="title">
          <div class="display">KORENATION ATLAS</div>
          <div class="sub">Sovereign Institutional Companion</div>
        </div>
        <img class="hero" src="{hero}"/>
        <img class="seal" src="{seal}"/>
        <div class="footer">KORE COLLECTIVE (PTY) LTD · REG. 2020/118214/07 · SOVEREIGN EDITION · FIRST PRINTING</div>
      </div>
    """
    return f'<section class="page">{inner}</section>'


def charter_page() -> str:
    body = """
      <div class="kicker">Foreword</div>
      <h1>The Sovereign Charter</h1>
      <p class="pull">The Kore Nation is not a brand. It is a sovereign operator quorum with a constitutional mandate and an anchored ledger.</p>
      <div class="two-col">
        <p class="lede">This volume is a sovereign companion to the twenty-one module white papers of the KoreNet platform. It is published under the constitutional mandate of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative, and printed on the authority of the Kore Collective (Pty) Ltd — Reg. 2020/118214/07.</p>
        <p>Where each module paper sets out the doctrine, architecture, interfaces and operational posture of a single subsystem, this Atlas presents the ecosystem as a whole: the constellation of modules, the corridors between them, the jurisdictional reach they accept, the governance tree under which they operate, and the evidence discipline by which they are measured. It is an editorial, coffee-table volume — intended to be read, annotated, and displayed as the canonical reference for the Kore Nation.</p>
        <p>Every plate in this Atlas is drawn from real production components, real cryptographic primitives, real regulatory anchors, and the real operator quorum that governs the platform. There is no placeholder content. There are no diagrammatic approximations. The constellation map, the per-module plates, the governance tree, the jurisdictional anchors and the corridor flows are all authored from the production codebase and the sovereign operating doctrine.</p>
        <p>The Atlas opens with the sovereign charter and closes with the appendices, with the twenty-one modular plates forming the heart of the volume. Each plate carries a hero illustration, a sovereign name card, a doctrinal tagline, a sovereign reference, and a short editorial note framing the module's role in the ecosystem. The Atlas is designed to be consulted alongside the module white papers, not in place of them.</p>
        <p>What follows is, ultimately, a single claim: that sovereign institutional infrastructure is possible — that it can be engineered, operated, attested and governed to the standards of a nation-state, without the overhead or the compromise of a nation-state. The Kore Nation exists to demonstrate that claim in practice.</p>
        <p><strong>— The Operator Quorum, Kore Society Sovereign DAO Cooperative.</strong></p>
      </div>
    """
    return _page(True, body, running="Foreword", pageno="ii")


def constellation_page() -> str:
    # Single-ring constellation: all 21 modules on one sovereign orbit with
    # labels placed OUTSIDE the ring radially so nothing overlaps the central
    # crest. Central shield holds the Kore Nation monogram.
    W, Hv = 1100, 1100
    cx, cy = W / 2, Hv / 2
    ring_r = 360
    parts: list[str] = []
    parts.append(
        f'<svg viewBox="0 0 {W} {Hv}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto;display:block;">'
    )
    parts.append(
        f"<defs>"
        f'<radialGradient id="bg" cx="50%" cy="40%" r="70%">'
        f'<stop offset="0%" stop-color="{NAVY_MID}"/>'
        f'<stop offset="100%" stop-color="{NAVY_DEEP}"/>'
        f"</radialGradient>"
        f'<linearGradient id="goldLG" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{GOLD_LIGHT}"/>'
        f'<stop offset="100%" stop-color="{GOLD_DARK}"/>'
        f"</linearGradient>"
        f"</defs>"
    )
    parts.append(f'<rect x="0" y="0" width="{W}" height="{Hv}" fill="url(#bg)"/>')
    # concentric decorative orbits
    for rr, op in (
        (ring_r - 80, 0.35),
        (ring_r, 0.7),
        (ring_r + 100, 0.25),
        (ring_r + 160, 0.18),
    ):
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{rr}" fill="none" stroke="{GOLD}" '
            f'stroke-width="0.8" opacity="{op}" stroke-dasharray="1 3"/>'
        )
    # soft connector rays (24 spokes)
    for i in range(24):
        a = -math.pi / 2 + i * 2 * math.pi / 24
        x1 = cx + 180 * math.cos(a)
        y1 = cy + 180 * math.sin(a)
        x2 = cx + (ring_r + 160) * math.cos(a)
        y2 = cy + (ring_r + 160) * math.sin(a)
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{GOLD}" stroke-width="0.4" opacity="0.14"/>'
        )
    # central crest shield
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="135" fill="url(#bg)" stroke="url(#goldLG)" stroke-width="3"/>'
    )
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="115" fill="none" stroke="{GOLD_LIGHT}" stroke-width="0.6" opacity="0.7"/>'
    )
    parts.append(
        f'<text x="{cx}" y="{cy-10}" text-anchor="middle" '
        f'font-family="Cinzel,serif" font-size="28" fill="{GOLD_LIGHT}" '
        f'letter-spacing="5">KORE</text>'
    )
    parts.append(
        f'<text x="{cx}" y="{cy+24}" text-anchor="middle" '
        f'font-family="Cinzel,serif" font-size="28" fill="{GOLD_LIGHT}" '
        f'letter-spacing="5">NATION</text>'
    )
    parts.append(
        f'<text x="{cx}" y="{cy+60}" text-anchor="middle" '
        f'font-family="Cinzel,serif" font-size="10" fill="{IVORY}" '
        f'letter-spacing="6" opacity="0.78">SOVEREIGN</text>'
    )
    parts.append(
        f'<text x="{cx}" y="{cy+78}" text-anchor="middle" '
        f'font-family="Cinzel,serif" font-size="10" fill="{IVORY}" '
        f'letter-spacing="6" opacity="0.78">CONSTELLATION</text>'
    )
    # All 21 modules on one ring
    n = len(ORDER)
    for i, s in enumerate(ORDER):
        a = -math.pi / 2 + i * 2 * math.pi / n
        x = cx + ring_r * math.cos(a)
        y = cy + ring_r * math.sin(a)
        meta = MODULES[s]
        label = meta["name"]
        ref = meta["reference"]
        # Node
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="24" fill="{NAVY}" '
            f'stroke="url(#goldLG)" stroke-width="1.6"/>'
        )
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="17" fill="{NAVY_DEEP}" '
            f'stroke="{GOLD_LIGHT}" stroke-width="0.4" opacity="0.9"/>'
        )
        for dx, dy in ((0, -9), (9, 0), (0, 9), (-9, 0)):
            parts.append(
                f'<circle cx="{x+dx:.1f}" cy="{y+dy:.1f}" r="0.9" fill="{GOLD_LIGHT}"/>'
            )
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="{GOLD_LIGHT}"/>')
        # Label positioned OUTSIDE the ring radially
        tx = cx + (ring_r + 55) * math.cos(a)
        ty = cy + (ring_r + 55) * math.sin(a)
        cos_a = math.cos(a)
        if cos_a > 0.25:
            anchor = "start"
        elif cos_a < -0.25:
            anchor = "end"
        else:
            anchor = "middle"
        parts.append(
            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}" '
            f'font-family="Cinzel,serif" font-size="13" fill="{IVORY}" '
            f'letter-spacing="1.8">{html.escape(label)}</text>'
        )
        parts.append(
            f'<text x="{tx:.1f}" y="{ty+16:.1f}" text-anchor="{anchor}" '
            f'font-family="Source Serif Pro,serif" font-size="9" '
            f'fill="{GOLD_LIGHT}" opacity="0.85" letter-spacing="1.2">'
            f"{html.escape(ref)}</text>"
        )
    parts.append("</svg>")
    svg = "".join(parts)
    body = f"""
      <div class="kicker">Chart I</div>
      <h1>Ecosystem Constellation</h1>
      <p class="lede">The twenty-one modules of the Kore Nation arranged in two sovereign orbits — the inner core around which all evidence coheres, and the outer ring of specialised instruments that extend that evidence to regulated rails, sovereign counterparties, and the full breadth of institutional finance.</p>
      <div class="constellation">{svg}</div>
      <p>Every node on this chart is a live, continuously-operated module on the <code>akskoreneet</code> AKS cluster. Every line between nodes represents a versioned, signed, policy-bound interface. Every position is anchored on KoreChain and reconciled by OmniView. The chart is the canonical ecosystem reference; subsequent plates in this Atlas expand each node with its own sovereign doctrine.</p>
    """
    return _page(True, body, running="Chart I — Constellation", pageno="iii")


def plate_page(slug: str, pageno: int) -> str:
    meta = MODULES[slug]
    hero = _uri(HEROES / f"{slug}.png")
    pillars = "".join(
        f"<li><strong>{html.escape(p[0])}.</strong> {html.escape(p[1])}</li>"
        for p in meta["pillars"]
    )
    flow = " → ".join(meta["flow"])
    metrics = "".join(
        f"<tr><td>{html.escape(m)}</td><td>{html.escape(t)}</td><td>{html.escape(d)}</td></tr>"
        for (m, t, d) in meta["metrics"]
    )
    integrations = ", ".join(meta["integrations"])
    body = f"""
      <div class="kicker">Module Plate · {html.escape(meta['reference'])}</div>
      <h1>{html.escape(meta['name'])}</h1>
      <div class="pull">{html.escape(meta['tagline'])}.</div>
      <div class="plate">
        <img src="{hero}"/>
        <div class="meta">
          <div class="ref">{html.escape(meta['classification'])}</div>
          <p><strong>Sovereign pillars.</strong></p>
          <ul>{pillars}</ul>
          <p><strong>Operational flow.</strong> {html.escape(flow)}.</p>
          <p><strong>Adjacent Kore Nation modules.</strong> {html.escape(integrations)}.</p>
        </div>
      </div>
      <h3>Headline Operating Metrics</h3>
      <table>
        <thead><tr><th>Metric</th><th>Target</th><th>Definition</th></tr></thead>
        <tbody>{metrics}</tbody>
      </table>
    """
    return _page(True, body, running=f"Plate · {meta['name']}", pageno=str(pageno))


def flows_page() -> str:
    hero = _uri(HEROES / "atlas-operational-flows.png")
    body = f"""
      <div class="kicker">Chart II</div>
      <h1>Operational Flows</h1>
      <p class="lede">The canonical corridor walk-through across the Kore Nation — from a counterparty instruction at the edge, through LICK attestation, KoreID entitlement, Sentinel enforcement, KoreVault custody, Settlement, and onward to KoreChain anchoring and OmniView reconciliation.</p>
      <img src="{hero}" style="width:100%;height:180mm;object-fit:cover;border:0.5pt solid var(--gold);margin:4mm 0 8mm 0;"/>
      <div class="two-col">
        <p><strong>1 · Ingress.</strong> The counterparty submits a signed instruction to <em>KoreNet.API</em>. The edge verifies the LICK HMAC signature, the KoreID signer certificate and the entitlement token. A missing or invalid element fails the request at the edge.</p>
        <p><strong>2 · Authorise.</strong> The entitlement is consulted against the active policy binding on KoreChain; Sentinel confirms the corridor state; Hummingbird contributes a behavioural score.</p>
        <p><strong>3 · Compose.</strong> <em>KoreOrchestrator</em> composes the plan into stages: debit, route, settle, attest, anchor. Every stage carries its own signed transition envelope.</p>
        <p><strong>4 · Custody.</strong> <em>KoreVault</em> debits the sovereign pool under the APO visibility pipeline; <em>Escrow</em> arms if the instruction is conditional.</p>
        <p><strong>5 · Settle.</strong> <em>KoreSettlement</em> performs the sovereign settlement ceremony; <em>GBCC</em> dispatches to the correspondent rail (SWIFT, RTGS, CBDC, or a crypto bridge via <em>KoreBridge</em>).</p>
        <p><strong>6 · Attest.</strong> <em>LICK</em> signs the outbound envelope; <em>KoreID</em> binds the attestation to a persona; <em>KorePulse</em> emits the real-time signal to dashboards.</p>
        <p><strong>7 · Anchor.</strong> <em>KoreChain</em> anchors the evidence envelope within the quorum-finality window; external anchors on Bitcoin, Ethereum and TRON are emitted at the declared cadence.</p>
        <p><strong>8 · Reconcile.</strong> <em>OmniView</em> reconciles the envelope across the five ledger tiers; any drift is raised as an exception and routed to Sentinel for corridor-level review.</p>
      </div>
    """
    return _page(True, body, running="Chart II — Operational Flows", pageno="—")


def jurisdictions_page() -> str:
    hero = _uri(HEROES / "atlas-jurisdictions.png")
    body = f"""
      <div class="kicker">Chart III</div>
      <h1>Jurisdictional Reach</h1>
      <p class="lede">The regulatory anchors under which Kore Nation corridors operate. The Kore Nation does not assert primacy over these frameworks — it composes with them, honours their data residency, and escalates any conflict to the sovereign operator quorum.</p>
      <img src="{hero}" style="width:100%;height:160mm;object-fit:cover;border:0.5pt solid var(--gold);margin:4mm 0 8mm 0;"/>
      <table>
        <thead><tr><th>Region</th><th>Primary frameworks</th><th>Sovereign posture</th></tr></thead>
        <tbody>
          <tr><td>South Africa</td><td>POPIA · FIC · SARB NPSD · FSCA</td><td>Home jurisdiction; primary data residency in Johannesburg.</td></tr>
          <tr><td>European Union</td><td>GDPR · PSD2 / PSD3 · MiCA · DORA</td><td>EU data residency honoured; ECB / NCA oversight on EUR corridors.</td></tr>
          <tr><td>United Kingdom</td><td>UK GDPR · FCA · PSR</td><td>UK data residency honoured; FCA oversight on GBP corridors.</td></tr>
          <tr><td>United States</td><td>FinCEN · OFAC · FFIEC · NYDFS Part 500</td><td>OFAC screening is a hard ingress precondition on USD corridors.</td></tr>
          <tr><td>International</td><td>FATF Travel Rule · CPMI-IOSCO PFMI · Basel III</td><td>Honoured at corridor level across all regions.</td></tr>
          <tr><td>Kore Nation</td><td>Sovereign constitution</td><td>Fail-closed, evidenced, policy-bound, quorum-governed. Overlay.</td></tr>
        </tbody>
      </table>
    """
    return _page(True, body, running="Chart III — Jurisdictional Reach", pageno="—")


def governance_page() -> str:
    hero = _uri(HEROES / "atlas-governance.png")
    body = f"""
      <div class="kicker">Chart IV</div>
      <h1>Governance Tree</h1>
      <p class="lede">The sovereign operator quorum is the authority of last resort across the Kore Nation. Below that quorum, every module carries its own governance owner, its own corridor owners, and its own change-control matrix; nothing is governed informally.</p>
      <img src="{hero}" style="width:100%;height:170mm;object-fit:cover;border:0.5pt solid var(--gold);margin:4mm 0 8mm 0;"/>
      <table>
        <thead><tr><th>Authority</th><th>Composition</th><th>Mandate</th></tr></thead>
        <tbody>
          <tr><td>Sovereign Operator Quorum</td><td>m-of-n sovereign operators (m ≥ 3)</td><td>Constitutional authority; signs all control-plane changes, cryptographic rotations, policy bundle promotions, and emergency freezes.</td></tr>
          <tr><td>Module Governance Owner</td><td>Named individual per module</td><td>Owns the module white paper, interface versions, risk register, and operational posture.</td></tr>
          <tr><td>Corridor Owner</td><td>Named individual per corridor</td><td>Owns the corridor policy bundle, entitlement matrix, enforcement state, and regulatory posture.</td></tr>
          <tr><td>Incident Commander (on rotation)</td><td>One sovereign operator, 24h rotation</td><td>Owns initial triage and escalation for any KorePulse incident above the P2 threshold.</td></tr>
          <tr><td>External Audit</td><td>Independent sovereign auditors</td><td>Quarterly attestation against the published sovereign posture; exceptions are published.</td></tr>
          <tr><td>Kore Society Sovereign DAO</td><td>Constitutional membership</td><td>Ratifies operator quorum membership, ratifies material governance changes, holds the sovereign treasury.</td></tr>
        </tbody>
      </table>
    """
    return _page(True, body, running="Chart IV — Governance Tree", pageno="—")


def appendices_page() -> str:
    body = """
      <div class="kicker">Appendices</div>
      <h1>Appendices</h1>
      <h3>A · Glossary of Sovereign Terms</h3>
      <div class="two-col">
        <p><strong>UETR.</strong> Unique End-to-End Transaction Reference. The canonical key on every evidence envelope.</p>
        <p><strong>LICK.</strong> Liquidity Instrument Control Kernel. The sovereign signing floor; every cross-boundary envelope is LICK-signed.</p>
        <p><strong>KoreID.</strong> The sovereign persona, entitlement and attestation service. Binds every signed envelope to a signer certificate.</p>
        <p><strong>KoreChain.</strong> The double-anchored institutional ledger. Authoritative reference for all evidence envelopes.</p>
        <p><strong>OmniView.</strong> The multi-tier ledger visibility plane. Reconciles across the five ledger tiers.</p>
        <p><strong>Sentinel.</strong> The evidence-driven transaction monitor. Owns corridor state and enforcement posture.</p>
        <p><strong>APO.</strong> Available / Pending / Outstanding. The visibility pipeline: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.</p>
        <p><strong>Corridor.</strong> A named sovereign flow between two Kore Nation surfaces, with its own policy bundle, entitlement matrix, and enforcement state.</p>
        <p><strong>Policy Binding.</strong> A signed statement by the operator quorum granting a capability within a module. Short-lived, revocable, anchored.</p>
        <p><strong>Quorum-finality window.</strong> The maximum time between a transition and its KoreChain anchor; declared per module, SLA-bound.</p>
      </div>
      <h3>B · Sovereign References</h3>
      <ul>
        <li>Kore Collective (Pty) Ltd — Reg. 2020/118214/07</li>
        <li>KoreNet monorepo — `github.com/Kore-Collective-Pty-Ltd/KoreNet`</li>
        <li>Sovereign operating doctrine — Kore Nation Constitutional Frame</li>
        <li>Module white paper pack — `docs/whitepapers/*.md`</li>
        <li>ISO 20022 · SWIFT MT · PACS.008 / PACS.009 · CAMT.053 / CAMT.054</li>
        <li>FIPS 140-3 · NIST SP 800-52 · PCI-DSS v4 · POPIA · GDPR · MiCA · DORA</li>
      </ul>
      <h3>C · Colophon</h3>
      <p>Typography: Cinzel and Playfair Display for display, Source Serif Pro for running text, JetBrains Mono for technical lines. Palette: sovereign navy, antique gold, ivory, paper. Plates rendered to A3 portrait, full-bleed, at 300 DPI print quality. Imagery generated under sovereign direction using the Kore Collective's in-house aesthetic doctrine; every hero plate carries the sovereign navy + antique gold + ivory palette without text overlays. This first printing is a sovereign edition authorised by the operator quorum.</p>
    """
    return _page(True, body, running="Appendices", pageno="—")


def index_page() -> str:
    items = "".join(
        f'<tr><td>{html.escape(m["reference"])}</td>'
        f'<td>{html.escape(m["name"])}</td>'
        f'<td>{html.escape(m["tagline"])}</td></tr>'
        for s, m in MODULES.items()
    )
    body = f"""
      <div class="kicker">Index</div>
      <h1>Module Index</h1>
      <p class="lede">Twenty-one sovereign modules of the Kore Nation, listed in their canonical order.</p>
      <table>
        <thead><tr><th>Ref.</th><th>Module</th><th>Sovereign tagline</th></tr></thead>
        <tbody>{items}</tbody>
      </table>
    """
    return _page(True, body, running="Module Index", pageno="i")


def grid_page() -> str:
    """Visual mini-grid of all 21 module plates on two pages, coffee-table style."""
    tiles = []
    for slug, meta in MODULES.items():
        hero = _uri(HEROES / f"{slug}.png")
        tiles.append(
            f'<div class="mini-plate">'
            f'<img src="{hero}"/>'
            f'<div class="n">{html.escape(meta["name"])}</div>'
            f'<div class="t">{html.escape(meta["tagline"])}</div>'
            f"</div>"
        )
    body = f"""
      <div class="kicker">Chart V</div>
      <h1>Sovereign Portrait</h1>
      <p class="lede">A single editorial impression of the Kore Nation: twenty-one sovereign modules, one ecosystem, one evidence discipline.</p>
      <div class="mini-grid">{''.join(tiles)}</div>
    """
    return _page(True, body, running="Chart V — Sovereign Portrait", pageno="—")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def build_html() -> str:
    pages: list[str] = []
    pages.append(cover_page())
    pages.append(index_page())
    pages.append(charter_page())
    pages.append(constellation_page())
    pages.append(grid_page())
    pageno = 1
    for slug in ORDER:
        pages.append(plate_page(slug, pageno))
        pageno += 1
    pages.append(flows_page())
    pages.append(jurisdictions_page())
    pages.append(governance_page())
    pages.append(appendices_page())
    return (
        "<!doctype html><html><head><meta charset='utf-8'/>"
        "<link href='https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&family=JetBrains+Mono:wght@400;500&display=swap' rel='stylesheet'/>"
        f"<style>{CSS}</style>"
        "</head><body>" + "".join(pages) + "</body></html>"
    )


async def render_pdf() -> Path:
    html_str = build_html()
    html_path = STAGING / "atlas.html"
    html_path.write_text(html_str, encoding="utf-8")
    pdf_path = ATLAS_DIR / "korenation-atlas.pdf"
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page()
            await page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            await page.wait_for_timeout(1500)
            await page.emulate_media(media="print")
            await page.pdf(
                path=str(pdf_path),
                width="297mm",
                height="420mm",
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )
        finally:
            await browser.close()
    size_kb = pdf_path.stat().st_size / 1024
    print(f"[atlas] {pdf_path} ({size_kb:.1f} KB)")
    return pdf_path


def main() -> int:
    asyncio.run(render_pdf())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
