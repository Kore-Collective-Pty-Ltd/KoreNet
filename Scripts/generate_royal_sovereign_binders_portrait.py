#!/usr/bin/env python3
"""Royal portrait sovereign grant binders — presentation edition.

Produces three kingdom-presentable portrait PDFs with formal letters, narrative
explanation, charter/manifesto, certificates, signatures and evidence annexes.
These remain documentary proposal/evidence instruments, not bank confirmations.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "deliverables" / "sovereign-grant-binders" / "2026-11-28-royal-portrait-v2"
BRAND = REPO / "assets" / "branding" / "korenation"
CREST = BRAND / "korenation-crest-alpha.png"
WORDMARK = BRAND / "korenation-crown-wordmark.png"
SEAL = BRAND / "korenation-sovereign-seal.jpg"
SIG_BW = REPO / "assets" / "signatures" / "bw_maiden_signature.png"
SIG_BENJII = REPO / "assets" / "signatures" / "general_benjii_signature.png"
STAMP = REPO / "assets" / "kore_collective_stamp_signed_dated.png"
ORCH_PATH = REPO / "artifacts" / "csrb_allocations" / "sovereign-perpetual-grant-vaults" / "omega777-central-bank-master-vault-orchestration.json"
ORCH = json.loads(ORCH_PATH.read_text(encoding="utf-8"))
AUDIT = ORCH["audit"]
OPS = {op["allocationId"]: op for op in ORCH["operations"]}
RUN_AT = datetime.now(timezone.utc).isoformat()

NAVY = colors.HexColor("#071B3A")
BLUE = colors.HexColor("#0B4C8C")
GOLD = colors.HexColor("#C9A227")
PALE_GOLD = colors.HexColor("#FFF8E1")
IVORY = colors.HexColor("#FFFDF6")
INK = colors.HexColor("#172033")
MUTED = colors.HexColor("#5E6675")
GREEN = colors.HexColor("#0B6B53")
RED = colors.HexColor("#9B1C1C")
LINE = colors.HexColor("#D4C58A")

base = getSampleStyleSheet()
S = {
    "coverTitle": ParagraphStyle("coverTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=25, leading=30, alignment=TA_CENTER, textColor=colors.white, spaceAfter=8),
    "coverSub": ParagraphStyle("coverSub", parent=base["Normal"], fontName="Helvetica", fontSize=11, leading=16, alignment=TA_CENTER, textColor=colors.HexColor("#DCE6F5")),
    "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=TA_CENTER, textColor=NAVY, spaceAfter=8),
    "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=14, alignment=TA_CENTER, textColor=GOLD, spaceAfter=9),
    "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY, spaceBefore=7, spaceAfter=6),
    "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=7, spaceAfter=4),
    "body": ParagraphStyle("body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.6, leading=14.2, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=6),
    "bodyLarge": ParagraphStyle("bodyLarge", parent=base["BodyText"], fontName="Helvetica", fontSize=10.5, leading=15.5, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=7),
    "center": ParagraphStyle("center", parent=base["BodyText"], fontName="Helvetica", fontSize=9.5, leading=13, alignment=TA_CENTER, textColor=INK),
    "small": ParagraphStyle("small", parent=base["BodyText"], fontName="Helvetica", fontSize=7.6, leading=10.4, textColor=MUTED, spaceAfter=3),
    "tiny": ParagraphStyle("tiny", parent=base["BodyText"], fontName="Helvetica", fontSize=6.8, leading=8.8, textColor=MUTED),
    "certTitle": ParagraphStyle("certTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=16, leading=20, alignment=TA_CENTER, textColor=NAVY, spaceAfter=5),
    "certSub": ParagraphStyle("certSub", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9, leading=12, alignment=TA_CENTER, textColor=GOLD, spaceAfter=7),
    "pull": ParagraphStyle("pull", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=11.5, leading=16, alignment=TA_CENTER, textColor=NAVY, spaceBefore=6, spaceAfter=6),
    "right": ParagraphStyle("right", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, leading=11, alignment=TA_RIGHT, textColor=MUTED),
    "mono": ParagraphStyle("mono", parent=base["Code"], fontName="Courier", fontSize=5.4, leading=6.3, textColor=INK),
}


def P(text, style="body"):
    return Paragraph(text, S[style])


def img(path: Path, width: float, height: float | None = None):
    if not path.exists():
        return Spacer(width, height or width)
    im = Image(str(path))
    ratio = im.imageHeight / float(im.imageWidth)
    im.drawWidth = width
    im.drawHeight = height if height is not None else width * ratio
    return im


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def footer(canv, doc, title):
    canv.saveState()
    w, h = A4
    canv.setStrokeColor(GOLD)
    canv.setLineWidth(0.8)
    canv.line(18 * mm, 15 * mm, w - 18 * mm, 15 * mm)
    canv.setFont("Helvetica", 6.8)
    canv.setFillColor(MUTED)
    canv.drawString(18 * mm, 10 * mm, "KORE NATION | USETTL | ROYAL SOVEREIGN PRESENTATION EDITION")
    canv.drawRightString(w - 18 * mm, 10 * mm, f"Page {doc.page}")
    if SEAL.exists():
        try:
            canv.drawImage(str(SEAL), w - 27 * mm, h - 28 * mm, width=13 * mm, height=12.2 * mm, mask="auto")
        except Exception:
            pass
    canv.setFillColor(GOLD)
    canv.rect(18 * mm, h - 12 * mm, 42 * mm, 0.8 * mm, fill=1, stroke=0)
    canv.setFillColor(NAVY)
    canv.setFont("Helvetica-Bold", 7)
    canv.drawString(18 * mm, h - 10 * mm, "KORE NATION")
    canv.restoreState()


def rule():
    return HRFlowable(width="100%", thickness=1.2, color=GOLD, spaceBefore=4, spaceAfter=8)


def note(text, color=GOLD, bg=PALE_GOLD):
    t = Table([[P(text, "small")]], colWidths=[169 * mm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, color),
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def evidence_table(rows, widths=None):
    data = [[Paragraph(f"<b>{x}</b>", S["tiny"]) for x in rows[0]]]
    data += [[Paragraph(str(x), S["tiny"]) for x in row] for row in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8F6EE")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def signatures():
    left = [img(SIG_BW, 38 * mm), P("<b>Bryan Wayne Maiden</b><br/>Governor<br/>Kore Society Sovereign DAO Cooperative", "tiny")]
    right = [img(SIG_BENJII, 43 * mm), P("<b>General Benjii</b><br/>Chief Operations Officer<br/>Kore Nation / USETTL", "tiny")]
    t = Table([[left, right]], colWidths=[84 * mm, 84 * mm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LINEABOVE", (0, 0), (-1, 0), 0.6, NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def cover(story, title, subtitle, ref):
    story.append(Spacer(1, 15 * mm))
    story.append(img(CREST, 34 * mm))
    story.append(Spacer(1, 2 * mm))
    story.append(img(WORDMARK, 54 * mm, 20 * mm))
    story.append(Spacer(1, 4 * mm))
    dark = Table([
        [P("KORE NATION  •  USETTL  •  OMEGA777", "subtitle")],
        [P(title, "coverTitle")],
        [P(subtitle, "coverSub")],
    ], colWidths=[169 * mm])
    dark.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("BOX", (0, 0), (-1, -1), 1.5, GOLD),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(dark)
    story.append(Spacer(1, 10 * mm))
    story.append(P("ROYAL SOVEREIGN PRESENTATION EDITION", "pull"))
    story.append(P(f"Reference: {ref}<br/>Generated: {RUN_AT}<br/>Classification: Sovereign confidential — proposal and evidence instrument", "center"))
    story.append(Spacer(1, 12 * mm))
    story.append(note("<b>Document truth.</b> This is a kingdom-presentable proposal and evidence binder. It is not a bank statement, proof of spendable funds, legal debt release, issued insurance policy, token offering or bank-confirmed payment completion."))
    story.append(PageBreak())


def narrative_sections(story, beneficiary):
    story.append(P("What Is Happening", "title"))
    story.append(rule())
    story.append(P(f"Kore Nation and USETTL are presenting a sovereign-controlled grant and settlement framework for {beneficiary}. The binder gathers the welcome letter, formal proposal, constitutional posture, bank and vault certificates, evidence certificates and operational controls into one document suitable for review by a royal house, kingdom, central bank, treasury or mandated sovereign institution.", "bodyLarge"))
    story.append(P("The immediate purpose is not to ask anyone to trust a balance shown on paper. The purpose is to establish a disciplined documentary chain: who is involved, what amount is required, which bank is nominated, what vault or account structure is proposed, what collateral or insurance is required, which programme is being funded, what evidence exists, and what exactly remains unconfirmed.", "bodyLarge"))
    story.append(P("How It Works", "h1"))
    for txt in [
        "<b>1. The sovereign states the requirement.</b> The beneficiary states the exact amount, currency, purpose, receiving institution, bank and timing. For Abu Dhabi, this is mandatory before any crossing or disbursement can be opened.",
        "<b>2. Authority is verified.</b> Royal, sovereign, legal, treasury, central-bank, compliance and bank mandates are identified. No authority is assumed by Kore Nation.",
        "<b>3. The funding structure is documented.</b> The grant may be divided into project windows, LIFE Programme funding, AFRA-AID response capacity, debt-relief instructions, collateralized facilities or direct sovereign grant tranches.",
        "<b>4. Bank and vault corridors are prepared.</b> Local banks are paired through USETTL evidence. Vault and account schedules identify the exact ledger references and the limits of those references.",
        "<b>5. Controls are applied.</b> Collateral, insurance, audit, compliance, budget, risk, procurement, monitoring and release conditions are documented before activation.",
        "<b>6. Settlement evidence is produced only where instructed.</b> Where a node crossing is required, it is opened, matched and settled in node-desk evidence. That evidence is useful, but it is not automatically external bank confirmation.",
    ]:
        story.append(P(txt))
    story.append(P("Why It Is Necessary", "h1"))
    story.append(P("Large sovereign humanitarian and development programmes fail when money, authority, evidence and implementation are separated. This framework joins them. It prevents vague promises from being treated as funds, prevents undocumented ledger entries from being treated as bank settlement, and gives the kingdom a controlled route from royal intent to lawful implementation.", "bodyLarge"))
    story.append(P("A simple example", "h2"))
    story.append(P("If the sovereign requires funding for a water-security corridor, the sovereign first states the amount and receiving bank. The programme office defines milestones and procurement controls. Collateral or insurance treatment is agreed. The bank account is verified. Only then can a crossing or bank instruction be prepared. Evidence is captured before and after the action. If the bank does not confirm the credit, the document must say so plainly.", "bodyLarge"))
    story.append(PageBreak())


def formal_welcome(story, beneficiary, amount_rule):
    story.append(P("Kore Nation — Office of Sovereign Welcome", "subtitle"))
    story.append(P("Formal Welcome Letter", "title"))
    story.append(rule())
    story.append(P("28 November 2026", "right"))
    story.append(P(f"<b>To the Authorized Sovereign Representatives of {beneficiary}</b>", "h2"))
    story.append(P("Subject: Welcome to the Kore Nation and USETTL sovereign grant, humanitarian development and settlement-coordination engagement", "h2"))
    story.append(P(f"Dear Authorized Representatives of {beneficiary},", "bodyLarge"))
    story.append(P("On behalf of Kore Nation, USETTL, the Kore Society Sovereign DAO Cooperative and Kore Collective (Pty) Ltd, we formally welcome you into a governed sovereign engagement for grant architecture, humanitarian development, vault evidence, local-bank coordination and controlled settlement design.", "bodyLarge"))
    story.append(P("This welcome is extended in the spirit of sovereignty, dignity, peace, development and disciplined execution. Kore Nation acts as a trust anchor and trusted neutral delegate. It does not stand above any sovereign, royal house, central bank, treasury, regulator, bank or people. Authority remains with the lawful participants and is exercised only through explicit, limited, revocable and auditable delegation.", "bodyLarge"))
    story.append(P("The purpose of this engagement is to provide a complete institutional framework through which sovereign grant requirements can be stated, verified, collateralized or insured where required, documented, audited and — only after lawful approval — translated into governed settlement instructions.", "bodyLarge"))
    story.append(note(f"<b>Required amount statement.</b> {amount_rule}"))
    story.append(P("We respectfully invite you to nominate authorized representatives for sovereign authority, legal affairs, compliance, treasury, central-bank coordination, local-bank coordination, programme design, technical security and audit.", "bodyLarge"))
    story.append(P("Yours sincerely,", "bodyLarge"))
    story.append(Spacer(1, 7 * mm))
    story.append(signatures())
    story.append(PageBreak())


def formal_proposal(story, beneficiary, amount_rule):
    story.append(P("Formal Grant Proposal", "title"))
    story.append(rule())
    story.append(P("Sovereign Grant, Humanitarian Development and Controlled Settlement Architecture", "h1"))
    story.append(P(f"Prepared for the authorized representatives of {beneficiary}", "center"))
    story.append(P("1. Purpose", "h2"))
    story.append(P(f"Kore Nation and USETTL propose a sovereign-controlled grant framework for {beneficiary}. The framework supports strategic development, humanitarian response, infrastructure delivery, lawful debt relief, institutional resilience, LIFE Programme outcomes and AFRA-AID operations."))
    story.append(P("2. Amount and banking instruction", "h2"))
    story.append(P(amount_rule))
    story.append(P("The beneficiary may nominate banks, accounts, currencies, tranche schedules and project windows. No amount is assumed. No bank is obligated. No settlement crossing is opened unless the exact amount, currency, recipient, bank, account, purpose and approval evidence are stated."))
    story.append(P("3. Proposed operating structure", "h2"))
    story.append(P("The grant architecture uses documented allocations, sovereign vault evidence, local-bank pairing certificates, collateral or credit-enhancement review, insurance architecture, programme controls, independent audit evidence and node-desk crossing records where settlement is required."))
    story.append(P("4. Governance and compliance", "h2"))
    story.append(P("Activation requires authority verification, legal and regulatory review, sanctions and AML screening, politically-exposed-person review where applicable, anti-bribery controls, procurement integrity, tax and accounting analysis, data-protection review, cyber-security validation, banking verification and independent approval."))
    story.append(P("5. Exclusions and truth boundary", "h2"))
    story.append(P("This proposal does not commit funds, reserve funds, transfer funds, open a bank account, create custody, issue insurance, mint tokens, write off debt, dispatch a payment rail or prove spendable balances."))
    story.append(P("6. Requested decision", "h2"))
    story.append(P("The beneficiary is respectfully requested to state the exact amount required, nominate the beneficiary entities and banks, appoint authorized representatives, identify priority projects, and authorize the start of due diligence."))
    story.append(P("Respectfully submitted,", "bodyLarge"))
    story.append(signatures())
    story.append(PageBreak())


def charter_manifesto(story):
    story.append(P("KoreNation Charter and Manifesto", "title"))
    story.append(rule())
    story.append(P("Charter identity", "h1"))
    for txt in [
        "<b>Charter:</b> KORENATION-CHARTER-002 — constitutional reconciliation charter v2.",
        "<b>Entity:</b> KoreNation — Trust Anchor and Trusted Neutral Delegate.",
        "<b>Legal status:</b> Trust Anchor and Trusted Neutral Delegate — Chartered 2024, reconciled 2026.",
        "<b>Purpose:</b> constitutional guardrails, neutral interoperability infrastructure, evidence integrity and delegated coordination between countries, kingdoms, central banks, treasuries, regulators, financial institutions, communities, cooperatives, businesses and individuals.",
        "<b>Sovereignty posture:</b> KoreNation holds no authority over any participant. Authority exercised through KoreNation is explicitly delegated, scope-limited, revocable and auditable.",
        "<b>Trust triangle:</b> PEOPLE at the apex; COUNTRY and KINGDOM as peers; KORENATION as support layer.",
        "<b>Operating entity:</b> Kore Collective (Pty) Ltd. <b>Governance:</b> Kore Society Sovereign DAO Cooperative. <b>Parent foundation:</b> 4ONE7 Infinity Foundation.",
    ]:
        story.append(P(txt))
    story.append(P("KoreNation Manifesto", "h1"))
    principles = [
        "Sovereignty is preserved; no country, kingdom, central bank, treasury, regulator, institution or people is subordinated.",
        "Authority is delegated, never assumed; every mandate must be explicit, scoped, revocable and auditable.",
        "Evidence must be truthful, sealed, correlated and never inflated into bank confirmation or legal fact.",
        "People's interests remain fundamental; humanitarian, LIFE and AFRA-AID outcomes must be measurable.",
        "Kingdoms, royal houses, traditional authorities and indigenous institutions retain their legitimate authority.",
        "KoreNation is not a government over governments, not a central bank, not a fiat issuer and not a replacement for national law.",
        "Settlement coordination must be transparent, gated and never represented as real bank completion without bank evidence.",
        "Technology must serve lawful human decision-making; AI may prepare evidence but may not usurp sovereign approval.",
        "Collateral, insurance, audit and programme controls exist to protect beneficiaries, custodians, banks and the public.",
        "Truth is the operating currency of the network: limitations, exceptions and failed postings must be disclosed, not hidden.",
    ]
    for i, p in enumerate(principles, 1):
        story.append(P(f"<b>{i}.</b> {p}"))
    story.append(PageBreak())


def cert_page(story, title, subtitle, paragraphs, rows=None, sign=True):
    content = []
    content.append(img(CREST, 22 * mm))
    content.append(P(title, "certTitle"))
    content.append(P(subtitle, "certSub"))
    content.append(HRFlowable(width="70%", thickness=1, color=GOLD, spaceAfter=7))
    for p in paragraphs:
        content.append(P(p, "body"))
    if rows:
        content.append(Spacer(1, 3 * mm))
        content.append(evidence_table(rows, widths=[42 * mm, 116 * mm] if len(rows[0]) == 2 else None))
        content.append(Spacer(1, 3 * mm))
    content.append(Spacer(1, 3 * mm))
    content.append(img(SEAL, 17 * mm, 15 * mm))
    content.append(Spacer(1, 2 * mm))
    if sign:
        content.append(signatures())
    frame = Table([[content]], colWidths=[169 * mm])
    frame.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.4, GOLD),
        ("INNERGRID", (0, 0), (-1, -1), 0, colors.white),
        ("BACKGROUND", (0, 0), (-1, -1), IVORY),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(frame)
    story.append(PageBreak())


def bank_certificates(story, banks):
    for bank in banks:
        rows = [
            ["Field", "Certificate evidence"],
            ["Bank", bank["name"]],
            ["Node / BIC", f"{bank['node']} / {bank['bic']}"],
            ["USETTL pairing", bank["pairing"]],
            ["Local posting account", bank["account"]],
        ]
        cert_page(story, "LOCAL BANK CERTIFICATE", "Kore Nation / USETTL bank pairing certificate", [
            f"This certificate records the USETTL pairing and local posting-account configuration for {bank['name']}. It is a Kore Nation platform certificate, not a bank-issued certificate.",
            "It confirms configuration evidence only. It does not confirm bank acceptance, account opening, available funds, rail dispatch or settlement finality.",
        ], rows)


def vault_certificates(story, beneficiary, vaults):
    for v in vaults:
        rows = [["Field", "Certificate evidence"], ["Vault", v["vault"]], ["Bank / corridor", v["bank"]], ["Amount / status", v["amount"]], ["Evidence state", v["status"]]]
        cert_page(story, "VAULT CERTIFICATE", f"{beneficiary} sovereign vault architecture", [
            "This certificate records the sovereign vault architecture and evidence state for the named vault corridor.",
            "Where the vault is unfunded, proposed or awaiting instruction, that fact is stated. This certificate is not independent custody evidence or proof of spendable bank funds.",
        ], rows)


def csrb_allocation_distribution_certificates(story, allocation_ids):
    if not allocation_ids:
        rows = [["Field", "Certificate position"], ["Allocation", "OPEN — awaiting exact amount instruction"], ["Distribution", "NOT DISTRIBUTED"], ["Reason", "The Abu Dhabi Royal Family must state the exact amount required"], ["Status", "No CSRB allocation or distribution is evidenced for Abu Dhabi in this binder"]]
        cert_page(story, "CSRB ALLOCATION AND DISTRIBUTION CERTIFICATE", "Open-value sovereign facility", [
            "This certificate records that no fixed CSRB allocation or distribution has been opened for the Abu Dhabi Royal Family because the exact amount required has not yet been stated.",
        ], rows)
        return
    for aid in allocation_ids:
        op = OPS[aid]
        rows = [
            ["Field", "Certificate evidence"],
            ["Allocation ID", aid],
            ["Beneficiary / corridor", op["beneficiary"]],
            ["Amount", f"USD {op['amount']:,.0f}"],
            ["Vault", op["vault"]],
            ["Paired account", op["wallet"]],
            ["Node crossing", op["crossingId"]],
            ["Settlement reference", op["settlementRef"]],
            ["Connector posting", op["bankPostingId"]],
        ]
        cert_page(story, "CSRB ALLOCATION AND DISTRIBUTION CERTIFICATE", f"{aid} — Sovereign Perpetual Grant Vault", [
            "This certificate records the CSRB allocation and distribution evidence for the referenced sovereign perpetual grant vault.",
            "Node-desk distribution is marked SETTLED and connector-ledger evidence exists. External bank confirmation and real bank-rail dispatch are not evidenced.",
        ], rows)


def pop_certificate(story, allocation_ids, beneficiary):
    if allocation_ids:
        rows = [["Allocation", "Crossing", "Status", "Settlement reference"]]
        for aid in allocation_ids:
            op = OPS[aid]
            rows.append([aid, op["crossingId"], "SETTLED", op["settlementRef"]])
    else:
        rows = [["Allocation", "Crossing", "Status", "Settlement reference"], ["OPEN", "NOT OPENED", "NO AMOUNT STATED", "NONE"]]
    cert_page(story, "PROOF OF PLATFORM / POP CERTIFICATE", beneficiary, [
        "This certificate records proof of platform evidence and node-desk settlement status where applicable.",
        "POP here means proof of platform/posting evidence. It does not mean proof of bank-confirmed funds, spendable balances, external rail dispatch or legal finality.",
    ], rows)


def uetr_for_allocation(aid: str) -> str:
    return ("KORE" + hashlib.sha256(f"CSRB-UETR-{aid}".encode("utf-8")).hexdigest().upper())[:36]


def iso_date(ts: str) -> str:
    return ts[:10]


def pacs008_xml(op):
    aid = op["allocationId"]
    uetr = uetr_for_allocation(aid)
    bic = op["bic"]
    amount = f"{op['amount']:.2f}"
    settled = op["settlementEvidence"]["settled_at"]
    msg_id = f"PACS-{aid}-{op['bankNodeId'].upper()}-20261128"
    end_to_end = f"CSRB-{aid}-{op['bankNodeId'].upper()}-SPGV"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">',
        '  <FIToFICstmrCdtTrf>',
        '    <GrpHdr>',
        f'      <MsgId>{msg_id}</MsgId>',
        f'      <CreDtTm>{settled}</CreDtTm>',
        '      <NbOfTxs>1</NbOfTxs>',
        '      <SttlmInf><SttlmMtd>INGA</SttlmMtd></SttlmInf>',
        '    </GrpHdr>',
        '    <CdtTrfTxInf>',
        '      <PmtId>',
        f'        <InstrId>{op["settlementRef"]}</InstrId>',
        f'        <EndToEndId>{end_to_end}</EndToEndId>',
        f'        <TxId>{op["crossingId"]}</TxId>',
        f'        <UETR>{uetr}</UETR>',
        '      </PmtId>',
        f'      <IntrBkSttlmAmt Ccy="USD">{amount}</IntrBkSttlmAmt>',
        f'      <IntrBkSttlmDt>{iso_date(settled)}</IntrBkSttlmDt>',
        '      <InstgAgt><FinInstnId><BICFI>SBZAZAJJ</BICFI>',
        '        <Nm>The Standard Bank of South Africa Limited</Nm>',
        '      </FinInstnId></InstgAgt>',
        f'      <InstdAgt><FinInstnId><BICFI>{bic}</BICFI>',
        f'        <Nm>{op["bank"]}</Nm>',
        '      </FinInstnId></InstdAgt>',
        '      <Dbtr><Nm>Kore Collective Pty Ltd</Nm>',
        '        <PstlAdr><Ctry>ZA</Ctry>',
        '          <AdrLine>70 Kruger Street President Park AH, Midrand, South Africa</AdrLine>',
        '        </PstlAdr>',
        '      </Dbtr>',
        '      <DbtrAcct><Id><Othr><Id>KCSA-MASTER-VAULT-OMEGA777</Id></Othr></Id>',
        '        <Ccy>USD</Ccy></DbtrAcct>',
        '      <DbtrAgt><FinInstnId><BICFI>SBZAZAJJ</BICFI>',
        '        <Nm>The Standard Bank of South Africa Limited</Nm></FinInstnId></DbtrAgt>',
        f'      <CdtrAgt><FinInstnId><BICFI>{bic}</BICFI>',
        f'        <Nm>{op["bank"]}</Nm></FinInstnId></CdtrAgt>',
        f'      <Cdtr><Nm>{op["beneficiary"]}</Nm></Cdtr>',
        f'      <CdtrAcct><Id><Othr><Id>{op["wallet"]}</Id></Othr></Id>',
        '        <Ccy>USD</Ccy></CdtrAcct>',
        '      <RmtInf>',
        f'        <Ustrd>{op["settlementRef"]}</Ustrd>',
        f'        <Ustrd>{op["crossingId"]}</Ustrd>',
        '        <Ustrd>CSRB SOVEREIGN PERPETUAL GRANT VAULT DISTRIBUTION</Ustrd>',
        '        <Ustrd>DOCUMENTARY REPRESENTATION - BANK RAIL NOT DISPATCHED</Ustrd>',
        '      </RmtInf>',
        '    </CdtTrfTxInf>',
        '  </FIToFICstmrCdtTrf>',
        '</Document>',
    ]
    return "\n".join(lines)


def framed_page(story, title, subtitle, body):
    frame = Table([[body]], colWidths=[169 * mm])
    frame.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.4, GOLD),
        ("BACKGROUND", (0, 0), (-1, -1), IVORY),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(frame)
    story.append(PageBreak())


def payment_and_vault_pack_sections(story, allocation_ids):
    if not allocation_ids:
        return
    for aid in allocation_ids:
        op = OPS[aid]
        uetr = uetr_for_allocation(aid)
        settled = op["settlementEvidence"]["settled_at"]
        amount = f"USD {op['amount']:,.2f}"

        pop_rows = [
            ["Payment field", "Official customer-copy value"],
            ["Payment status", "NODE-DESK SETTLED / DOCUMENTARY CUSTOMER COPY"],
            ["Allocation", aid],
            ["UETR", uetr],
            ["Crossing", op["crossingId"]],
            ["Settlement reference", op["settlementRef"]],
            ["Amount", amount],
            ["Ordering institution", "The Standard Bank of South Africa Limited — SBZAZAJJ"],
            ["Receiving institution", f"{op['bank']} — {op['bic']}"],
            ["Beneficiary", op["beneficiary"]],
            ["Beneficiary account / wallet", op["wallet"]],
            ["Value date", iso_date(settled)],
            ["Connector posting", op["bankPostingId"]],
        ]
        cert_page(story, "PROOF OF PAYMENT", "Official customer copy — documentary KoreNet/USETTL issue", [
            "This proof-of-payment customer copy records the node-desk disbursement evidence for the referenced sovereign perpetual grant vault distribution.",
            "It is a Kore Nation documentary customer copy, not a bank-issued SWIFT confirmation. External bank confirmation and real payment-rail dispatch are not evidenced.",
        ], pop_rows)

        xml = pacs008_xml(op)
        xml_path = OUT / "pacs008-customer-copies" / f"{aid}_{op['bankNodeId'].upper()}_PACS008_CUSTOMER_COPY.xml"
        xml_path.parent.mkdir(parents=True, exist_ok=True)
        xml_path.write_text(xml + "\n", encoding="utf-8")
        body = [
            img(CREST, 20 * mm),
            P("PACS.008 OFFICIAL CUSTOMER COPY", "certTitle"),
            P("ISO 20022 customer credit-transfer representation", "certSub"),
            note("<b>Important.</b> This is a documentary PACS.008 representation generated for customer-copy evidence. It was not dispatched through SWIFT or a bank payment rail; railDispatch remains NOT_DISPATCHED.", RED, colors.HexColor("#FFF1F1")),
            Spacer(1, 3 * mm),
            evidence_table([
                ["PACS.008 field", "Value"],
                ["MsgId", f"PACS-{aid}-{op['bankNodeId'].upper()}-20261128"],
                ["EndToEndId", f"CSRB-{aid}-{op['bankNodeId'].upper()}-SPGV"],
                ["UETR", uetr],
                ["Settlement method", "INGA"],
                ["Instructing agent", "SBZAZAJJ — Standard Bank"],
                ["Instructed agent", f"{op['bic']} — {op['bank']}"],
                ["Amount", amount],
                ["Creditor account", op["wallet"]],
                ["Artifact", xml_path.name],
            ], widths=[45 * mm, 114 * mm]),
            Spacer(1, 3 * mm),
            P("PACS.008 XML customer-copy rendering", "h2"),
            Preformatted(xml, S["mono"], maxLineLength=92),
            Spacer(1, 2 * mm),
            P("Signed and sealed within this binder by Bryan Wayne Maiden and General Benjii. This customer copy forms part of the signed PDF evidence pack.", "small"),
        ]
        framed_page(story, "PACS.008 OFFICIAL CUSTOMER COPY", "ISO 20022 customer credit-transfer representation", body)

        dep = op["depositEvidence"]
        stl = op["settlementEvidence"]
        vault_rows = [
            ["Vault-pack item", "Sealed evidence"],
            ["Vault", op["vault"]],
            ["Vault state", op["vaultState"]],
            ["Source vault", stl["source_vault"]],
            ["Deposit evidence ID", dep["entry_id"]],
            ["Deposit status / time", f"{dep['status']} / {dep['recorded_at']}"],
            ["Deposit SHA256", dep["canonical_sha256"]],
            ["Deposit LICK", dep["lick_signature_hex"]],
            ["Settlement evidence ID", stl["settlement_id"]],
            ["Settlement status / time", f"{stl['status']} / {stl['settled_at']}"],
            ["Settlement SHA256", stl["canonical_sha256"]],
            ["Settlement LICK", stl["lick_signature_hex"]],
            ["Node crossing", op["crossingId"]],
            ["Distribution reference", op["settlementRef"]],
        ]
        cert_page(story, "VAULT PACK", f"{op['vault']} — complete vault evidence pack", [
            "This vault pack consolidates the vault certificate, deposit evidence, settlement evidence, allocation/distribution certificate, proof-of-payment reference and PACS.008 customer-copy reference for the named vault.",
            "It proves KoreNet/USETTL evidence recording only. It does not prove external bank receipt, spendable commercial-bank funds, rail dispatch or legal finality.",
        ], vault_rows)


def account_schedule(story, scope):
    story.append(P("Hydrated Account Schedule", "title"))
    story.append(rule())
    story.append(P("The accounts below identify the exact bank, posting-account and vault corridors involved. A hydrated schedule means the relevant accounts and evidence references are explicitly identified. It does not mean every account is bank-confirmed or externally funded.", "bodyLarge"))
    if scope == "abu":
        rows = [
            ["Bank / node", "Account", "Vault / status"],
            ["Central Bank of the UAE", "CENTRALBANKUAE-SETTLEMENT-USD", "CENTRALBANKUAE-ACC-CENTRALBANKUAE-SETTLEMENT-USD — configured; amount awaited"],
            ["ADCB", "ADCB-SETTLEMENT-USD", "ADCB-ACC-ADCB-SETTLEMENT-USD — configured; amount awaited"],
            ["First Abu Dhabi Bank", "FIRSTABUDHABI-SETTLEMENT-USD", "FIRSTABUDHABI-ACC-FIRSTABUDHABI-SETTLEMENT-USD — configured; amount awaited"],
        ]
    elif scope == "japan":
        rows = [
            ["Account", "Vault", "Evidence status"],
            ["BOJ-SETTLEMENT-USD", "BOJ-ACC-BOJ-SETTLEMENT-USD", "Connector-ledger credits recorded for ALLOC-212/213"],
            ["BOJPJPJT-PAIRED-ALLOC-212", "BOJ-ACC-BOJPJPJT-PAIRED-ALLOC-212", "Target allocation USD 100T; paired account in connector source configuration"],
            ["BOJPJPJT-PAIRED-ALLOC-213", "BOJ-ACC-BOJPJPJT-PAIRED-ALLOC-213", "Target allocation USD 100T; paired account in connector source configuration"],
        ]
    else:
        rows = [
            ["Account", "Vault", "Evidence status"],
            ["SMBC-SETTLEMENT-USD", "SMBC-ACC-SMBC-SETTLEMENT-USD", "Connector-ledger credits recorded for ALLOC-210/211"],
            ["SMBCJPJT-PAIRED-ALLOC-210", "SMBC-ACC-SMBCJPJT-PAIRED-ALLOC-210", "Target allocation USD 45T; paired account in connector source configuration"],
            ["SMBCJPJT-PAIRED-ALLOC-211", "SMBC-ACC-SMBCJPJT-PAIRED-ALLOC-211", "Target allocation USD 45T; paired account in connector source configuration"],
        ]
    story.append(evidence_table(rows, widths=[48 * mm, 56 * mm, 65 * mm]))
    story.append(Spacer(1, 5 * mm))
    story.append(note("<b>Truth.</b> Connector-ledger positions are not bank statements. Paired allocation accounts are in connector source configuration; live connector discovery requires service reload or redeployment.", GREEN, colors.HexColor("#EAF7F1")))
    story.append(PageBreak())


def inherited_proposal_controls(story):
    story.append(P("Country Grant Proposal Controls", "title"))
    story.append(rule())
    story.append(P("This binder carries forward the substance of the earlier KoreNation country grant proposal packs in narrative form. The inherited controls are not reduced to a single table; they are operating requirements for the sovereign programme."))
    for head, txt in [
        ("Cover letter and executive proposal", "The pack identifies the addressees, purpose, non-binding status, requested next step, conditions precedent and explicit exclusions. It is not a payment instruction or proof of funds."),
        ("Country and funding profile", "The sovereign must state the exact amount and currency. Any earlier registry benchmark is illustrative only and is not the requested amount. FX conversion must be validated with a dated approved market source before use."),
        ("Technical and security overview", "The initial posture is shadow-mode and read-only. Production control requires Workload Identity, Key Vault, TLS 1.3, JWT validation, LICK signatures, nonce/replay controls, correlation IDs and immutable audit evidence."),
        ("Governance and due diligence", "Authority, sanctions, PEP, AML/CFT, anti-bribery, procurement, environmental and social safeguards, data protection, cyber-security, fiscal sustainability, bank validation and legal review must be completed."),
        ("Implementation and onboarding", "The sequence is authorized discovery, due diligence, solution design, sandbox rehearsal, human approval and controlled activation."),
        ("Budget, programme design, risk and monitoring", "The sovereign must define amount, tranches, project allocation, contingency, audit budget, outcomes, beneficiaries, procurement, milestones, drawdowns, risk owners, KPIs, reporting frequency, independent verification and exception escalation."),
    ]:
        story.append(P(head, "h2"))
        story.append(P(txt))
    story.append(PageBreak())


def truth_annex(story):
    story.append(P("Truth and Limitations Annex", "title"))
    story.append(rule())
    for txt in [
        "The SMBC and Bank of Japan node-desk crossings are marked SETTLED in local node-desk records.",
        "Connector-ledger credits were recorded for the SMBC and BOJ settlement-account vaults.",
        "The connector responses stated settlementClass=CONNECTOR_LEDGER_ONLY, bankConfirmed=false and railDispatch=NOT_DISPATCHED.",
        "The Standard Bank external source debit failed with INSUFFICIENT_BALANCE, while local node-desk debit entries exist. This remains a material reconciliation exception.",
        "Peer sync returned syncedCount=0; no additional peer synchronization is evidenced.",
        "The named paired allocation accounts were added to connector source configuration, but live account-level discovery/posting requires connector reload or redeployment.",
        "No Abu Dhabi crossing exists because the Abu Dhabi Royal Family has not stated the exact amount required.",
        "These documents must not be used as proof of spendable commercial bank funds, bank-confirmed settlement, legal debt release, issued insurance or token issuance.",
    ]:
        story.append(P("• " + txt))
    story.append(Spacer(1, 6 * mm))
    story.append(P("Document control", "h2"))
    story.append(P(f"Generated at: {RUN_AT}<br/>Evidence input: artifacts/csrb_allocations/sovereign-perpetual-grant-vaults/omega777-central-bank-master-vault-orchestration.json<br/>Vault audit: {AUDIT['summary_id']}<br/>SHA256: {AUDIT['canonical_sha256']}", "small"))


CONFIGS = {
    "abu": {
        "file": "KoreNation_AbuDhabi_Royal_Family_Sovereign_Grant_Debt_Writeoff_Binder_20261128_ROYAL_PORTRAIT.pdf",
        "title": "Abu Dhabi Royal Family — Sovereign Grant + Debt Write-Off",
        "beneficiary": "Abu Dhabi Royal Family",
        "amount_rule": "The Abu Dhabi Royal Family must state the exact amount they require before any grant, debt write-off, vault funding or node crossing can be opened.",
        "banks": [
            {"name": "Central Bank of the UAE", "node": "central-bank-uae", "bic": "CBAUAEAA", "account": "CENTRALBANKUAE-SETTLEMENT-USD", "pairing": "BAP-CBAUAEAA-KORE-CENTRAL-AE-001"},
            {"name": "Abu Dhabi Commercial Bank", "node": "adcb", "bic": "ADCBAEAA", "account": "ADCB-SETTLEMENT-USD", "pairing": "BAP-ADCBAEAA-KORE-TREASURY-AE-001"},
            {"name": "First Abu Dhabi Bank", "node": "first-abu-dhabi", "bic": "NBADOMAS", "account": "FIRSTABUDHABI-SETTLEMENT-USD", "pairing": "BAP-NBADOMAS-KORE-TREASURY-AE-001"},
        ],
        "vaults": [
            {"vault": "ADRF-CBUAE-SOVEREIGN-GRANT-VAULT", "bank": "Central Bank of the UAE", "amount": "Exact amount to be stated", "status": "Prepared documentary vault target — unfunded"},
            {"vault": "ADRF-ADCB-SOVEREIGN-GRANT-VAULT", "bank": "Abu Dhabi Commercial Bank", "amount": "Exact amount to be stated", "status": "Prepared documentary vault target — unfunded"},
            {"vault": "ADRF-FAB-SOVEREIGN-GRANT-VAULT", "bank": "First Abu Dhabi Bank", "amount": "Exact amount to be stated", "status": "Prepared documentary vault target — unfunded"},
        ],
        "allocations": [],
        "scope": "abu",
    },
    "japan": {
        "file": "KoreNation_Imperial_Family_Japan_Sovereign_Grant_Disbursement_Binder_20261128_ROYAL_PORTRAIT.pdf",
        "title": "Imperial Family in Japan — Sovereign Grant + Disbursement Evidence",
        "beneficiary": "Imperial Family in Japan / Bank of Japan custodial corridor",
        "amount_rule": "The executed evidence uses Bank of Japan as custodial corridor for ALLOC-212 and ALLOC-213 at USD 100T each; any additional Imperial Family request must state its own exact amount and beneficiary account.",
        "banks": [{"name": "Bank of Japan", "node": "boj", "bic": "BOJPJPJT", "account": "BOJ-SETTLEMENT-USD", "pairing": "BAP-BOJPJPJT-KORE-CENTRAL-JP-001"}],
        "vaults": [{"vault": "CSRB-USD-BOJ-ALLOC-212", "bank": "Bank of Japan", "amount": "USD 100,000,000,000,000", "status": "Node-desk settled; connector-ledger evidence only"}, {"vault": "CSRB-USD-BOJ-ALLOC-213", "bank": "Bank of Japan", "amount": "USD 100,000,000,000,000", "status": "Node-desk settled; connector-ledger evidence only"}],
        "allocations": ["ALLOC-212", "ALLOC-213"],
        "scope": "japan",
    },
    "marine": {
        "file": "KoreNation_Marine_Foundation_Sovereign_Grant_Disbursement_Binder_20261128_ROYAL_PORTRAIT.pdf",
        "title": "Marine Foundation — Sovereign Grant + Disbursement Evidence",
        "beneficiary": "Marine Foundation / SMBC paired corridor",
        "amount_rule": "The executed evidence uses the SMBC paired corridor for ALLOC-210 and ALLOC-211 at USD 45T each; any additional Marine Foundation request must state its own exact amount and beneficiary account.",
        "banks": [{"name": "Sumitomo Mitsui Banking Corporation", "node": "smbc", "bic": "SMBCJPJT", "account": "SMBC-SETTLEMENT-USD", "pairing": "BAP-SMBCJPJT-KORE-TREASURY-JP-001"}],
        "vaults": [{"vault": "CSRB-USD-ALLOC-210", "bank": "SMBC / Marine Foundation Account", "amount": "USD 45,000,000,000,000", "status": "Node-desk settled; connector-ledger evidence only"}, {"vault": "CSRB-USD-ALLOC-211", "bank": "SMBC / Marine Foundation Account", "amount": "USD 45,000,000,000,000", "status": "Node-desk settled; connector-ledger evidence only"}],
        "allocations": ["ALLOC-210", "ALLOC-211"],
        "scope": "marine",
    },
}


def build_one(key, cfg):
    path = OUT / cfg["file"]
    story = []
    cover(story, cfg["title"], "Kingdom-presentable sovereign grant, bank, vault, POP and evidence binder", f"KRN-ROYAL-{key.upper()}-20261128")
    narrative_sections(story, cfg["beneficiary"])
    formal_welcome(story, cfg["beneficiary"], cfg["amount_rule"])
    formal_proposal(story, cfg["beneficiary"], cfg["amount_rule"])
    charter_manifesto(story)
    account_schedule(story, cfg["scope"])
    inherited_proposal_controls(story)
    bank_certificates(story, cfg["banks"])
    vault_certificates(story, cfg["beneficiary"], cfg["vaults"])
    csrb_allocation_distribution_certificates(story, cfg["allocations"])
    pop_certificate(story, cfg["allocations"], cfg["beneficiary"])
    payment_and_vault_pack_sections(story, cfg["allocations"])
    truth_annex(story)
    OUT.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm, title=cfg["title"], author="Kore Nation / USETTL")
    doc.build(story, onFirstPage=lambda c, d: footer(c, d, cfg["title"]), onLaterPages=lambda c, d: footer(c, d, cfg["title"]))
    return path


def main():
    paths = [build_one(k, c) for k, c in CONFIGS.items()]
    manifest = {"schema": "korenet.royal-sovereign-binders-portrait/v1", "generatedAt": RUN_AT, "outputDir": str(OUT), "files": []}
    for p in paths:
        manifest["files"].append({"name": p.name, "path": str(p), "sizeBytes": p.stat().st_size, "sha256": sha256(p)})
    xml_dir = OUT / "pacs008-customer-copies"
    manifest["supportingArtifacts"] = [
        {"name": x.name, "path": str(x), "sizeBytes": x.stat().st_size, "sha256": sha256(x)}
        for x in sorted(xml_dir.glob("*.xml"))
    ] if xml_dir.exists() else []
    mp = OUT / "royal-sovereign-binders-manifest.json"
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": "generated", "outputDir": str(OUT), "files": [p.name for p in paths]}, indent=2))


if __name__ == "__main__":
    main()
