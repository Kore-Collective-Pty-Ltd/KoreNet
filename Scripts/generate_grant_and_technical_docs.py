#!/usr/bin/env python3
"""Generate two KoreNation-branded institutional PDFs:

  1. KoreNation Sovereign Development Funding Proposal  (a *proposal* only)
  2. KoreNet Platform Technical Overview               (real architecture)

HONESTY / GOVERNANCE CONSTRAINTS (deliberate):
- The funding proposal is a conditional PROPOSAL. It is NOT a grant certificate,
  NOT proof of funds, NOT a settlement record, and asserts no committed money.
  Any amounts are indicative and subject to due diligence, agreement and
  availability.
- The technical document describes the real platform. It contains NO secrets:
  no private keys, no JWTs, no connection strings, no vault/treasury signatures.
  Credentials are always provisioned via Azure Key Vault + Workload Identity;
  this document only references that fact.
"""

from __future__ import annotations

import os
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
TODAY = datetime.now(timezone.utc).strftime("%d %B %Y")
YEAR = datetime.now(timezone.utc).strftime("%Y")


def _styles():
    base = getSampleStyleSheet()
    s = {}
    s["brand"] = ParagraphStyle(
        "brand",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=28,
        textColor=GOLD,
        alignment=TA_CENTER,
        leading=32,
    )
    s["csub"] = ParagraphStyle(
        "csub",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=11,
        textColor=colors.white,
        alignment=TA_CENTER,
        leading=16,
    )
    s["ctitle"] = ParagraphStyle(
        "ctitle",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=21,
        textColor=colors.white,
        alignment=TA_CENTER,
        leading=26,
    )
    s["cgold"] = ParagraphStyle(
        "cgold",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=GOLD_LIGHT,
        alignment=TA_CENTER,
        leading=18,
    )
    s["h1"] = ParagraphStyle(
        "h1",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=NAVY,
        leading=17,
        spaceBefore=13,
        spaceAfter=5,
    )
    s["h2"] = ParagraphStyle(
        "h2",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=NAVY_LIGHT,
        leading=15,
        spaceBefore=9,
        spaceAfter=3,
    )
    s["body"] = ParagraphStyle(
        "body",
        parent=base["Normal"],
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
    s["cell"] = ParagraphStyle(
        "cell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=INK,
        leading=12,
    )
    s["cellh"] = ParagraphStyle(
        "cellh",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.white,
        leading=12,
    )
    s["small"] = ParagraphStyle(
        "small",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=SLATE,
        leading=11,
        alignment=TA_JUSTIFY,
    )
    s["notice"] = ParagraphStyle(
        "notice",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=NAVY,
        leading=13,
        alignment=TA_JUSTIFY,
    )
    s["code"] = ParagraphStyle(
        "code",
        parent=base["Normal"],
        fontName="Courier",
        fontSize=8.5,
        textColor=INK,
        leading=12,
    )
    return s


ST = _styles()
_FOOTER = {"label": "", "note": ""}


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
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7.3)
    canvas.drawString(18 * mm, 9.5 * mm, doc._foot)
    canvas.drawRightString(w - 18 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _doc(path, title, hdr, foot):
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
    d._foot = foot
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


def _cover(story, title, subtitle, kind):
    story += [
        Spacer(1, 6 * mm),
        Paragraph(BRAND, ST["brand"]),
        Paragraph(ORG, ST["csub"]),
        Spacer(1, 24 * mm),
        Paragraph(title, ST["ctitle"]),
        Spacer(1, 5 * mm),
        Paragraph(subtitle, ST["csub"]),
        Spacer(1, 26 * mm),
        Paragraph(kind, ST["cgold"]),
        Spacer(1, 24 * mm),
        Paragraph(f"Date: {TODAY}", ST["csub"]),
        Paragraph("CONFIDENTIAL", ST["csub"]),
        Paragraph(f"{ORG} \u2022 {ORG_REG}", ST["csub"]),
    ]
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())


# ---------------------------------------------------------------------------
# Document 1 — Sovereign Development Funding Proposal
# ---------------------------------------------------------------------------
def build_funding_proposal(out_dir) -> str:
    path = os.path.join(
        out_dir, "KoreNation_Sovereign_Development_Funding_Proposal.pdf"
    )
    d = _doc(
        path,
        "KoreNation Sovereign Development Funding Proposal",
        f"{BRAND}  \u2022  Sovereign Development Funding Proposal",
        "CONFIDENTIAL \u2014 Proposal only. Not a grant certificate, offer, or proof of funds.",
    )
    st = []
    _cover(
        st,
        "SOVEREIGN DEVELOPMENT FUNDING PROPOSAL",
        "A proposed framework for development funding &amp; concessional finance",
        "PROPOSAL \u2014 subject to due diligence &amp; agreement",
    )

    st.append(Paragraph("1. Purpose &amp; nature of this document", ST["h1"]))
    st.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    st.append(
        Paragraph(
            f"This document is a <b>proposal</b> by {ORG}, through the {BRAND} framework, to explore the "
            f"establishment of a development funding and concessional-finance programme with interested "
            f"sovereign and institutional partners. It is a basis for discussion only. It is <b>not</b> a "
            f"grant, a grant certificate, an offer capable of acceptance, a confirmation of funds, or a "
            f"settlement record, and it commits no money. Any figures are indicative and are subject to due "
            f"diligence, definitive agreements, regulatory approval, and the actual availability of funding.",
            ST["notice"],
        )
    )

    st.append(Paragraph("2. Concept &amp; objectives", ST["h1"]))
    st.append(
        Paragraph(
            "The proposed programme would aim to mobilise development capital toward infrastructure, trade "
            "enablement, food and energy security, digital public infrastructure, and financial-market "
            "deepening \u2014 with a particular focus on African partner states and the trade corridors "
            "described in the companion cooperation proposals. The intent is to complement, not replace, "
            "existing multilateral and bilateral development finance, and to route support transparently and "
            "auditably through partners' own institutions.",
            ST["body"],
        )
    )

    st.append(Paragraph("3. Proposed instruments (indicative)", ST["h1"]))
    for b in _bul(
        [
            "Development grants for defined public-benefit projects, milestone-based and independently verified.",
            "Concessional and blended-finance facilities (below-market or risk-sharing structures), subject to "
            "credit and legal review.",
            "Trade-enablement and guarantee facilities aligned with recognised international rules.",
            "Technical assistance and capacity-building support.",
        ]
    ):
        st.append(b)
    st.append(
        Paragraph(
            "Instrument sizes, tenors and pricing would be set only in definitive agreements. No amount is "
            "committed by this document.",
            ST["small"],
        )
    )

    st.append(Paragraph("4. Eligibility &amp; allocation framework", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Eligible recipients",
                    "Sovereign entities, central banks, development finance institutions, and "
                    "vetted programme implementers.",
                ),
                (
                    "Selection basis",
                    "Development impact, readiness, governance capacity, and alignment with "
                    "programme objectives.",
                ),
                (
                    "Allocation",
                    "Determined by a joint governance committee under agreed criteria; indicative only "
                    "until agreed.",
                ),
                (
                    "Conditionality",
                    "Milestone-based; funds released only against verified progress and satisfied "
                    "conditions.",
                ),
            ]
        )
    )

    st.append(Paragraph("5. Governance, compliance &amp; safeguards", ST["h1"]))
    for b in _bul(
        [
            "Sovereignty first: recipients retain full control of their own institutions, law and currency.",
            "KYC, AML/CFT and sanctions screening aligned with FATF standards and each jurisdiction's law.",
            "Independent monitoring, evaluation and audit of every disbursement.",
            "Anti-corruption, environmental and social safeguards on funded projects.",
            "Fail-closed controls: no disbursement without verified conditions and dual authorisation.",
        ]
    ):
        st.append(b)

    st.append(Paragraph("6. Disbursement mechanics", ST["h1"]))
    st.append(
        Paragraph(
            "If a programme is agreed, disbursements would flow through the recipient's own central bank and "
            "regulated banking system, on milestone completion, using standard settlement rails (RTGS, ISO "
            "20022, and regional systems such as PAPSS where applicable). Every disbursement would carry an "
            "audit reference and be independently verifiable. No funds move on the strength of this proposal.",
            ST["body"],
        )
    )

    st.append(Paragraph("7. Sources of funding", ST["h1"]))
    st.append(
        Paragraph(
            "The funding sources, mix and quantum would be confirmed during structuring and set out in the "
            "definitive agreements. This proposal makes no representation that any specific funds are "
            "presently available, committed, or on deposit. [Sources and envelope to be confirmed.]",
            ST["body"],
        )
    )

    st.append(Paragraph("8. Proposed roadmap", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Phase 1 \u2014 Memorandum",
                    "Non-binding MoU; joint working group; confidentiality.",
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
                    "Milestone-based, audited disbursement via recipients' own rails.",
                ),
            ]
        )
    )

    st.append(Paragraph("9. Important notices", ST["h1"]))
    st.append(
        Paragraph(
            "This is a proposal for discussion. It is not a grant, grant certificate, letter of award, offer, "
            "guarantee, confirmation of funds, or proof of payment; it confers no right to funding and creates "
            "no legal obligation on any party. Any amounts are indicative and subject to due diligence, "
            "regulatory approval, funding availability and signed definitive agreements. It must not be "
            "presented to any party as evidence of committed or available funds.",
            ST["notice"],
        )
    )
    st.append(Spacer(1, 6 * mm))
    st.append(Paragraph("Respectfully submitted,", ST["body"]))
    st.append(
        Paragraph(
            f"{ORG} \u2014 on behalf of the {BRAND} framework ({ORG_REG})", ST["h2"]
        )
    )
    st.append(Paragraph(f"Correspondence: {CONTACT}", ST["small"]))

    d.build(st)
    return path


# ---------------------------------------------------------------------------
# Document 2 — KoreNet Platform Technical Overview
# ---------------------------------------------------------------------------
def build_technical(out_dir) -> str:
    path = os.path.join(out_dir, "KoreNet_Platform_Technical_Overview.pdf")
    d = _doc(
        path,
        "KoreNet Platform Technical Overview",
        f"{BRAND}  \u2022  KoreNet Platform Technical Overview",
        "CONFIDENTIAL \u2014 Technical overview. Contains no secrets; credentials via Key Vault only.",
    )
    st = []
    _cover(
        st,
        "KORENET PLATFORM",
        "Technical Overview \u2014 Architecture, Security &amp; Governance",
        "TECHNICAL DOCUMENT",
    )

    st.append(Paragraph("1. Purpose &amp; scope", ST["h1"]))
    st.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    st.append(
        Paragraph(
            "This document describes the architecture, security posture, and operational governance of the "
            "KoreNet platform for technical and institutional review. It is descriptive only. It contains "
            "<b>no secrets</b> \u2014 no private keys, no access tokens, no connection strings, and no "
            "signing material. All credentials are provisioned at runtime from Azure Key Vault via Workload "
            "Identity; nothing sensitive is embedded in this document or in source control.",
            ST["notice"],
        )
    )

    st.append(Paragraph("2. Platform overview", ST["h1"]))
    st.append(
        Paragraph(
            "KoreNet is a sovereign-grade connectivity and settlement platform organised in two layers:",
            ST["body"],
        )
    )
    st.append(
        _table(
            [
                (
                    "Layer 3 \u2014 KoreNet Connectivity",
                    "Network fabric, routing, messaging and service discovery "
                    "across corridors and counterparties.",
                ),
                (
                    "Layer 4 \u2014 S.A.T.O.S.H.I Settlement",
                    "The settlement state machine, ledgering, and "
                    "reconciliation for payment and settlement flows.",
                ),
            ],
            w0=58,
        )
    )
    st.append(
        Paragraph(
            "The platform operates in an observability / diagnostics posture (\u201cshadow mode\u201d): it "
            "reads and reconciles operational state and proposes actions, but it does not itself execute or "
            "reverse payments. Money movement always occurs on the counterparties' own regulated banking rails "
            "and central-bank settlement systems.",
            ST["body"],
        )
    )

    st.append(Paragraph("3. Architecture", ST["h1"]))
    for b in _bul(
        [
            "Cloud-native on Azure Kubernetes Service (AKS), images from Azure Container Registry (ACR).",
            "Microservice and Model Context Protocol (MCP) fleet for observability, orchestration and diagnostics.",
            "Event-driven backbone on Azure Service Bus (the EventBus) with structured, correlation-tracked events.",
            "Azure SQL persistence accessed read-only for observability via Workload Identity.",
            "Structured JSON logging with a correlationId on every call for end-to-end traceability.",
        ]
    ):
        st.append(b)

    st.append(Paragraph("4. Settlement &amp; payments", ST["h1"]))
    st.append(
        Paragraph(
            "Settlement interfaces use the ISO 20022 messaging standard and integrate with real-time gross "
            "settlement (RTGS) systems and, where applicable, regional rails such as PAPSS and the SADC-RTGS. "
            "The settlement tier provides pending-queue visibility, reconciliation summaries, exception "
            "handling, and SLA monitoring. State-changing settlement operations are never automatic \u2014 they "
            "run only through the governed runbook path described in \u00a76.",
            ST["body"],
        )
    )

    st.append(Paragraph("5. Security &amp; identity", ST["h1"]))
    st.append(
        _table(
            [
                (
                    "Transport",
                    "Mutual TLS (mTLS), minimum TLS 1.3, client certificate required.",
                ),
                (
                    "Service identity",
                    "Unified RS256 JWT contract; per-agent identity via Workload Identity.",
                ),
                (
                    "Message integrity",
                    "LICK HMAC-SHA256 signatures on inter-service calls (signed out, verified in).",
                ),
                (
                    "Secrets",
                    "Azure Key Vault only, retrieved via Workload Identity / DefaultAzureCredential.",
                ),
                (
                    "Access model",
                    "Zero-trust, least-privilege; scoped managed identities per workload.",
                ),
                (
                    "CI/CD auth",
                    "OIDC federated credentials (no static cloud credentials in pipelines).",
                ),
            ],
            w0=42,
        )
    )
    st.append(
        Paragraph(
            "No secret, key, or token is stored in code, manifests, or this document. Registration and signing "
            "credentials (e.g. certificates, HMAC keys, JWT signing keys) are held exclusively in Key Vault.",
            ST["small"],
        )
    )

    st.append(Paragraph("6. Governance &amp; controls", ST["h1"]))
    st.append(
        Paragraph(
            "KoreNet is fail-closed by design. Any state-changing operation is executed only by the runbook "
            "executor and only after two independent gates pass:",
            ST["body"],
        )
    )
    for b in _bul(
        [
            "An exact human confirmation phrase for the specific runbook (dual-authorisation).",
            "A pre-execution readiness (PNR) preflight check \u2014 execution is refused if the system is not "
            "armed, if a kill-switch is set, or if the readiness service is unreachable (fail-closed).",
        ]
    ):
        st.append(b)
    st.append(
        Paragraph(
            "Every caught error is logged as structured JSON and published to a mapped Service Bus error topic "
            "(payment, settlement, compliance, infrastructure, or vault), with severity and correlationId. "
            "Errors are never silently suppressed.",
            ST["body"],
        )
    )

    st.append(Paragraph("7. Runbooks &amp; playbooks (governed process)", ST["h1"]))
    st.append(
        Paragraph(
            "Operational runbooks and incident playbooks are version-controlled and executed through the gated "
            "runbook executor. This document describes the process and control model; it deliberately does not "
            "reproduce live runbook parameters or any embedded credentials. Categories include settlement "
            "recovery, reconciliation, deployment/rollout (health-gated with auto-rollback), and incident "
            "response \u2014 each requiring the confirmation-phrase and PNR gates above.",
            ST["body"],
        )
    )

    st.append(Paragraph("8. Deployment &amp; operations", ST["h1"]))
    for b in _bul(
        [
            "Helm-based deployment to AKS; images built and scanned into ACR.",
            "Health and readiness endpoints (/health, /readyz) on every service.",
            "Ingress with TLS; DNS per service; horizontal scaling with resource limits.",
            "Non-root containers, read-only root filesystem where possible, no privileged workloads.",
            "Health-gated rollouts with automatic rollback on failed readiness.",
        ]
    ):
        st.append(b)

    st.append(Paragraph("9. Compliance &amp; auditability", ST["h1"]))
    st.append(
        Paragraph(
            "The platform is designed for regulated environments: immutable audit trails, correlation-tracked "
            "events, reconciliation and exception reporting, and alignment with data-protection and financial "
            "surveillance requirements. Every material action is attributable and independently reviewable.",
            ST["body"],
        )
    )

    st.append(Paragraph("10. Notice", ST["h1"]))
    st.append(
        Paragraph(
            "This overview is provided for technical and institutional review. It describes platform "
            "capabilities and controls; it is not an offer, a warranty, or a representation of any specific "
            "financial position. Access to any live environment is provisioned separately, under least-"
            "privilege controls, with credentials issued exclusively via Azure Key Vault.",
            ST["notice"],
        )
    )
    st.append(Spacer(1, 5 * mm))
    st.append(
        Paragraph(
            f"{ORG} \u2014 {BRAND} ({ORG_REG})  \u2022  Registered credit provider {NCRCP}",
            ST["small"],
        )
    )
    st.append(Paragraph(f"Correspondence: {CONTACT}", ST["small"]))

    d.build(st)
    return path


def main():
    out = "sovereign_grant_and_technical_output"
    os.makedirs(out, exist_ok=True)
    p1 = build_funding_proposal(out)
    p2 = build_technical(out)
    for p in (p1, p2):
        print(f"  generated {os.path.basename(p)} ({os.path.getsize(p):,} bytes)")
    print(f"Output: ./{out}/")


if __name__ == "__main__":
    main()
