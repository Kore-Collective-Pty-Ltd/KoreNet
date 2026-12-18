#!/usr/bin/env python3
"""Generate the KoreNation 3-document sovereign pack for EVERY country and key
institution in the global registry — in the honest proposal format.

For each entity (nation or institution) three PDFs are produced:
  1. Sovereign / Institutional Cooperation Proposal
  2. KoreNet Platform Technical Overview
  3. Development Cooperation & Funding Proposal

HONESTY / GOVERNANCE (deliberate, non-negotiable):
- These are PROPOSAL documents only. They contain NO grant certificate, NO
  committed grant amount, NO proof of funds, NO settlement/UETR/ledger record.
- The registry's "grant_usd" figures are intentionally NOT rendered. Funding is
  described as indicative and subject to due diligence, agreement and availability.
- The technical document contains NO secrets (keys/tokens/connection strings);
  credentials are provisioned via Azure Key Vault + Workload Identity only.
- Facts used (name, capital/HQ, central bank, currency, region) come straight
  from the registry — nothing about ports/commodities is invented per entity.
"""

from __future__ import annotations

import importlib.util
import os
import re
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Load the registry directly (bypass sovereign/__init__.py fastapi deps)
# ---------------------------------------------------------------------------
_REG_PATH = os.path.join(
    "korenet_infrastructure", "sovereign", "global_nations_registry.py"
)
_spec = importlib.util.spec_from_file_location("global_nations_registry", _REG_PATH)
_reg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_reg)
get_all_nations = _reg.get_all_nations
KEY_INSTITUTIONS = _reg.KEY_INSTITUTIONS

# ---------------------------------------------------------------------------
# Branding
# ---------------------------------------------------------------------------
NAVY = colors.HexColor("#0B1F3A")
NAVY_LIGHT = colors.HexColor("#16335C")
GOLD = colors.HexColor("#C6A15B")
GOLD_LIGHT = colors.HexColor("#E4D2A6")
INK = colors.HexColor("#1A1A1A")
SLATE = colors.HexColor("#4A5568")
PAPER = colors.HexColor("#FBFAF6")
LINE = colors.HexColor("#D8D2C2")

ORG = "Kore Collective (Pty) Ltd"
ORG_REG = "Reg 2020/118214/07"
NCRCP = "NCRCP5973"
BRAND = "KoreNation"
CONTACT = "operations@korenet.cloud"
ANCHOR = "the Republic of South Africa and African partner states"
TODAY = datetime.now(timezone.utc).strftime("%d %B %Y")
YEAR = datetime.now(timezone.utc).strftime("%Y")


def _styles():
    b = getSampleStyleSheet()
    s = {}
    s["brand"] = ParagraphStyle(
        "brand",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=27,
        textColor=GOLD,
        alignment=TA_CENTER,
        leading=31,
    )
    s["csub"] = ParagraphStyle(
        "csub",
        parent=b["Normal"],
        fontName="Helvetica",
        fontSize=11,
        textColor=colors.white,
        alignment=TA_CENTER,
        leading=16,
    )
    s["ctitle"] = ParagraphStyle(
        "ctitle",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=colors.white,
        alignment=TA_CENTER,
        leading=25,
    )
    s["cgold"] = ParagraphStyle(
        "cgold",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=GOLD_LIGHT,
        alignment=TA_CENTER,
        leading=19,
    )
    s["h1"] = ParagraphStyle(
        "h1",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=NAVY,
        leading=17,
        spaceBefore=12,
        spaceAfter=5,
    )
    s["h2"] = ParagraphStyle(
        "h2",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=NAVY_LIGHT,
        leading=15,
        spaceBefore=9,
        spaceAfter=3,
    )
    s["body"] = ParagraphStyle(
        "body",
        parent=b["Normal"],
        fontName="Helvetica",
        fontSize=10,
        textColor=INK,
        leading=15,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    s["bullet"] = ParagraphStyle(
        "bullet", parent=s["body"], leftIndent=14, spaceAfter=3
    )
    s["addr"] = ParagraphStyle(
        "addr", parent=s["body"], alignment=TA_LEFT, spaceAfter=2
    )
    s["cell"] = ParagraphStyle(
        "cell",
        parent=b["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=INK,
        leading=12,
    )
    s["cellh"] = ParagraphStyle(
        "cellh",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.white,
        leading=12,
    )
    s["small"] = ParagraphStyle(
        "small",
        parent=b["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=SLATE,
        leading=11,
        alignment=TA_JUSTIFY,
    )
    s["notice"] = ParagraphStyle(
        "notice",
        parent=b["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=NAVY,
        leading=13,
        alignment=TA_JUSTIFY,
    )
    return s


ST = _styles()


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _cover_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, w, h, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 6 * mm, w, 6 * mm, fill=1, stroke=0)
    canvas.rect(0, 0, w, 6 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(16 * mm, 16 * mm, w - 32 * mm, h - 32 * mm, stroke=1, fill=0)
    canvas.restoreState()


def _body_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(18 * mm, h - 11 * mm, doc._hdr)
    canvas.setFillColor(GOLD_LIGHT)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w - 18 * mm, h - 11 * mm, doc._entity[:48])
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7.3)
    canvas.drawString(
        18 * mm,
        9.5 * mm,
        f"CONFIDENTIAL \u2014 {ORG} ({ORG_REG}). Proposal only; not a grant, offer, or proof of funds.",
    )
    canvas.drawRightString(w - 18 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _doc(path, title, hdr, entity):
    d = BaseDocTemplate(
        path,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=18 * mm,
        title=title,
        author=ORG,
    )
    d._hdr = hdr
    d._entity = entity
    fc = Frame(
        0,
        0,
        *A4,
        id="c",
        leftPadding=28 * mm,
        rightPadding=28 * mm,
        topPadding=40 * mm,
        bottomPadding=40 * mm,
    )
    fb = Frame(d.leftMargin, d.bottomMargin, d.width, d.height, id="b")
    d.addPageTemplates(
        [
            PageTemplate(id="cover", frames=[fc], onPage=_cover_bg),
            PageTemplate(id="body", frames=[fb], onPage=_body_bg),
        ]
    )
    return d


def _table(rows, w0=52):
    data = [[Paragraph(k, ST["cellh"]), Paragraph(v, ST["cell"])] for k, v in rows]
    t = Table(data, colWidths=[w0 * mm, (167 - w0) * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), NAVY_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                ("ROWBACKGROUNDS", (1, 0), (1, -1), [PAPER, colors.white]),
            ]
        )
    )
    return t


def _bul(items):
    return [Paragraph(f"\u2022&nbsp;&nbsp;{i}", ST["bullet"]) for i in items]


def _cover(story, title, subtitle, entity, kind):
    story += [
        Spacer(1, 6 * mm),
        Paragraph(BRAND, ST["brand"]),
        Paragraph(f"{ORG} \u2022 Registered Credit Provider {NCRCP}", ST["csub"]),
        Spacer(1, 22 * mm),
        Paragraph(title, ST["ctitle"]),
        Spacer(1, 5 * mm),
        Paragraph(subtitle, ST["csub"]),
        Spacer(1, 18 * mm),
        Paragraph("Presented to", ST["csub"]),
        Spacer(1, 2 * mm),
        Paragraph(entity, ST["cgold"]),
        Spacer(1, 24 * mm),
        Paragraph(kind, ST["cgold"]),
        Spacer(1, 14 * mm),
        Paragraph(f"Date: {TODAY}", ST["csub"]),
        Paragraph("CONFIDENTIAL", ST["csub"]),
    ]
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())


# ---------------------------------------------------------------------------
# Doc 1 — Cooperation Proposal
# ---------------------------------------------------------------------------
def doc_cooperation(entity: dict, out_dir: str) -> str:
    is_inst = entity.get("_kind") == "institution"
    name = entity["name"]
    path = os.path.join(out_dir, "1_Sovereign_Cooperation_Proposal.pdf")
    d = _doc(
        path,
        f"{BRAND} Cooperation Proposal \u2014 {name}",
        f"{BRAND} \u2022 Cooperation Proposal",
        name,
    )
    st = []
    _cover(
        st,
        (
            "SOVEREIGN COOPERATION PROPOSAL"
            if not is_inst
            else "INSTITUTIONAL COOPERATION PROPOSAL"
        ),
        "Commodities \u2022 Shipping \u2022 Settlement &amp; Payment Corridors",
        name,
        "PROPOSAL",
    )
    if is_inst:
        addr = f"the leadership of {name} ({entity.get('abbr','')})".strip()
        at_glance = [
            ("Institution", name),
            ("Abbreviation", entity.get("abbr", "\u2014")),
            ("Headquarters", entity.get("hq", "\u2014")),
            ("Type", entity.get("type", "\u2014")),
            ("Reference currency", entity.get("currency", "\u2014")),
        ]
        role = "a multilateral / institutional partner in the cooperation framework"
    else:
        addr = f"the {entity.get('central_bank','the central bank')} and the Government of {name}"
        at_glance = [
            ("Country", name),
            ("Capital", entity.get("capital", "\u2014")),
            ("Central bank", entity.get("central_bank", "\u2014")),
            ("Currency", entity.get("currency", "\u2014")),
            ("Region", entity.get("region", "\u2014")),
        ]
        role = "a sovereign partner in the cooperation framework"

    st.append(Paragraph("Addressed to", ST["h1"]))
    st.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    st.append(Paragraph(addr + ",", ST["addr"]))
    st.append(Paragraph(f"Date: {TODAY}", ST["addr"]))
    st.append(
        Paragraph(
            f"From: {ORG} ({ORG_REG}), a registered credit provider ({NCRCP}), on behalf of the {BRAND} framework",
            ST["addr"],
        )
    )
    st.append(Spacer(1, 3 * mm))

    st.append(Paragraph("1. Executive summary", ST["h1"]))
    st.append(
        Paragraph(
            f"{ORG}, through the {BRAND} framework, respectfully invites {name} to participate in a multilateral "
            f"cooperation framework anchored by {ANCHOR}. {name} is proposed as {role}. Cooperation is organised "
            f"around four practical pillars \u2014 commodities and resource trade; shipping and logistics corridors; "
            f"settlement and payment corridors; and trade facilitation and finance \u2014 on transparent, auditable "
            f"and sovereign-respecting terms, using each party's own duly authorised financial rails.",
            ST["body"],
        )
    )

    st.append(Paragraph(f"2. {name} at a glance", ST["h1"]))
    st.append(_table(at_glance))

    st.append(Paragraph("3. Proposed cooperation pillars", ST["h1"]))
    st.append(Paragraph("3.1 Commodities &amp; resource trade", ST["h2"]))
    st.append(
        Paragraph(
            "Structured, transparent trade with standardised contracts, independent quality assay, "
            "price referencing, and provenance tracking from source to delivery \u2014 favouring "
            "beneficiation closer to source.",
            ST["body"],
        )
    )
    st.append(Paragraph("3.2 Shipping &amp; logistics corridors", ST["h2"]))
    st.append(
        Paragraph(
            "Coordinated maritime and inland corridors with harmonised customs documentation, "
            "electronic bills of lading, and agreed Incoterms to reduce dwell time and cost.",
            ST["body"],
        )
    )
    st.append(Paragraph("3.3 Settlement &amp; payment corridors", ST["h2"]))
    st.append(
        Paragraph(
            "Interoperable cross-border payment corridors on real-time gross settlement (RTGS) and the ISO 20022 "
            "standard, using established correspondent banking and, where available, regional rails such as PAPSS, "
            "SADC-RTGS and Buna \u2014 with payment-versus-payment (PvP) risk reduction, netting and clear settlement "
            "finality. All money movement remains on the counterparties' own authorised, central-bank-supervised rails.",
            ST["body"],
        )
    )
    st.append(Paragraph("3.4 Trade facilitation &amp; finance", ST["h2"]))
    st.append(
        Paragraph(
            "Trade instruments (letters of credit, documentary collections, guarantees, supply-chain "
            "finance) aligned with the AfCFTA where applicable and recognised international rules "
            "(UCP 600, URDG).",
            ST["body"],
        )
    )

    st.append(Paragraph("4. Governance, compliance &amp; sovereignty", ST["h1"]))
    for x in _bul(
        [
            "Sovereignty first: each party retains full control of its own currency, central bank, rails and law.",
            "Compliance by design: KYC, AML/CFT and sanctions screening aligned with FATF standards and each jurisdiction's law.",
            "Auditability: every corridor transaction is traceable end to end with a correlation reference.",
            "Fail-closed operations: the technology layer observes and reconciles; it does not execute or reverse payments.",
        ]
    ):
        st.append(x)

    st.append(
        Paragraph("5. Institutional architecture (the role of KoreNet)", ST["h1"])
    )
    st.append(
        Paragraph(
            "KoreNet is proposed strictly as a neutral technology and settlement-infrastructure layer: "
            "corridor orchestration, ISO 20022 messaging, reconciliation and observability. It holds no "
            "depositor funds, issues no currency, and moves no money of its own.",
            ST["body"],
        )
    )

    st.append(Paragraph("6. Proposed roadmap", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Phase 1 \u2014 Memorandum",
                    "Non-binding MoU; working group; confidentiality.",
                ),
                (
                    "Phase 2 \u2014 Design",
                    "Joint corridor design with the central bank / relevant bodies; legal, compliance and technical scoping.",
                ),
                (
                    "Phase 3 \u2014 Pilot",
                    "Limited, supervised technical pilot in a controlled (shadow) posture.",
                ),
                (
                    "Phase 4 \u2014 Go-live",
                    "Phased, gated activation under the parties' own authorised rails, with full audit.",
                ),
            ]
        )
    )

    st.append(Paragraph("7. Invitation &amp; next steps", ST["h1"]))
    st.append(
        Paragraph(
            f"We would be honoured to present this proposal and to agree a Phase 1 memorandum of "
            f"understanding. Correspondence: {CONTACT}.",
            ST["body"],
        )
    )
    st.append(Spacer(1, 4 * mm))
    st.append(
        Paragraph(
            "This document is a proposal for discussion only. It is not an offer of finance, a grant, "
            "a security, a proof of payment, or a binding commitment, and creates no legal obligation "
            "until reduced to a signed agreement between the parties.",
            ST["small"],
        )
    )
    d.build(st)
    return path


# ---------------------------------------------------------------------------
# Doc 2 — Technical Overview (generic, no secrets)
# ---------------------------------------------------------------------------
def doc_technical(entity: dict, out_dir: str) -> str:
    name = entity["name"]
    path = os.path.join(out_dir, "2_KoreNet_Platform_Technical_Overview.pdf")
    d = _doc(
        path,
        f"KoreNet Platform Technical Overview \u2014 {name}",
        f"{BRAND} \u2022 Technical Overview",
        name,
    )
    st = []
    _cover(
        st,
        "KORENET PLATFORM",
        "Technical Overview \u2014 Architecture, Security &amp; Governance",
        name,
        "TECHNICAL DOCUMENT",
    )
    st.append(Paragraph("1. Purpose &amp; scope", ST["h1"]))
    st.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    st.append(
        Paragraph(
            "Descriptive technical overview of the KoreNet platform. It contains <b>no secrets</b> \u2014 "
            "no private keys, tokens, connection strings or signing material. All credentials are "
            "provisioned at runtime from Azure Key Vault via Workload Identity.",
            ST["notice"],
        )
    )
    st.append(Paragraph("2. Platform overview", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Layer 3 \u2014 Connectivity",
                    "Network fabric, routing, messaging and service discovery across corridors.",
                ),
                (
                    "Layer 4 \u2014 S.A.T.O.S.H.I Settlement",
                    "Settlement state machine, ledgering and reconciliation.",
                ),
            ],
            w0=58,
        )
    )
    st.append(
        Paragraph(
            "The platform runs in an observability / diagnostics posture (shadow mode): it reads and "
            "reconciles state and proposes actions; it does not itself execute or reverse payments.",
            ST["body"],
        )
    )
    st.append(Paragraph("3. Architecture", ST["h1"]))
    for x in _bul(
        [
            "Cloud-native on Azure Kubernetes Service (AKS); images from Azure Container Registry (ACR).",
            "Microservice + Model Context Protocol (MCP) fleet for observability and diagnostics.",
            "Event-driven backbone on Azure Service Bus with correlation-tracked events.",
            "Azure SQL accessed read-only for observability via Workload Identity.",
            "Structured JSON logging with a correlationId on every call.",
        ]
    ):
        st.append(x)
    st.append(Paragraph("4. Settlement &amp; payments", ST["h1"]))
    st.append(
        Paragraph(
            "ISO 20022 messaging integrating with RTGS systems and, where applicable, regional rails "
            "(PAPSS, SADC-RTGS). State-changing settlement runs only via the governed runbook path.",
            ST["body"],
        )
    )
    st.append(Paragraph("5. Security &amp; identity", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Transport",
                    "Mutual TLS (mTLS), min TLS 1.3, client certificate required.",
                ),
                (
                    "Service identity",
                    "Unified RS256 JWT; per-agent identity via Workload Identity.",
                ),
                (
                    "Message integrity",
                    "LICK HMAC-SHA256 signatures (signed out, verified in).",
                ),
                (
                    "Secrets",
                    "Azure Key Vault only, via Workload Identity / DefaultAzureCredential.",
                ),
                (
                    "Access model",
                    "Zero-trust, least-privilege, scoped managed identities.",
                ),
                (
                    "CI/CD auth",
                    "OIDC federated credentials (no static cloud credentials).",
                ),
            ],
            w0=42,
        )
    )
    st.append(Paragraph("6. Governance &amp; controls", ST["h1"]))
    st.append(
        Paragraph(
            "Fail-closed by design. State-changing operations run only via the runbook executor after "
            "two gates: an exact human confirmation phrase, and a pre-execution readiness (PNR) preflight "
            "(refused if not armed, kill-switch set, or readiness unreachable). Every caught error is "
            "logged and routed to a mapped Service Bus topic; errors are never silently suppressed.",
            ST["body"],
        )
    )
    st.append(Paragraph("7. Notice", ST["h1"]))
    st.append(
        Paragraph(
            "Provided for technical review. It describes capabilities and controls; it is not an offer, "
            "warranty, or representation of any financial position. Live access is provisioned separately "
            "under least-privilege controls with credentials issued only via Azure Key Vault.",
            ST["notice"],
        )
    )
    d.build(st)
    return path


# ---------------------------------------------------------------------------
# Doc 3 — Development Cooperation & Funding Proposal (conditional, no amounts)
# ---------------------------------------------------------------------------
def doc_funding(entity: dict, out_dir: str) -> str:
    name = entity["name"]
    path = os.path.join(out_dir, "3_Development_Funding_Proposal.pdf")
    d = _doc(
        path,
        f"{BRAND} Development Funding Proposal \u2014 {name}",
        f"{BRAND} \u2022 Funding Proposal",
        name,
    )
    st = []
    _cover(
        st,
        "DEVELOPMENT FUNDING PROPOSAL",
        "A proposed framework for development funding &amp; concessional finance",
        name,
        "PROPOSAL \u2014 subject to due diligence",
    )
    st.append(Paragraph("1. Nature of this document", ST["h1"]))
    st.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    st.append(
        Paragraph(
            f"This is a <b>proposal</b> by {ORG} to explore a development funding and concessional-finance "
            f"programme with {name}. It is a basis for discussion only. It is <b>not</b> a grant, grant "
            f"certificate, offer capable of acceptance, confirmation of funds, or settlement record, and "
            f"commits no money. Any figures discussed later would be indicative and subject to due "
            f"diligence, definitive agreements, regulatory approval and the actual availability of funding.",
            ST["notice"],
        )
    )
    st.append(Paragraph("2. Concept &amp; objectives", ST["h1"]))
    st.append(
        Paragraph(
            "The proposed programme would aim to mobilise development capital toward infrastructure, trade "
            "enablement, food and energy security, digital public infrastructure, and financial-market "
            "deepening \u2014 complementing, not replacing, existing multilateral and bilateral development "
            "finance, and routing support transparently through the partner's own institutions.",
            ST["body"],
        )
    )
    st.append(Paragraph("3. Proposed instruments (indicative)", ST["h1"]))
    for x in _bul(
        [
            "Development grants for defined public-benefit projects, milestone-based and independently verified.",
            "Concessional / blended-finance facilities, subject to credit and legal review.",
            "Trade-enablement and guarantee facilities aligned with recognised international rules.",
            "Technical assistance and capacity-building support.",
        ]
    ):
        st.append(x)
    st.append(
        Paragraph(
            "Instrument sizes, tenors and pricing would be set only in definitive agreements. No amount "
            "is committed by this document.",
            ST["small"],
        )
    )
    st.append(Paragraph("4. Governance &amp; safeguards", ST["h1"]))
    for x in _bul(
        [
            "Sovereignty first: the partner retains full control of its own institutions, law and currency.",
            "KYC, AML/CFT and sanctions screening aligned with FATF standards.",
            "Independent monitoring, evaluation and audit of every disbursement.",
            "Fail-closed controls: no disbursement without verified conditions and dual authorisation.",
        ]
    ):
        st.append(x)
    st.append(Paragraph("5. Disbursement mechanics", ST["h1"]))
    st.append(
        Paragraph(
            "If a programme is agreed, disbursements would flow through the partner's own central bank and "
            "regulated banking system on milestone completion, via standard settlement rails, each with an "
            "audit reference. No funds move on the strength of this proposal.",
            ST["body"],
        )
    )
    st.append(Paragraph("6. Proposed roadmap", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Phase 1 \u2014 Memorandum",
                    "Non-binding MoU; working group; confidentiality.",
                ),
                (
                    "Phase 2 \u2014 Due diligence",
                    "Legal, financial, compliance and impact due diligence; structuring.",
                ),
                (
                    "Phase 3 \u2014 Agreement",
                    "Definitive, binding agreements with conditions precedent.",
                ),
                (
                    "Phase 4 \u2014 Gated disbursement",
                    "Milestone-based, audited disbursement via the partner's own rails.",
                ),
            ]
        )
    )
    st.append(Paragraph("7. Important notices", ST["h1"]))
    st.append(
        Paragraph(
            "This is a proposal for discussion. It is not a grant, grant certificate, letter of award, "
            "offer, guarantee, confirmation of funds, or proof of payment; it confers no right to funding "
            "and creates no legal obligation. Any amounts would be indicative and subject to due diligence, "
            "regulatory approval, funding availability and signed agreements. It must not be presented as "
            "evidence of committed or available funds.",
            ST["notice"],
        )
    )
    d.build(st)
    return path


def build_entity(entity: dict, root: str) -> int:
    slug = (
        _slug(entity.get("abbr") or entity["name"])
        if entity.get("_kind") == "institution"
        else _slug(entity["name"])
    )
    out = os.path.join(
        root,
        ("institutions" if entity.get("_kind") == "institution" else "countries"),
        slug,
    )
    os.makedirs(out, exist_ok=True)
    doc_cooperation(entity, out)
    doc_technical(entity, out)
    doc_funding(entity, out)
    return 3


def main():
    import sys

    root = "sovereign_3doc_packs_output"
    os.makedirs(root, exist_ok=True)
    nations = get_all_nations()
    institutions = [dict(i, _kind="institution") for i in KEY_INSTITUTIONS]
    entities = nations + institutions
    only = sys.argv[1:]
    if only:
        entities = [
            e
            for e in entities
            if _slug(e.get("abbr") or e["name"]) in only or _slug(e["name"]) in only
        ]
    print("=" * 68)
    print(f"{BRAND} 3-DOCUMENT SOVEREIGN PACK GENERATOR")
    print("=" * 68)
    total = 0
    n = 0
    for e in entities:
        try:
            total += build_entity(e, root)
            n += 1
        except Exception as ex:  # noqa: BLE001
            print(f"  ! {e.get('name')}: {ex}")
    print("-" * 68)
    print(
        f"Entities: {n}  |  PDFs: {total}  |  Output: ./{root}/ (countries/ + institutions/)"
    )


if __name__ == "__main__":
    main()
