"""Local Zambia Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force Zambian
banking, payments, capital markets, AML and tax law that would apply to any
Kore Collective / KoreNation proposed banking, payments or financial-services
relationship in Zambia.

No dated, bank-specific sovereign JV proposal for a named Zambian bank exists
in this repository at the time of writing. This bible therefore does not name
a specific Zambian bank counterpart or claim any Zambian banking
relationship, application or licence is in progress; it states what the real
Zambian legal perimeter is, so that a specific proposal - if and when one
exists - can be checked against it. Every chapter states what Kore proposes
to supply or how a proposed activity relates to a named, real, in-force
Zambian statute or regulator; none certifies that a licence, registration,
exemption or clearance has been obtained. This is not legal advice.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

import brand
import build_rmb_fnb_jv_binder as rmb_fnb
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

REPO = rmb_fnb.REPO
OUT = REPO / "deliverables/zambia-compliance-bible/2026-09-11"
WIDTH, HEIGHT = rmb_fnb.WIDTH, rmb_fnb.HEIGHT
NAVY, FOREST, GOLD, WHITE, INK, PAPER, GREEN = (
    rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK, rmb_fnb.PAPER, rmb_fnb.GREEN
)


def fit_label(text, size=12, font="Arial-Bold", max_width=290):
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    while text and pdfmetrics.stringWidth(text + "...", font, size) > max_width:
        text = text[:-1]
    return text.rstrip(", ") + "..."


def section(title, paragraphs, statute="", diagram=None):
    return {"title": title, "paragraphs": paragraphs, "statute": statute, "sources": statute,
            "diagram": ("layers", diagram) if diagram else None}


class Binder(rmb_fnb.Binder):
    def start(self, title, category="Executive proposal", dark=False):
        if self.page:
            self.canvas.showPage()
        self.page += 1
        self.contents.append((self.page, title))
        self.canvas.setFillColor(HexColor(FOREST if dark else WHITE))
        self.canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(NAVY))
        self.canvas.rect(0, HEIGHT - 55, WIDTH, 55, fill=1, stroke=0)
        self.mark("crest", 12, 5, 44, 44)
        self.text("KoreNation", 68, 7, 28, WHITE, "Georgia", 350)
        self.text("KORE COLLECTIVE", 645, 22, 10, WHITE, "Arial-Bold", 160)
        self.canvas.setFillColor(HexColor(GREEN))
        self.canvas.rect(0, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(GOLD))
        self.canvas.rect(WIDTH / 2, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.text(category.upper(), 48, 82, 9, GOLD if dark else FOREST, "Arial-Bold")
        title_size = 30
        while pdfmetrics.stringWidth(title.split("\n")[0], "Georgia", title_size) > 754 and title_size > 16:
            title_size -= 1
        self.text(title, 48, 107, title_size, WHITE if dark else NAVY, "Georgia", 754)
        self.canvas.setStrokeColor(HexColor(GOLD))
        self.canvas.line(48, 42, 802, 42)
        self.canvas.setFont("Arial", 8)
        self.canvas.setFillColor(HexColor(WHITE if dark else INK))
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY BOZ OR ANY ZAMBIAN BANK")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The Bank of Zambia and the Banking and Financial Services Act", [
        ("Zambia's central bank and prudential regulator", "The Bank of Zambia (BOZ) is both Zambia's central bank and the licensing and prudential supervisor of banks and non-bank financial institutions under the Banking and Financial Services Act No. 7 of 2017 (BFSA). Only a BOZ-licensed institution may take deposits from the public in Zambia; Kore Collective, KoreNation and any proposed Zambian JV entity hold no such licence, and none is represented as applied for anywhere in this bible."),
        ("Banks and non-bank financial institutions distinguished", "The BFSA regulates both banks and a range of non-bank financial institutions (including microfinance institutions, leasing and factoring companies, and credit reference bureaus) under different licence categories with different capital and conduct requirements; a proposed Zambian financial relationship in Kore's wider plans would need to identify the specific licence category its counterpart holds."),
        ("BOZ's resolution powers", "The BFSA gives BOZ statutory management and resolution powers over a distressed bank or financial institution; this is background on how a Zambian bank counterparty is itself regulated, not a status Kore holds directly."),
        ("No 'reserve' or 'treasury' language confers BOZ status", "Any 'vault', 'reserve' or 'treasury' language used elsewhere in Kore's wider AFRA-AID and kingdom-mandate materials describes a proposed operating concept only and confers no BOZ licence, deposit-taking permission or central-bank status on Kore or any proposed JV, regardless of which Zambian institution might eventually be a counterparty."),
    ], "Banking and Financial Services Act No. 7 of 2017 (Zambia)",
    ["BOZ: central bank + bank licensing", "Banks vs non-bank financial institutions", "BOZ resolution powers over distressed banks", "No BOZ status held by Kore today"]),
    section("The Financial Intelligence Centre and AML law", [
        ("Zambia's AML statute and its regulator", "The Prohibition and Prevention of Money Laundering Act No. 14 of 2001 (as amended) and the Financial Intelligence Centre Act No. 46 of 2010 (as amended) together require accountable/reporting entities - including banks and money remitters - to conduct customer due diligence, keep records and report suspicious transactions to Zambia's Financial Intelligence Centre (FIC). Any proposed Zambian banking or payments relationship in Kore's wider plans would be subject to this due diligence, a process this bible does not represent as completed."),
        ("Beneficial ownership and politically exposed persons", "Zambian AML law requires identification of beneficial owners and enhanced due diligence for politically exposed persons; given the kingdom-mandate relationships referenced elsewhere in Kore's wider materials, this enhanced-diligence category is directly relevant and is not assessed or cleared by this bible."),
        ("Regional AML context, stated carefully", "Zambia participates in ESAAMLG (Eastern and Southern Africa Anti-Money Laundering Group) mutual evaluation; whether Zambia is currently subject to any FATF or ESAAMLG monitoring status as at the date a reader relies on this bible is a fact that changes over time and must be checked against those bodies' own current public statements, not assumed from this paragraph."),
    ], "Prohibition and Prevention of Money Laundering Act No. 14 of 2001 (as amended); Financial Intelligence Centre Act No. 46 of 2010 (as amended)",
    ["CDD + suspicious-transaction reporting", "FIC is Zambia's financial intelligence unit", "PEP enhanced due diligence applies", "FATF/ESAAMLG status: verify independently"]),
    section("The National Payment Systems Act", [
        ("BOZ's payment-systems mandate", "The National Payment Systems Act No. 1 of 2007 gives BOZ authority to license and oversee payment system operators and payment service providers in Zambia, including mobile money and other digital payment services. Any proposed Zambian payments product in Kore's wider materials would need its own licensing analysis under this Act."),
        ("Mobile money and interoperability", "Mobile money is a major payment channel in Zambia, operated by licensed payment service providers under BOZ oversight, with a national switch supporting interoperability between providers; Kore does not represent that it holds, or has applied for, any payment service provider licence under this Act."),
        ("Settlement finality and BOZ oversight", "The Act gives BOZ oversight of designated payment systems' settlement finality; access to designated systems is restricted to participating institutions, not available directly to a non-bank counterparty such as Kore, mirroring the pattern described in this programme's other regional compliance bibles."),
    ], "National Payment Systems Act No. 1 of 2007 (Zambia)",
    ["BOZ licenses payment providers", "Mobile money + national switch interoperability", "Settlement finality for designated systems", "No PSP licence held by Kore"]),
    section("Securities and Exchange Commission Zambia", [
        ("Securities regulation", "The Securities and Exchange Commission (SEC Zambia), established under the Securities Act No. 41 of 2016, licenses and supervises securities dealers, investment advisers, collective investment schemes and the Lusaka Securities Exchange (LuSE). Any instrument described in Kore's wider JV proposals - an NCD, note or structured product - offered to Zambian investors would need its own SEC Zambia classification analysis, which this bible does not perform."),
        ("Licensing is activity-specific", "A person dealing in securities, providing investment advice, or operating a collective investment scheme in Zambia generally requires a specific SEC Zambia licence for that activity; Kore does not represent that it, KoreNation or any proposed Zambian entity holds any such licence."),
    ], "Securities Act No. 41 of 2016 (Zambia)",
    ["SEC Zambia licenses securities activity", "LuSE is the licensed exchange", "Licensing is activity-specific", "No SEC Zambia licence held by Kore"]),
    section("Pensions and Insurance Authority", [
        ("A combined pensions and insurance regulator", "The Pensions and Insurance Authority (PIA), under the Pension Scheme Regulation Act No. 28 of 1996 (as amended) and the Insurance Act No. 38 of 2021, licenses and supervises both pension schemes and insurers/reinsurers in Zambia - a combined mandate distinct from most other jurisdictions in this programme's compliance bibles, where insurance and pensions are separately regulated."),
        ("Neither perimeter assessed here", "Any insurance-adjacent or pension-adjacent product discussed in Kore's wider materials touching Zambia would fall within the PIA's perimeter; this bible does not represent that any such product has been classified, registered or licensed."),
    ], "Pension Scheme Regulation Act No. 28 of 1996 (as amended); Insurance Act No. 38 of 2021 (Zambia)",
    ["PIA: combined pensions + insurance regulator", "Distinct from most other jurisdictions here", "Neither perimeter assessed here", "No PIA licence held by Kore"]),
    section("Companies Act and business registration", [
        ("The Companies Act No. 10 of 2017", "Any Zambian entity in Kore's wider proposals - a proposed JV or local subsidiary - would be incorporated under the Companies Act No. 10 of 2017 and registered with the Patents and Companies Registration Agency (PACRA); no such entity is represented as incorporated today."),
        ("Directors' duties", "Zambian company law imposes fiduciary and statutory duties on directors broadly analogous to those described in this programme's South Africa Banking Compliance Bible (Companies Act 71 of 2008, ss 76-77); any nominee director for a proposed Zambian JV would take on these duties personally once appointed, a determination this bible does not make in advance."),
    ], "Companies Act No. 10 of 2017 (Zambia)",
    ["PACRA registers Zambian companies", "No Zambian JV entity incorporated today", "Directors' duties apply once appointed", "Analogous to SA Companies Act ss 76-77"]),
    section("The Zambia Revenue Authority and tax law", [
        ("Income Tax Act and withholding", "The Income Tax Act (Cap. 323, as amended) and its administration by the Zambia Revenue Authority (ZRA) govern withholding tax, corporate income tax and related reporting for any Zambia-sourced income; any Zambia-linked payment in Kore's wider proposals would need its own withholding and reporting analysis by the paying institution."),
        ("Property Transfer Tax and other Zambia-specific levies", "Zambia imposes specific taxes - including Property Transfer Tax and mineral royalty regimes relevant to resource-linked structures - beyond standard income tax; this bible does not assess any proposed Zambian structure against these specific levies."),
    ], "Income Tax Act, Cap. 323 (as amended, Zambia)",
    ["ZRA administers income tax + withholding", "Property Transfer Tax + royalty regimes exist", "No Zambia-sourced flow assessed here", "ZRA registration not represented"]),
    section("Exchange control and cross-border capital movement", [
        ("BOZ's balance-of-payments monitoring", "While Zambia liberalised most exchange controls, BOZ retains reporting requirements for cross-border transactions above specified thresholds under balance-of-payments monitoring regulations, and authorised dealer banks must report large or unusual flows; any cross-border flow in Kore's wider proposals touching Zambia would need its own compliance analysis at whichever authorised dealer executes it."),
        ("No exchange-control clearance represented", "This bible does not represent that any flow discussed in Kore's wider materials - kingdom assets, the ACE-related portfolio, strategic-partner capital - has been assessed against Zambia's balance-of-payments reporting and AML requirements; that assessment must occur before, not after, any Zambian institution is asked to process such a flow."),
    ], "Bank of Zambia balance-of-payments monitoring regulations (made under the Bank of Zambia Act)",
    ["Reporting thresholds for large flows", "Authorised dealer banks must report", "No flow assessed against it here", "Cross-border clearance not represented"]),
    section("The Data Protection Act, 2021", [
        ("Zambia's data protection statute", "The Data Protection Act No. 3 of 2021, administered by the Office of the Data Protection Commissioner, requires lawful collection and processing of personal data, consent, and registration of data controllers and processors; any payroll, KYC or kingdom-mandate data referenced elsewhere in Kore's wider proposals that touches a Zambian data subject would be subject to this Act, independent of where Kore itself is based."),
        ("Cross-border transfer conditions", "The Act restricts cross-border transfer of personal data unless adequate protection is demonstrated or another lawful basis applies; any proposed Zambia-linked data flow in Kore's wider architecture would need its own transfer-mechanism analysis, which this bible does not perform, consistent with the same discipline applied to POPIA (South Africa), GDPR (EU) and Uganda's Data Protection and Privacy Act elsewhere in this programme's compliance bibles."),
    ], "Data Protection Act No. 3 of 2021 (Zambia)",
    ["Lawful basis + consent required", "Office of the Data Protection Commissioner", "Cross-border transfer conditions apply", "No data flow assessed against it here"]),
    section("What a Zambia chapter cannot assume", [
        ("No single Zambian financial licence", "Every chapter above describes a real, distinct Zambian regime; there is no single 'Zambia banking licence' or compliance certificate that satisfies all of them at once - BOZ banking, SEC Zambia securities, PIA pensions/insurance, PACRA company registration and FIC/AML obligations are each separately administered."),
        ("Kore holds no Zambian financial-sector licence today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed Zambian JV entity currently holds a BOZ banking or payment-system licence, a SEC Zambia securities licence, a PIA pension or insurance licence, or PACRA incorporation. Any specific proposed Zambian relationship would need each applicable determination made fresh, by qualified Zambian counsel, before reliance."),
    ], "Summary chapter - see the statute-specific chapters above for sources",
    ["No single Zambian 'financial licence'", "Regulators are separately administered", "No Zambia licence held by Kore today", "Each proposal needs its own Zambian counsel"]),
]


def render_chapter(binder, chapter):
    footer = ("Source basis: " + chapter["sources"] +
              " / see source register. Proposed terms are not bank, regulator or counsel acceptance.")
    first_half, second_half = chapter["paragraphs"][:3], chapter["paragraphs"][3:]
    binder.start(chapter["title"])
    top = binder.diagram(chapter["diagram"][1], kind=chapter["diagram"][0]) if chapter["diagram"] else 179
    for heading, body in first_half:
        top = binder.text(heading, 48, top, 15, FOREST, "Arial-Bold") + 6
        top = binder.text(body, 48, top, 13, width=754) + 15
    binder.text(footer, 48, 771, 8, FOREST)
    if second_half:
        binder.start(chapter["title"] + " (continued)")
        top = binder.diagram(chapter["diagram"][1], kind=chapter["diagram"][0]) if chapter["diagram"] else 179
        heading, body = second_half[0]
        top = binder.text("KEY POINT", 48, top + 10, 11, GOLD, "Arial-Bold") + 10
        top = binder.text(heading, 48, top, 20, FOREST, "Arial-Bold") + 12
        binder.canvas.setStrokeColor(HexColor(GOLD))
        binder.canvas.setLineWidth(1)
        binder.canvas.line(48, HEIGHT - top - 4, 802, HEIGHT - top - 4)
        top += 20
        top = binder.text(body, 48, top, 16, width=754) + 15
        binder.text(footer, 48, 771, 8, FOREST)


def divider(binder, part_label, title, body):
    binder.start(title, part_label, dark=True)
    binder.text(body, 48, 233, 16, WHITE, width=700)
    binder.canvas.setStrokeColor(HexColor(GOLD))
    binder.canvas.setLineWidth(2)
    binder.canvas.line(48, HEIGHT - 320, 802, HEIGHT - 320)


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    primary = OUT / "ZAMBIA_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | Zambia Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("Zambia\nBanking & Financial Compliance Bible", "Zambian law and regulator reference / 11 September 2026", dark=True)
    binder.text("BOZ/BFSA, FIC/AML, National Payment Systems Act, SEC Zambia, PIA, PACRA, ZRA, Data Protection Act", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / Zambia legal and regulatory reference - no named Zambian bank relationship exists today", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("No dated, bank-specific Zambia sovereign JV proposal exists in this programme today. This bible states the real Zambian legal perimeter so any future proposal can be checked against it.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: BOZ, AML, payments", "Part Two: securities, pensions/insurance, companies",
        "Part Three: tax, exchange control, data protection", "Part Four: what this bible does not assume")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real Zambian statute or regulator; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real Zambian legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed Zambian banking, payments or financial-services relationship. It follows the same discipline as this programme's other regional compliance bibles: name the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified Zambian counsel and the relevant institution. No named Zambian bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Regulator"),
                  ("Banking / deposit-taking", "Bank of Zambia (BOZ)"),
                  ("AML / financial intelligence", "Financial Intelligence Centre (FIC)"),
                  ("Payment systems", "Bank of Zambia (BOZ)"),
                  ("Securities / capital markets", "Securities and Exchange Commission (SEC Zambia)"),
                  ("Pensions and insurance", "Pensions and Insurance Authority (PIA)"),
                  ("Company registration", "Patents and Companies Registration Agency (PACRA)"),
                  ("Tax", "Zambia Revenue Authority (ZRA)"),
                  ("Data protection", "Office of the Data Protection Commissioner")], [280, 474], top, 10)

    divider(binder, "PART ONE", "BOZ, AML\nand payments",
            "The Bank of Zambia and the Banking and Financial Services Act, the Financial Intelligence Centre and AML law, and the National Payment Systems Act.")
    for chapter in CHAPTERS[:3]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Securities, pensions/insurance\nand companies",
            "The Securities and Exchange Commission Zambia, the Pensions and Insurance Authority, and the Companies Act.")
    for chapter in CHAPTERS[3:6]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Tax, exchange control\nand data protection",
            "The Zambia Revenue Authority and Zambian tax law, exchange control and cross-border capital movement, and the Data Protection Act, 2021.")
    for chapter in CHAPTERS[6:9]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What this bible\ndoes not assume",
            "Why there is no single Zambian 'financial licence', and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[9])

    binder.start("Regulator directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and regulators; it does not itself constitute verification. The table below lists the actual Zambian authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("Bank of Zambia (BOZ)", "Banking licensing, payment systems, exchange control", "boz.zm"),
                  ("Financial Intelligence Centre (FIC)", "AML/CFT", "fic.gov.zm"),
                  ("Securities and Exchange Commission (SEC Zambia)", "Securities, LuSE", "seczambia.org.zm"),
                  ("Pensions and Insurance Authority (PIA)", "Pensions, insurance", "pia.org.zm"),
                  ("Patents and Companies Registration Agency (PACRA)", "Company registration", "pacra.org.zm"),
                  ("Zambia Revenue Authority (ZRA)", "Tax", "zra.org.zm"),
                  ("ESAAMLG", "Regional AML/CFT mutual evaluation", "esaamlg.org")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute cited above is real and, to the best of the available drafting record, currently in force in Zambia. This bible does not invent legislation, does not invent a Zambian regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Regulator / Act")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as this programme's other regional compliance bibles to real Zambian law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "ZAMBIA_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# Zambia Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. No named Zambian bank relationship, application or licence exists today.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "zambia_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-zambia-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED ZAMBIAN BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "ZAMBIA_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
