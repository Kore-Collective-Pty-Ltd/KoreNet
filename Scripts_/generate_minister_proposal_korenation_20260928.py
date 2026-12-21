# KoreNation proposal to the Minister of Finance (RSA) — PDF generator.
# Produces a formal, content-complete proposal covering KoreNet, KoreNation,
# Kore Collective, the proposed African Bank acquisition, and the SANTACO
# programme. Branding per assets/branding/korenation.
from __future__ import annotations

from datetime import date
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parents[1]
BRAND = REPO / "assets" / "branding" / "korenation"
OUT_DIR = REPO / "deliverables" / "korenation"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT = OUT_DIR / "KoreNation-Proposal-Minister-of-Finance-20260928.pdf"
if OUT.exists():
    try:
        OUT.rename(OUT)  # probe: fails while the file is open in a viewer
    except OSError:
        OUT = OUT_DIR / "KoreNation-Proposal-Minister-of-Finance-20260928-v2.pdf"

INK = HexColor("#16201c")
NAVY = HexColor("#0a1f3a")
NAVY_DEEP = HexColor("#061224")
GOLD = HexColor("#c6a15b")
GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#fffdf8")
MUTED = HexColor("#66716b")
LINE = HexColor("#cfc9bc")

W, H = A4
MARGIN = 20 * mm


def S(name, **kw):
    base = dict(fontName="Helvetica", fontSize=10, leading=14.5, textColor=INK,
                alignment=TA_JUSTIFY, spaceAfter=6)
    base.update(kw)
    return ParagraphStyle(name, **base)


TITLE = S("title", fontName="Helvetica-Bold", fontSize=24, leading=29,
          textColor=NAVY, alignment=TA_CENTER, spaceAfter=10)
SUBTITLE = S("subtitle", fontName="Helvetica", fontSize=12, leading=16,
             textColor=GOLD_DEEP, alignment=TA_CENTER, spaceAfter=8)
H1 = S("h1", fontName="Helvetica-Bold", fontSize=14, leading=18,
       textColor=NAVY, spaceBefore=14, spaceAfter=8, alignment=TA_LEFT)
H2 = S("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=15,
       textColor=GOLD_DEEP, spaceBefore=10, spaceAfter=5, alignment=TA_LEFT)
BODY = S("body")
BULLET = S("bullet", leftIndent=14, bulletIndent=4, spaceAfter=4)
SMALL = S("small", fontSize=8.5, leading=11.5, textColor=MUTED)
LETTER = S("letter", fontSize=10.5, leading=15, alignment=TA_LEFT)
CENTER = S("center", alignment=TA_CENTER)


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, H - 14 * mm, W, 14 * mm, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, H - 15 * mm, W, 1 * mm, stroke=0, fill=1)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.setFillColor(PAPER)
    canvas.drawString(MARGIN, H - 9.5 * mm, "KORENATION")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(W - MARGIN, H - 9.5 * mm,
                           "Proposal to the Minister of Finance  |  28 September 2026")
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, 14 * mm, W - MARGIN, 14 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 9.5 * mm,
                      "KoreNation / Kore Collective (Pty) Ltd  |  korenet.cloud")
    canvas.drawRightString(W - MARGIN, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def cover(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(NAVY_DEEP)
    canvas.rect(0, 0, W, H, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, H - 8 * mm, W, 8 * mm, stroke=0, fill=1)
    canvas.rect(0, 0, W, 8 * mm, stroke=0, fill=1)
    crest = BRAND / "korenation-crest-alpha.png"
    if crest.is_file():
        # crest bottom at y = H-115mm, top at H-55mm — all text sits below
        canvas.drawImage(str(crest), W / 2 - 30 * mm, H - 115 * mm,
                         width=60 * mm, height=60 * mm,
                         mask="auto", preserveAspectRatio=True)

    def c(y, font, size, text, color):
        canvas.setFont(font, size)
        canvas.setFillColor(color)
        canvas.drawCentredString(W / 2, H - y, text)

    c(140 * mm, "Helvetica-Bold", 30, "KORENATION", GOLD)
    c(158 * mm, "Helvetica-Bold", 19, "PROPOSAL TO THE MINISTER OF FINANCE", PAPER)
    c(168 * mm, "Helvetica-Bold", 19, "OF THE REPUBLIC OF SOUTH AFRICA", PAPER)
    c(182 * mm, "Helvetica", 12, "The Honourable Enoch Godongwana, MP", GOLD)
    c(202 * mm, "Helvetica", 11.5,
      "Sovereign financial infrastructure for South Africa:", PAPER)
    c(209 * mm, "Helvetica", 11.5,
      "KoreNet, KoreNation and Kore Collective — the proposed acquisition", PAPER)
    c(216 * mm, "Helvetica", 11.5,
      "of African Bank, and the SANTACO digitisation programme", PAPER)
    c(246 * mm, "Helvetica", 10,
      "28 September 2026  |  KoreNation, Johannesburg, South Africa", GOLD)
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=24 * mm, bottomMargin=20 * mm,
        title="KoreNation Proposal to the Minister of Finance",
        author="KoreNation / Kore Collective (Pty) Ltd",
        subject="KoreNet, KoreNation, Kore Collective, African Bank acquisition, SANTACO programme",
    )
    frame = Frame(MARGIN, 20 * mm, W - 2 * MARGIN, H - 44 * mm, id="main")
    cover_frame = Frame(MARGIN, 30 * mm, W - 2 * MARGIN, H - 60 * mm, id="cover")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=cover),
        PageTemplate(id="body", frames=[frame], onPage=header_footer),
    ])

    gold_rule = Table([[""]], colWidths=[W - 2 * MARGIN], rowHeights=[1.2])
    gold_rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GOLD)]))

    story = []

    # ---------------- cover ---------------- (all drawn in the cover() callback)
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # ---------------- letter of transmittal ----------------
    story.append(Paragraph("LETTER OF TRANSMITTAL", H1))
    story.append(gold_rule)
    story.append(Spacer(1, 4 * mm))
    letter = [
        "The Honourable Enoch Godongwana, MP",
        "Minister of Finance",
        "National Treasury",
        "Private Bag X115, Pretoria, 0001",
        "Republic of South Africa",
    ]
    for line in letter:
        story.append(Paragraph(line, LETTER))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Dear Minister Godongwana,", LETTER))
    story.append(Paragraph(
        "KoreNation is pleased to submit this proposal for the consideration of the National "
        "Treasury. It sets out the KoreNet sovereign financial infrastructure platform, the role of "
        "KoreNation and Kore Collective (Pty) Ltd, our intention to pursue the acquisition of "
        "African Bank, and the national programme we are executing with the South African National "
        "Taxi Council (SANTACO) to digitise the minibus taxi economy.",
        BODY))
    story.append(Paragraph(
        "Each element of this proposal is designed to serve the Republic's stated objectives: "
        "broadening financial inclusion, lowering the cost of payments for working South Africans, "
        "keeping critical financial infrastructure under sovereign control, and formalising "
        "cash-intensive sectors of the economy without disrupting the livelihoods that depend on them.",
        BODY))
    story.append(Paragraph(
        "We respectfully request the opportunity to present this programme to you and your "
        "officials, and to begin the regulatory engagement that any bank acquisition in South "
        "Africa properly requires.",
        BODY))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Yours sincerely,", LETTER))
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("<b>Bryan Maiden</b><br/>Principal, KoreNation<br/>"
                           "Kore Collective (Pty) Ltd<br/>bryan@korenet.cloud", LETTER))
    story.append(PageBreak())

    # ---------------- 1. executive summary ----------------
    story.append(Paragraph("1. EXECUTIVE SUMMARY", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "KoreNation has built KoreNet — a sovereign-grade financial settlement and custody "
        "platform engineered for African markets. KoreNet operates a permissioned ledger "
        "(KoreChain, chain identifier 7777), institutional vault custody, corridor payment rails, "
        "a full audit and evidence layer, and identity services under the KoreID standard. The "
        "platform is live and operating.",
        BODY))
    story.append(Paragraph(
        "Kore Collective (Pty) Ltd is the operating entity through which KoreNation holds "
        "commercial positions — including a demonstration custody estate (the OMEGA777 rand "
        "vault pair, holding USDT and rand cash legs with paired wallet, bank-account and "
        "subledger records) that exercises the same production paths a national programme will use.",
        BODY))
    story.append(Paragraph(
        "This proposal advances two national-scale initiatives:",
        BODY))
    story.append(Paragraph(
        "<b>(a) Acquisition of African Bank.</b> Kore Collective intends to acquire African Bank "
        "Holdings and operate it as a KoreNet-native retail institution — preserving its mandate "
        "to underbanked South Africans while replacing its operating stack with sovereign "
        "settlement, custody and payment rails.", BULLET))
    story.append(Paragraph(
        "<b>(b) The SANTACO programme.</b> In cooperation with the South African National Taxi "
        "Council, KoreNation is digitising fare collection, driver earnings, and operator "
        "settlement across the minibus taxi industry — the largest cash economy in the country — "
        "with KoreID-secured wallets and subledger accounting for every participant.", BULLET))
    story.append(Paragraph(
        "We ask the National Treasury for a formal engagement: a briefing to the Minister and "
        "Deputy Ministers, a named liaison within the Intergovernmental Fintech Working Group, and "
        "in-principle support for our engagement with the Prudential Authority on the acquisition.",
        BODY))

    # ---------------- 2. korenation ----------------
    story.append(Paragraph("2. KORENATION", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "KoreNation is a South African sovereign-technology initiative building the country's "
        "independent financial operating layer. Its premise is that a modern state should own, "
        "operate and audit the rails on which its citizens' money moves — rather than depend on "
        "foreign processors, correspondent chains and opaque intermediaries for every transaction.",
        BODY))
    story.append(Paragraph(
        "KoreNation governs the platform under explicit operating orders: financial actions are "
        "fail-closed, every state-changing operation is gated, signed and audited, and no ledger "
        "entry, vault movement or settlement path executes without an evidence trail. Governance "
        "is embedded in the deployed agents themselves, not merely documented.",
        BODY))

    # ---------------- 3. korenet ----------------
    story.append(Paragraph("3. KORENET — THE PLATFORM", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "KoreNet is the production platform operated by KoreNation. Its principal capabilities:",
        BODY))
    for t in [
        "<b>KoreChain ledger</b> — a permissioned, EVM-compatible settlement chain (chain ID 7777) with cryptographic anchoring of ledger state, signed attestations and verifiable block provenance.",
        "<b>Institutional vault custody</b> — multi-currency vaults with paired wallets, bank-account pairings, multisig controls, regulatory jurisdiction tagging and per-transaction limits.",
        "<b>Subledger accounting</b> — double-entry ledger accounts and entries per member, vault and corridor, with reconciliation against source systems.",
        "<b>Corridor payments</b> — scored payment corridors across African markets with liquidity visibility, settlement orchestration and nostro/vostro position tracking.",
        "<b>KoreID identity</b> — a sovereign identity layer binding members, wallets, accounts and transactions to anchored identities.",
        "<b>Evidence and audit</b> — every governed operation emits signed evidence packs, correlation IDs and EventBus audit events; error paths route to operations channels in real time.",
        "<b>Shadow-mode bank observability</b> — read-only ingestion of partner-bank statements and confirmations so positions are verified against external records rather than asserted.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph(
        "The platform is deployed on sovereign cloud infrastructure in South Africa under "
        "workload-identity security, with kill-switch governance retained by the platform owner.",
        BODY))

    # ---------------- 4. kore collective ----------------
    story.append(Paragraph("4. KORE COLLECTIVE (PTY) LTD", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "Kore Collective (Pty) Ltd is KoreNation's commercial operating company and the proposed "
        "acquisition vehicle for African Bank. It holds the member treasury account structure, "
        "custody vaults and subledgers that the national programmes below will use.",
        BODY))
    story.append(Paragraph(
        "As a live demonstration of the platform's custody path, Kore Collective operates the "
        "OMEGA777 rand estate: a paired USDT and ZAR vault structure with a bound KoreSafe wallet, "
        "linked treasury bank account, and dedicated subledger accounts recording opening "
        "positions. Every artefact in that chain — vault record, wallet pairing, account link and "
        "ledger entry — is independently queryable and reconciled by the platform's "
        "shadow-verification layer against source systems.",
        BODY))
    story.append(Paragraph(
        "This is the same custody-and-subledger architecture that will carry SANTACO participant "
        "funds and, subject to regulatory approval, African Bank customer deposits.",
        BODY))
    story.append(PageBreak())

    # ---------------- 5. african bank ----------------
    story.append(Paragraph("5. PROPOSED ACQUISITION OF AFRICAN BANK", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "African Bank occupies a singular position in South African finance: a retail institution "
        "built for customers the traditional banks underserved — transactional banking, personal "
        "lending and savings for working South Africans. Kore Collective proposes to acquire "
        "African Bank and operate it as the retail arm of the KoreNation estate.",
        BODY))
    story.append(Paragraph("5.1 Rationale", H2))
    for t in [
        "<b>Mission continuity.</b> African Bank's founding mandate — financial access for ordinary South Africans — is identical to KoreNation's. The acquisition preserves and deepens that mandate rather than repurposing the franchise.",
        "<b>Technology replacement, not patchwork.</b> KoreNet would replace the bank's settlement, custody, reconciliation and payment orchestration layers with a modern sovereign stack — lowering unit cost per transaction and enabling products legacy cores cannot support.",
        "<b>A sovereign core banking alternative.</b> The acquisition creates a live demonstration that a South African bank can run on South African infrastructure — a proof point with export value across the continent.",
        "<b>Distribution for the SANTACO programme.</b> A licensed retail bank converts platform capability into regulated consumer products: accounts, cards and savings instruments for taxi operators, drivers and commuters.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph("5.2 Structure and regulatory path", H2))
    story.append(Paragraph(
        "The acquisition will be conducted by Kore Collective (Pty) Ltd under the Banks Act 94 of "
        "1990 and the Financial Sector Regulation Act 9 of 2017. We recognise that acquiring a "
        "controlling interest in a bank requires the prior written approval of the Prudential "
        "Authority under section 37 of the Banks Act, and engagement with the Competition "
        "Commission and, where applicable, the South African Reserve Bank. We are prepared to "
        "meet every statutory requirement — including the fit-and-proper, source-of-funds and "
        "capital-adequacy evaluations — in full and in the ordinary sequence.",
        BODY))
    story.append(Paragraph(
        "Valuation, consideration structure and phasing will be determined through formal due "
        "diligence and engagement with African Bank Holdings' shareholders and the regulators. "
        "We do not pre-empt that process; this proposal seeks the Ministry's blessing to begin it.",
        BODY))
    story.append(Paragraph("5.3 Commitments", H2))
    for t in [
        "Retention of African Bank's retail banking licence, brand and branch footprint.",
        "No forced migration of customers; existing accounts honoured on current terms during transition.",
        "Preservation of employment with reskilling onto the KoreNet stack.",
        "Subledger-level transparency for the Prudential Authority — regulators get read access to reconciliation evidence, not periodic extracts.",
        "Continued engagement with the South African Reserve Bank on settlement-system participation.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))

    # ---------------- 6. santaco ----------------
    story.append(Paragraph("6. THE SANTACO PROGRAMME", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "The minibus taxi industry moves most of South Africa's workforce and transacts almost "
        "entirely in cash. KoreNation, working with the South African National Taxi Council "
        "(SANTACO), is executing a phased digitisation programme:",
        BODY))
    for t in [
        "<b>Phase 1 — operator settlement.</b> Association and fleet-level vaults with subledger accounting, so fare revenue is recorded, auditable and splittable between operators, owners and associations without cash handling.",
        "<b>Phase 2 — driver wallets.</b> KoreID-bound wallets for drivers and queue marshals: same-day earnings settlement, savings pockets and a verifiable income history that unlocks credit access.",
        "<b>Phase 3 — commuter fare rails.</b> Tap-to-pay and QR fare collection on KoreNet rails, priced at a fraction of card-interchange economics, with offline tolerance for low-connectivity routes.",
        "<b>Phase 4 — corridor economics.</b> Fuel, maintenance, insurance and parts procurement paid through scored KoreNet corridors, compressing the operating cost of every vehicle on the network.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph(
        "The programme is deliberately non-disruptive: cash remains accepted during transition, "
        "formalisation is incentivised rather than forced, and every rand remains traceable — "
        "which is precisely the visibility the state has sought in this sector for decades.",
        BODY))
    story.append(PageBreak())

    # ---------------- 7. asks ----------------
    story.append(Paragraph("7. REQUESTS TO THE MINISTER", H1))
    story.append(gold_rule)
    for i, t in enumerate([
        "A briefing session with the Minister and Deputy Ministers of Finance on the KoreNet platform and this programme.",
        "The nomination of a National Treasury liaison within the Intergovernmental Fintech Working Group for ongoing technical engagement.",
        "In-principle support for Kore Collective's engagement with the Prudential Authority regarding the African Bank acquisition.",
        "Treasury participation in a structured review of the SANTACO programme's fiscal and formalisation benefits, including tax-base visibility of the taxi economy.",
    ], start=1):
        story.append(Paragraph(f"<b>{i}.</b> {t}", BODY))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "KoreNation has built the infrastructure this proposal describes. What we seek from the "
        "Ministry is partnership in putting it to work for the Republic — under full regulatory "
        "supervision, in the ordinary statutory sequence, and with the transparency our own "
        "architecture makes unavoidable.",
        BODY))
    story.append(Spacer(1, 8 * mm))
    story.append(gold_rule)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "<b>Contact for this proposal</b><br/>"
        "Bryan Maiden — Principal, KoreNation<br/>"
        "Kore Collective (Pty) Ltd<br/>"
        "bryan@korenet.cloud  |  korenet.cloud",
        LETTER))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Technical and platform verification materials are available to Treasury officials on "
        "request, including ledger attestation records and vault custody evidence.",
        SMALL))

    doc.build(story)
    print(f"WROTE {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
