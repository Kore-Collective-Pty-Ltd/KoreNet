"""Local United Kingdom Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force UK banking,
payments, AML, sanctions and tax law that would apply to any Kore Collective
/ KoreNation proposed banking, payments or financial-services relationship in
the United Kingdom. The UK left the EU on 31 January 2020; while several UK
statutes originated as EU law (retained EU law, now amended by UK domestic
legislation), the UK regime has diverged and is regulated independently of
the European Union framework described in this programme's European Union
Banking & Financial Compliance Bible. That EU bible explicitly does not cover
the UK; this bible fills that gap.

No dated, bank-specific sovereign JV proposal for a named UK bank exists in
this repository at the time of writing. Every chapter states what Kore
proposes to supply or how a proposed activity relates to a named, real,
in-force UK statute or regulator; none certifies that a licence,
registration, exemption or clearance has been obtained. This is not legal
advice.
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
OUT = REPO / "deliverables/uk-compliance-bible/2026-09-11"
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY THE FCA, PRA OR ANY UK BANK")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The FCA and PRA: the UK's twin-peaks model", [
        ("Two regulators since 2013", "Since the Financial Services Act 2012 restructured UK financial regulation, the Prudential Regulation Authority (PRA, part of the Bank of England) supervises the safety and soundness of banks, building societies, credit unions, insurers and major investment firms, while the Financial Conduct Authority (FCA) supervises conduct and market integrity for all financial services firms, including those the PRA does not prudentially regulate. Any proposed UK bank counterparty in Kore's wider plans would be jointly supervised by both, not by a single 'UK banking regulator'."),
        ("Dual-regulated vs solo-regulated firms", "A 'dual-regulated' firm (most banks and larger insurers) answers to both the PRA and FCA; a 'solo-regulated' firm (most payment institutions, smaller investment firms and consumer credit firms) answers to the FCA alone. Which category a specific proposed UK relationship falls into depends on the exact activity and firm type, a determination this bible does not make."),
        ("No FCA or PRA authorisation held today", "Kore Collective, KoreNation and any proposed UK JV entity hold no FCA or PRA authorisation of any kind, and none is represented as applied for anywhere in this bible."),
    ], "Financial Services Act 2012; Financial Services and Markets Act 2000 (as amended)",
    ["PRA: prudential (Bank of England)", "FCA: conduct, for all firms", "Dual- vs solo-regulated firms differ", "No FCA/PRA authorisation held by Kore"]),
    section("The Financial Services and Markets Act", [
        ("FSMA 2000 as amended by FSMA 2023", "The Financial Services and Markets Act 2000 (FSMA) is the primary UK statute establishing the 'general prohibition' - that no person may carry on a regulated activity in the UK without FCA or PRA authorisation or an applicable exemption. The Financial Services and Markets Act 2023 introduced the post-Brexit 'smarter regulatory framework', progressively replacing retained EU law (including UK PSD2 and MiFID II transpositions) with UK-specific FCA/PRA rules over a multi-year programme."),
        ("Regulated activities are defined precisely", "The Financial Services and Markets Act 2000 (Regulated Activities) Order 2001 (RAO) sets out the specific activities (deposit-taking, dealing in investments, arranging deals, advising on investments, operating a payment system, and others) that trigger the general prohibition; any instrument or activity in Kore's wider JV proposals would need its own RAO classification analysis before being offered in the UK."),
        ("Section 21: financial promotion restrictions", "FSMA section 21 restricts communicating an invitation or inducement to engage in investment activity unless made or approved by an authorised person, or an exemption applies; this bible does not represent that any communication in Kore's wider materials has been assessed against, or cleared under, this restriction."),
    ], "Financial Services and Markets Act 2000 (as amended by the Financial Services and Markets Act 2023); Regulated Activities Order 2001",
    ["General prohibition without authorisation", "FSMA 2023: replacing retained EU law", "RAO defines regulated activities precisely", "Section 21: financial promotion restriction"]),
    section("Money laundering regulations and FCA AML supervision", [
        ("The Money Laundering Regulations 2017", "The Money Laundering, Terrorist Financing and Transfer of Funds (Information on the Payer) Regulations 2017 (MLRs), as amended, require UK-regulated firms to conduct customer due diligence, identify beneficial owners, and report suspicious activity to the National Crime Agency (NCA); the FCA supervises AML compliance for firms it regulates, alongside sector-specific supervisors for other business types."),
        ("The Proceeds of Crime Act 2002", "The Proceeds of Crime Act 2002 (POCA) creates the underlying money-laundering offences and the suspicious activity report (SAR) regime that the MLRs' reporting obligations feed into; any transaction discussed in Kore's wider proposals touching the UK would be subject to this framework at whichever UK institution is involved, a determination this bible does not make."),
        ("UK Financial Intelligence Unit", "SARs are submitted to the UK Financial Intelligence Unit, hosted within the National Crime Agency; this bible does not represent that any transaction or relationship in Kore's wider materials has been reported, reviewed or cleared under this regime."),
    ], "Money Laundering, Terrorist Financing and Transfer of Funds (Information on the Payer) Regulations 2017 (as amended); Proceeds of Crime Act 2002",
    ["CDD + beneficial ownership identification", "SARs to the NCA's UKFIU", "POCA creates the underlying offences", "No transaction reported or cleared here"]),
    section("OFSI and UK sanctions", [
        ("The Sanctions and Anti-Money Laundering Act 2018", "Post-Brexit, the UK operates its own autonomous sanctions regime under the Sanctions and Anti-Money Laundering Act 2018 (SAMLA), administered by the Office of Financial Sanctions Implementation (OFSI, part of HM Treasury), which maintains the UK's own consolidated sanctions list - materially overlapping with, but legally distinct from, the EU and US sanctions regimes described elsewhere in this programme's compliance bibles."),
        ("Strict liability and licensing", "As with OFAC sanctions in the United States (described in this programme's US Banking & Financial Compliance Bible), UK financial sanctions are generally strict-liability, and dealing with a designated person or entity without an OFSI licence is a criminal offence; this bible does not represent that any transaction in Kore's wider proposals has been screened against, or cleared under, the UK sanctions list."),
        ("Three separate sanctions lists to check", "A cross-border transaction touching the UK, the EU and the US - plausible given Kore's wider proposals - may need to be checked against three legally distinct sanctions regimes (OFSI's UK list, the EU's consolidated list, and OFAC's SDN list), which do not always designate the same persons; this bible does not perform that screening."),
    ], "Sanctions and Anti-Money Laundering Act 2018",
    ["OFSI: UK's own post-Brexit sanctions list", "Strict liability; licence needed to deal", "Distinct from EU and US sanctions lists", "No screening performed by this bible"]),
    section("Payment services and e-money regulation", [
        ("The Payment Services Regulations 2017", "The Payment Services Regulations 2017 (PSRs) are the UK's retained-EU-law implementation of PSD2, regulating payment institutions, account information service providers and payment initiation service providers under FCA authorisation or registration; unlike the EU bible's description of EEA passporting, a UK payment institution licence no longer passports into the EU (and vice versa) following Brexit."),
        ("The Electronic Money Regulations 2011", "The Electronic Money Regulations 2011 (EMRs) separately regulate electronic money institutions issuing e-money in the UK; any proposed UK e-money or stored-value product in Kore's wider materials would need its own EMR authorisation analysis, distinct from a PSR payment-institution licence."),
        ("No UK payment or e-money authorisation held today", "This bible does not represent that Kore, KoreNation or any proposed UK entity holds, or has applied for, any PSR payment-institution or EMR electronic-money-institution authorisation."),
    ], "Payment Services Regulations 2017; Electronic Money Regulations 2011",
    ["PSRs: UK's own PSD2 implementation", "No EU passporting since Brexit", "EMRs regulate e-money separately", "No UK payment/e-money licence held"]),
    section("The UK's evolving cryptoasset regime", [
        ("FCA registration under the MLRs today", "As an interim step, UK cryptoasset businesses must currently register with the FCA under the Money Laundering Regulations 2017 (as extended to cryptoasset activity) before carrying on business, a materially lighter regime than the EU's MiCA framework described in this programme's European Union bible - the UK does not yet have a MiCA equivalent in force."),
        ("The Financial Services and Markets Act 2023's future framework", "FSMA 2023 empowers HM Treasury to bring a wider range of cryptoasset activities within the FCA/PRA regulatory perimeter (broadly comparable in ambition to MiCA, though implemented through UK secondary legislation on its own timetable); because this framework is still being phased in, this bible does not assert a final, settled UK cryptoasset compliance position and a reader should check the current state of implementation."),
        ("Kore holds no UK cryptoasset registration today", "This bible does not represent that Kore, KoreNation or any proposed UK entity holds, or has applied for, FCA cryptoasset-business registration under the MLRs or any future FSMA 2023 cryptoasset authorisation."),
    ], "Money Laundering, Terrorist Financing and Transfer of Funds (Information on the Payer) Regulations 2017, as extended to cryptoasset activity; Financial Services and Markets Act 2023 (future framework, phasing in)",
    ["FCA MLR registration is today's regime", "No UK MiCA-equivalent in force yet", "FSMA 2023 will widen the perimeter", "No UK cryptoasset registration held"]),
    section("UK GDPR and the ICO", [
        ("Retained EU law, now UK-specific", "Following Brexit, the EU GDPR was retained in UK law as the 'UK GDPR', now amended by the Data (Use and Access) Act 2025 and sitting alongside the Data Protection Act 2018; the Information Commissioner's Office (ICO) enforces this framework, materially similar to but legally distinct from the EU GDPR described in this programme's European Union bible."),
        ("International data transfers, UK to EU and beyond", "Personal data transfers from the UK to the EU (and vice versa) are no longer automatically 'internal' as they were pre-Brexit; the UK and EU have adequacy arrangements in each direction as at the time of writing, but any proposed data flow in Kore's wider architecture touching both the UK and the EU should have its own transfer-mechanism analysis rather than assuming continuity with the pre-Brexit position."),
    ], "UK General Data Protection Regulation (retained EU law, as amended); Data Protection Act 2018; Data (Use and Access) Act 2025",
    ["UK GDPR: retained EU law, now amended", "ICO is the UK's enforcement authority", "UK-EU data transfers need their own check", "Not automatically 'internal' post-Brexit"]),
    section("Companies House and UK tax", [
        ("UK company incorporation", "A proposed UK JV entity in Kore's wider materials would be incorporated under the Companies Act 2006 and registered with Companies House; no such entity is represented as incorporated today. UK directors owe statutory duties under Companies Act 2006 ss 171-177, broadly analogous to the director-duty provisions described in this programme's other regional compliance bibles."),
        ("HMRC and UK tax law", "Corporation tax, PAYE/National Insurance and withholding on UK-source payments are administered by HM Revenue & Customs (HMRC) under the Corporation Tax Act 2009/2010 and related legislation; any UK-linked payment in Kore's wider proposals would need its own withholding and reporting analysis by the paying institution, not an assumption carried over from this bible."),
    ], "Companies Act 2006; Corporation Tax Act 2009/2010 (HMRC-administered)",
    ["Companies House incorporation", "Director duties under ss 171-177", "HMRC administers corporation tax/PAYE", "No UK entity incorporated today"]),
    section("Why the UK is not the EU", [
        ("Retained EU law is not EU law", "Every UK statute in this bible either originated independently (FSMA, POCA, SAMLA) or began as retained EU law now amended by UK-specific legislation (the PSRs, EMRs, UK GDPR); none of them is directly supervised by an EU institution, and this programme's European Union Banking & Financial Compliance Bible does not apply to the UK, despite historical similarity. A proposal that assumes 'UK equals EU-adjacent' for compliance purposes would be wrong on every regime in this bible."),
        ("Kore holds no UK financial-sector authorisation today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed UK JV entity currently holds an FCA or PRA authorisation of any kind, a PSR or EMR licence, FCA cryptoasset registration, or Companies House incorporation. Any specific proposed UK relationship would need each applicable determination made fresh, by qualified UK counsel, before reliance."),
    ], "Summary chapter - see the statute-specific chapters above for sources",
    ["UK law diverges from the EU regime", "This bible replaces, not supplements, the EU one for UK matters", "No UK authorisation held by Kore today", "Each proposal needs its own UK counsel"]),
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
    primary = OUT / "UK_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | United Kingdom Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("United Kingdom\nBanking & Financial Compliance Bible", "UK law and regulator reference, post-Brexit / 11 September 2026", dark=True)
    binder.text("FCA/PRA twin peaks, FSMA 2000/2023, MLRs/POCA, OFSI sanctions, PSRs/EMRs, UK cryptoasset regime, UK GDPR, HMRC", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / United Kingdom legal and regulatory reference - not covered by the EU bible", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("The UK left the EU in 2020 and is regulated independently. This programme's European Union Banking & Financial Compliance Bible explicitly excludes the UK; this bible states the real UK legal perimeter in its place.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: FCA/PRA, FSMA, AML, sanctions", "Part Two: payments, crypto-assets",
        "Part Three: data protection, companies, tax", "Part Four: why the UK is not the EU")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real UK statute or regulator; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real UK legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed UK banking, payments or financial-services relationship, post-Brexit. It follows the same discipline as this programme's other regional compliance bibles: name the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified UK counsel and the relevant institution. No named UK bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Regulator"),
                  ("Prudential supervision", "Prudential Regulation Authority (PRA, Bank of England)"),
                  ("Conduct supervision", "Financial Conduct Authority (FCA)"),
                  ("AML / suspicious activity reports", "National Crime Agency (NCA / UKFIU)"),
                  ("Sanctions", "Office of Financial Sanctions Implementation (OFSI)"),
                  ("Payments / e-money", "FCA (PSRs, EMRs)"),
                  ("Cryptoassets", "FCA (MLR registration today)"),
                  ("Data protection", "Information Commissioner's Office (ICO)"),
                  ("Company registration", "Companies House"),
                  ("Tax", "HM Revenue & Customs (HMRC)")], [280, 474], top, 10)

    divider(binder, "PART ONE", "FCA/PRA, FSMA,\nAML and sanctions",
            "The FCA/PRA twin-peaks model, the Financial Services and Markets Act, UK money laundering regulations and POCA, and OFSI's post-Brexit sanctions regime.")
    for chapter in CHAPTERS[:4]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Payments\nand cryptoassets",
            "The Payment Services Regulations 2017 and Electronic Money Regulations 2011, and the UK's evolving cryptoasset regime ahead of the FSMA 2023 framework.")
    for chapter in CHAPTERS[4:6]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Data protection,\ncompanies and tax",
            "UK GDPR and the ICO, Companies House incorporation, and HMRC-administered UK tax law.")
    for chapter in CHAPTERS[6:8]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "Why the UK\nis not the EU",
            "Why retained EU law is not the same as EU law, and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[8])

    binder.start("Regulator directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and regulators; it does not itself constitute verification. The table below lists the actual UK authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("Financial Conduct Authority (FCA)", "Conduct, payments, cryptoassets", "fca.org.uk"),
                  ("Prudential Regulation Authority (PRA)", "Prudential supervision", "bankofengland.co.uk/pra"),
                  ("National Crime Agency (NCA) / UKFIU", "AML / SARs", "nationalcrimeagency.gov.uk"),
                  ("Office of Financial Sanctions Implementation (OFSI)", "UK sanctions", "gov.uk/ofsi"),
                  ("Information Commissioner's Office (ICO)", "UK GDPR", "ico.org.uk"),
                  ("Companies House", "Company registration", "gov.uk/companieshouse"),
                  ("HM Revenue & Customs (HMRC)", "Tax", "gov.uk/hmrc")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute and regulation cited above is real and currently in force in the United Kingdom (noting where a regime is still phasing in, as flagged in the relevant chapter). This bible does not invent legislation, does not invent a UK regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Statute / regulator")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as this programme's other regional compliance bibles to real UK law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "UK_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# United Kingdom Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. Not covered by the EU Banking & Financial Compliance Bible. No named UK bank relationship, application or licence exists today.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "uk_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-uk-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED UK BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "UK_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
