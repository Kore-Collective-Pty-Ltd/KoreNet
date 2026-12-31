#!/usr/bin/env python3
"""Generate three Kore Nation sovereign grant/debt proposal binders.

Outputs:
  1. Abu Dhabi Royal Family sovereign grant + debt write-off binder
  2. Imperial Family in Japan sovereign grant/disbursement binder
  3. Marine Foundation sovereign grant/disbursement binder

These are proposal/evidence documents. They do not claim bank-confirmed funds,
rail dispatch, custody, legal enforceability, token issuance, insurance coverage,
or spendable balances unless independently evidenced.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "deliverables" / "sovereign-grant-binders" / "2026-11-28-v3"
BRAND = REPO / "assets" / "branding" / "korenation"
CREST = BRAND / "korenation-crest-alpha.png"
SEAL = BRAND / "korenation-sovereign-seal.jpg"
WORDMARK = BRAND / "korenation-crown-wordmark.png"
ORCH_PATH = REPO / "artifacts" / "csrb_allocations" / "sovereign-perpetual-grant-vaults" / "omega777-central-bank-master-vault-orchestration.json"

PAGE = landscape(A4)
NAVY = colors.HexColor("#071B3A")
DEEP_NAVY = colors.HexColor("#030B18")
BLUE = colors.HexColor("#0A4A8F")
GOLD = colors.HexColor("#C9A227")
LIGHT_GOLD = colors.HexColor("#F5E8B8")
IVORY = colors.HexColor("#FFFDF5")
INK = colors.HexColor("#172033")
MUTED = colors.HexColor("#5C667A")
GREEN = colors.HexColor("#0E6B53")
RED = colors.HexColor("#9B1C1C")
PALE_BLUE = colors.HexColor("#EAF1FA")
PALE_GREEN = colors.HexColor("#EAF7F1")
PALE_RED = colors.HexColor("#FFF0F0")
GRID = colors.HexColor("#CBD3E1")

RUN_AT = datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def money(value: float | int) -> str:
    return f"USD {value:,.0f}"


def load_orchestration() -> dict:
    return json.loads(ORCH_PATH.read_text(encoding="utf-8"))


ORCH = load_orchestration()
AUDIT = ORCH["audit"]
OPS = {op["allocationId"]: op for op in ORCH["operations"]}


def styles():
    base = getSampleStyleSheet()
    return {
        "CoverKicker": ParagraphStyle("CoverKicker", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=13, alignment=TA_CENTER, textColor=GOLD, spaceAfter=6, tracking=1.5),
        "CoverTitle": ParagraphStyle("CoverTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=30, leading=34, alignment=TA_CENTER, textColor=IVORY, spaceAfter=10),
        "CoverSub": ParagraphStyle("CoverSub", parent=base["Normal"], fontName="Helvetica", fontSize=13, leading=18, alignment=TA_CENTER, textColor=colors.HexColor("#DCE7F7"), spaceAfter=8),
        "CoverMeta": ParagraphStyle("CoverMeta", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#AAB8D0")),
        "H1": ParagraphStyle("H1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=NAVY, spaceBefore=6, spaceAfter=9),
        "H2": ParagraphStyle("H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=14.5, leading=18, textColor=BLUE, spaceBefore=9, spaceAfter=5),
        "H3": ParagraphStyle("H3", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=11.2, leading=14, textColor=NAVY, spaceBefore=6, spaceAfter=3),
        "Body": ParagraphStyle("Body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.2, leading=13.2, textColor=INK, spaceAfter=5),
        "Small": ParagraphStyle("Small", parent=base["BodyText"], fontName="Helvetica", fontSize=7.6, leading=10.2, textColor=MUTED, spaceAfter=3),
        "Tiny": ParagraphStyle("Tiny", parent=base["BodyText"], fontName="Helvetica", fontSize=6.8, leading=8.7, textColor=MUTED),
        "Cell": ParagraphStyle("Cell", parent=base["BodyText"], fontName="Helvetica", fontSize=7.4, leading=9.4, textColor=INK),
        "CellSmall": ParagraphStyle("CellSmall", parent=base["BodyText"], fontName="Helvetica", fontSize=6.5, leading=8.2, textColor=INK),
        "CellHead": ParagraphStyle("CellHead", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.2, leading=9, textColor=colors.white),
        "CertTitle": ParagraphStyle("CertTitle", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=17, leading=21, alignment=TA_CENTER, textColor=NAVY, spaceAfter=8),
        "CertName": ParagraphStyle("CertName", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, alignment=TA_CENTER, textColor=BLUE, spaceAfter=7),
        "PullQuote": ParagraphStyle("PullQuote", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=13.5, leading=18, textColor=NAVY, alignment=TA_CENTER, spaceBefore=8, spaceAfter=8),
        "Truth": ParagraphStyle("Truth", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=8.2, leading=11.2, textColor=RED, spaceAfter=4),
        "Center": ParagraphStyle("Center", parent=base["BodyText"], fontName="Helvetica", fontSize=9, leading=12, alignment=TA_CENTER, textColor=INK),
    }


S = styles()


def para(text: str, style: str = "Body") -> Paragraph:
    return Paragraph(text, S[style])


def cell(text: str, small: bool = False) -> Paragraph:
    return Paragraph(str(text), S["CellSmall" if small else "Cell"])


def make_table(rows, widths=None, header=True, small=False, repeat=1):
    data = []
    for r, row in enumerate(rows):
        if r == 0 and header:
            data.append([Paragraph(str(x), S["CellHead"]) for x in row])
        else:
            data.append([cell(x, small=small) for x in row])
    t = Table(data, colWidths=widths, repeatRows=repeat if header else 0, hAlign="LEFT")
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.45, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        cmds += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        for i in range(1, len(rows)):
            cmds.append(("BACKGROUND", (0, i), (-1, i), colors.white if i % 2 else colors.HexColor("#F6F8FC")))
    t.setStyle(TableStyle(cmds))
    return t


def banner(title: str, subtitle: str, tone: str = "blue"):
    bg = {"blue": NAVY, "green": GREEN, "red": RED, "gold": GOLD}.get(tone, NAVY)
    t = Table([[Paragraph(title, ParagraphStyle("bt", fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=colors.white)), Paragraph(subtitle, ParagraphStyle("bs", fontName="Helvetica", fontSize=8, leading=10, textColor=colors.white, alignment=TA_RIGHT))]], colWidths=[175 * mm, 82 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 1, bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def note(text: str, tone: str = "blue") -> Table:
    bg = {"blue": PALE_BLUE, "green": PALE_GREEN, "red": PALE_RED, "gold": LIGHT_GOLD}.get(tone, PALE_BLUE)
    line = {"blue": BLUE, "green": GREEN, "red": RED, "gold": GOLD}.get(tone, BLUE)
    t = Table([[Paragraph(text, S["Small"])]], colWidths=[257 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.8, line),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def img(path: Path, width: float, height: float | None = None):
    if not path.exists():
        return Spacer(width, height or width)
    im = Image(str(path))
    ratio = im.imageHeight / float(im.imageWidth)
    im.drawWidth = width
    im.drawHeight = height if height is not None else width * ratio
    return im


def footer_canvas(canv, doc, title: str):
    canv.saveState()
    w, h = PAGE
    canv.setFillColor(NAVY)
    canv.rect(0, 0, w, 11 * mm, fill=1, stroke=0)
    canv.setFillColor(GOLD)
    canv.rect(0, 10.5 * mm, w, 0.7 * mm, fill=1, stroke=0)
    canv.setFont("Helvetica-Bold", 6.7)
    canv.setFillColor(colors.white)
    canv.drawString(12 * mm, 4.2 * mm, "KORE NATION  |  USETTL  |  QUANTUM SOVEREIGN GLOBAL AUDIT BINDER")
    canv.setFont("Helvetica", 6.5)
    canv.drawCentredString(w / 2, 4.2 * mm, title[:88])
    canv.drawRightString(w - 12 * mm, 4.2 * mm, f"Page {doc.page}  |  Confidential proposal/evidence instrument")
    if SEAL.exists():
        try:
            canv.drawImage(str(SEAL), w - 22 * mm, h - 22 * mm, width=12 * mm, height=12 * mm, mask="auto")
        except Exception:
            pass
    canv.setFont("Helvetica", 6.5)
    canv.setFillColor(MUTED)
    canv.drawString(12 * mm, h - 8 * mm, "KORE NATION")
    canv.setFillColor(GOLD)
    canv.rect(12 * mm, h - 10 * mm, 40 * mm, 0.7 * mm, fill=1, stroke=0)
    canv.restoreState()


def cover(story, title: str, subtitle: str, proposal_ref: str, classification: str):
    cover_table = Table([
        [img(CREST, 28 * mm), img(WORDMARK, 62 * mm), img(CREST, 28 * mm)],
        [Paragraph("KORE NATION  •  USETTL  •  OMEGA777", S["CoverKicker"]), "", ""],
        [Paragraph(title, S["CoverTitle"]), "", ""],
        [Paragraph(subtitle, S["CoverSub"]), "", ""],
    ], colWidths=[86 * mm, 85 * mm, 86 * mm])
    cover_table.setStyle(TableStyle([
        ("SPAN", (0, 1), (-1, 1)),
        ("SPAN", (0, 2), (-1, 2)),
        ("SPAN", (0, 3), (-1, 3)),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, -1), DEEP_NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(Spacer(1, 10 * mm))
    story.append(cover_table)
    story.append(Spacer(1, 8 * mm))
    meta_rows = [
        ["Proposal reference", proposal_ref, "Issued", RUN_AT],
        ["Format", "Cinematic coffee-table institutional sovereign binder", "Quality", "Vector PDF / high-resolution print master"],
        ["Classification", classification, "Issuer surface", "Kore Nation + USETTL documentary governance"],
    ]
    mt = make_table([["Field", "Value", "Field", "Value"]] + meta_rows, widths=[34 * mm, 105 * mm, 30 * mm, 88 * mm], small=True)
    story.append(mt)
    story.append(Spacer(1, 7 * mm))
    story.append(note("<b>Documentary truth notice.</b> This binder is a sovereign proposal and evidence compilation. It is not a bank statement, legal opinion, insurance policy, token prospectus, custody receipt, proof of spendable funds, or confirmation that commercial bank settlement has completed. Where evidence is limited to node-desk or connector-ledger records, that limitation is stated expressly.", "gold"))
    story.append(PageBreak())


def audit_section(story):
    story.append(banner("QUANTUM SOVEREIGN GLOBAL AUDIT", "Evidence chain • register • orchestration • constraints"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This audit page consolidates the machine-generated evidence identifiers available at the time of binder generation. It distinguishes authoritative documentary records from bank-confirmed settlement evidence."))
    rows = [
        ["Control plane", "Evidence identifier", "Result / value", "Truth posture"],
        ["CSRB amendment chain", "v1.0 through v1.27", "Successor amendments verified in repository chain", "Documentary register evidence"],
        ["Omega777 master vault", "KCSA-MASTER-VAULT-OMEGA777", "Central source-vault orchestration recorded", "Evidence-level orchestration"],
        ["Vault audit", AUDIT["summary_id"], f"Entries {AUDIT['total_entries']} / net position {money(AUDIT['net_position'])}", "LICK-sealed local evidence"],
        ["Canonical SHA256", AUDIT["canonical_sha256"], "SHA256 digest", "Tamper-evidence reference"],
        ["LICK signature", AUDIT["lick_signature_hex"], "HMAC-SHA256 signature hex", "Local evidence signature"],
        ["External bank confirmation", "bankConfirmed=false", "No bank-side confirmation returned by connector postings", "Not bank-confirmed"],
        ["Rail dispatch", "NOT_DISPATCHED", "No real bank-rail instruction dispatched", "Not a payment completion"],
        ["Source debit", "STANDARDBANK-SETTLEMENT", "Connector debit blocked by insufficient balance; local node-desk debit entries exist", "Reconciliation exception"],
    ]
    story.append(make_table(rows, widths=[43 * mm, 58 * mm, 88 * mm, 68 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(note("<b>Audit conclusion.</b> The local sovereign evidence chain is internally documented and sealed. It does not independently establish spendable commercial bank funds, external bank acceptance, legal title transfer, or central-bank settlement finality.", "red"))
    story.append(PageBreak())


def programmes_section(story, beneficiary: str):
    story.append(banner("LIFE PROGRAMME + AFRA-AID INSTITUTIONAL COMMITMENTS", "Humanitarian, resilience and development architecture", "green"))
    story.append(Spacer(1, 5 * mm))
    story.append(para(f"The following programmes are named as owner-directed priority commitments within the {beneficiary} sovereign grant architecture. Inclusion in this binder is a funding mandate proposal; implementation remains subject to definitive documentation, compliance clearance, counterparty acceptance and controlled disbursement governance."))
    rows = [
        ["Programme", "Mission", "Indicative funding use", "Governance control"],
        ["LIFE Programme", "Longitudinal infrastructure, food, health, housing, water and education resilience", "Sovereign project escrow and milestone-grant windows", "Independent monitoring, evidence-of-impact, staged release"],
        ["AFRA-AID", "Continental and cross-border humanitarian response institution", "Emergency liquidity, logistics, medical supply, disaster recovery", "Humanitarian compliance, sanctions screening, audited deployment"],
        ["Quantum Health Grid", "National digital-health, genomic and emergency-care infrastructure", "Hospital systems, sovereign data vaults, response fleets", "Data-residency and clinical-governance approval"],
        ["Blue-Green Water Security", "Desalination, water reuse, aquifer protection and distribution resilience", "Utility capex and water-security corridors", "Engineering validation and public procurement controls"],
        ["Sovereign Food & Agri Logistics", "Food security, cold chains, smart agriculture and strategic reserves", "Agri-processing, logistics hubs, farmer financing", "Commodity audit and warehouse receipt controls"],
        ["AI Education & Digital Identity", "Sovereign AI skills, digital public infrastructure, cyber-safe citizen services", "Education platforms, digital identity, national AI capacity", "Privacy, ethics, cyber-security and national approvals"],
    ]
    story.append(make_table(rows, widths=[42 * mm, 70 * mm, 73 * mm, 72 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(para("Funding commitment architecture", "H2"))
    story.append(para("Kore Nation and USETTL document a commitment pipeline rather than a single lump-sum transfer: capital is requested by the sovereign beneficiary, mapped to programme outcomes, collateralised or insured where required, and released only through governed bank/vault instructions. This structure is designed to preserve flexibility while preventing undocumented or uncontrolled movement of value."))
    story.append(PageBreak())


def token_collateral_section(story, beneficiary: str, flexible=True):
    story.append(banner("GRANT BREAKDOWN, TOKEN MODEL + COLLATERAL ARRANGEMENT", "Open-value sovereign facility architecture", "gold"))
    story.append(Spacer(1, 5 * mm))
    if flexible:
        story.append(para(f"The {beneficiary} facility is intentionally amount-agnostic: the sovereign beneficiary may request <b>any amount</b>, for itself or for any duly nominated bank, subject to final approval, legal enforceability, compliance and availability of a governed settlement path. No amount in this section is a cap unless a definitive grant agreement says so."))
    rows = [
        ["Layer", "Instrument / account", "Purpose", "Control"],
        ["Sovereign grant", "KORE-SOVGRANT entitlement record", "Master grant request and approval ledger", "No transfer before authorised instruction"],
        ["Debt write-off", "KORE-DEBTWRITE-OFF memorandum record", "Tracks sovereign debt relief/write-off instructions", "Requires creditor/debtor legal execution"],
        ["Programme token model", "LIFE / AFRA-AID programme allocation records", "Earmarking and impact reporting", "Proposed only; no tokens minted or transferred by this binder"],
        ["Project escrow", "Bank or vault escrow sub-accounts", "Milestone-based infrastructure funding", "Engineering certificate + dual release approval"],
        ["Reserve/collateral", "Sovereign assets, receivables, insured assets, central-bank/vault attestations", "Credit enhancement and recourse waterfall", "Independent valuation, custody and legal perfection"],
        ["Insurance wrap", "Sovereign grant protection certificate", "Documentary risk mitigation for misuse, non-completion, political risk and custody exceptions", "Not an issued policy unless insurer executes"],
    ]
    story.append(make_table(rows, widths=[38 * mm, 65 * mm, 79 * mm, 75 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    rows2 = [
        ["Collateral waterfall step", "Application"],
        ["1. Beneficiary request", "Amount, currency, bank/node, project, timing and urgency are captured without a preset ceiling."],
        ["2. Eligibility and legal review", "Authority, sanctions, AML, sovereign immunity, creditor consent and enforceability are assessed."],
        ["3. Collateral or credit enhancement", "Collateral is independently valued and perfected, or an approved uncollateralised grant exception is recorded."],
        ["4. Insurance and audit evidence", "Insurance certificate, audit hash, programme KPI and release condition evidence is attached."],
        ["5. Governed release", "Bank instruction or ledger movement occurs only after required approvals and operational acceptance."],
    ]
    story.append(make_table(rows2, widths=[58 * mm, 199 * mm], small=True))
    story.append(Spacer(1, 4 * mm))
    story.append(note("<b>Token truth.</b> Token names above are documentary allocation/reference constructs in this binder. This document does not mint, list, sell, transfer or create a digital asset and is not a securities or token offering.", "gold"))
    story.append(PageBreak())


def request_matrix_section(story, beneficiary: str):
    story.append(banner("OPEN-VALUE SOVEREIGN REQUEST MATRIX", "Any amount • any approved bank • controlled release"))
    story.append(Spacer(1, 5 * mm))
    story.append(para(f"{beneficiary} may use the following matrix to request any amount and nominate any bank or banks. The matrix is deliberately broad so the sovereign is not constrained by a pre-filled amount. Each request becomes specific only when the sovereign completes the instruction schedule and the governed approval path accepts it."))
    rows = [
        ["Request field", "Sovereign input", "Validation / release dependency"],
        ["Requested amount", "[EXACT AMOUNT REQUIRED — the sovereign beneficiary must state the amount they require]", "Credit, collateral, legal, liquidity and settlement-path review"],
        ["Currency", "[USD / AED / JPY / multi-currency basket]", "FX, reserve and nostro/vostro availability"],
        ["Beneficiary", "[Sovereign, ministry, royal office, agency or project entity]", "KYC/KYB, authority and mandate evidence"],
        ["Nominated bank(s)", "[Any bank nominated by the sovereign]", "USETTL membership or bilateral onboarding, account provisioning"],
        ["Node / crossing path", "[Sovereign rail, node-desk crossing, correspondent, central-bank or approved internal rail]", "Rail acceptance and operational cutoff"],
        ["Purpose", "[Grant / debt write-off / LIFE / AFRA-AID / named project]", "Use-of-proceeds controls and audit evidence"],
        ["Collateral package", "[Sovereign assets / receivables / guarantees / insurance / uncollateralised exception]", "Independent valuation, perfection and enforcement analysis"],
        ["Release schedule", "[Single tranche / milestones / standby facility / emergency window]", "Milestone certificates and dual-control approvals"],
    ]
    story.append(make_table(rows, widths=[48 * mm, 91 * mm, 118 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(para("Nominated bank schedule", "H2"))
    rows2 = [
        ["Bank nominee", "BIC / node", "Account / vault", "Status"],
        ["[Bank 1]", "[to be nominated]", "[to be provisioned]", "Awaiting sovereign instruction"],
        ["[Bank 2]", "[to be nominated]", "[to be provisioned]", "Awaiting sovereign instruction"],
        ["[Bank 3]", "[to be nominated]", "[to be provisioned]", "Awaiting sovereign instruction"],
        ["Central bank / treasury", "[to be nominated]", "[master account / vault]", "Awaiting sovereign instruction"],
    ]
    story.append(make_table(rows2, widths=[58 * mm, 52 * mm, 82 * mm, 65 * mm], small=True))
    story.append(PageBreak())


def hydrated_accounts_section(story, scope: str):
    """Hydrated account schedule for the banks and vault corridors involved."""
    story.append(banner("HYDRATED ACCOUNT SCHEDULE", "Accounts, vault corridors, posting references and amount instructions", "green"))
    story.append(Spacer(1, 5 * mm))
    if scope == "abu-dhabi":
        story.append(para("<b>Required sovereign amount statement:</b> the Abu Dhabi Royal Family must state the exact amount they require. No amount is fixed, inferred, reserved, committed or disbursed until they state that amount and the governed approval path accepts it."))
        rows = [
            ["Bank / node", "BIC / pairing", "Hydrated account / vault", "Amount and hydration status"],
            ["Central Bank of the UAE / central-bank-uae", "CBAUAEAA / BAP-CBAUAEAA-KORE-CENTRAL-AE-001", "CENTRALBANKUAE-SETTLEMENT-USD<br/>CENTRALBANKUAE-ACC-CENTRALBANKUAE-SETTLEMENT-USD", "USETTL admitted; posting account configured. Exact amount awaited from Abu Dhabi Royal Family."],
            ["Abu Dhabi Commercial Bank / adcb", "ADCBAEAA / BAP-ADCBAEAA-KORE-TREASURY-AE-001", "ADCB-SETTLEMENT-USD<br/>ADCB-ACC-ADCB-SETTLEMENT-USD", "USETTL admitted; posting account configured. Available for sovereign nomination; no amount inferred."],
            ["First Abu Dhabi Bank / first-abu-dhabi", "NBADOMAS / BAP-NBADOMAS-KORE-TREASURY-AE-001", "FIRSTABUDHABI-SETTLEMENT-USD<br/>FIRSTABUDHABI-ACC-FIRSTABUDHABI-SETTLEMENT-USD", "USETTL admitted; posting account configured. Available for sovereign nomination; no amount inferred."],
            ["Any additional nominated Abu Dhabi/UAE bank", "[sovereign nominates]", "[account and vault to be provisioned after nomination]", "Open nomination lane. The sovereign may nominate any bank; onboarding and account validation are required."],
        ]
    elif scope == "japan":
        rows = [
            ["Account / node", "Vault / posting reference", "Hydrated amount", "Truth status"],
            ["BOJ-SETTLEMENT-USD / boj", "BOJ-ACC-BOJ-SETTLEMENT-USD", "USD 200,000,001,000,000 connector-ledger balance after the two USD 100T credits and pre-existing USD 1,000,000", "Connector-ledger only; bankConfirmed=false"],
            ["BOJPJPJT-PAIRED-ALLOC-212", "BOJ-ACC-BOJPJPJT-PAIRED-ALLOC-212", "Target allocation USD 100,000,000,000,000", "Paired account provisioned in connector source configuration; live connector reload/deployment required before account-level posting"],
            ["BOJPJPJT-PAIRED-ALLOC-213", "BOJ-ACC-BOJPJPJT-PAIRED-ALLOC-213", "Target allocation USD 100,000,000,000,000", "Paired account provisioned in connector source configuration; live connector reload/deployment required before account-level posting"],
            ["STANDARDBANK-SETTLEMENT / standardbank", "SBZAZAJJ-TENANT-ACC-STANDARDBANK-SETTLEMENT", "Source debit not externally posted", "Material exception: connector debit failed INSUFFICIENT_BALANCE"],
        ]
    else:
        rows = [
            ["Account / node", "Vault / posting reference", "Hydrated amount", "Truth status"],
            ["SMBC-SETTLEMENT-USD / smbc", "SMBC-ACC-SMBC-SETTLEMENT-USD", "USD 90,000,001,000,000 connector-ledger balance after the two USD 45T credits and pre-existing USD 1,000,000", "Connector-ledger only; bankConfirmed=false"],
            ["SMBCJPJT-PAIRED-ALLOC-210", "SMBC-ACC-SMBCJPJT-PAIRED-ALLOC-210", "Target allocation USD 45,000,000,000,000", "Paired account provisioned in connector source configuration; live connector reload/deployment required before account-level posting"],
            ["SMBCJPJT-PAIRED-ALLOC-211", "SMBC-ACC-SMBCJPJT-PAIRED-ALLOC-211", "Target allocation USD 45,000,000,000,000", "Paired account provisioned in connector source configuration; live connector reload/deployment required before account-level posting"],
            ["STANDARDBANK-SETTLEMENT / standardbank", "SBZAZAJJ-TENANT-ACC-STANDARDBANK-SETTLEMENT", "Source debit not externally posted", "Material exception: connector debit failed INSUFFICIENT_BALANCE"],
        ]
    story.append(make_table(rows, widths=[55 * mm, 66 * mm, 67 * mm, 69 * mm], small=True))
    story.append(Spacer(1, 4 * mm))
    story.append(note("<b>Hydration truth.</b> Hydrated account schedules identify the exact accounts and vault corridors involved. Where a balance is shown, it is a KoreNet connector-ledger/posting-vault position only and is not a bank statement or proof of spendable funds. Paired allocation accounts have been added to connector source configuration; production account discovery requires the connector service to reload or redeploy that configuration.", "green"))
    story.append(PageBreak())


def country_grant_inheritance_sections(story, beneficiary: str, country: str, iso: str, central_bank: str, capital: str, currency: str, fx_rate: str, registry_amount_usd: str, registry_amount_local: str):
    """Include the complete content architecture of the prior country grant proposal packs."""
    story.append(banner("COUNTRY GRANT PROPOSAL INHERITANCE", "All prior country-proposal content carried into this binder", "gold"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This section carries forward the full content architecture of the earlier KoreNation country grant proposal packs: cover letter, executive grant proposal, country and funding profile, technical and security overview, governance/due-diligence controls, and implementation/onboarding plan. It also adds the programme-design, budget, risk-register and monitoring-evaluation control matrix used in the consolidated proposal governance model."))
    rows = [
        ["Registry profile field", "Value carried forward"],
        ["Country / sovereign territory", country],
        ["ISO identifiers", iso],
        ["Capital", capital],
        ["Central bank", central_bank],
        ["Local currency", currency],
        ["Configured FX reference", f"1 USD = {fx_rate} {currency}"],
        ["Previous registry benchmark", f"USD {registry_amount_usd} / {currency} {registry_amount_local}"],
        ["Current required amount", "The sovereign beneficiary must state the exact amount required; the registry benchmark is not the requested amount."],
        ["Legal status", "CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED"],
    ]
    story.append(make_table(rows, widths=[65 * mm, 192 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Prior proposal document", "Inherited content in this binder"],
        ["00 Cover Letter", "Addressees, purpose, non-binding status, requested next step, and instruction that no credentials or financial instructions are requested through the proposal."],
        ["01 Executive Grant Proposal", "Proposal objective, conditions precedent, explicit exclusions, and statement that an AI agent cannot activate the proposal."],
        ["02 Country and Funding Profile", "Registry-grounded country profile, configured FX calculation, and bilateral details requiring completion."],
        ["03 Technical and Security Overview", "Layer 3 connectivity, Layer 4 controlled settlement-state design, shadow-mode start, Key Vault, Workload Identity, TLS 1.3, JWT, LICK, nonce/replay and audit controls."],
        ["04 Governance, Due Diligence and Controls", "Decision authority, sanctions/AML/PEP/anti-bribery/procurement/data/cyber due diligence, audit evidence and revocation controls."],
        ["05 Implementation and Onboarding Plan", "Authorized discovery, due diligence, solution design, sandbox rehearsal, human approval and controlled activation."],
        ["Programme design / budget / risk register / monitoring", "Programme categories, beneficiaries, milestones, procurement routes, drawdown schedule, risk owners, indicators, reporting cadence and independent audit requirements."],
    ]
    story.append(make_table(rows, widths=[75 * mm, 182 * mm], small=True))
    story.append(PageBreak())

    story.append(banner("COVER LETTER + EXECUTIVE GRANT PROPOSAL", beneficiary))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Element", "Proposal text"],
        ["Addressees", f"To the authorized sovereign representatives of {beneficiary}; cc {central_bank}; location {capital}, {country}."],
        ["Purpose", "Present a non-binding sovereign development funding, grant, debt-relief and humanitarian programme framework for review, due diligence and structured engagement."],
        ["Requested next step", "Nominate authorized government, royal-office, central-bank, legal, compliance, technical and bank representatives for controlled discovery and due diligence."],
        ["No-instruction control", "This binder is not a payment instruction, bank instruction, funding commitment, account confirmation, proof of funds or evidence of disbursement."],
        ["Proposal objective", "Establish a transparent framework through which eligible programmes may be assessed, governed, monitored and independently audited."],
        ["Conditions precedent", "Authority verification, legal/regulatory review, sanctions/AML/anti-bribery/procurement/tax/data due diligence, verified banking arrangements, signed agreements, reporting and independent human approvals."],
        ["AI limitation", "AI systems may prepare analysis and evidence but may not sign, approve, release, redirect or execute grants, payments, settlements, bank instructions or production deployments."],
        ["Explicit exclusions", "No funds are reserved, committed, transferred, settled or made available for withdrawal by this binder; no credential, UETR, SWIFT message, bank receipt or proof-of-funds artifact is created."],
    ]
    story.append(make_table(rows, widths=[58 * mm, 199 * mm], small=True))
    story.append(PageBreak())

    story.append(banner("TECHNICAL, SECURITY + GOVERNANCE CONTROLS", "Shadow-mode first • fail-closed execution controls"))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Control domain", "Inherited control"],
        ["Platform posture", "KoreNet Layer 3 governed connectivity, messaging, observability and integration boundaries; S.A.T.O.S.H.I Layer 4 controlled settlement-state, ledger and reconciliation capabilities only after separate authorization and readiness."],
        ["Initial engagement", "Shadow-mode and read-only: architecture discovery, schema review, synthetic testing, health checks, evidence capture and reconciliation design."],
        ["Identity/security", "Microsoft Entra Workload Identity, least-privilege RBAC, Azure Key Vault, TLS 1.3 mutual authentication, unified JWT validation, LICK request signatures, nonce/replay controls, correlation IDs and immutable audit events."],
        ["Credential handling", "No secrets, tokens, passwords, private keys, certificates or live credentials are included. Any credential handoff must use approved secure channels and Key Vault storage."],
        ["State-change gate", "Registered fixed-scope runbook, exact human confirmation, signed approval envelope, PNR armed state, clear kill switch, health gates and rollback."],
        ["Decision authority", "Only verified authorized representatives of the sovereign, central bank, participating financial institutions and KoreNet governance may approve binding arrangements within their mandates."],
        ["Due diligence", "Authority and beneficial ownership, sanctions/PEP, AML/CFT, anti-bribery, procurement integrity, environmental/social safeguards, data protection, cyber-security, fiscal sustainability, banking validation and independent legal review."],
        ["Audit/revocation", "Correlation and causation IDs, actor evidence, approvals, parameters, timestamps, results, rollback status and revocable authority. Failures close the gate."],
    ]
    story.append(make_table(rows, widths=[55 * mm, 202 * mm], small=True))
    story.append(PageBreak())

    story.append(banner("IMPLEMENTATION, BUDGET, RISK + MONITORING PLAN", "Six-phase onboarding and programme-control matrix"))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Phase / control", "Required completion"],
        ["Phase 1 — Authorized discovery", "Confirm parties, authority, objectives, source records, legal perimeter, programme owners and data-sharing boundaries."],
        ["Phase 2 — Due diligence", "Complete legal, regulatory, compliance, banking, procurement, security, privacy and implementation-capacity assessments."],
        ["Phase 3 — Solution design", "Agree programme scope, milestones, controls, reporting, audit model, technical interfaces and non-production test plan."],
        ["Phase 4 — Sandbox rehearsal", "Use synthetic data only; validate identity, mTLS, JWT, LICK, event routing, reconciliation, failure handling, kill switch and rollback."],
        ["Phase 5 — Human approval", "Execute binding agreements and obtain sovereign, central-bank, bank, legal, compliance and KoreNet governance approvals."],
        ["Phase 6 — Controlled activation", "Only after every gate passes, use a registered runbook with immutable artifacts, exact confirmation, signed approval, PNR preflight and post-action verification."],
        ["Budget proposal", "The beneficiary must state amount, currency, tranche schedule, project allocation, contingency, administrative cap, audit budget and local-equivalent calculation before activation."],
        ["Programme design", "Define outcomes, beneficiaries, eligibility, implementing agencies, procurement route, milestones, drawdowns, safeguards and completion criteria."],
        ["Risk register", "Record legal, credit, liquidity, FX, operational, cyber, political, sanctions, procurement, safeguarding, custody, insurance and delivery risks with owners and mitigations."],
        ["Monitoring and evaluation", "Define KPIs, evidence sources, reporting frequency, independent verification, audit firm, exception escalation, impact measurement and public/private reporting boundaries."],
    ]
    story.append(make_table(rows, widths=[65 * mm, 192 * mm], small=True))
    story.append(Spacer(1, 4 * mm))
    story.append(note("<b>Completion criterion inherited from prior country proposals.</b> All source records verified; due diligence accepted; agreements executed; implementation and audit plans approved; sandbox evidence passed; credentials provisioned through approved controls; production readiness confirmed; PNR armed; kill switch clear; and a human-authorized runbook approved for the exact action.", "gold"))
    story.append(PageBreak())


CROSSING_PROOF = {
    "ALLOC-210": {
        "crossingId": "XNG-MX08XECX-44319B62",
        "reference": "CSRB-ALLOC210-SMBC-USD45T-SPGV-20261128",
        "amount": "USD 45,000,000,000,000",
        "status": "SETTLED",
        "settledAt": "2026-11-28T10:07:41.144Z",
        "settlementRef": "SETTLE-CSRB-ALLOC210-SMBC-USD45T-SPGV-20261128",
        "counterpartyAccount": "SMBCJPJT-PAIRED-ALLOC-210",
    },
    "ALLOC-211": {
        "crossingId": "XNG-MX08XHFC-4DB26B9A",
        "reference": "CSRB-ALLOC211-SMBC-USD45T-SPGV-20261128",
        "amount": "USD 45,000,000,000,000",
        "status": "SETTLED",
        "settledAt": "2026-11-28T10:07:49.763Z",
        "settlementRef": "SETTLE-CSRB-ALLOC211-SMBC-USD45T-SPGV-20261128",
        "counterpartyAccount": "SMBCJPJT-PAIRED-ALLOC-211",
    },
    "ALLOC-212": {
        "crossingId": "XNG-MX08XK5D-0F66DFF6",
        "reference": "CSRB-ALLOC212-BOJ-USD100T-SPGV-20261128",
        "amount": "USD 100,000,000,000,000",
        "status": "SETTLED",
        "settledAt": "2026-11-28T10:08:03.186Z",
        "settlementRef": "SETTLE-CSRB-ALLOC212-BOJ-USD100T-SPGV-20261128",
        "counterpartyAccount": "BOJPJPJT-PAIRED-ALLOC-212",
    },
    "ALLOC-213": {
        "crossingId": "XNG-MX08XNVN-D3CFA801",
        "reference": "CSRB-ALLOC213-BOJ-USD100T-SPGV-20261128",
        "amount": "USD 100,000,000,000,000",
        "status": "SETTLED",
        "settledAt": "2026-11-28T10:08:06.971Z",
        "settlementRef": "SETTLE-CSRB-ALLOC213-BOJ-USD100T-SPGV-20261128",
        "counterpartyAccount": "BOJPJPJT-PAIRED-ALLOC-213",
    },
}


def formal_welcome_letter(story, beneficiary: str, amount_rule: str):
    """Full-page formal welcome letter, written as a letter rather than a table cell."""
    story.append(banner("KORE NATION  |  OFFICE OF SOVEREIGN WELCOME", "Formal welcome letter", "gold"))
    story.append(Spacer(1, 8 * mm))
    story.append(para("28 November 2026", "Center"))
    story.append(Spacer(1, 5 * mm))
    story.append(para(f"<b>To the Authorized Sovereign Representatives of {beneficiary}</b>", "H2"))
    story.append(para("<b>Subject: Welcome to the Kore Nation and USETTL Sovereign Grant, Humanitarian Development and Settlement-Coordination Engagement</b>", "H3"))
    story.append(Spacer(1, 4 * mm))
    story.append(para(f"Dear Authorized Representatives of {beneficiary},"))
    story.append(para("On behalf of Kore Nation, USETTL, the Kore Society Sovereign DAO Cooperative and Kore Collective (Pty) Ltd, we formally welcome you into a governed sovereign engagement for grant architecture, humanitarian development, vault evidence, local-bank coordination and controlled settlement design."))
    story.append(para("This welcome is extended in the spirit of sovereignty, dignity, peace, development and disciplined execution. Kore Nation acts as a trust anchor and trusted neutral delegate. It does not stand above any sovereign, royal house, central bank, treasury, regulator, bank or people. Authority remains with the lawful participants and is exercised only through explicit, limited, revocable and auditable delegation."))
    story.append(para("The purpose of this engagement is to provide a complete institutional framework through which sovereign grant requirements can be stated, verified, collateralized or insured where required, documented, audited and — only after lawful approval — translated into governed settlement instructions."))
    story.append(note(f"<b>Required amount statement.</b> {amount_rule}", "gold"))
    story.append(para("We respectfully invite you to nominate authorized representatives for sovereign authority, legal affairs, compliance, treasury, central-bank coordination, local-bank coordination, programme design, technical security and audit. Once nominated, the parties can complete due diligence, verify bank arrangements, agree programme milestones, approve collateral or insurance treatment, and prepare exact operational instructions."))
    story.append(para("No password, private key, token, certificate, UETR, SWIFT message or bank credential is included in or requested through this letter. This letter is not a bank instruction, proof of funds, custody receipt, payment confirmation or legal commitment."))
    story.append(Spacer(1, 7 * mm))
    story.append(para("Yours sincerely,"))
    story.append(Spacer(1, 8 * mm))
    sig = Table([
        [Paragraph("<b>Bryan Wayne Maiden</b><br/>Governor<br/>Kore Society Sovereign DAO Cooperative", S["Cell"]), Paragraph("<b>General Benjii</b><br/>Chief Operations Officer<br/>Kore Nation / USETTL", S["Cell"])],
    ], colWidths=[128 * mm, 128 * mm])
    sig.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, 0), (0, 0), 0.7, NAVY),
        ("LINEABOVE", (1, 0), (1, 0), 0.7, NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 20),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(sig)
    story.append(Spacer(1, 5 * mm))
    story.append(para("Kore Collective (Pty) Ltd — Registration No. 2020/118214/07", "Small"))
    story.append(PageBreak())


def formal_grant_proposal(story, beneficiary: str, amount_rule: str):
    """Full-page formal grant proposal letter/narrative."""
    story.append(banner("FORMAL GRANT PROPOSAL", beneficiary, "blue"))
    story.append(Spacer(1, 7 * mm))
    story.append(para("Sovereign Grant, Humanitarian Development and Controlled Settlement Architecture", "CertTitle"))
    story.append(para(f"Prepared for the authorized representatives of {beneficiary}", "Center"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("1. Purpose", "H2"))
    story.append(para(f"Kore Nation and USETTL propose a sovereign-controlled grant framework for {beneficiary}. The framework is intended to support strategic development, humanitarian response, infrastructure delivery, debt relief where lawfully approved, institutional resilience, LIFE Programme outcomes and AFRA-AID operations."))
    story.append(para("2. Amount and banking instruction", "H2"))
    story.append(para(amount_rule))
    story.append(para("The beneficiary may nominate one or more banks, accounts, currencies, tranche schedules and project windows. No amount is assumed. No bank is obligated. No settlement crossing is opened unless the beneficiary states the exact amount, currency, recipient, bank, account, purpose and approval evidence."))
    story.append(para("3. Proposed operating structure", "H2"))
    story.append(para("The grant architecture uses documented allocations, sovereign vault evidence, local-bank pairing certificates, collateral or credit-enhancement review, insurance architecture, programme controls, independent audit evidence and node-desk crossing records where settlement is required. Every action remains subject to lawful human approval and fail-closed operational controls."))
    story.append(PageBreak())
    story.append(banner("FORMAL GRANT PROPOSAL — CONTINUED", beneficiary, "blue"))
    story.append(Spacer(1, 6 * mm))
    story.append(para("4. Governance and compliance", "H2"))
    story.append(para("Activation requires authority verification, legal and regulatory review, sanctions and AML screening, politically-exposed-person review where applicable, anti-bribery controls, procurement integrity, tax and accounting analysis, data-protection review, cyber-security validation, banking verification and independent approval by the relevant sovereign, bank and KoreNet governance authorities."))
    story.append(para("5. Exclusions and truth boundary", "H2"))
    story.append(para("This proposal does not commit funds, reserve funds, transfer funds, open a bank account, create custody, issue insurance, mint tokens, write off debt, dispatch a payment rail or prove spendable balances. Any later node-desk or connector-ledger evidence must be read within its exact evidential limits and must never be represented as external bank confirmation unless a bank actually confirms it."))
    story.append(para("6. Requested decision", "H2"))
    story.append(para("The beneficiary is respectfully requested to state the exact amount required, nominate the beneficiary entities and banks, appoint authorized representatives, identify priority projects, and authorize the start of due diligence. Upon completion, definitive grant, collateral, insurance, audit and settlement documents may be executed."))
    story.append(Spacer(1, 6 * mm))
    story.append(para("Respectfully submitted,"))
    story.append(Spacer(1, 6 * mm))
    story.append(para("<b>Kore Nation / USETTL Sovereign Grant Office</b><br/>Kore Collective (Pty) Ltd<br/>Kore Society Sovereign DAO Cooperative", "Body"))
    story.append(PageBreak())


def welcome_grant_charter_sections(story, beneficiary: str, amount_rule: str):
    """Welcome letter, grant proposal letter, KoreNation charter and manifesto."""
    formal_welcome_letter(story, beneficiary, amount_rule)
    formal_grant_proposal(story, beneficiary, amount_rule)

    story.append(banner("KORENATION CHARTER + MANIFESTO", "Constitutional trust-anchor posture and sovereign operating principles"))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Charter field", "Operative position"],
        ["Charter", "KORENATION-CHARTER-002 — constitutional reconciliation charter v2"],
        ["Entity", "KoreNation — Trust Anchor and Trusted Neutral Delegate"],
        ["Legal status", "Trust Anchor and Trusted Neutral Delegate — Chartered 2024, reconciled 2026"],
        ["Purpose", "Constitutional guardrails, neutral interoperability infrastructure, evidence integrity and delegated coordination between countries, kingdoms, central banks, treasuries, regulators, financial institutions, communities, cooperatives, businesses and individuals."],
        ["Sovereignty posture", "KoreNation holds no authority over any participant. Authority exercised through KoreNation is explicitly delegated, scope-limited, revocable and auditable."],
        ["Trust triangle", "PEOPLE at the apex; COUNTRY and KINGDOM as peers; KORENATION as support layer."],
        ["Operating entity", "Kore Collective (Pty) Ltd"],
        ["Cooperative governance", "Kore Society Sovereign DAO Cooperative"],
        ["Parent foundation", "4ONE7 Infinity Foundation"],
    ]
    story.append(make_table(rows, widths=[55 * mm, 202 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(para("KoreNation Manifesto", "H2"))
    rows = [
        ["#", "Manifesto principle"],
        ["1", "Sovereignty is preserved; no country, kingdom, central bank, treasury, regulator, institution or people is subordinated."],
        ["2", "Authority is delegated, never assumed; every mandate must be explicit, scoped, revocable and auditable."],
        ["3", "Evidence must be truthful, sealed, correlated and never inflated into bank confirmation or legal fact."],
        ["4", "People's interests remain fundamental; humanitarian, LIFE and AFRA-AID outcomes must be measurable."],
        ["5", "Kingdoms, royal houses, traditional authorities and indigenous institutions retain their legitimate authority."],
        ["6", "KoreNation is not a government over governments, not a central bank, not a fiat issuer and not a replacement for national law."],
        ["7", "Settlement coordination must be transparent, gated, reversible where possible, and never represented as real bank completion without bank evidence."],
        ["8", "Technology must serve lawful human decision-making; AI may prepare evidence but may not usurp sovereign approval."],
        ["9", "Collateral, insurance, audit and programme controls exist to protect beneficiaries, custodians, banks and the public."],
        ["10", "Truth is the operating currency of the network: limitations, exceptions and failed postings must be disclosed, not hidden."],
    ]
    story.append(make_table(rows, widths=[15 * mm, 242 * mm], small=True))
    story.append(PageBreak())


def local_bank_certificates_section(story, scope: str):
    story.append(banner("LOCAL BANK CERTIFICATES", "Kore Nation / USETTL bank pairing certificates — not bank-issued", "blue"))
    story.append(Spacer(1, 4 * mm))
    if scope == "abu-dhabi":
        banks = [
            ("Central Bank of the UAE", "central-bank-uae", "CBAUAEAA", "CENTRALBANKUAE-SETTLEMENT-USD", "BAP-CBAUAEAA-KORE-CENTRAL-AE-001"),
            ("Abu Dhabi Commercial Bank", "adcb", "ADCBAEAA", "ADCB-SETTLEMENT-USD", "BAP-ADCBAEAA-KORE-TREASURY-AE-001"),
            ("First Abu Dhabi Bank", "first-abu-dhabi", "NBADOMAS", "FIRSTABUDHABI-SETTLEMENT-USD", "BAP-NBADOMAS-KORE-TREASURY-AE-001"),
        ]
    elif scope == "japan":
        banks = [("Bank of Japan", "boj", "BOJPJPJT", "BOJ-SETTLEMENT-USD", "BAP-BOJPJPJT-KORE-CENTRAL-JP-001")]
    else:
        banks = [("Sumitomo Mitsui Banking Corporation", "smbc", "SMBCJPJT", "SMBC-SETTLEMENT-USD", "BAP-SMBCJPJT-KORE-TREASURY-JP-001")]
    for name, node, bic, acct, pairing in banks:
        rows = [
            ["Field", "Certificate position"],
            ["Bank", name],
            ["Node / BIC", f"{node} / {bic}"],
            ["USETTL pairing", pairing],
            ["Local posting account", acct],
            ["Certificate type", "Kore Nation / USETTL local bank pairing and account-configuration certificate"],
            ["Membership evidence", "USETTL member registry / signed pairing manifest"],
            ["Truth limitation", "This is not a bank-issued certificate, bank confirmation, account opening letter, regulatory approval or proof of funds."],
        ]
        certificate(story, f"LOCAL BANK CERTIFICATE — {name}", "USETTL member bank configuration evidence", rows, "blue")
        story.append(Spacer(1, 4 * mm))
    story.append(PageBreak())


def abu_dhabi_vault_certificates_section(story):
    story.append(banner("VAULT CERTIFICATES — ABU DHABI OPEN-VALUE FACILITY", "Prepared vault architecture; no amount fixed", "gold"))
    story.append(Spacer(1, 4 * mm))
    for bank, node, vault in [
        ("Central Bank of the UAE", "central-bank-uae", "ADRF-CBUAE-SOVEREIGN-GRANT-VAULT"),
        ("Abu Dhabi Commercial Bank", "adcb", "ADRF-ADCB-SOVEREIGN-GRANT-VAULT"),
        ("First Abu Dhabi Bank", "first-abu-dhabi", "ADRF-FAB-SOVEREIGN-GRANT-VAULT"),
    ]:
        rows = [
            ["Field", "Certificate position"],
            ["Vault name", vault],
            ["Bank / node", f"{bank} / {node}"],
            ["Vault purpose", "Open-value sovereign grant, debt write-off, LIFE Programme, AFRA-AID and approved project funding"],
            ["Amount", "The Abu Dhabi Royal Family must state the exact amount required"],
            ["Vault state", "Prepared documentary vault target; not funded and not bank-confirmed"],
            ["Activation requirement", "Sovereign amount instruction, bank nomination, due diligence, legal documentation, collateral/insurance decision and governed approval"],
        ]
        certificate(story, "VAULT CERTIFICATE", f"{bank} prepared vault architecture", rows, "gold")
        story.append(Spacer(1, 4 * mm))
    story.append(PageBreak())


def node_crossing_pop_section(story, allocation_ids, beneficiary_label: str):
    story.append(banner("PROOF OF PLATFORM / POP + NODE CROSSING SETTLEMENT", beneficiary_label, "green"))
    story.append(Spacer(1, 5 * mm))
    if not allocation_ids:
        story.append(para("No Abu Dhabi node crossing has been opened or settled because the Abu Dhabi Royal Family has not yet stated the exact amount required. Once the amount, beneficiary bank, currency and account are provided, a node-desk crossing can be opened, matched and settled under the same evidence model used for SMBC and Bank of Japan."))
        rows = [
            ["POP field", "Position"],
            ["Required before crossing", "Exact amount, currency, beneficiary, nominated bank, account, purpose and approval evidence"],
            ["Current status", "NOT OPENED — no amount stated"],
            ["Funds settled", "NO"],
            ["Reason", "Cannot settle an unstated amount without creating false evidence"],
        ]
        story.append(make_table(rows, widths=[60 * mm, 197 * mm], small=True))
    else:
        rows = [["Allocation", "Crossing", "Amount", "Status", "Settled at", "Settlement reference"]]
        for alloc in allocation_ids:
            p = CROSSING_PROOF[alloc]
            rows.append([alloc, p["crossingId"], p["amount"], p["status"], p["settledAt"], p["settlementRef"]])
        story.append(make_table(rows, widths=[28 * mm, 48 * mm, 48 * mm, 25 * mm, 49 * mm, 59 * mm], small=True))
        story.append(Spacer(1, 4 * mm))
        story.append(note("<b>POP truth.</b> This is proof of platform/node-desk settlement evidence. It is not proof of bank-confirmed funds, bank-rail dispatch, spendable balances or legal finality. The crossings are internal-rail, dlt-broadcast node-desk records; external connector truth remains bankConfirmed=false and railDispatch=NOT_DISPATCHED.", "green"))
    story.append(PageBreak())


def abu_dhabi_binder() -> Path:
    title = "Abu Dhabi Royal Family — Sovereign Grant + Debt Write-Off"
    path = OUT / "KoreNation_AbuDhabi_Royal_Family_Sovereign_Grant_Debt_Writeoff_Binder_20261128.pdf"
    story = []
    cover(story, title, "Sovereign-to-sovereign open-value grant, debt relief and humanitarian-development master proposal", "KRN-USETTL-ADRF-SGDW-20261128", "Sovereign confidential — conditional proposal")
    audit_section(story)
    hydrated_accounts_section(story, "abu-dhabi")
    welcome_grant_charter_sections(story, "Abu Dhabi Royal Family", "The Abu Dhabi Royal Family must state the exact amount they require before any grant, debt write-off, vault funding or node crossing can be opened.")
    local_bank_certificates_section(story, "abu-dhabi")
    abu_dhabi_vault_certificates_section(story)
    node_crossing_pop_section(story, [], "Abu Dhabi Royal Family")
    story.append(banner("EXECUTIVE SOVEREIGN MANDATE", "Open-value architecture for the Abu Dhabi Royal Family", "gold"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This binder presents a sovereign-to-sovereign grant and debt write-off framework for the Abu Dhabi Royal Family. It is deliberately structured to permit the sovereign beneficiary to request any amount, in any approved currency, for itself or for any nominated bank, while preserving documentary control, collateral discipline, insurance evidence and post-release auditability."))
    rows = [
        ["Sovereign instrument", "Scope", "Documentary effect", "Limitations"],
        ["Sovereign grant", "Open-value capital grant request facility", "Creates proposal framework and instruction schedule", "No funds committed or moved by this binder alone"],
        ["Debt write-off", "Sovereign-to-sovereign debt relief / cancellation architecture", "Creates negotiation, consent and memorandum framework", "Requires creditor, debtor and legal execution"],
        ["Humanitarian window", "LIFE Programme + AFRA-AID", "Names priority commitment channels", "Subject to compliance and project documentation"],
        ["Bank nomination", "Any bank nominated by Abu Dhabi sovereign authority", "Provides onboarding and account provisioning matrix", "No bank is obligated without acceptance"],
    ]
    story.append(make_table(rows, widths=[48 * mm, 70 * mm, 74 * mm, 65 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(para("Owner-directed key projects", "H2"))
    rows = [
        ["Key project", "Strategic outcome", "Funding channel"],
        ["Khalifa Port sovereign logistics expansion", "Trade resilience, industrial corridors and high-throughput customs automation", "Project escrow + infrastructure grant"],
        ["Abu Dhabi quantum health grid", "National health data, AI triage, emergency care and genomic research capacity", "LIFE Programme"],
        ["Blue-green water and food security corridor", "Desalination, reuse, agriculture, cold-chain and strategic reserves", "LIFE Programme + project escrow"],
        ["AFRA-AID humanitarian response institution", "Regional rapid-response finance, logistics and medical relief capacity", "AFRA-AID humanitarian window"],
        ["Sovereign AI education and digital identity", "AI skills, cyber-safe digital public infrastructure and sovereign cloud capability", "Programme allocation"],
        ["Sustainable energy transition reserve", "Grid storage, hydrogen, solar, industrial decarbonisation and resilience", "Project finance + grant blend"],
    ]
    story.append(make_table(rows, widths=[69 * mm, 118 * mm, 70 * mm], small=True))
    story.append(PageBreak())
    token_collateral_section(story, "Abu Dhabi Royal Family", flexible=True)
    request_matrix_section(story, "Abu Dhabi Royal Family")
    country_grant_inheritance_sections(story, "Abu Dhabi Royal Family", "United Arab Emirates", "AE / ARE", "Central Bank of the UAE", "Abu Dhabi", "AED", "3.67", "50,000,000,000.00", "183,500,000,000.00")
    programmes_section(story, "Abu Dhabi Royal Family")
    story.append(banner("DEBT WRITE-OFF MASTER TERM SHEET", "Sovereign-to-sovereign conditional architecture", "red"))
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Term", "Proposed position"],
        ["Beneficiary", "Abu Dhabi Royal Family / duly authorised sovereign entities"],
        ["Write-off perimeter", "Sovereign, quasi-sovereign, royal-office, project or humanitarian debt as specifically scheduled"],
        ["Amount", "Open-value; any amount may be requested and scheduled"],
        ["Mechanism", "Cancellation, forgiveness, novation, grant-funded repayment, reserve substitution or collateral release"],
        ["Required consents", "Creditor, debtor, guarantor, sovereign authority, legal counsel and any required regulator"],
        ["Documentation", "Definitive write-off deed, release certificate, ledger adjustment instruction and tax/accounting opinion"],
        ["Audit evidence", "Before/after debt schedule, creditor acknowledgement, release hash and sovereign certificate"],
        ["Status in this binder", "Proposal only; no debt is legally written off by this document"],
    ]
    story.append(make_table(rows, widths=[55 * mm, 202 * mm], small=True))
    story.append(Spacer(1, 6 * mm))
    story.append(note("<b>Legal truth.</b> Debt cancellation requires legally effective creditor/debtor documentation. This binder is not itself a waiver, release, forgiveness deed, accord and satisfaction, or accounting write-off.", "red"))
    story.append(PageBreak())
    truth_annex(story, title)
    build_pdf(path, story, title)
    return path


def build_pdf(path: Path, story, title: str):
    OUT.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=PAGE, rightMargin=15 * mm, leftMargin=15 * mm, topMargin=15 * mm, bottomMargin=16 * mm, title=title, author="Kore Nation / USETTL")
    doc.build(story, onFirstPage=lambda c, d: footer_canvas(c, d, title), onLaterPages=lambda c, d: footer_canvas(c, d, title))


def certificate(story, cert_title: str, subtitle: str, rows, tone: str = "blue"):
    story.append(KeepTogether([
        banner(cert_title, subtitle, tone),
        Spacer(1, 4 * mm),
        Table([[img(CREST, 18 * mm), Paragraph(subtitle, S["CertName"]), img(SEAL, 18 * mm)]], colWidths=[45 * mm, 167 * mm, 45 * mm], style=TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND", (0, 0), (-1, -1), IVORY), ("BOX", (0, 0), (-1, -1), 0.6, GOLD),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])),
        Spacer(1, 4 * mm),
        make_table(rows, widths=[48 * mm, 209 * mm], small=True),
    ]))


def evidence_rows(op):
    return [
        ["Allocation ID", op["allocationId"]],
        ["Beneficiary / custodial corridor", op["beneficiary"]],
        ["Bank / node", f"{op['bank']} / {op['bankNodeId']} / {op['bic']}"],
        ["Amount", money(op["amount"])],
        ["Vault", op["vault"]],
        ["Paired wallet/account reference", op["wallet"]],
        ["Node-desk crossing", op["crossingId"]],
        ["Settlement reference", op["settlementRef"]],
        ["Connector posting ID", op["bankPostingId"]],
        ["Evidence status", "Node-desk crossing marked SETTLED; connector-ledger credit recorded"],
        ["Material limitation", "bankConfirmed=false; railDispatch=NOT_DISPATCHED; not proof of spendable bank funds"],
    ]


def disbursement_certificates(story, allocation_ids, beneficiary_label: str):
    story.append(banner("DISBURSEMENT EVIDENCE CERTIFICATES", beneficiary_label, "green"))
    story.append(Spacer(1, 4 * mm))
    story.append(para(f"The following certificates compile the available disbursement evidence for {beneficiary_label}. They certify the existence of node-desk and connector-ledger records only; they do not overstate those records as bank-confirmed payment completion."))
    for idx, alloc in enumerate(allocation_ids):
        op = OPS[alloc]
        certificate(story, f"DISBURSEMENT CERTIFICATE — {alloc}", f"{beneficiary_label} sovereign grant evidence", [["Field", "Certified evidence"]] + evidence_rows(op), "green")
        story.append(Spacer(1, 4 * mm))
        if idx < len(allocation_ids) - 1:
            story.append(Spacer(1, 2 * mm))
    story.append(PageBreak())


def vault_insurance_summary_certificates(story, allocation_ids, beneficiary_label: str):
    story.append(banner("VAULT, INSURANCE + SUMMARY CERTIFICATES", beneficiary_label, "gold"))
    story.append(Spacer(1, 4 * mm))
    total = sum(OPS[a]["amount"] for a in allocation_ids)
    vault_rows = [["Field", "Certificate position"]] + [
        ["Vault family", "CSRB Sovereign Perpetual Grant Vaults"],
        ["Beneficiary / corridor", beneficiary_label],
        ["Allocations", ", ".join(allocation_ids)],
        ["Aggregate recorded amount", money(total)],
        ["Vault state", "Seeded, paired, initialized, peered/synced and orchestrated in local sovereign evidence"],
        ["Omega777 orchestration", f"{AUDIT['summary_id']} / SHA256 {AUDIT['canonical_sha256']}"],
        ["Truth limitation", "Evidence-level vault orchestration; not independent custody or bank-confirmed funds"],
    ]
    certificate(story, "VAULT CERTIFICATE", beneficiary_label, vault_rows, "blue")
    story.append(Spacer(1, 5 * mm))
    insurance_rows = [["Field", "Certificate position"]] + [
        ["Insurance instrument", "Sovereign grant protection certificate — documentary proposal"],
        ["Covered operational risks", "Misuse, non-completion, documentation failure, collateral exception, operational delay and reconciliation variance"],
        ["Benefit trigger", "Certified exception event reviewed under sovereign claims governance"],
        ["Evidence controls", "LICK signatures, amendment chain, crossing IDs, connector posting IDs, audit digest and exception annex"],
        ["Status", "Certificate of proposed protection architecture only; no insurer policy is issued by this PDF"],
    ]
    certificate(story, "INSURANCE CERTIFICATE", beneficiary_label, insurance_rows, "gold")
    story.append(Spacer(1, 5 * mm))
    summary_rows = [["Field", "Certificate position"]] + [
        ["Issuer surface", "Kore Nation + USETTL documentary governance"],
        ["Register reference", "config/blockchain/csrb-allocation-register.v1.27-amendments.json"],
        ["Orchestration output", "artifacts/csrb_allocations/sovereign-perpetual-grant-vaults/omega777-central-bank-master-vault-orchestration.json"],
        ["Local node-desk status", "SETTLED for the referenced crossings"],
        ["External settlement status", "Not bank-confirmed; rail not dispatched"],
        ["POP posture", "POP means proof of platform/disbursement evidence only, not proof of spendable commercial bank funds"],
    ]
    certificate(story, "SUMMARY CERTIFICATE + POP", beneficiary_label, summary_rows, "green")
    story.append(PageBreak())


def truth_annex(story, title: str):
    story.append(banner("TRUTH, LIMITATIONS + EXECUTION EXCEPTION ANNEX", "Mandatory read-before-use controls", "red"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This annex is integral to the binder. It prevents the evidence chain from being misread as a bank statement or final external payment confirmation."))
    rows = [
        ["Topic", "Documented status", "Required interpretation"],
        ["Node-desk crossings", "Relevant crossings are marked SETTLED in local node-desk records", "Internal/member ledger evidence only"],
        ["Connector ledger postings", "Credits were accepted into SMBC/BOJ settlement-account vault ledgers", "CONNECTOR_LEDGER_ONLY; bankConfirmed=false"],
        ["Rail dispatch", "NOT_DISPATCHED", "No real bank-rail instruction was sent"],
        ["Source debit", "Standard Bank external connector debit failed with INSUFFICIENT_BALANCE", "Material reconciliation exception requiring resolution"],
        ["Paired accounts", "Named paired allocation accounts were not connector-provisioned; credits used settlement accounts", "Pairing is documentary/ledger-level, not account-level bank evidence"],
        ["Peer sync", "ledger_sync returned syncedCount=0", "No additional peer sync completion is evidenced"],
        ["Spendable funds", "Not established", "This binder must not be used as proof of spendable bank funds"],
        ["Insurance", "Proposed protection architecture only", "No policy, premium, insurer acceptance or claim right is created"],
        ["Tokens", "Reference constructs only", "No token mint, transfer, sale or offering"],
        ["Legal enforceability", "Not established", "Definitive legal agreements and sovereign/bank execution are required"],
    ]
    story.append(make_table(rows, widths=[45 * mm, 96 * mm, 116 * mm], small=True))
    story.append(Spacer(1, 6 * mm))
    story.append(para("Document control", "H2"))
    rows2 = [
        ["Control", "Value"],
        ["Generated at", RUN_AT],
        ["Binder title", title],
        ["Generator", "Scripts/generate_sovereign_grant_debt_binders.py"],
        ["Evidence input", str(ORCH_PATH.relative_to(REPO))],
        ["Audit summary", AUDIT["summary_id"]],
        ["Audit SHA256", AUDIT["canonical_sha256"]],
    ]
    story.append(make_table(rows2, widths=[55 * mm, 202 * mm], small=True))
    story.append(Spacer(1, 5 * mm))
    story.append(note("<b>End state.</b> Use this binder as a sovereign proposal and evidence dossier. Do not represent it to a bank, regulator, court, insurer, investor or counterparty as proof of available or spendable funds.", "red"))


def imperial_japan_binder() -> Path:
    title = "Imperial Family in Japan — Sovereign Grant + Disbursement Evidence"
    path = OUT / "KoreNation_Imperial_Family_Japan_Sovereign_Grant_Disbursement_Binder_20261128.pdf"
    story = []
    cover(story, title, "Bank of Japan custodial corridor • central-bank master vault evidence • sovereign grant architecture", "KRN-USETTL-IFJ-SGDE-20261128", "Sovereign confidential — evidence and proposal")
    audit_section(story)
    hydrated_accounts_section(story, "japan")
    welcome_grant_charter_sections(story, "Imperial Family in Japan", "The executed evidence currently uses Bank of Japan as custodial corridor for ALLOC-212 and ALLOC-213 at USD 100T each; any additional Imperial Family request must state its own exact amount and beneficiary account.")
    local_bank_certificates_section(story, "japan")
    node_crossing_pop_section(story, ["ALLOC-212", "ALLOC-213"], "Imperial Family in Japan / Bank of Japan custodial corridor")
    story.append(banner("IMPERIAL JAPAN SOVEREIGN PROPOSAL", "Bank of Japan custodial corridor", "gold"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This binder presents the Imperial Family in Japan sovereign proposal and compiles the Bank of Japan central-bank master-vault evidence currently available. For documentary precision, the executed register/crossing evidence names <b>Bank of Japan</b> as beneficiary/custodial corridor. No separate direct Imperial Family bank account was provisioned or credited in the evidence set."))
    rows = [
        ["Proposal element", "Position"],
        ["Sovereign beneficiary", "Imperial Family in Japan"],
        ["Custodian / settlement institution", "Bank of Japan"],
        ["Allocation evidence", "ALLOC-212 and ALLOC-213, USD 100T each"],
        ["Vault model", "Central-bank master vault under Omega777 orchestration"],
        ["Programme windows", "LIFE Programme, AFRA-AID, health, resilience, culture, education, disaster recovery"],
        ["Truth limitation", "No direct Imperial Family bank-side disbursement is evidenced; BOJ connector-ledger evidence is documented"],
    ]
    story.append(make_table(rows, widths=[58 * mm, 199 * mm], small=True))
    story.append(PageBreak())
    token_collateral_section(story, "Imperial Family in Japan", flexible=True)
    request_matrix_section(story, "Imperial Family in Japan")
    country_grant_inheritance_sections(story, "Imperial Family in Japan", "Japan", "JP / JPN", "Bank of Japan", "Tokyo", "JPY", "150.00", "50,000,000,000.00", "7,500,000,000,000.00")
    programmes_section(story, "Imperial Family in Japan")
    disbursement_certificates(story, ["ALLOC-212", "ALLOC-213"], "Imperial Family in Japan / Bank of Japan custodial corridor")
    vault_insurance_summary_certificates(story, ["ALLOC-212", "ALLOC-213"], "Imperial Family in Japan / Bank of Japan custodial corridor")
    truth_annex(story, title)
    build_pdf(path, story, title)
    return path


def marine_binder() -> Path:
    title = "Marine Foundation — Sovereign Grant + Disbursement Evidence"
    path = OUT / "KoreNation_Marine_Foundation_Sovereign_Grant_Disbursement_Binder_20261128.pdf"
    story = []
    cover(story, title, "SMBC paired Marine Foundation Account • sovereign perpetual grant vault evidence", "KRN-USETTL-MF-SGDE-20261128", "Sovereign confidential — evidence and proposal")
    audit_section(story)
    hydrated_accounts_section(story, "marine")
    welcome_grant_charter_sections(story, "Marine Foundation", "The executed evidence uses the SMBC paired corridor for ALLOC-210 and ALLOC-211 at USD 45T each; any additional Marine Foundation request must state its own exact amount and beneficiary account.")
    local_bank_certificates_section(story, "marine")
    node_crossing_pop_section(story, ["ALLOC-210", "ALLOC-211"], "Marine Foundation / SMBC paired corridor")
    story.append(banner("MARINE FOUNDATION SOVEREIGN PROPOSAL", "SMBC paired account corridor", "gold"))
    story.append(Spacer(1, 5 * mm))
    story.append(para("This binder presents the Marine Foundation sovereign grant architecture and compiles the SMBC/Marine Corporation vault evidence currently available. The CSRB v1.27 structure records two USD 45T allocations, ALLOC-210 and ALLOC-211, for the Marine Foundation Account through the SMBC corridor."))
    rows = [
        ["Proposal element", "Position"],
        ["Beneficiary", "Marine Foundation Account"],
        ["Paired bank corridor", "Sumitomo Mitsui Banking Corporation / SMBCJPJT"],
        ["Allocation evidence", "ALLOC-210 and ALLOC-211, USD 45T each"],
        ["Vault model", "Sovereign Perpetual Grant Vaults under Omega777 orchestration"],
        ["Programme windows", "Marine conservation, blue economy, LIFE Programme, AFRA-AID humanitarian logistics"],
        ["Truth limitation", "Connector-ledger evidence only; no bank-confirmed or spendable funds evidence"],
    ]
    story.append(make_table(rows, widths=[58 * mm, 199 * mm], small=True))
    story.append(PageBreak())
    token_collateral_section(story, "Marine Foundation", flexible=True)
    request_matrix_section(story, "Marine Foundation")
    country_grant_inheritance_sections(story, "Marine Foundation", "Japan", "JP / JPN", "Bank of Japan", "Tokyo", "JPY", "150.00", "50,000,000,000.00", "7,500,000,000,000.00")
    programmes_section(story, "Marine Foundation")
    disbursement_certificates(story, ["ALLOC-210", "ALLOC-211"], "Marine Foundation / SMBC paired corridor")
    vault_insurance_summary_certificates(story, ["ALLOC-210", "ALLOC-211"], "Marine Foundation / SMBC paired corridor")
    truth_annex(story, title)
    build_pdf(path, story, title)
    return path


def main():
    paths = [abu_dhabi_binder(), imperial_japan_binder(), marine_binder()]
    manifest = {
        "schema": "korenet.sovereign-grant-debt-binders/v1",
        "generatedAt": RUN_AT,
        "outputDir": str(OUT),
        "truthNotice": "Proposal/evidence documents only; not bank-confirmed settlement, spendable funds, legal debt release, issued insurance or token issuance.",
        "files": [],
    }
    for p in paths:
        manifest["files"].append({"file": str(p), "name": p.name, "sizeBytes": p.stat().st_size, "sha256": sha256(p)})
    mpath = OUT / "sovereign-grant-debt-binders-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": "generated", "outputDir": str(OUT), "files": [p.name for p in paths], "manifest": str(mpath)}, indent=2))


if __name__ == "__main__":
    main()
