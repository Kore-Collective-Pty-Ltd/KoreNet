"""
KoreNation Academy — Course & Certification Prospectus.

Single large-format (A3 portrait) coffee-table-grade PDF rendered to:

    docs/whitepapers/prospectus/korenation-prospectus.pdf

Coverage — every course and credential in the Kore Nation academy:

  * Kore Academy            (35 units: 7 tracks × 5 levels)
  * KoreChain-DLT           (26 units: 5 tracks × 5 levels + Sovereign Validator Charter)
  * Role Family Orientations (4 units: TEC / ADM / GOV / OPS)

Per-unit card on each page: credential code, title, one-paragraph course
narrative, topics covered, duration (weeks / contact / self-study),
prerequisites, anchor modules, regulatory anchors. Typography and palette
match the Kore Nation Atlas (navy + antique gold + ivory, Cinzel + Playfair
Display + Source Serif Pro).

Drives directly off docs/whitepapers/build/courses/curriculum.py so the
prospectus stays in lock-step with the canonical 65-unit / 390-PDF matrix.
"""

from __future__ import annotations

import asyncio
import html
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parent
ASSETS = ROOT / "assets"
HEROES = ASSETS / "heroes"
PROSPECTUS_DIR = ROOT / "prospectus"
PROSPECTUS_DIR.mkdir(parents=True, exist_ok=True)
STAGING = BUILD / "_prospectus_staging"
STAGING.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BUILD / "courses"))
from curriculum import (  # type: ignore  # noqa: E402
    KORE_ACADEMY_TRACKS,
    KORECHAIN_DLT_TRACKS,
    LEVELS,
    ROLE_FAMILIES,
    Track,
    UNITS,
    Unit,
)


# ---------------------------------------------------------------------------
# Editorial palette (matches Kore Nation Atlas)
# ---------------------------------------------------------------------------

NAVY_DEEP = "#061633"
NAVY = "#0a2250"
NAVY_MID = "#12306a"
GOLD_DARK = "#8c6a1d"
GOLD = "#c8a24c"
GOLD_LIGHT = "#eccb6c"
IVORY = "#f7f0d8"
PAPER = "#fbf9f2"
INK = "#14213d"


NAMED_PATHWAYS = [
  {
    "pathway": "Treasury Operator",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT + OPS role family",
    "bundle": "SCR preferred",
    "placement": "Treasury desk · liquidity control · release duty",
  },
  {
    "pathway": "Correspondent Settlement Operator",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS role family",
    "bundle": "CES preferred",
    "placement": "Corridor dispatch · SWIFT ops · settlement control",
  },
  {
    "pathway": "Identity & Signing Administrator",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "TEC optional",
    "placement": "KoreID registry · signing floor · entitlement hygiene",
  },
  {
    "pathway": "Validator Operator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "LCB + VO + TEC role family",
    "bundle": "GOV optional",
    "placement": "Validator lifecycle · epoch rotation · evidence survival",
  },
  {
    "pathway": "Bridge Custodian",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + CT",
    "bundle": "OPS preferred",
    "placement": "Bridge release control · custody evidence · atomic swap duty",
  },
  {
    "pathway": "Incident Commander",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + CES + OPS role family",
    "bundle": "CP optional",
    "placement": "Paging lead · live-fire response · incident attestation",
  },
  {
    "pathway": "Compliance Enforcement Officer",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + GOV or OPS role family",
    "bundle": "SCR preferred",
    "placement": "Sanctions review · release doctrine · evidence escalation",
  },
  {
    "pathway": "Sovereign Solution Architect",
    "issuer": "Kore Academy",
    "anchor": "CP",
    "combination": "CP Architect + one adjacent Practitioner+ track",
    "bundle": "GOV optional",
    "placement": "Cross-track design · go-live review · control-plane doctrine",
  },
  {
    "pathway": "Treasury Auditor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Treasury assurance · release review · quarterly challenge",
  },
  {
    "pathway": "Corridor Onboarding Officer",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Counterparty intake · admission packs · go-live readiness",
  },
  {
    "pathway": "Corridor Recovery Engineer",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + TEC role family",
    "bundle": "CP preferred",
    "placement": "Break-glass recovery · rollback discipline · remediation",
  },
  {
    "pathway": "Ledger Assurance Auditor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV role family",
    "bundle": "BAS preferred",
    "placement": "Validator evidence review · bridge assurance · anchor continuity",
  },
  {
    "pathway": "Card Operations Specialist",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS role family",
    "bundle": "OPS preferred",
    "placement": "Card-rail dispatch · scheme windows · settlement exceptions",
  },
  {
    "pathway": "Access Recovery Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or OPS role family",
    "bundle": "CP preferred",
    "placement": "Identity recovery · signer reset · break-glass restoration",
  },
  {
    "pathway": "Bridge Policy Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV role family",
    "bundle": "CT preferred",
    "placement": "Bridge doctrine · release policy · cross-ledger approval design",
  },
  {
    "pathway": "Corridor Security Architect",
    "issuer": "Kore Academy",
    "anchor": "CP",
    "combination": "CP Architect+ + TEC role family",
    "bundle": "IAS preferred",
    "placement": "Control-plane hardening · signer policy · secure go-live review",
  },
  {
    "pathway": "Settlement Reconciliation Analyst",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM role family",
    "bundle": "CT preferred",
    "placement": "End-of-day balancing · mismatch triage · settlement close",
  },
  {
    "pathway": "Validator Incident Responder",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + OPS or TEC role family",
    "bundle": "LCB preferred",
    "placement": "Validator triage · slashing prevention · anchor recovery",
  },
  {
    "pathway": "Sovereign Entitlement Architect",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + TEC or GOV role family",
    "bundle": "CP preferred",
    "placement": "Least-privilege design · role claims · signer policy",
  },
  {
    "pathway": "Corridor Evidence Analyst",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Evidence-pack review · exception files · decision support",
  },
  {
    "pathway": "Liquidity Coverage Controller",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT + ADM or OPS role family",
    "bundle": "SCR preferred",
    "placement": "Coverage windows · funding sufficiency · release readiness",
  },
  {
    "pathway": "Sanctions Review Analyst",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Sanctions-case prep · hit triage · review-lane support",
  },
  {
    "pathway": "Bridge Incident Commander",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + OPS or TEC role family",
    "bundle": "OPS preferred",
    "placement": "Bridge failure containment · recovery command · custody exceptions",
  },
  {
    "pathway": "Validator Charter Analyst",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV role family",
    "bundle": "LCB preferred",
    "placement": "Charter review · quorum support · validator ratification evidence",
  },
  {
    "pathway": "Cross-Border Release Controller",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS or GOV role family",
    "bundle": "CT preferred",
    "placement": "Cross-border release control · evidence-complete dispatch handoff",
  },
  {
    "pathway": "Signing Ceremony Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Signer ceremony execution · key-material control · witness discipline",
  },
  {
    "pathway": "Corridor Entitlement Administrator",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "CES preferred",
    "placement": "Role claims · access-change hygiene · corridor activation",
  },
  {
    "pathway": "Settlement Assurance Auditor",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Settlement evidence assurance · finality review · exception closure",
  },
  {
    "pathway": "DLT Recovery Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + TEC or GOV role family",
    "bundle": "BAS preferred",
    "placement": "Recovery doctrine · replay planning · degraded DLT authority",
  },
  {
    "pathway": "Evidence Escalation Officer",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or OPS role family",
    "bundle": "OPS preferred",
    "placement": "Escalation framing · case-pack routing · control-lane handoff",
  },
  {
    "pathway": "Correspondent Exception Manager",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM or OPS role family",
    "bundle": "CES preferred",
    "placement": "Exception-lane ownership · remediation · counterparty follow-up",
  },
  {
    "pathway": "Persona Governance Auditor",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Persona assurance · entitlement lineage · governance review",
  },
  {
    "pathway": "Key Rotation Architect",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Engineer+ + TEC role family",
    "bundle": "CP preferred",
    "placement": "Signer rotation design · certificate rollover · crypto transition",
  },
  {
    "pathway": "Corridor Continuity Planner",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + TEC or GOV role family",
    "bundle": "CP preferred",
    "placement": "Continuity design · fallback planning · readiness assurance",
  },
  {
    "pathway": "Bridge Settlement Analyst",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + ADM or OPS role family",
    "bundle": "CT preferred",
    "placement": "Bridge settlement support · custody-state matching · release analysis",
  },
  {
    "pathway": "Sovereign Release Auditor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "SCR preferred",
    "placement": "Release authority review · quorum correctness · evidence sufficiency",
  },
  {
    "pathway": "Treasury Release Governor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Governed release authority · quorum challenge · treasury approval",
  },
  {
    "pathway": "Identity Revocation Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Revocation-event handling · signer authority withdrawal · impact review",
  },
  {
    "pathway": "Access Certification Analyst",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "CP preferred",
    "placement": "Access request review · claim certification · activation support",
  },
  {
    "pathway": "Control Room Duty Officer",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS role family",
    "bundle": "SCR preferred",
    "placement": "Live duty coverage · alert triage · status coordination",
  },
  {
    "pathway": "Validator Evidence Reviewer",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator proof review · evidence sufficiency · attestation quality",
  },
  {
    "pathway": "Bridge Continuity Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + TEC or GOV role family",
    "bundle": "VO preferred",
    "placement": "Bridge resilience design · cross-ledger fallback · failure containment",
  },
]

PATHWAY_FAMILIES = [
  {
    "family": "Treasury & Settlement Operations",
    "pathways": "Treasury Operator · Correspondent Settlement Operator · Card Operations Specialist · Settlement Reconciliation Analyst · Corridor Onboarding Officer · Liquidity Coverage Controller · Correspondent Exception Manager · Treasury Release Governor",
    "focus": "Live rail dispatch, balancing, treasury control, and corridor intake",
  },
  {
    "family": "Identity, Access & Recovery",
    "pathways": "Identity & Signing Administrator · Access Recovery Officer · Sovereign Entitlement Architect · Signing Ceremony Officer · Corridor Entitlement Administrator · Persona Governance Auditor · Key Rotation Architect · Identity Revocation Officer · Access Certification Analyst",
    "focus": "Persona governance, signing-floor hygiene, break-glass recovery, and entitlement design",
  },
  {
    "family": "Operations, Resilience & Security",
    "pathways": "Incident Commander · Corridor Recovery Engineer · Corridor Security Architect · Cross-Border Release Controller · Evidence Escalation Officer · Corridor Continuity Planner · Control Room Duty Officer",
    "focus": "Service continuity, recovery execution, hardening, and secure go-live readiness",
  },
  {
    "family": "Governance, Assurance & Control",
    "pathways": "Compliance Enforcement Officer · Treasury Auditor · Corridor Evidence Analyst · Ledger Assurance Auditor · Sanctions Review Analyst · Settlement Assurance Auditor · Sovereign Release Auditor · Validator Evidence Reviewer",
    "focus": "Evidence review, control challenge, assurance, and policy-backed adjudication",
  },
  {
    "family": "DLT, Bridge & Sovereign Architecture",
    "pathways": "Validator Operator · Validator Incident Responder · Bridge Custodian · Bridge Policy Architect · Sovereign Solution Architect · Bridge Incident Commander · Validator Charter Analyst · DLT Recovery Architect · Bridge Settlement Analyst · Bridge Continuity Architect",
    "focus": "Validator duty, bridge governance, anchor continuity, and cross-track architecture",
  },
]


def _uri(path: Path) -> str:
    return path.resolve().as_uri()


CREST = _uri(ASSETS / "crest.png")
WORDMARK = _uri(ASSETS / "wordmark.png")
SEAL = _uri(ASSETS / "seal.png")
WATERMARK = _uri(ASSETS / "watermark.png")
HERO_COVER = _uri(HEROES / "atlas-cover.png")
HERO_ACADEMY = _uri(HEROES / "koreacademy.png")
HERO_CHAIN = _uri(HEROES / "korechain-certification.png")
HERO_ROLES = _uri(HEROES / "korenet-certification-roles.png")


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
h1 { font-size:44pt; line-height:1.05; margin:0 0 10mm 0; }
h2 { font-size:26pt; line-height:1.15; margin:0 0 6mm 0; }
h3 { font-size:15pt; line-height:1.2; margin:0 0 4mm 0; }
h4 { font-size:12pt; line-height:1.3; margin:0 0 3mm 0; letter-spacing:0.12em; text-transform:uppercase; color:var(--gold-dark); }
.eyebrow {
  font-size:9pt; letter-spacing:0.28em; color:var(--gold-dark);
  text-transform:uppercase; margin-bottom:5mm;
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
  position:absolute; top:36mm; left:50%; transform:translateX(-50%);
  width:62mm; height:auto;
}
.cover .title {
  position:absolute; top:116mm; left:0; right:0; text-align:center;
}
.cover .title .display {
  font-size:52pt; letter-spacing:0.10em; color:var(--ivory);
  font-weight:500; line-height:1.05;
}
.cover .title .display.small { font-size:26pt; letter-spacing:0.18em; margin-top:4mm; color:var(--gold-light); }
.cover .title .sub {
  font-size:13pt; letter-spacing:0.32em; color:var(--gold-light);
  margin-top:8mm; text-transform:uppercase;
}
.cover .hero {
  position:absolute; left:50%; top:196mm; transform:translateX(-50%);
  width:228mm; height:auto; border:1pt solid var(--gold-light);
  box-shadow:0 0 30mm rgba(0,0,0,0.35);
}
.cover .footer {
  position:absolute; bottom:22mm; left:0; right:0; text-align:center;
  color:var(--ivory); letter-spacing:0.28em; font-size:10pt;
}
.cover .seal {
  position:absolute; bottom:30mm; right:26mm; width:32mm; height:auto;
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
  position:absolute; bottom:40mm; right:-60mm;
  width:340mm; height:auto; opacity:0.05; pointer-events:none;
  z-index:0;
}

/* ---------- Typography blocks ---------- */
.pull {
  font-family:'Playfair Display',Georgia,serif; font-style:italic;
  font-size:17pt; line-height:1.35; color:var(--navy);
  border-left:2pt solid var(--gold); padding:4mm 0 4mm 8mm;
  margin:8mm 0;
}
.lede {
  font-family:'Source Serif Pro',Georgia,serif;
  font-size:13.5pt; line-height:1.55; color:var(--navy-deep);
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

/* ---------- Unit card ---------- */
.unit {
  border:0.5pt solid var(--gold);
  background:#fff;
  padding:10mm 10mm 8mm 10mm;
  margin-bottom:8mm;
}
.unit .unit-head {
  display:flex; justify-content:space-between; align-items:baseline;
  margin-bottom:3mm; padding-bottom:3mm;
  border-bottom:0.3pt solid var(--gold-light);
}
.unit .unit-head .cred {
  font-family:'Cinzel',serif; font-size:11pt;
  letter-spacing:0.22em; color:var(--gold-dark);
}
.unit .unit-head .ref {
  font-family:'JetBrains Mono',monospace; font-size:9.5pt;
  color:var(--navy);
}
.unit h3 {
  font-size:17pt; margin:0 0 4mm 0; color:var(--navy-deep);
}
.unit .para {
  font-size:11.5pt; line-height:1.55; color:var(--ink);
  margin: 0 0 4mm 0;
}
.unit .facts {
  display:grid; grid-template-columns:1fr 1fr; gap:3mm 8mm;
  font-size:10pt; margin:4mm 0;
}
.unit .facts .label {
  font-family:'Cinzel',serif; font-size:8.5pt;
  letter-spacing:0.16em; text-transform:uppercase;
  color:var(--gold-dark); margin-bottom:1mm;
}
.unit .facts .val {
  font-size:10.5pt; color:var(--navy); line-height:1.4;
}
.unit .facts li { font-size:9.5pt; line-height:1.4; }
.unit .topics { margin-top:4mm; }
.unit .topics .label {
  font-family:'Cinzel',serif; font-size:8.5pt;
  letter-spacing:0.16em; text-transform:uppercase;
  color:var(--gold-dark); margin-bottom:2mm;
}
.unit .topics ul {
  column-count:2; column-gap:8mm; margin:0;
  font-size:10pt; line-height:1.45;
}

/* ---------- Track intro ---------- */
.track-hero {
  background:linear-gradient(135deg, var(--navy-deep) 0%, var(--navy) 70%);
  color:var(--ivory); padding:18mm 16mm;
  border:1pt solid var(--gold); margin-bottom:6mm;
}
.track-hero .code {
  font-family:'Cinzel',serif; font-size:11pt;
  letter-spacing:0.28em; color:var(--gold-light); text-transform:uppercase;
  margin-bottom:3mm;
}
.track-hero h2 { color:var(--ivory); font-size:30pt; margin-bottom:4mm; }
.track-hero .tagline {
  font-family:'Playfair Display',Georgia,serif; font-style:italic;
  font-size:16pt; color:var(--gold-light); line-height:1.4;
  margin-bottom:4mm;
}
.track-hero .pillars { font-size:10.5pt; line-height:1.55; color:var(--ivory); }
.track-hero .pillars ul { margin-left:5mm; }
.track-hero .pillars li { margin-bottom:1.5mm; }

/* ---------- Credential ladder ---------- */
.ladder {
  display:grid; grid-template-columns:repeat(5, 1fr); gap:6mm;
  margin:6mm 0 10mm 0;
}
.ladder .rung {
  background:#fff; border:0.5pt solid var(--gold);
  padding:6mm 5mm; text-align:center;
  position:relative;
}
.ladder .rung .lvl-code {
  font-family:'Cinzel',serif; font-size:14pt; letter-spacing:0.2em;
  color:var(--gold-dark); margin-bottom:2mm;
}
.ladder .rung .lvl-name {
  font-family:'Cinzel',serif; font-size:13pt;
  color:var(--navy-deep); margin-bottom:2mm;
}
.ladder .rung .lvl-tag {
  font-size:9.5pt; line-height:1.35; color:var(--ink);
  min-height:18mm;
}
.ladder .rung .lvl-dur {
  margin-top:3mm; font-size:9pt; color:var(--gold-dark);
  font-family:'Cinzel',serif; letter-spacing:0.14em;
  padding-top:2mm; border-top:0.3pt solid var(--gold-light);
}

/* ---------- Programme overview ---------- */
.programmes {
  display:grid; grid-template-columns:1fr; gap:6mm;
  margin: 4mm 0 8mm 0;
}
.programmes .prog {
  border:0.5pt solid var(--gold); padding:8mm 10mm; background:#fff;
  display:grid; grid-template-columns: 90mm 1fr; gap:10mm;
}
.programmes .prog img {
  width:90mm; height:90mm; object-fit:cover; border:0.5pt solid var(--gold-light);
}
.programmes .prog h3 { font-size:18pt; margin-bottom:2mm; }
.programmes .prog .cnt { color:var(--gold-dark); font-family:'Cinzel',serif; font-size:10pt; letter-spacing:0.18em; margin-bottom:3mm;}
.programmes .prog p { font-size:11.5pt; line-height:1.55; color:var(--ink); margin-bottom:3mm; }

/* ---------- Pathway diagram ---------- */
.pathway {
  margin: 6mm 0;
  background:#fff; border:0.5pt solid var(--gold); padding:8mm;
}
.pathway .row {
  display:grid; grid-template-columns:32mm repeat(5, 1fr) 32mm; gap:2mm;
  align-items:center; margin-bottom:3mm;
}
.pathway .row .head {
  font-family:'Cinzel',serif; font-size:9pt; letter-spacing:0.16em;
  color:var(--gold-dark); text-transform:uppercase; padding:2mm;
}
.pathway .row .cell {
  background:var(--paper); border:0.3pt solid var(--gold-light);
  padding:3mm; text-align:center;
}
.pathway .row .cell.hdr {
  background:var(--navy); color:var(--gold-light);
  font-family:'Cinzel',serif; letter-spacing:0.14em;
  font-size:9pt; text-transform:uppercase;
}
.pathway .row .cell .code {
  font-family:'JetBrains Mono',monospace; font-size:9pt; color:var(--navy);
}
.pathway .row .cell .ttl {
  font-size:9.5pt; color:var(--navy-deep); line-height:1.3;
  margin-top:1.5mm;
}
"""


# ---------------------------------------------------------------------------
# Per-unit course narrative
# ---------------------------------------------------------------------------

LEVEL_NARRATIVE: dict[str, str] = {
    "associate": (
        "An induction-grade unit that establishes sovereign platform literacy and "
        "doctrinal grounding across the track's anchor modules. Candidates learn "
        "the canonical shapes of the track's subsystems, can read and reproduce "
        "the core evidence envelopes, and can describe the track's regulatory "
        "posture at a working level. The cohort is assessed predominantly on "
        "written examination supplemented by a supervised corridor exercise."
    ),
    "practitioner": (
        "An operational unit that builds on the Associate grounding with live "
        "corridor responsibility. Candidates execute end-to-end flows under "
        "supervision, operate the track's runbooks, reconcile evidence across "
        "the five-ledger stack, and participate in incident triage. Assessment "
        "shifts toward laboratory competence and short-form case defence."
    ),
    "engineer": (
        "A design-grade unit that covers system-level hardening, capacity "
        "planning, cryptographic hygiene, and regulatory anchoring. Candidates "
        "design new corridor shapes, harden existing ones against a named threat "
        "model, and ratify the track's policy bundles. Assessment weights are "
        "balanced between laboratory build-work and a written design paper."
    ),
    "architect": (
        "A doctrine-grade unit that licenses the candidate to set and ratify "
        "cross-track sovereign design. Candidates author and defend a sovereign "
        "design document, sit as co-owner on a corridor, and chair at least one "
        "control-plane rotation. Assessment leans on oral defence (viva) and "
        "ratified design artefacts."
    ),
    "sovereign-auditor": (
        "The independent conscience of the Kore Nation. Candidates receive "
        "institutional authority to audit any corridor, any module, any operator "
        "quorum decision, and to publish findings into the sovereign record. "
        "Assessment is weighted heavily on case defence and requires a signed "
        "Bond-of-Honour re-affirmation before the cohort begins."
    ),
    "orientation": (
        "A role-family orientation unit. Candidates receive the doctrinal, "
        "governance, and operating posture of their role family; the unit does "
        "not confer a technical credential but is a mandatory pre-condition for "
        "every role in the family prior to taking up sovereign-corridor duty."
    ),
}


def unit_paragraph(unit: Unit) -> str:
    base = LEVEL_NARRATIVE.get(unit.level_key, LEVEL_NARRATIVE["associate"])
    track = unit.track
    anchors = ", ".join(track.anchor_modules[:3])
    pillar_suffix = track.doctrinal_pillars[0] if track.doctrinal_pillars else ""
    tail = (
        f" Within the {track.name} track, this level is anchored on "
        f"{anchors} and grounded in the sovereign operating doctrine "
        f"(“{pillar_suffix.rstrip('.')}”)."
    )
    return base + tail


def unit_topics(unit: Unit, count: int = 8) -> list[str]:
    """Distil topics covered from track.concepts + doctrinal_pillars."""
    topics: list[str] = []
    topics.extend(
        unit.track.doctrinal_pillars[: min(3, len(unit.track.doctrinal_pillars))]
    )
    for name, desc in unit.track.concepts[: max(0, count - len(topics))]:
        topics.append(f"{name} — {desc}")
    return topics[:count]


def unit_duration(unit: Unit) -> str:
    if unit.level_key == "orientation":
        return "2 weeks · 30 contact hours · 40 self-study hours"
    lvl = unit.level
    return (
        f"{lvl['duration_weeks']} weeks · {lvl['contact_hours']} contact hours"
        f" · {lvl['self_study_hours']} self-study hours"
    )


def unit_prerequisites(unit: Unit) -> list[str]:
    if unit.level_key == "orientation":
        return [
            "KoreID enrolment (CitizenOnly or higher)",
            "Signed Bond-of-Honour on file",
            "Role-family offer or secondment on record",
        ]
    return unit.level["prerequisites"]


def unit_assessment(unit: Unit) -> str:
    if unit.level_key == "orientation":
        return "Pass / fail — attendance + signed attestation (no graded components)"
    lvl = unit.level
    return (
        f"Written {lvl['written_weight']}% · Laboratory {lvl['lab_weight']}%"
        f" · Viva {lvl['viva_weight']}% — pass {lvl['pass_threshold']}%,"
        f" distinction {lvl['distinction_threshold']}%"
    )


# ---------------------------------------------------------------------------
# Page building blocks
# ---------------------------------------------------------------------------


def _page(
    interior: bool, body: str, running: str = "", pageno: str = "", last: bool = False
) -> str:
    cls = "page interior" if interior else "page cover"
    if last:
        cls += " last"
    frame = (
        '<div class="frame-gold"></div>'
        '<div class="corners"><span class="tl"></span><span class="tr"></span>'
        '<span class="bl"></span><span class="br"></span></div>'
    )
    if interior:
        head = (
            f'<header class="run"><span>{html.escape(running)}</span>'
            f"<span>Kore Nation · Course & Certification Prospectus</span></header>"
        )
        foot = (
            f'<footer class="run"><span>Kore Collective (Pty) Ltd · Reg. 2020/118214/07</span>'
            f"<span>{html.escape(pageno)}</span></footer>"
        )
        seal = f'<img class="bg-seal" src="{SEAL}"/>'
        return (
            f'<section class="{cls}">{frame}{head}{seal}'
            f'<div class="content">{body}</div>{foot}</section>'
        )
    return f'<section class="{cls}">{frame}{body}</section>'


# ---------------------------------------------------------------------------
# Content pages
# ---------------------------------------------------------------------------


def cover_page() -> str:
    body = f"""
      <img class="crest" src="{CREST}"/>
      <div class="title">
        <div class="display">KORE NATION</div>
        <div class="display small">ACADEMY</div>
        <div class="sub">Course &amp; Certification Prospectus</div>
      </div>
      <img class="hero" src="{HERO_COVER}"/>
      <img class="seal" src="{SEAL}"/>
      <div class="footer">Sovereign Edition · 2026 · Kore Collective (Pty) Ltd · Reg. 2020/118214/07</div>
    """
    return _page(False, body)


def foreword_page() -> str:
    body = """
      <div class="kicker">Foreword</div>
      <h1>A Sovereign Academy for a Sovereign Ecosystem</h1>
      <p class="lede">The Kore Nation Academy credentials the people who operate, build, govern and audit the sovereign financial mesh of the Kore Collective. Every course in this prospectus is authored from the production codebase and sovereign operating doctrine — no placeholder pedagogy, no generic financial-services boilerplate.</p>
      <p>The academy rests on a five-rung credential ladder — <strong>Associate → Practitioner → Engineer → Architect → Sovereign Auditor</strong> — that is portable across the three sovereign programmes and all twelve technical tracks. Candidates are not taught about the Kore Nation in abstraction; they are taught the exact subsystems they will later operate — KoreNet.API, KoreVault, RailSync, LICK, KoreID, KoreChain, Sentinel, Hummingbird, KORS.GoLive and the remainder of the module catalogue — under the sovereign operating posture every corridor in production enforces.</p>
      <p class="pull">“Doctrine is the ligament of sovereignty. A credential that is not anchored to live production is ornamental; the Kore Nation does not grant ornamental credentials.”</p>
      <p>Alongside the technical programmes, the academy issues <em>Role-Family Orientations</em> for the four sovereign role families — Technical, Administrative, Governance and Operations — which are mandatory pre-conditions for every role prior to taking up corridor duty. Orientation units are not graded, but an Orientation without a signed Bond-of-Honour is not valid.</p>
      <p>Every unit is continuously re-anchored. If the production codebase advances, the corresponding unit's syllabus, handbook, laboratory runbook, examination bank and case defence scenarios advance with it. Holders of an expired re-attestation are not holders of a live credential; the academy publishes its re-attestation cadence with the same discipline as its primary instruction.</p>
      <p>This prospectus is the single authoritative guide to every unit on offer — 65 units across three programmes, with every level's duration, prerequisites, topic map and anchor modules stated in full. Where a course is still under cohort construction, the unit card indicates the current phase; where a course is in live delivery, the card carries the current delivery cadence.</p>
    """
    return _page(True, body, running="Foreword", pageno="I")


def ladder_page() -> str:
    rungs = ""
    for key in [
        "associate",
        "practitioner",
        "engineer",
        "architect",
        "sovereign-auditor",
    ]:
        lvl = LEVELS[key]
        rungs += f"""
          <div class="rung">
            <div class="lvl-code">{html.escape(lvl['code'])}</div>
            <div class="lvl-name">{html.escape(lvl['name'])}</div>
            <div class="lvl-tag">{html.escape(lvl['tagline'])}</div>
            <div class="lvl-dur">{lvl['duration_weeks']}w · {lvl['contact_hours']}h</div>
          </div>
        """
    body = f"""
      <div class="kicker">Credential Ladder</div>
      <h1>Five Rungs of Sovereign Competence</h1>
      <p class="lede">Every Kore Nation technical credential is a rung on one of twelve tracks. The ladder climbs from induction-grade sovereign literacy to the independent-audit authority of the Sovereign Auditor. Tracks are portable within a programme; cross-walk pathways are published for candidates migrating between programmes.</p>
      <div class="ladder">{rungs}</div>
      <table>
        <thead>
          <tr><th>Rung</th><th>Bloom ceiling</th><th>Written / Lab / Viva</th><th>Pass</th><th>Distinction</th></tr>
        </thead>
        <tbody>
          {"".join(
              f"<tr><td>{html.escape(LEVELS[k]['name'])}</td>"
              f"<td>{html.escape(LEVELS[k]['bloom_ceiling'])}</td>"
              f"<td>{LEVELS[k]['written_weight']}% / {LEVELS[k]['lab_weight']}% / {LEVELS[k]['viva_weight']}%</td>"
              f"<td>{LEVELS[k]['pass_threshold']}%</td>"
              f"<td>{LEVELS[k]['distinction_threshold']}%</td></tr>"
              for k in ["associate","practitioner","engineer","architect","sovereign-auditor"]
          )}
        </tbody>
      </table>
      <p class="pull">Every rung re-attests on a published cadence. A credential without a current attestation on the Kore Society ledger is not a live credential, regardless of how it was originally earned.</p>
    """
    return _page(True, body, running="Credential Ladder", pageno="II")


def programmes_page() -> str:
    ka_count = sum(1 for u in UNITS if u.programme == "kore-academy")
    dlt_count = sum(1 for u in UNITS if u.programme == "korechain-dlt")
    rf_count = sum(1 for u in UNITS if u.programme == "role-family")
    body = f"""
      <div class="kicker">Programmes at a Glance</div>
      <h1>Three Programmes, One Ecosystem</h1>
      <p class="lede">The academy credentials three institutional populations: the operators of the sovereign gateway (Kore Academy), the validators and architects of the sovereign ledger (KoreChain-DLT), and the four sovereign role families that staff every Kore Nation operating surface. The three programmes share a single credential ladder and a single evidence discipline, but each carries its own doctrinal centre of gravity.</p>
      <div class="programmes">
        <div class="prog">
          <img src="{HERO_ACADEMY}"/>
          <div>
            <h3>Kore Academy</h3>
            <div class="cnt">{ka_count} units · 7 tracks · 5 levels</div>
            <p>The institutional programme for operators of the sovereign gateway and its orchestration plane. Seven tracks — Core Platform, Identity &amp; Signing, Corridor Technology, Liquidity &amp; Cross-Border, Compliance &amp; Evidence, Operations &amp; Observability, Security &amp; Continuity — cover every working surface of KoreNet.API, KoreVault, RailSync, LICK, KoreID, Sentinel, Hummingbird and KORS.GoLive.</p>
            <p>Kore Academy credentials are the operational licence to sit on a sovereign control plane; they are the pre-condition for every console, every break-glass procedure, and every rail-connector operator seat.</p>
          </div>
        </div>
        <div class="prog">
          <img src="{HERO_CHAIN}"/>
          <div>
            <h3>KoreChain-DLT</h3>
            <div class="cnt">{dlt_count} units · 5 tracks + Sovereign Validator Charter</div>
            <p>The distributed-ledger programme for validators, bridge operators, DLT-application architects, blockchain-assurance auditors and mining-token operators. Covers Ethereum / Besu consortium topology, Bitcoin-fiat relay, atomic swap, double-anchoring, proof-of-authority rotation, and sovereign validator charter duties.</p>
            <p>The <strong>Sovereign Validator Charter</strong> is an institutional credential on the DLT-Validator-Operations track at Architect tier, gated behind an operator-quorum nomination and a Kore Society ratification.</p>
          </div>
        </div>
        <div class="prog">
          <img src="{HERO_ROLES}"/>
          <div>
            <h3>Role Family Orientations</h3>
            <div class="cnt">{rf_count} units · 4 orientations · ungraded, mandatory</div>
            <p>The four sovereign role families — Technical (TEC), Administrative (ADM), Governance (GOV), Operations (OPS) — carry mandatory orientation units that ground every new entrant in doctrine, evidence discipline and Bond-of-Honour obligations before they take up corridor duty.</p>
            <p>Orientation is not graded, but an orientation without a signed Bond-of-Honour is not valid. Holders of a technical credential who change role family re-sit the orientation for the new family.</p>
          </div>
        </div>
      </div>
    """
    return _page(True, body, running="Programmes at a Glance", pageno="III")


def contents_page(entries: list[tuple[str, str]]) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(code)}</td><td>{html.escape(title)}</td></tr>"
        for code, title in entries
    )
    body = f"""
      <div class="kicker">Contents</div>
      <h1>Index</h1>
      <p class="lede">An auditable table of contents for the full academy catalogue. Entries are ordered programme → track → level, matching the canonical ordering in the curriculum matrix.</p>
      <table>
        <thead><tr><th style="width:90mm;">Reference</th><th>Unit</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    """
    return _page(True, body, running="Contents", pageno="IV")


def track_intro_page(track: Track, programme_label: str, pageno: int) -> str:
    pillars = "".join(f"<li>{html.escape(p)}</li>" for p in track.doctrinal_pillars)
    anchors = ", ".join(track.anchor_modules)
    anchors_html = html.escape(anchors)
    regulatory = "".join(f"<li>{html.escape(r)}</li>" for r in track.regulatory_anchors)
    body = f"""
      <div class="kicker">{html.escape(programme_label)} · Track {html.escape(track.code)}</div>
      <div class="track-hero">
        <div class="code">Track {html.escape(track.code)} · {html.escape(track.slug)}</div>
        <h2>{html.escape(track.name)}</h2>
        <div class="tagline">{html.escape(track.tagline)}</div>
        <div class="pillars">
          <h4 style="color:var(--gold-light);">Doctrinal Pillars</h4>
          <ul>{pillars}</ul>
        </div>
      </div>
      <h3>Anchor Modules</h3>
      <p>{anchors_html}</p>
      <h3>Regulatory Anchors</h3>
      <ul>{regulatory}</ul>
      <h3>Concept Spine</h3>
      <p class="lede">{"The concept spine below is the family&#8217;s non-negotiable vocabulary. Every orientation candidate is assessed against their ability to explain, articulate and embody these concepts in the exact language used by the sovereign operating doctrine." if "orientation" in track.levels and len(track.levels) == 1 else "The concept spine below is the track&#8217;s non-negotiable vocabulary. Every unit in the track — from Associate to Sovereign Auditor — is assessed against its ability to explain, apply and defend these concepts in the exact language used by the production codebase."}</p>
      <table>
        <thead><tr><th>Concept</th><th>Canonical description</th></tr></thead>
        <tbody>
          {"".join(f"<tr><td>{html.escape(n)}</td><td>{html.escape(d)}</td></tr>" for n,d in track.concepts[:16])}
        </tbody>
      </table>
    """
    return _page(
        True, body, running=f"{programme_label} · {track.name}", pageno=str(pageno)
    )


def unit_card_page(unit: Unit, programme_label: str, pageno: int) -> str:
    para = unit_paragraph(unit)
    topics = unit_topics(unit, count=10)
    duration = unit_duration(unit)
    prerequisites = unit_prerequisites(unit)
    assessment = unit_assessment(unit)
    anchors = ", ".join(unit.track.anchor_modules)

    topics_html = "".join(f"<li>{html.escape(t)}</li>" for t in topics)
    prereq_html = "".join(f"<li>{html.escape(p)}</li>" for p in prerequisites)

    level_name = (
        unit.level["name"] if unit.level_key != "orientation" else "Orientation"
    )
    level_tag = (
        unit.level["tagline"]
        if unit.level_key != "orientation"
        else "Role-family induction; mandatory pre-condition to corridor duty."
    )

    body = f"""
      <div class="kicker">{html.escape(programme_label)} · Unit</div>
      <h2>{html.escape(unit.track.name)} — {html.escape(level_name)}</h2>
      <p class="lede">{html.escape(level_tag)}</p>

      <div class="unit">
        <div class="unit-head">
          <span class="cred">{html.escape(unit.credential_code)}</span>
          <span class="ref">{html.escape(unit.reference)}</span>
        </div>
        <h3>{html.escape(unit.title)}</h3>
        <p class="para">{html.escape(para)}</p>

        <div class="facts">
          <div>
            <div class="label">Duration</div>
            <div class="val">{html.escape(duration)}</div>
          </div>
          <div>
            <div class="label">Assessment</div>
            <div class="val">{html.escape(assessment)}</div>
          </div>
          <div>
            <div class="label">Prerequisites</div>
            <ul class="val">{prereq_html}</ul>
          </div>
          <div>
            <div class="label">Anchor Modules</div>
            <div class="val">{html.escape(anchors)}</div>
          </div>
        </div>

        <div class="topics">
          <div class="label">Topics Covered</div>
          <ul>{topics_html}</ul>
        </div>
      </div>

      <p class="pull">Artefact pack per unit: 01 · Syllabus &nbsp; 02 · Student Handbook &nbsp; 03 · Laboratory Corridor Runbook &nbsp; 04 · Mock Examination Bank &nbsp; 05 · Case Defence Scenarios &nbsp; 06 · Instructor Facilitator Guide.</p>
    """
    return _page(
        True,
        body,
        running=f"{programme_label} · {unit.track.name} · {level_name}",
        pageno=str(pageno),
    )


def pathway_page(programme: str, label: str, tracks: list[Track], pageno: int) -> str:
    """Renders a per-programme certification pathway grid."""
    rows = ""
    for track in tracks:
        cells = ""
        for lvl_key in [
            "associate",
            "practitioner",
            "engineer",
            "architect",
            "sovereign-auditor",
        ]:
            if lvl_key not in track.levels:
                cells += '<div class="cell">—</div>'
                continue
            lvl = LEVELS[lvl_key]
            prefix = (
                "KN"
                if programme == "kore-academy"
                else "KN-DLT" if programme == "korechain-dlt" else "KN-RF"
            )
            if programme == "kore-academy":
                cred = f"KN-{lvl['code']}-{track.code}"
            elif programme == "korechain-dlt":
                cred = f"KN-{lvl['code']}-DLT-{track.code}"
            else:
                cred = f"KN-RF-{track.code}"
            cells += (
                '<div class="cell">'
                f'<div class="code">{html.escape(cred)}</div>'
                f'<div class="ttl">{html.escape(track.name[:24])}</div>'
                "</div>"
            )
        rows += f"""
          <div class="row">
            <div class="head">{html.escape(track.code)} · {html.escape(track.name[:22])}</div>
            {cells}
            <div class="head">{html.escape(track.name[:22])}</div>
          </div>
        """

    header_row = """
      <div class="row">
        <div class="head">Track</div>
        <div class="cell hdr">Associate</div>
        <div class="cell hdr">Practitioner</div>
        <div class="cell hdr">Engineer</div>
        <div class="cell hdr">Architect</div>
        <div class="cell hdr">Sovereign Auditor</div>
        <div class="head">Track</div>
      </div>
    """
    body = f"""
      <div class="kicker">Pathways</div>
      <h1>{html.escape(label)} — Certification Pathway</h1>
      <p class="lede">The pathway grid below reads left to right: a candidate climbs the ladder at the pace the sovereign operating doctrine and the candidate's employer agree. Gaps (—) indicate a level not offered in that track (for example, Role-Family Orientations are ungraded single units and do not climb the ladder).</p>
      <div class="pathway">
        {header_row}
        {rows}
      </div>
      <p>Cross-track mobility: a holder of an Engineer credential in one track may challenge the Practitioner-grade paper in an adjacent track with a waived prerequisite chain, subject to anchor-module overlap and the Kore Society registrar's ratification.</p>
      <p>Cross-programme mobility: holders of a <em>Kore Academy — Architect (any track)</em> credential may challenge <em>KoreChain-DLT — Practitioner (any track)</em> directly, and vice-versa, provided the candidate has at least twelve months of corridor tenure on the adjacent programme.</p>
    """
    return _page(True, body, running=f"Pathway · {label}", pageno=str(pageno))


def named_pathways_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['issuer'])}</td>"
        f"<td>{html.escape(item['pathway'])}</td>"
        f"<td>{html.escape(item['anchor'])}</td>"
        f"<td>{html.escape(item['combination'])}</td>"
        f"<td>{html.escape(item['bundle'])}</td>"
        f"<td>{html.escape(item['placement'])}</td></tr>"
        for item in NAMED_PATHWAYS
    )
    body = f"""
      <div class="kicker">Named Pathways</div>
      <h1>Named Pathways &amp; Course Combinations</h1>
      <p class="lede">The ladder grids show the constitutional credential matrix. The catalogue below shows the public-facing duty pathways built from that same matrix: a recognised combination of track, level, and role-family doctrine that tells registrars and employers what a holder is ready to do.</p>
      <table>
        <thead>
          <tr>
            <th style="width:28mm;">Issuer</th>
            <th style="width:50mm;">Pathway</th>
            <th style="width:16mm;">Anchor</th>
            <th>Core combination</th>
            <th style="width:34mm;">Preferred bundle</th>
            <th style="width:64mm;">Typical placement</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Named pathways do not create a fourth credential class. They are a registrar-readable and employer-readable portfolio view over already-issued credentials and live role-family claims.</p>
      <p>Where a preferred bundle is missing, the underlying credential remains valid but the named pathway should be presented as partial rather than fully production-ready for the listed placement.</p>
    """
    return _page(True, body, running="Named Pathways & Course Combinations", pageno=str(pageno))


def pathway_families_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['family'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['focus'])}</td></tr>"
        for item in PATHWAY_FAMILIES
    )
    body = f"""
      <div class="kicker">Pathway Families</div>
      <h1>Pathway Families</h1>
      <p class="lede">The named pathways do not sit as an undifferentiated list. For staffing and prospectus use, they cluster into family views that match how institutions actually structure desks, registries, control rooms, and governance functions.</p>
      <table>
        <thead>
          <tr>
            <th style="width:52mm;">Family</th>
            <th>Included pathways</th>
            <th style="width:70mm;">Staffing focus</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>These family groupings are descriptive staffing lenses, not substitute credentials. The authoritative facts remain the issued track credential, seniority rung, and live role-family claim in the credential envelope.</p>
    """
    return _page(True, body, running="Pathway Families", pageno=str(pageno))


def admissions_page() -> str:
    body = """
      <div class="kicker">Admissions</div>
      <h1>Admissions, Fees &amp; Cadence</h1>
      <h3>Entry requirements</h3>
      <p>Every Kore Nation credential is gated on a KoreID enrolment (CitizenOnly or higher), a signed Bond-of-Honour on file, and, for the non-induction levels, the appropriate prerequisite credential or cross-walk. Candidates without an existing KoreID persona complete enrolment before their cohort induction day.</p>
      <h3>Cohorts and delivery</h3>
      <p>Technical programmes (Kore Academy, KoreChain-DLT) run four cohorts per calendar year, aligned to the Kore Nation operational quarters. Each cohort runs synchronously with live corridor exposure; self-paced completion of some artefacts is permitted up to the published cohort gate, but the gate is firm.</p>
      <h3>Fees</h3>
      <p>Published per cohort by the Kore Society registrar; institutional sponsorship via sovereign corridor operators is available for every technical credential. Role-Family Orientations are fully sponsored by the Kore Collective for all new entrants to a sovereign corridor role.</p>
      <h3>Re-attestation cadence</h3>
      <p>Associate 24 months · Practitioner 18 months · Engineer 18 months · Architect 12 months · Sovereign Auditor 12 months. Orientation units re-sit on role-family change (never expiring while the role family is unchanged).</p>
      <h3>Appeals</h3>
      <p>Candidates who fail a gate may appeal to the Board of Examiners within ten working days. The appeal ledger is maintained by the Kore Society registrar and is published in summary to the sovereign record every quarter. Appeals are heard in the language of the original assessment.</p>
      <h3>Exceptional access</h3>
      <p>The Board of Examiners may, by two-thirds vote, admit a candidate who does not carry the nominal prerequisite but whose sovereign operating history demonstrates equivalent competence. Such admissions are recorded on the sovereign record with the Board's citation.</p>
    """
    return _page(True, body, running="Admissions, Fees & Cadence", pageno="V")


def glossary_page() -> str:
    body = """
      <div class="kicker">Glossary</div>
      <h1>Glossary of Sovereign Terms</h1>
      <div class="two-col">
        <p><strong>APO Pipeline.</strong> Four-state sovereign spendability ladder: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE. Enforced by RailSync on every cross-boundary envelope.</p>
        <p><strong>Bond of Honour.</strong> The sovereign undertaking every operator signs on admission and re-affirms on every step of the credential ladder. A breach is recorded on the Kore Society's Honour Ledger.</p>
        <p><strong>Cohort gate.</strong> The published date after which a cohort's live delivery window closes. Work not submitted by the gate is not assessed.</p>
        <p><strong>Corridor.</strong> A named sovereign flow between two Kore Nation surfaces, with its own policy bundle, entitlement matrix, enforcement state and regulatory posture.</p>
        <p><strong>Credential code.</strong> Short identifier for a unit: KN-{level}-{track} for Kore Academy; KN-{level}-DLT-{track} for KoreChain-DLT; KN-RF-{family} for Role-Family Orientations; KN-SVC for the Sovereign Validator Charter.</p>
        <p><strong>Cross-walk.</strong> An acknowledged mapping of a non-Kore-Nation credential (institutional or academic) onto a Kore Nation rung, ratified by the Board of Examiners.</p>
        <p><strong>Evidence envelope.</strong> A signed message carrying a sovereign event across the mesh. Anchored to KoreChain and retrievable from OmniView.</p>
        <p><strong>KoreChain.</strong> The double-anchored institutional ledger. Authoritative reference for every evidence envelope.</p>
        <p><strong>KoreID.</strong> The sovereign persona, entitlement and attestation service. Binds every signed envelope to a signer certificate.</p>
        <p><strong>LICK.</strong> Liquidity Instrument Control Kernel. The sovereign signing floor; every cross-boundary envelope is LICK-signed.</p>
        <p><strong>OmniView.</strong> The multi-tier ledger visibility plane. Reconciles across the five ledger tiers.</p>
        <p><strong>Orientation.</strong> Mandatory pre-corridor role-family induction unit. Ungraded; invalid without a signed Bond-of-Honour.</p>
        <p><strong>Re-attestation.</strong> Periodic re-sit of a portion of the original assessment, on a published cadence, to maintain a live credential.</p>
        <p><strong>RailSync.</strong> The rail dispatcher and APO enforcement plane. Owns corridor-level spendability.</p>
        <p><strong>Sentinel.</strong> The evidence-driven transaction monitor. Owns corridor state and enforcement posture; dual-enum model (TransactionState 0–12, SentinelState tier escalation).</p>
        <p><strong>Sovereign Auditor.</strong> The independent conscience of the Kore Nation. Authority to audit any corridor, any module, any operator-quorum decision.</p>
        <p><strong>Sovereign Validator Charter.</strong> The institutional KoreChain-DLT credential on the Validator-Operations track at Architect tier, gated by Kore Society ratification.</p>
        <p><strong>UETR.</strong> Unique End-to-End Transaction Reference (UUIDv4). The canonical key on every evidence envelope.</p>
      </div>
    """
    return _page(True, body, running="Glossary", pageno="VI")


def references_page() -> str:
    body = """
      <div class="kicker">References</div>
      <h1>Sovereign References</h1>
      <h3>Published white papers</h3>
      <ul>
        <li><code>docs/whitepapers/koreacademy.md</code> — Kore Academy programme charter</li>
        <li><code>docs/whitepapers/korechain-certification.md</code> — KoreChain-DLT programme charter</li>
        <li><code>docs/whitepapers/korenet-certification-roles.md</code> — Role-family orientation charter</li>
        <li><code>docs/whitepapers/certification-pathways.md</code> — named pathways and course-combination doctrine</li>
        <li><code>docs/whitepapers/certification-pathway-employer-matrix.md</code> — employer-facing staffing and hiring matrix</li>
        <li><code>docs/whitepapers/koreid.md</code>, <code>korevault.md</code>, <code>korechain.md</code>, <code>railsync.md</code>, <code>sentinel.md</code>, <code>hummingbird.md</code>, <code>paylockx.md</code>, <code>kors-golive.md</code> — anchor-module white papers</li>
      </ul>
      <h3>Regulatory &amp; standards anchors</h3>
      <ul>
        <li>ISO 20022 — CBPR+ usage guidelines (PACS.008, PACS.009, CAMT.053, CAMT.054)</li>
        <li>SWIFT CSP — Customer Security Programme</li>
        <li>FATF Recommendation 16 — Wire Transfer Rule</li>
        <li>PSD2 / PSD3 — strong-customer-authentication</li>
        <li>FIPS 140-3 — cryptographic module validation</li>
        <li>NIST SP 800-52 — TLS configuration</li>
        <li>NIST SP 800-63-3 — digital identity guidelines</li>
        <li>PCI-DSS v4 — payment-card data protection</li>
        <li>eIDAS — electronic identification &amp; trust services (EU)</li>
        <li>POPIA · GDPR · MiCA · DORA — data-protection, crypto-asset and digital-operational-resilience regimes</li>
        <li>ICC Uniform Customs &amp; Practice (UCP 600) — documentary credits</li>
        <li>BIS Principles for Financial Market Infrastructures</li>
      </ul>
      <h3>Institutional anchors</h3>
      <ul>
        <li>Kore Collective (Pty) Ltd — Reg. <strong>2020/118214/07</strong></li>
        <li>KoreNet monorepo — <code>github.com/Kore-Collective-Pty-Ltd/KoreNet</code></li>
        <li>Kore Society Sovereign DAO — constitutional membership, Honour Ledger, registrar</li>
        <li>Board of Examiners — appeals, exceptional access, ratifications</li>
      </ul>
      <h3>Colophon</h3>
      <p>Typography: Cinzel and Playfair Display for display, Source Serif Pro for running text, JetBrains Mono for reference codes. Palette: sovereign navy (#0a2250), antique gold (#c8a24c), ivory (#f7f0d8), paper (#fbf9f2). Rendered to A3 portrait, full-bleed, at 300 DPI print quality. Authored from the canonical curriculum matrix in <code>docs/whitepapers/build/courses/curriculum.py</code>; no placeholder content.</p>
    """
    return _page(True, body, running="References", pageno="VII", last=True)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def build_html() -> str:
    pages: list[str] = []

    # Front matter
    pages.append(cover_page())
    pages.append(foreword_page())
    pages.append(ladder_page())
    pages.append(programmes_page())

    # Index (all 65 units)
    entries = [(u.reference, u.title) for u in UNITS]
    pages.append(contents_page(entries))

    pageno = 1

    # Part I — Kore Academy
    for track in KORE_ACADEMY_TRACKS:
        pages.append(track_intro_page(track, "Kore Academy", pageno))
        pageno += 1
        for lvl_key in track.levels:
            unit = next(
                u
                for u in UNITS
                if u.programme == "kore-academy"
                and u.track.code == track.code
                and u.level_key == lvl_key
            )
            pages.append(unit_card_page(unit, "Kore Academy", pageno))
            pageno += 1

    # Part II — KoreChain-DLT
    for track in KORECHAIN_DLT_TRACKS:
        pages.append(track_intro_page(track, "KoreChain-DLT", pageno))
        pageno += 1
        for lvl_key in track.levels:
            unit = next(
                u
                for u in UNITS
                if u.programme == "korechain-dlt"
                and u.track.code == track.code
                and u.level_key == lvl_key
                and u.slug != "dlt-svc-charter"
            )
            pages.append(unit_card_page(unit, "KoreChain-DLT", pageno))
            pageno += 1

    # Sovereign Validator Charter
    svc = next(u for u in UNITS if u.slug == "dlt-svc-charter")
    pages.append(
        unit_card_page(svc, "KoreChain-DLT · Sovereign Validator Charter", pageno)
    )
    pageno += 1

    # Part III — Role Family Orientations
    for family in ROLE_FAMILIES:
        pages.append(track_intro_page(family, "Role Family Orientations", pageno))
        pageno += 1
        unit = next(
            u
            for u in UNITS
            if u.programme == "role-family" and u.track.code == family.code
        )
        pages.append(unit_card_page(unit, "Role Family Orientation", pageno))
        pageno += 1

    # Certification pathways
    pages.append(
        pathway_page("kore-academy", "Kore Academy", KORE_ACADEMY_TRACKS, pageno)
    )
    pageno += 1
    pages.append(
        pathway_page("korechain-dlt", "KoreChain-DLT", KORECHAIN_DLT_TRACKS, pageno)
    )
    pageno += 1
    pages.append(named_pathways_page(pageno))
    pageno += 1
    pages.append(pathway_families_page(pageno))
    pageno += 1

    # Back matter
    pages.append(admissions_page())
    pages.append(glossary_page())
    pages.append(references_page())

    return (
        "<!doctype html><html><head><meta charset='utf-8'/>"
        "<link href='https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&family=JetBrains+Mono:wght@400;500&display=swap' rel='stylesheet'/>"
        f"<style>{CSS}</style>"
        "</head><body>" + "".join(pages) + "</body></html>"
    )


async def render_pdf() -> Path:
    html_str = build_html()
    html_path = STAGING / "prospectus.html"
    html_path.write_text(html_str, encoding="utf-8")
    pdf_path = PROSPECTUS_DIR / "korenation-prospectus.pdf"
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
    print(f"[prospectus] {pdf_path} ({size_kb:.1f} KB)")
    return pdf_path


def main() -> int:
    asyncio.run(render_pdf())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
