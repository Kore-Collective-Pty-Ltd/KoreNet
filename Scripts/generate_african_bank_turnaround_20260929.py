# African Bank turnaround plan — "The People's Bank of Africa" with NAFCOC.
# Working document describing the proposed post-acquisition transformation of
# African Bank on KoreNet infrastructure, with NAFCOC as the black business
# and SME partnership anchor. No executed agreements implied.
# Branding per assets/branding/korenation.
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
OUT = OUT_DIR / "African-Bank-Turnaround-Peoples-Bank-20260929.pdf"
if OUT.exists():
    try:
        OUT.rename(OUT)  # probe: fails while the file is open in a viewer
    except OSError:
        OUT = OUT_DIR / "African-Bank-Turnaround-Peoples-Bank-20260929-v2.pdf"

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
                           "African Bank Turnaround Plan  |  29 September 2026")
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
    c(158 * mm, "Helvetica-Bold", 19, "AFRICAN BANK TURNAROUND PLAN", PAPER)
    c(168 * mm, "Helvetica-Bold", 15,
      "THE PEOPLE'S BANK OF AFRICA", GOLD)
    c(184 * mm, "Helvetica", 12, "In partnership with NAFCOC", PAPER)
    c(204 * mm, "Helvetica", 11.5,
      "A working plan for transforming African Bank into the retail,", PAPER)
    c(211 * mm, "Helvetica", 11.5,
      "SME and community banking champion of the continent —", PAPER)
    c(218 * mm, "Helvetica", 11.5,
      "running on sovereign KoreNet infrastructure", PAPER)
    c(238 * mm, "Helvetica-Oblique", 9.5,
      "Working plan — subject to regulatory approval and due diligence.", PAPER)
    c(248 * mm, "Helvetica", 10,
      "29 September 2026  |  KoreNation, Johannesburg, South Africa", GOLD)
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=24 * mm, bottomMargin=20 * mm,
        title="African Bank Turnaround Plan — The People's Bank of Africa",
        author="KoreNation / Kore Collective (Pty) Ltd",
        subject="African Bank turnaround, People's Bank of Africa, NAFCOC partnership, KoreNet",
    )
    frame = Frame(MARGIN, 20 * mm, W - 2 * MARGIN, H - 44 * mm, id="main")
    cover_frame = Frame(MARGIN, 30 * mm, W - 2 * MARGIN, H - 60 * mm, id="cover")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=cover),
        PageTemplate(id="body", frames=[frame], onPage=header_footer),
    ])

    gold_rule = Table([[""]], colWidths=[W - 2 * MARGIN], rowHeights=[1.2])
    gold_rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GOLD)]))

    def table(header, rows, col0=45 * mm):
        data = [[Paragraph(f"<b>{header[0]}</b>", CELL_B),
                 Paragraph(f"<b>{header[1]}</b>", CELL_B)]]
        for a, b in rows:
            data.append([Paragraph(f"<b>{a}</b>", CELL), Paragraph(b, CELL)])
        t = Table(data, colWidths=[col0, W - 2 * MARGIN - col0])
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

    # ---------------- 1. thesis ----------------
    story.append(Paragraph("1. THE THESIS — THE PEOPLE'S BANK OF AFRICA", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "African Bank was created for the customers the established banks priced out — "
        "mineworkers, taxi families, township traders, domestic workers, stokvel savers. That "
        "mandate was right then and it is right now. What failed was never the mission: it was "
        "an operating stack and a funding model built for a different era. This plan turns "
        "African Bank around not by changing who it serves, but by finally giving it "
        "infrastructure worthy of the people it serves.",
        BODY))
    story.append(Paragraph(
        "The turnaround rests on three pillars: <b>replace the technology</b> with the KoreNet "
        "sovereign stack (settlement, custody, subledger, identity and evidence layers); "
        "<b>re-root the bank in its communities</b> through a structural partnership with "
        "NAFCOC — the chamber of black business — and the SANTACO programme reaching the "
        "minibus taxi economy; and <b>rebuild the economics</b> so that serving low-income "
        "customers profitably is a design property, not a marketing claim.",
        BODY))
    story.append(Paragraph(
        "This is a working plan. The acquisition itself remains subject to the approvals this "
        "document acknowledges throughout — Prudential Authority consent under section 37 of "
        "the Banks Act, Competition Commission review, and shareholder processes. Nothing here "
        "pre-empts those proceedings.",
        BODY))

    # ---------------- 2. diagnosis ----------------
    story.append(Paragraph("2. WHAT BROKE — AND WHAT DIDN'T", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "An honest turnaround starts with an honest diagnosis:",
        BODY))
    for t in [
        "<b>What did not break:</b> the customer franchise. Millions of South Africans still bank, save and borrow with African Bank because it was built for them. The brand carries generational trust in communities where trust is the scarcest asset in finance.",
        "<b>What broke first — funding and technology.</b> A wholesale-funding-dependent balance sheet and a legacy operating stack left the bank carrying unit costs that made its own mandate uneconomic. Serving the underserved was expensive because the plumbing was expensive.",
        "<b>What broke second — product reach.</b> Without modern rails, the bank could not cost-effectively deliver the products its customers actually needed: instant low-cost payments, agent banking, SME tools, group savings instruments, earnings-based credit.",
        "<b>The lesson:</b> you cannot run a people's bank on extractive infrastructure. The turnaround fixes the plumbing first, because every product promise downstream depends on it.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(PageBreak())

    # ---------------- 3. pillars ----------------
    story.append(Paragraph("3. THE THREE PILLARS", H1))
    story.append(gold_rule)
    story.append(Paragraph("3.1 Pillar One — replace the operating stack", H2))
    story.append(Paragraph(
        "African Bank's settlement, custody, reconciliation, payment orchestration and audit "
        "layers migrate onto KoreNet: KoreChain-anchored ledger state (chain ID 7777), "
        "vault-based custody with paired wallets and bank accounts, double-entry subledger "
        "accounting per customer and product line, KoreID identity binding, and an evidence "
        "layer where every state change carries a signed, queryable record. The unit cost of "
        "an account, a payment and a reconciliation falls by design — which is what makes "
        "low-income banking profitable without hidden fees.",
        BODY))
    story.append(Paragraph("3.2 Pillar Two — the NAFCOC partnership", H2))
    story.append(Paragraph(
        "NAFCOC — the National African Federated Chamber of Commerce and Industry — is the "
        "historic chamber of black business, with reach into township economies, informal "
        "traders, spaza networks, black-owned SMEs and professional associations across all "
        "nine provinces. The partnership makes NAFCOC's constituency the bank's core growth "
        "market, and makes the bank the constituency's natural financial home:",
        BODY))
    for t in [
        "<b>SME banking at chamber scale.</b> Transactional accounts, working-capital products and payments acceptance designed with NAFCOC sector structures — priced for businesses the incumbents underserve.",
        "<b>Earnings and trade history as credit evidence.</b> Platform-level income and trading records (with member consent) become bankable credit history — formalising without forcing.",
        "<b>Procurement corridors.</b> Chamber-member supply chains paid through scored KoreNet corridors — stock, fuel, equipment and services settle cheaper and audibly.",
        "<b>Group and stokvel instruments.</b> Digital stokvel, burial-society and savings-club products honouring how communities actually save — group custody on vault structures with member-level subledger visibility.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph("3.3 Pillar Three — community economics", H2))
    story.append(Paragraph(
        "The SANTACO rank programme brings the largest cash economy in the country onto the "
        "bank's rails: fare collection, driver wallets, operator settlement and procurement. "
        "NAFCOC's traders and SMEs surround the same ranks. The result is a closed community "
        "economy loop — commuter to driver to operator to supplier — where the people's bank "
        "holds the deposits, moves the money and earns the margin that today leaks to "
        "infrastructure the community does not own.",
        BODY))
    story.append(PageBreak())

    # ---------------- 4. roles ----------------
    story.append(Paragraph("4. WHO DOES WHAT", H1))
    story.append(gold_rule)
    story.append(table(("PARTY", "ROLE IN THE TURNAROUND"), [
        ("African Bank", "The institution being rebuilt. Retains its licence, brand and "
                         "branch footprint; becomes the retail, SME and community bank of the "
                         "estate; migrates operations onto KoreNet in sequenced waves."),
        ("NAFCOC", "Strategic partner and constituency anchor. Sector-structured product "
                   "design input; member onboarding pipelines; aggregation of chamber "
                   "programmes onto the bank's rails; a standing joint steering committee."),
        ("KoreNation / KoreNet", "Technology and infrastructure provider. Operates the "
                                 "platform the bank runs on; delivers migration tooling, "
                                 "KoreID, custody and subledger layers and the evidence/"
                                 "audit estate."),
        ("Kore Collective (Pty) Ltd", "Proposed acquisition vehicle and programme funder. "
                                      "Holds the shareholding intent, funds the migration "
                                      "programme, and operates the OMEGA777 custody estate "
                                      "that proves the architecture."),
        ("SANTACO (adjacent)", "Not a party to the bank — but the industry partner whose "
                               "rank-digitisation programme creates the flow volumes, wallets "
                               "and settlement legs that make community economics real."),
        ("Regulators", "Prudential Authority, SARB, Competition Commission — engaged in the "
                       "ordinary sequence: s.37 approval, fit-and-proper, source-of-funds, "
                       "capital adequacy, competition review."),
    ]))

    # ---------------- 5. products ----------------
    story.append(Paragraph("5. THE PRODUCT RE-LAUNCH", H1))
    story.append(gold_rule)
    story.append(Paragraph(
        "On the new stack, the bank relaunches around the products its constituency has always "
        "needed but could never be profitably offered on legacy infrastructure:",
        BODY))
    for t in [
        "<b>People's Account</b> — a near-zero-cost transactional account: instant KoreNet-rail payments, QR and tap acceptance, no punitive fee structure.",
        "<b>Community Saver</b> — digital stokvel and group-savings instruments with vault custody and member-level transparency; the formalisation of what communities already do.",
        "<b>Trader & SME Suite</b> — NAFCOC-designed business accounts, acceptance devices, stock and working-capital credit against verified trading history.",
        "<b>Earnings Credit</b> — personal lending priced off actual earnings records rather than blunt scoring: taxi drivers, gig workers, traders — the income the bureau cannot see, the platform can (with consent).",
        "<b>Corridor Payments</b> — remittance and cross-border products on scored KoreNet corridors across African markets — the \"of Africa\" in the promise.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Paragraph(
        "Each product launches only when its reconciliation path is proven — a product that "
        "cannot reconcile cannot ship. That is the operating discipline the platform enforces "
        "fail-closed, and it is how a people's bank earns trust the second time.",
        BODY))
    story.append(PageBreak())

    # ---------------- 6. phasing ----------------
    story.append(Paragraph("6. TRANSFORMATION SEQUENCE", H1))
    story.append(gold_rule)
    story.append(table(("HORIZON", "WORK AND GATES"), [
        ("Horizon 0 — Mandate", "Acquisition approvals (Banks Act s.37, Competition "
                                "Commission); NAFCOC partnership framework agreed; joint "
                                "steering committee constituted; migration discovery on the "
                                "bank's existing estate."),
        ("Horizon 1 — Stabilise", "Shadow-verification first: KoreNet reconciliation runs "
                                  "read-only against the bank's books before anything "
                                  "migrates. Deposit and ledger integrity evidenced. No "
                                  "customer-facing change until the shadow estate matches "
                                  "source truth."),
        ("Horizon 2 — Core rail migration", "Settlement, custody and subledger layers move to "
                                            "KoreNet in bounded waves — one product line at a "
                                            "time, dual-run and reconciled, PG-equivalent "
                                            "source paths demoted only after verified "
                                            "parity."),
        ("Horizon 3 — Product launch", "People's Account and Community Saver piloted in "
                                       "NAFCOC-structured communities and at SANTACO "
                                       "programme ranks; Trader Suite follows verified "
                                       "earnings-history evidence."),
        ("Horizon 4 — Continental", "Corridor products across African markets; the People's "
                                    "Bank franchise becomes a proof point for sovereign "
                                    "financial infrastructure on the continent."),
    ]))
    story.append(Paragraph(
        "Every horizon is gated on evidence — reconciliation cleanliness, customer-impact "
        "measures and regulator posture — never on calendar pressure.",
        BODY))

    # ---------------- 7. safeguards ----------------
    story.append(Paragraph("7. SAFEGUARDS AND HONEST LIMITS", H1))
    story.append(gold_rule)
    for t in [
        "<b>Depositor protection first.</b> No depositor's account, balance or terms change without notice, consent mechanics and regulator visibility. Migration is invisible to customers by design — same money, better plumbing.",
        "<b>Employment preserved.</b> Reskilling onto the new stack is the plan; the branch footprint is the distribution asset, not the cost line.",
        "<b>Regulatory supremacy.</b> The Prudential Authority gets subledger-level read access to reconciliation evidence — continuous supervision rather than periodic extracts.",
        "<b>No invented numbers.</b> Capital, valuation, deposit and market figures will be set by due diligence and statutory process; this plan deliberately states structure and method, not figures that do not yet exist.",
        "<b>Fail-closed by construction.</b> Every state-changing operation on the platform is gated, signed and audited; an entry that cannot reconcile does not post.",
    ]:
        story.append(Paragraph(t, BULLET, bulletText="•"))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "Prepared by KoreNation as a working turnaround plan for engagement with African Bank "
        "stakeholders, NAFCOC and regulators. Contact: bryan@korenet.cloud  |  korenet.cloud",
        SMALL))

    doc.build(story)
    print("WROTE", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
