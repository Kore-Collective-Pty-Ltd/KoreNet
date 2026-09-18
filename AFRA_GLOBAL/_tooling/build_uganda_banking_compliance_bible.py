"""Local Uganda Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force Ugandan banking,
payments, capital markets, AML and tax law that would apply to any Kore
Collective / KoreNation proposed banking, payments or financial-services
relationship in Uganda.

No dated, bank-specific sovereign JV proposal for a named Ugandan bank exists
in this repository at the time of writing. This bible therefore does not name
a specific Ugandan bank counterpart or claim any Ugandan banking relationship,
application or licence is in progress; it states what the real Ugandan legal
perimeter is, so that a specific proposal - if and when one exists - can be
checked against it. Every chapter states what Kore proposes to supply or how
a proposed activity relates to a named, real, in-force Ugandan statute or
regulator; none certifies that a licence, registration, exemption or
clearance has been obtained. This is not legal advice.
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
OUT = REPO / "deliverables/uganda-compliance-bible/2026-09-11"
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY BOU OR ANY UGANDAN BANK")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The Bank of Uganda and the Financial Institutions Act", [
        ("Uganda's central bank and prudential regulator", "The Bank of Uganda (BOU) is both Uganda's central bank and the licensing and prudential supervisor of banks, credit institutions and microfinance deposit-taking institutions under the Financial Institutions Act, 2004 (as amended by the Financial Institutions (Amendment) Act, 2016). Only a BOU-licensed financial institution may take deposits from the public in Uganda; Kore Collective, KoreNation and any proposed Ugandan JV entity hold no such licence, and none is represented as applied for anywhere in this bible."),
        ("Tiered licensing", "The 2016 amendment introduced a tiered structure recognising Islamic banking, agent banking and bancassurance, alongside the core commercial-bank licence; a proposed Ugandan banking relationship in Kore's wider plans would need to identify the specific tier and licence type its counterpart holds, since not every BOU-regulated institution offers every product."),
        ("BOU's other functions", "Beyond licensing, BOU administers monetary policy, oversees the national payment system (covered in its own chapter below), and can place a distressed institution under statutory management or resolution; this is background on how a Ugandan bank counterparty is itself regulated, not a status Kore holds directly."),
        ("No 'reserve' or 'treasury' language confers BOU status", "Any 'vault', 'reserve' or 'treasury' language used elsewhere in Kore's wider AFRA-AID and kingdom-mandate materials describes a proposed operating concept only and confers no BOU licence, deposit-taking permission or central-bank status on Kore or any proposed JV, regardless of which Ugandan institution might eventually be a counterparty."),
    ], "Financial Institutions Act, 2004 (as amended by the Financial Institutions (Amendment) Act, 2016)",
    ["BOU: central bank + bank licensing", "Tiered licences (incl. Islamic, agent banking)", "BOU can place a bank under resolution", "No BOU status held by Kore today"]),
    section("The Anti-Money Laundering Act and the Financial Intelligence Authority", [
        ("Uganda's AML statute and its regulator", "The Anti-Money Laundering Act, 2013 (as amended in 2017 and 2023) requires accountable persons - including banks, forex bureaus and money remitters - to conduct customer due diligence, keep records and report suspicious transactions to Uganda's Financial Intelligence Authority (FIA), the country's financial intelligence unit. Any proposed Ugandan banking or payments relationship in Kore's wider plans would be subject to this due diligence, a process this bible does not represent as completed."),
        ("Beneficial ownership and politically exposed persons", "The amended Act requires identification of beneficial owners and enhanced due diligence for politically exposed persons and their close associates; given the kingdom-mandate relationships referenced elsewhere in Kore's wider materials, this enhanced-diligence category is directly relevant and is not assessed or cleared by this bible."),
        ("FATF context, stated carefully", "Uganda's AML/CFT framework has been subject to FATF and ESAAMLG (Eastern and Southern Africa Anti-Money Laundering Group) mutual evaluation and monitoring at various points; whether Uganda is currently subject to any FATF or ESAAMLG monitoring status as at the date a reader relies on this bible is a fact that changes over time and must be checked against FATF's and ESAAMLG's own current public statements, not assumed from this paragraph - the same discipline applied to South Africa's grey-list status elsewhere in this programme's compliance bibles."),
    ], "Anti-Money Laundering Act, 2013 (as amended 2017, 2023)",
    ["CDD + suspicious-transaction reporting", "FIA is Uganda's financial intelligence unit", "PEP enhanced due diligence applies", "FATF/ESAAMLG status: verify independently"]),
    section("The National Payment Systems Act, 2020", [
        ("A modern payment-systems law", "The National Payment Systems Act, 2020 gives BOU authority to license and oversee payment system operators, payment service providers and issuers of electronic money in Uganda, replacing a previously fragmented regulatory basis for mobile money and other digital payment services. Any proposed Ugandan payments product in Kore's wider materials - mobile-money-adjacent or otherwise - would need its own licensing analysis under this Act."),
        ("Mobile money's central role", "Mobile money is a dominant payment channel in Uganda, operated by licensed payment service providers (typically telecom-affiliated) under BOU oversight; Kore does not represent that it holds, or has applied for, any payment service provider or electronic money issuer licence under this Act."),
        ("Settlement finality and BOU oversight", "The Act gives BOU oversight of designated payment systems' settlement finality and risk management, mirroring the settlement-finality protections described in this programme's other regional compliance bibles (SARB's SAMOS, the Eurosystem's TARGET2, the US Fedwire/CHIPS); access to designated systems is restricted to participating institutions, not available directly to a non-bank counterparty such as Kore."),
    ], "National Payment Systems Act, 2020",
    ["BOU licenses payment providers", "Mobile money is the dominant rail", "Settlement finality for designated systems", "No PSP/e-money licence held by Kore"]),
    section("Capital Markets Authority and the Uganda Securities Exchange", [
        ("Securities regulation", "The Capital Markets Authority (CMA), established under the Capital Markets Authority Act (Cap. 84), licenses and supervises securities dealers, investment advisers, collective investment schemes and the Uganda Securities Exchange (USE). Any instrument described in Kore's wider JV proposals - an NCD, note or structured product - offered to Ugandan investors would need its own CMA classification analysis, which this bible does not perform."),
        ("Licensing is activity-specific", "A person dealing in securities, providing investment advice, or operating a collective investment scheme in Uganda generally requires a specific CMA licence for that activity; Kore does not represent that it, KoreNation or any proposed Ugandan entity holds any such licence."),
    ], "Capital Markets Authority Act, Cap. 84 (Uganda)",
    ["CMA licenses securities activity", "USE is the licensed exchange", "Licensing is activity-specific", "No CMA licence held by Kore"]),
    section("Insurance and pensions regulators", [
        ("Insurance Regulatory Authority of Uganda", "The Insurance Regulatory Authority of Uganda (IRA), established under the Insurance Act, 2017, licenses and supervises insurers, reinsurers and intermediaries; any insurance-adjacent product discussed in Kore's wider materials would fall within this perimeter and is not represented as licensed."),
        ("Uganda Retirement Benefits Regulatory Authority", "The Uganda Retirement Benefits Regulatory Authority (URBRA), under the Uganda Retirement Benefits Regulatory Authority Act, 2011, regulates retirement benefits schemes including the National Social Security Fund (NSSF); any pension or retirement-benefit-adjacent proposal in Kore's wider materials would need its own URBRA analysis, not performed here."),
    ], "Insurance Act, 2017; Uganda Retirement Benefits Regulatory Authority Act, 2011",
    ["IRA licenses insurers/intermediaries", "URBRA regulates pensions incl. NSSF", "Neither perimeter assessed here", "No licence held by Kore in either"]),
    section("Tier 4 microfinance and money lending", [
        ("The Tier 4 Microfinance Institutions and Money Lenders Act, 2016", "This Act brought savings and credit cooperatives (SACCOs), microfinance institutions not licensed as deposit-taking under the Financial Institutions Act, and money lenders under a registration and conduct regime administered by the Uganda Microfinance Regulatory Authority (UMRA). Any microfinance-adjacent or lending activity in Kore's wider materials touching Uganda would need its own Tier 4 classification and registration analysis."),
        ("Distinct from BOU-licensed deposit-taking", "Tier 4 institutions are explicitly not permitted to take deposits from the general public in the same manner as a BOU-licensed bank or credit institution; this bible does not represent that any proposed Kore activity has been classified into, or registered under, this Tier 4 regime."),
    ], "Tier 4 Microfinance Institutions and Money Lenders Act, 2016",
    ["SACCOs, MFIs, money lenders", "UMRA registers and supervises", "Not deposit-taking like a BOU bank", "No Tier 4 registration held by Kore"]),
    section("Foreign exchange and cross-border capital movement", [
        ("The Foreign Exchange Act, 2004", "Uganda operates a liberalised but licensed foreign exchange market: forex bureaus and authorised dealers must be licensed by BOU under the Foreign Exchange Act, 2004, and large or unusual cross-border flows attract BOU and FIA scrutiny under the AML framework described earlier. Any cross-border flow in Kore's wider proposals touching Uganda would need its own foreign-exchange compliance analysis at whichever licensed dealer executes it."),
        ("No exchange-control clearance represented", "This bible does not represent that any flow discussed in Kore's wider materials - kingdom assets, the ACE-related portfolio, strategic-partner capital - has been assessed against Uganda's foreign exchange and AML requirements; that assessment must occur before, not after, any Ugandan institution is asked to process such a flow."),
    ], "Foreign Exchange Act, 2004",
    ["Licensed forex bureaus/dealers", "BOU + FIA scrutiny on large flows", "No flow assessed against it here", "Cross-border clearance not represented"]),
    section("The Uganda Revenue Authority and tax law", [
        ("Income Tax Act and withholding", "The Income Tax Act (Cap. 340, as amended) and its administration by the Uganda Revenue Authority (URA) govern withholding tax, corporate income tax and related reporting for any Uganda-sourced income; any Uganda-linked payment in Kore's wider proposals would need its own withholding and reporting analysis by the paying institution."),
        ("Tax Procedures Code Act", "The Tax Procedures Code Act, 2014 harmonises registration, assessment, objection and enforcement procedures across URA-administered taxes; this bible does not represent that any proposed Ugandan structure has been assessed against, or registered under, these procedures."),
    ], "Income Tax Act, Cap. 340 (as amended); Tax Procedures Code Act, 2014",
    ["URA administers income tax + withholding", "Tax Procedures Code: registration, assessment", "No Uganda-sourced flow assessed here", "URA registration not represented"]),
    section("The Data Protection and Privacy Act, 2019", [
        ("Uganda's data protection statute", "The Data Protection and Privacy Act, 2019, administered by the Personal Data Protection Office (PDPO), requires lawful collection and processing of personal data, consent, and registration of data controllers and processors; any payroll, KYC or kingdom-mandate data referenced elsewhere in Kore's wider proposals that touches a Ugandan data subject would be subject to this Act, independent of where Kore itself is based."),
        ("Cross-border transfer conditions", "The Act restricts cross-border transfer of personal data unless adequate protection is demonstrated or the data subject consents; any proposed Uganda-linked data flow in Kore's wider architecture would need its own transfer-mechanism analysis, which this bible does not perform, consistent with the same discipline applied to POPIA (South Africa) and GDPR (EU) elsewhere in this programme's compliance bibles."),
    ], "Data Protection and Privacy Act, 2019",
    ["Lawful basis + consent required", "PDPO administers the Act", "Cross-border transfer conditions apply", "No data flow assessed against it here"]),
    section("What a Uganda chapter cannot assume", [
        ("No single Ugandan financial licence", "Every chapter above describes a real, distinct Ugandan regime; there is no single 'Uganda banking licence' or compliance certificate that satisfies all of them at once - BOU banking, CMA securities, IRA insurance, URBRA pensions, UMRA Tier 4 and FIA/AML obligations are each separately administered."),
        ("Kore holds no Ugandan financial-sector licence today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed Ugandan JV entity currently holds a BOU banking or payment-system licence, a CMA securities licence, an IRA insurance licence, a URBRA pension registration, or a UMRA Tier 4 registration. Any specific proposed Ugandan relationship would need each applicable determination made fresh, by qualified Ugandan counsel, before reliance."),
    ], "Summary chapter - see the statute-specific chapters above for sources",
    ["No single Ugandan 'financial licence'", "Regulators are separately administered", "No Uganda licence held by Kore today", "Each proposal needs its own Ugandan counsel"]),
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
    primary = OUT / "UGANDA_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | Uganda Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("Uganda\nBanking & Financial Compliance Bible", "Ugandan law and regulator reference / 11 September 2026", dark=True)
    binder.text("BOU/Financial Institutions Act, FIA/AML, National Payment Systems Act, CMA, IRA, URBRA, UMRA, URA, PDPO", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / Uganda legal and regulatory reference - no named Ugandan bank relationship exists today", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("No dated, bank-specific Uganda sovereign JV proposal exists in this programme today. This bible states the real Ugandan legal perimeter so any future proposal can be checked against it.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: BOU, AML, payments", "Part Two: securities, insurance, pensions, microfinance",
        "Part Three: forex, tax, data protection", "Part Four: what this bible does not assume")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real Ugandan statute or regulator; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real Ugandan legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed Ugandan banking, payments or financial-services relationship. It follows the same discipline as this programme's other regional compliance bibles: name the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified Ugandan counsel and the relevant institution. No named Ugandan bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Regulator"),
                  ("Banking / deposit-taking", "Bank of Uganda (BOU)"),
                  ("AML / financial intelligence", "Financial Intelligence Authority (FIA)"),
                  ("Payment systems", "Bank of Uganda (BOU)"),
                  ("Securities / capital markets", "Capital Markets Authority (CMA)"),
                  ("Insurance", "Insurance Regulatory Authority (IRA)"),
                  ("Pensions", "Uganda Retirement Benefits Regulatory Authority (URBRA)"),
                  ("Tier 4 microfinance / money lending", "Uganda Microfinance Regulatory Authority (UMRA)"),
                  ("Tax", "Uganda Revenue Authority (URA)"),
                  ("Data protection", "Personal Data Protection Office (PDPO)")], [280, 474], top, 10)

    divider(binder, "PART ONE", "BOU, AML\nand payments",
            "The Bank of Uganda and the Financial Institutions Act, the Anti-Money Laundering Act and the Financial Intelligence Authority, and the National Payment Systems Act, 2020.")
    for chapter in CHAPTERS[:3]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Securities, insurance,\npensions and microfinance",
            "The Capital Markets Authority and the Uganda Securities Exchange, the Insurance Regulatory Authority, the Uganda Retirement Benefits Regulatory Authority, and Tier 4 microfinance and money lending.")
    for chapter in CHAPTERS[3:6]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Forex, tax\nand data protection",
            "The Foreign Exchange Act, the Uganda Revenue Authority and Ugandan tax law, and the Data Protection and Privacy Act, 2019.")
    for chapter in CHAPTERS[6:9]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What this bible\ndoes not assume",
            "Why there is no single Ugandan 'financial licence', and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[9])

    binder.start("Regulator directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and regulators; it does not itself constitute verification. The table below lists the actual Ugandan authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("Bank of Uganda (BOU)", "Banking licensing, payment systems, forex", "bou.or.ug"),
                  ("Financial Intelligence Authority (FIA)", "AML/CFT", "fia.go.ug"),
                  ("Capital Markets Authority (CMA)", "Securities, USE", "cmauganda.co.ug"),
                  ("Insurance Regulatory Authority (IRA)", "Insurance", "ira.go.ug"),
                  ("Uganda Retirement Benefits Regulatory Authority (URBRA)", "Pensions", "urbra.go.ug"),
                  ("Uganda Microfinance Regulatory Authority (UMRA)", "Tier 4 microfinance, money lending", "umra.go.ug"),
                  ("Uganda Revenue Authority (URA)", "Tax", "ura.go.ug"),
                  ("Personal Data Protection Office (PDPO)", "Data protection", "pdpo.go.ug"),
                  ("ESAAMLG", "Regional AML/CFT mutual evaluation", "esaamlg.org")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute cited above is real and, to the best of the available drafting record, currently in force in Uganda. This bible does not invent legislation, does not invent a Ugandan regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Regulator / Act")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as this programme's other regional compliance bibles to real Ugandan law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "UGANDA_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# Uganda Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. No named Ugandan bank relationship, application or licence exists today.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "uganda_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-uganda-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED UGANDAN BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "UGANDA_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
