# SANTACO rank digitisation blueprint — example working document.
# Blueprint for SANTACO x African Bank x U-Bank cooperation on KoreNet rails
# at taxi ranks. Branding per assets/branding/korenation. Example/draft
# framing: illustrative structure, no executed agreements implied.
from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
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
OUT = OUT_DIR / "SANTACO-Rank-Digitisation-Blueprint-20260928.pdf"
if OUT.exists():
    try:
        OUT.rename(OUT)  # probe: fails while the file is open in a viewer
    except OSError:
        OUT = OUT_DIR / "SANTACO-Rank-Digitisation-Blueprint-20260928-v2.pdf"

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


H1 = S("h1", fontName="Helvetica-Bold", fontSize=14, leading=18,
       textColor=NAVY, spaceBefore=14, spaceAfter=8, alignment=TA_LEFT)
H2 = S("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=15,
       textColor=GOLD_DEEP, spaceBefore=10, spaceAfter=5, alignment=TA_LEFT)
BODY = S("body")
BULLET = S("bullet", leftIndent=14, bulletIndent=4, spaceAfter=4)
SMALL = S("small", fontSize=8.5, leading=11.5, textColor=MUTED)
CELL = S("cell", fontSize=9, leading=12, alignment=TA_LEFT, spaceAfter=0)
CELL_B = S("cellb", fontSize=9, leading=12, alignment=TA_LEFT,
           textColor=PAPER, fontName="Helvetica-Bold", spaceAfter=0)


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
                           "SANTACO Rank Digitisation Blueprint  |  28 September 2026")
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
        canvas.drawImage(str(crest), W / 2 - 30 * mm, H - 115 * mm,
                         width=60 * mm, height=60 * mm,
                         mask="auto", preserveAspectRatio=True)

    def c(y, font, size, text, color):
        canvas.setFont(font, size)
        canvas.setFillColor(color)
        canvas.drawCentredString(W / 2, H - y, text)

    c(140 * mm, "Helvetica-Bold", 30, "KORENATION", GOLD)
    c(158 * mm, "Helvetica-Bold", 19, "SANTACO RANK DIGITISATION", PAPER)
    c(168 * mm, "Helvetica-Bold", 19, "BLUEPRINT", PAPER)
    c(182 * mm, "Helvetica", 12, "SANTACO  x  African Bank  x  U-Bank", GOLD)
    c(202 * mm, "Helvetica", 11.5,
      "An example operating blueprint for digitising fare collection,", PAPER)
    c(209 * mm, "Helvetica", 11.5,
      "driver earnings and operator settlement at taxi ranks —", PAPER)
    c(216 * mm, "Helvetica", 11.5,
      "on KoreNet rails with dual-bank sponsorship", PAPER)
    c(236 * mm, "Helvetica-Oblique", 9.5,
      "Illustrative example — for discussion with the named parties.", PAPER)
    c(246 * mm, "Helvetica", 10,
      "28 September 2026  |  KoreNation, Johannesburg, South Africa", GOLD)
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=24 * mm, bottomMargin=20 * mm,
        title="SANTACO Rank Digitisation Blueprint",
        author="KoreNation / Kore Collective (Pty) Ltd",
        subject="SANTACO, African Bank, U-Bank — taxi rank digitisation blueprint",
    )
    frame = Frame(MARGIN, 20 * mm, W - 2 * MARGIN, H - 44 * mm, id="main")
    cover_frame = Frame(MARGIN, 30 * mm, W - 2 * MARGIN, H - 60 * mm, id="cover")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=cover),
        PageTemplate(id="body", frames=[frame], onPage=header_footer),
    ])

    gold_rule = Table([[""]], colWidths=[W - 2 * MARGIN], rowHeights=[1.2])
    gold_rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GOLD)]))

    def role_table(rows):
        data = [[Paragraph("<b>PARTY</b>", CELL_B),
                 Paragraph("<b>ROLE IN THE BLUEPRINT</b>", CELL_B)]]
        for p, r in rows:
            data.append([Paragraph(f"<b>{p}</b>", CELL), Paragraph(r, CELL)])
        t = Table(data, colWidths=[45 * mm, W - 2 * MARGIN - 45 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, HexColor("#f4f0e6")]),
            ("GRID", (0, 0), (-1, -1), 0.5, LINE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        return t

    story = []
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # ---------------- 1. purpose ----------------
    story.append(Paragraph("1. PURPOSE AND STATUS OF THIS DOCUMENT", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "This blueprint describes an example operating model for digitising the minibus taxi "
        "economy at rank level, combining the industry authority of the South African National "
        "Taxi Council (SANTACO) with two complementary banking partners — African Bank and "
        "U-Bank — on the KoreNet settlement and custody platform operated by KoreNation.",
        BODY))
    story.append(Paragraph(
        "It is an illustrative working document. No agreement between the parties is implied. "
        "Every figure of participation, commercial term and deployment sequence described here is "
        "a proposal to be negotiated, and every regulated element is subject to the approvals that "
        "the Banks Act, the Prudential Authority and the South African Reserve Bank require.",
        BODY))
    story.append(Paragraph(
        "The blueprint answers one question: <b>how does cash collected at a taxi rank become "
        "auditable digital value for the driver, the operator, the association and the "
        "commuter — without breaking the industry's existing cash cycle?</b>",
        BODY))

    # ---------------- 2. parties ----------------
    story.append(Paragraph("2. THE PARTIES AND THEIR ROLES", H1))
    story.append(gold_rule)
    story.append(role_table([
        ("SANTACO", "Industry authority and convening body. Mandates participation across its "
                    "provincial structures and associations; owns the rank-level operating rules, "
                    "dispute resolution and levy policy. Certifies that the programme serves "
                    "operators and drivers rather than extracting from them."),
        ("African Bank", "Primary regulated banking sponsor and settlement bank. Holds the "
                         "programme's pooled trust/settlement accounts; provides acquiring "
                         "sponsorship for fare acceptance; issues transactional accounts and "
                         "savings products to drivers, marshals and operators; extends credit "
                         "against verified earnings history."),
        ("U-Bank", "Community banking partner for cash-in/cash-out reach. Operates agent "
                   "networks and branch presence in the areas taxi routes actually serve — "
                   "mining towns, rural nodes and high-density commuter corridors — where "
                   "physical cash still enters and exits the system."),
        ("KoreNation / KoreNet", "Technology provider. Operates KoreChain (chain ID 7777), "
                                 "KoreID identity, KoreSafe wallets, rank and association vaults, "
                                 "double-entry subledger, corridor scoring and the evidence/audit "
                                 "layer. Provides the platform on which the banks and SANTACO "
                                 "operate — not a regulated deposit-taker itself."),
        ("Kore Collective (Pty) Ltd", "Programme operating company. Contracts with SANTACO and "
                                      "the banks, funds deployment, and holds the platform "
                                      "operating accounts and demonstration custody estate "
                                      "(the OMEGA777 vault pair) used to prove the architecture."),
    ]))
    story.append(Paragraph(
        "The two-bank structure is deliberate. African Bank provides the regulated settlement "
        "anchor and product depth; U-Bank provides the physical presence where the taxi economy "
        "lives. Neither is asked to be the other's customer; both read from the same KoreNet "
        "evidence layer.",
        BODY))
    story.append(PageBreak())

    # ---------------- 3. rank model ----------------
    story.append(Paragraph("3. THE RANK OPERATING MODEL", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "Each participating rank becomes a node on the platform with its own custody and "
        "subledger structure. The unit of account remains rand throughout — digital value moves "
        "inside the platform while the legal money sits in the sponsoring banks' settlement "
        "accounts.",
        BODY))
    story.append(Paragraph("3.1 Entities provisioned per rank", H2))
    for t in [
        "<b>Rank vault pair</b> — a custody vault for collected fares and a paired cash-leg vault, following the same vault/wallet/account/subledger pattern already proven on the OMEGA777 estate.",
        "<b>Association subledger accounts</b> — double-entry accounts per association, operator and driver, so every rand that enters the rank's books has a debit, a credit and an audit trail.",
        "<b>Marshal and driver wallets</b> — KoreSafe wallets bound to KoreID-verified identities. A marshal's device records boarding and fare events; a driver's wallet receives same-day earnings.",
        "<b>Operator accounts</b> — transactional accounts at the sponsoring bank for vehicle owners, fed by automated revenue splits rather than weekly cash handovers.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph("3.2 The fare lifecycle at a digitised rank", H2))
    for i, t in enumerate([
        "Commuter pays — tap-to-pay card/device, QR scan, or cash deposited at the rank's cash-in point. Cash is physically banked through the U-Bank agent/branch network.",
        "The fare posts to the rank vault as a double-entry event with a correlation ID. The amount, route, vehicle and marshal are bound to one auditable record.",
        "At end of shift, the subledger executes the agreed split automatically: driver earnings, operator revenue, association dues, rank operating levy, and any SANTACO-approved programme contribution.",
        "Each leg settles to its owner — driver wallet (spendable immediately), operator bank account (nightly batch at African Bank), association account, U-Bank cash-float reconciliation for the physical legs.",
        "Every event emits to the EventBus with signed evidence. SANTACO, the banks and KoreNation each hold read access to the same reconciliation view — no party asserts a number another cannot verify.",
    ], 1):
        story.append(Paragraph(f"<b>Step {i}.</b> {t}", BULLET))
    story.append(Paragraph(
        "Cash is never eliminated by decree. The blueprint runs hybrid rails for as long as the "
        "industry needs them; digital adoption is driven by making the digital leg cheaper, "
        "faster and safer for the driver — not by gatekeeping commuters.",
        BODY))
    story.append(PageBreak())

    # ---------------- 4. money flows ----------------
    story.append(Paragraph("4. MONEY AND SETTLEMENT FLOWS", H1))
    story.append(gold_rule)
    story.append(Paragraph("4.1 Digital legs (inside KoreNet)", H2))
    for t in [
        "Commuter wallet/card → rank vault → automated split → driver wallet, operator account, association account.",
        "Procurement legs (fuel, tyres, maintenance, insurance) paid from operator accounts through scored KoreNet corridors — the same corridor machinery KoreNet operates for cross-border settlement.",
        "Subledger entries are fail-closed: an entry that cannot reconcile to a vault event does not post.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph("4.2 Bank legs (regulated money)", H2))
    for t in [
        "<b>African Bank</b> holds the programme settlement account. Digital value in the platform is fully backed by rand balances at the sponsor — the subledger and the bank statement are reconciled continuously, not monthly.",
        "<b>U-Bank</b> carries the physical float: agent deposits of cash collected at ranks, branch withdrawals for participants who still need notes, and community savings products for drivers who want value out of the digital loop entirely.",
        "Inter-bank legs between African Bank and U-Bank settle through ordinary national payment rails; KoreNet records but does not intermediate them.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph("4.3 What each party sees", H2))
    for t in [
        "<b>SANTACO</b> — rank-level and association-level dashboards: fare volumes, split conformance, levy collection, dispute events.",
        "<b>African Bank</b> — settlement-account reconciliation, product-level customer records, credit-relevant earnings histories.",
        "<b>U-Bank</b> — agent float positions, cash-in/cash-out volumes, reconciliation against the digital legs its network feeds.",
        "<b>KoreNation</b> — platform integrity: vault/subledger state, correlation completeness, evidence-pack verification, anomaly detection.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))

    # ---------------- 5. technical architecture ----------------
    story.append(Paragraph("5. PLATFORM ARCHITECTURE", H1))
    story.append(gold_rule)
    for t in [
        "<b>KoreChain anchoring</b> — rank vault and subledger state anchored to KoreChain (chain ID 7777) with signed attestations, so reported figures carry cryptographic provenance.",
        "<b>KoreID identity</b> — every wallet and account binds to a verified identity. Drivers build a portable earnings record they own and can present to any lender — not only the programme banks.",
        "<b>Offline tolerance</b> — marshal devices queue fare events against signed vouchers when connectivity drops; events reconcile on re-sync rather than rejecting payment mid-route.",
        "<b>Fail-closed controls</b> — governed operations are gated, signed and audited; error paths route to operations channels in real time; no ledger write succeeds without an evidence trail.",
        "<b>Shadow verification</b> — platform state is reconciled against sponsor-bank source records (statement and confirmation ingestion), so positions are verified against external truth rather than asserted by the platform.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(PageBreak())

    # ---------------- 6. phases ----------------
    story.append(Paragraph("6. PHASED ROLLOUT", H1))
    story.append(gold_rule)
    story.append(role_table([
        ("Phase 0", "Foundation. SANTACO programme mandate confirmed; African Bank and U-Bank "
                    "engagement letters; regulator briefing (Prudential Authority, SARB "
                    "national payment system division); pilot rank selection with association "
                    "leadership."),
        ("Phase 1", "Pilot rank(s) live on operator settlement only — rank vault, subledger, "
                    "automated splits to operator accounts. No commuter-facing change. Success "
                    "gate: 90 consecutive days of clean reconciliation."),
        ("Phase 2", "Driver wallets at pilot ranks — same-day earnings, savings pockets, "
                    "earnings-history anchoring. U-Bank agent network carries cash-in/out "
                    "around the pilot geography."),
        ("Phase 3", "Commuter fare acceptance at pilot ranks — QR and tap-to-pay on KoreNet "
                    "rails alongside cash. African Bank acquiring sponsorship live."),
        ("Phase 4", "Regional scale-out through SANTACO provincial structures; corridor "
                    "procurement economics activated (fuel, parts, insurance); credit products "
                    "from the sponsor banks against verified earnings."),
    ]))
    story.append(Paragraph(
        "Each phase is gated on evidence, not dates: reconciliation cleanliness, participation "
        "rates, dispute volumes and regulator posture decide advancement.",
        BODY))

    # ---------------- 7. governance ----------------
    story.append(Paragraph("7. GOVERNANCE, RISK AND REGULATION", H1))
    story.append(gold_rule)
    for t in [
        "<b>Regulatory perimeter.</b> The banks carry the regulated obligations — deposits, KYC, payment services. KoreNet provides infrastructure. Nothing in this blueprint asks the platform to hold deposits or intermediate regulated money outside the sponsor banks.",
        "<b>Data governance.</b> Participant data is partitioned by role; SANTACO sees aggregate industry views, the banks see their own customers' records, and KoreNation sees platform integrity — not personal financial profiles.",
        "<b>Dispute handling.</b> SANTACO's existing structures remain first instance; the evidence layer gives every dispute an auditable record rather than competing recollections.",
        "<b>Exit and portability.</b> Driver earnings histories and association books are exportable; no party is locked into the platform to retain their own records.",
        "<b>Financial truthfulness.</b> Custody vault balances are declared positions reconciled to sponsor-bank records; nothing is presented as bank-confirmed until the bank's own records say so.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))

    # ---------------- 8. kpis ----------------
    story.append(Paragraph("8. SUCCESS MEASURES", H1))
    story.append(gold_rule)
    for t in [
        "Reconciliation: zero unexplained variance between subledger, vault and sponsor-bank positions over rolling 90-day windows.",
        "Driver benefit: median time-to-earnings measured in hours, not weeks; percentage of drivers with an exportable earnings record.",
        "Adoption: share of fares digitised per rank, measured against the hybrid baseline — never by suppressing cash.",
        "Cost: unit cost per settled fare versus card-interchange economics.",
        "Stability: dispute volume per 10,000 transactions and median resolution time under SANTACO structures.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "Prepared by KoreNation as a working blueprint for discussion with SANTACO, African Bank "
        "and U-Bank. Contact: bryan@korenet.cloud  |  korenet.cloud", SMALL))

    doc.build(story)
    print("WROTE", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
