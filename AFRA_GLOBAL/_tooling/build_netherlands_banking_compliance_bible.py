"""Local Netherlands Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force Dutch (and,
where applicable, EU-level) banking, payments, AML and tax law that would
apply to any Kore Collective / KoreNation proposed banking, payments or
financial-services relationship in the Netherlands. This bible is a
member-state deep dive that complements, and must be read alongside, this
programme's European Union Banking & Financial Compliance Bible: EU-level
regulations and directives described there (CRD IV/CRR, PSD2, the AML
Directives, MiCA, GDPR, MiFID II) apply in the Netherlands too, transposed or
directly applicable exactly as described there; this bible adds the specific
Dutch statutes, authorities and national detail the EU bible does not cover
at member-state level.

No dated, bank-specific sovereign JV proposal for a named Dutch bank exists
in this repository at the time of writing. Every chapter states what Kore
proposes to supply or how a proposed activity relates to a named, real,
in-force Dutch statute or authority; none certifies that a licence,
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
OUT = REPO / "deliverables/netherlands-compliance-bible/2026-09-11"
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY DNB, AFM OR ANY DUTCH BANK")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("DNB and the AFM: the Dutch twin-peaks model", [
        ("Two regulators, two mandates", "The Netherlands supervises financial institutions through a twin-peaks model: De Nederlandsche Bank (DNB) is the prudential supervisor (capital, liquidity, soundness) and, for the largest Dutch banks, works alongside the European Central Bank under the Single Supervisory Mechanism described in this programme's European Union Banking & Financial Compliance Bible; the Autoriteit Financiële Markten (AFM) is the conduct supervisor (market conduct, disclosure, consumer protection) for banks, investment firms and other market participants."),
        ("Significant vs less-significant Dutch banks", "The largest Dutch banks (by the ECB's significance criteria) are directly supervised by the ECB under the SSM, with DNB assisting; smaller Dutch banks are supervised directly by DNB. A proposed Dutch bank counterparty in Kore's wider plans would sit under one or the other regime depending on its size, not a single uniform 'Dutch bank regulator'."),
        ("No licence held today", "Kore Collective, KoreNation and any proposed Dutch JV entity hold no DNB or AFM licence or registration of any kind, and none is represented as applied for anywhere in this bible."),
    ], "Wet op het financieel toezicht (Wft, Financial Supervision Act); Regulation (EU) No 1024/2013 (SSM Regulation)",
    ["DNB: prudential supervisor", "AFM: conduct supervisor", "ECB/SSM for significant banks only", "No DNB/AFM licence held by Kore"]),
    section("The Wft: the Financial Supervision Act", [
        ("A single consolidated statute", "The Wet op het financieel toezicht (Wft) consolidates most Dutch financial-sector licensing and conduct requirements - for banks, payment institutions, investment firms, insurers and crypto-service providers - into a single statute, unlike some other jurisdictions in this programme's compliance bibles where multiple separate Acts apply. Any proposed Dutch financial activity in Kore's wider materials would be assessed against the Wft's specific licensing chapter for that activity type."),
        ("DNB and AFM licences under the same Act", "Because the Wft is a single Act, a specific activity's licence may be issued by DNB (prudential licences, e.g. banking, insurance) or the AFM (conduct licences, e.g. investment firms, payment institutions) depending on the activity - the twin-peaks split from the previous chapter operates within this one statute rather than across separate laws."),
        ("No Wft licence of any kind held today", "This bible does not represent that Kore, KoreNation or any proposed Dutch entity holds, or has applied for, any Wft licence - banking, payment institution, investment firm, insurance or crypto-asset service provider."),
    ], "Wet op het financieel toezicht (Wft)",
    ["One consolidated licensing statute", "DNB issues prudential licences", "AFM issues conduct licences", "No Wft licence held by Kore"]),
    section("The Wwft: Dutch AML/CFT law", [
        ("Transposing the EU AML Directives into Dutch law", "The Wet ter voorkoming van witwassen en financieren van terrorisme (Wwft) is the Netherlands' transposition of the EU Anti-Money Laundering Directives described in this programme's European Union Banking & Financial Compliance Bible, requiring Dutch banks and other obliged entities to conduct customer due diligence, identify beneficial owners against the Dutch UBO register (Handelsregister), and report unusual transactions to the Financial Intelligence Unit-Netherlands (FIU-Nederland)."),
        ("Unusual transaction reporting, not 'suspicious'", "Unlike some jurisdictions that use a suspicious-transaction-report threshold, Dutch law requires reporting of 'unusual' transactions (a broader, more objective trigger defined by specific indicators) to FIU-Nederland; any proposed Dutch banking relationship in Kore's wider plans would be subject to this reporting regime at whichever institution holds the account."),
        ("This bible does not represent CDD as completed", "No proposed Kore entity or transaction described elsewhere in this programme's materials has had Wwft customer due diligence completed, and this bible does not represent otherwise."),
    ], "Wet ter voorkoming van witwassen en financieren van terrorisme (Wwft)",
    ["Dutch transposition of EU AML Directives", "UBO register via Handelsregister (KVK)", "'Unusual transaction' reporting to FIU-NL", "No CDD represented as completed"]),
    section("PSD2 and MiCA in the Netherlands", [
        ("Payment institutions licensed by DNB", "Under the Wft's implementation of PSD2 (described at EU level in this programme's European Union bible), a Dutch payment institution or e-money institution is licensed by DNB, not the AFM, reflecting the Netherlands' specific allocation of PSD2 licensing to the prudential rather than conduct regulator - a member-state detail the EU-level bible does not specify. Any proposed Dutch payments product in Kore's wider materials would need this specific DNB licensing analysis."),
        ("MiCA and the AFM's crypto-asset role", "For crypto-asset service providers under MiCA (also described at EU level), the Netherlands has allocated most CASP authorisation and supervision to the AFM, with DNB retaining a role for specific prudential aspects of e-money-token and asset-referenced-token issuers; any crypto-asset or stablecoin-adjacent instrument in Kore's wider proposals offered in the Netherlands would need this specific allocation analysed, not the generic EU-level description alone."),
    ], "Wft (PSD2 implementation); Regulation (EU) 2023/1114 (MiCA), as implemented in the Netherlands",
    ["DNB licenses PSD2 payment institutions", "AFM leads MiCA CASP authorisation", "Member-state allocation, not generic EU rule", "No Dutch PSD2/MiCA licence held by Kore"]),
    section("Dutch data protection: the Autoriteit Persoonsgegevens", [
        ("GDPR enforcement in the Netherlands", "GDPR (described at EU level in this programme's European Union bible) is enforced in the Netherlands by the Autoriteit Persoonsgegevens (AP), the Dutch data protection authority; any payroll, KYC or kingdom-mandate data referenced elsewhere in Kore's wider proposals that touches a Dutch data subject would fall under GDPR as enforced by the AP, independent of where Kore itself is based."),
        ("The Uitvoeringswet AVG", "The Uitvoeringswet Algemene Verordening Gegevensbescherming (UAVG) is the Dutch implementing act that fills the specific gaps GDPR leaves to member states (for example, the age of consent for children's data processing, and specific public-sector processing conditions); this bible does not assess any proposed Dutch data flow against these member-state-specific provisions."),
    ], "Regulation (EU) 2016/679 (GDPR); Uitvoeringswet Algemene Verordening Gegevensbescherming (UAVG)",
    ["AP is the Dutch GDPR authority", "UAVG fills member-state-specific gaps", "No Dutch data flow assessed here", "Applies alongside the EU-level GDPR chapter"]),
    section("Dutch company law and the Chamber of Commerce", [
        ("BV and NV entity forms", "A proposed Dutch JV entity in Kore's wider materials would most likely take the form of a besloten vennootschap (BV, private limited company) or naamloze vennootschap (NV, public limited company) under Book 2 of the Dutch Civil Code (Burgerlijk Wetboek); no such entity is represented as incorporated today."),
        ("KVK registration and the UBO register", "Every Dutch company must register with the Kamer van Koophandel (KVK, Chamber of Commerce) and file beneficial-ownership information to the UBO register referenced in the Wwft chapter above; this bible does not represent that any proposed Dutch entity has been registered."),
        ("Directors' duties", "Dutch company law imposes fiduciary and statutory duties on bestuurders (directors) broadly analogous to those described in this programme's South Africa Banking Compliance Bible (Companies Act 71 of 2008, ss 76-77) and includes personal liability exposure for improper management (onbehoorlijk bestuur); any nominee director for a proposed Dutch JV would take on these duties personally once appointed."),
    ], "Burgerlijk Wetboek, Boek 2 (Dutch Civil Code, Book 2)",
    ["BV/NV entity forms under Book 2 BW", "KVK registration + UBO register filing", "Directors' duties, personal liability risk", "No Dutch entity incorporated today"]),
    section("Dutch tax: the Belastingdienst", [
        ("Corporate income tax and withholding", "The Wet op de vennootschapsbelasting 1969 (corporate income tax act) and the Wet op de dividendbelasting 1965 (dividend withholding tax act), administered by the Belastingdienst (Dutch Tax and Customs Administration), govern corporate tax and withholding on Dutch-sourced income; any Dutch-linked payment in Kore's wider proposals would need its own withholding and reporting analysis by the paying institution."),
        ("The Netherlands' treaty network", "The Netherlands has an extensive double-taxation treaty network, historically relevant to cross-border structuring; this bible does not assess any proposed structure in Kore's wider materials against Dutch tax treaty eligibility, substance requirements, or anti-abuse rules - each requires its own qualified Dutch tax advice."),
    ], "Wet op de vennootschapsbelasting 1969; Wet op de dividendbelasting 1965",
    ["Belastingdienst administers Dutch tax", "Extensive double-taxation treaty network", "No structure assessed against treaty rules", "Requires dedicated Dutch tax advice"]),
    section("What a Netherlands chapter cannot assume", [
        ("EU-level and Dutch national law both apply", "This bible does not repeat the EU-level regulations and directives already described in this programme's European Union Banking & Financial Compliance Bible (CRD IV/CRR, PSD2, the AML Directives, MiCA, GDPR, MiFID II); they apply in full in the Netherlands, and this bible's Dutch-specific chapters sit alongside them, not instead of them. A proposed Dutch relationship must be checked against both bibles together."),
        ("Kore holds no Dutch financial-sector licence today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed Dutch JV entity currently holds a Wft banking, payment-institution, investment-firm, insurance or crypto-asset-service-provider licence from either DNB or the AFM, or is registered with the KVK. Any specific proposed Dutch relationship would need each applicable determination made fresh, by qualified Dutch (and EU) counsel, before reliance."),
    ], "Summary chapter - see the statute-specific chapters above, and the EU Banking & Financial Compliance Bible, for sources",
    ["Read alongside the EU-level bible", "Not a substitute for EU-level chapters", "No Dutch licence held by Kore today", "Each proposal needs its own Dutch counsel"]),
]


def render_chapter(binder, chapter):
    footer = ("Source basis: " + chapter["sources"] +
              " / see source register. Proposed terms are not bank, authority or counsel acceptance.")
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
    primary = OUT / "NETHERLANDS_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | Netherlands Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("Netherlands\nBanking & Financial Compliance Bible", "Dutch law and authority reference / 11 September 2026", dark=True)
    binder.text("DNB/AFM twin peaks, Wft, Wwft, PSD2/MiCA in NL, AP/UAVG, KVK/Book 2 BW, Belastingdienst", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / Netherlands legal and regulatory reference - a member-state deep dive on the EU bible", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("Read alongside this programme's European Union Banking & Financial Compliance Bible: EU-level regulations and directives apply in full in the Netherlands; this bible adds the Dutch-specific statutes and authorities.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: DNB/AFM, Wft, Wwft", "Part Two: PSD2/MiCA in NL, data protection",
        "Part Three: company law, tax", "Part Four: what this bible does not assume")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real Dutch statute or authority; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real Dutch (and cross-referenced EU-level) legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed Dutch banking, payments or financial-services relationship. It follows the same discipline as this programme's other regional compliance bibles: name the real statute and authority, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified Dutch (and EU) counsel and the relevant institution. No named Dutch bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Authority"),
                  ("Prudential supervision", "De Nederlandsche Bank (DNB); ECB/SSM for significant banks"),
                  ("Conduct supervision", "Autoriteit Financiele Markten (AFM)"),
                  ("AML / financial intelligence", "FIU-Nederland (under the Wwft)"),
                  ("Data protection", "Autoriteit Persoonsgegevens (AP)"),
                  ("Company registration", "Kamer van Koophandel (KVK)"),
                  ("Tax", "Belastingdienst")], [280, 474], top, 10)

    divider(binder, "PART ONE", "DNB/AFM,\nWft and Wwft",
            "The Dutch twin-peaks model (DNB and the AFM), the Wft as a single consolidated licensing statute, and the Wwft's transposition of EU AML law into Dutch practice.")
    for chapter in CHAPTERS[:3]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "PSD2/MiCA in the Netherlands\nand data protection",
            "How PSD2 payment-institution licensing and MiCA crypto-asset authorisation are specifically allocated between DNB and the AFM in the Netherlands, and Dutch enforcement of GDPR through the AP and the UAVG.")
    for chapter in CHAPTERS[3:5]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Company law\nand tax",
            "Dutch company law (BV/NV entity forms, KVK registration, directors' duties) and Dutch corporate tax administered by the Belastingdienst.")
    for chapter in CHAPTERS[5:7]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What this bible\ndoes not assume",
            "Why this bible must be read alongside the EU-level bible, and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[7])

    binder.start("Authority directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and authorities; it does not itself constitute verification. The table below lists the actual Dutch authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("De Nederlandsche Bank (DNB)", "Prudential supervision, PSD2 payment institutions", "dnb.nl"),
                  ("Autoriteit Financiele Markten (AFM)", "Conduct supervision, MiCA CASP authorisation", "afm.nl"),
                  ("FIU-Nederland", "Wwft unusual-transaction reporting", "fiu-nederland.nl"),
                  ("Autoriteit Persoonsgegevens (AP)", "GDPR / UAVG", "autoriteitpersoonsgegevens.nl"),
                  ("Kamer van Koophandel (KVK)", "Company registration, UBO register", "kvk.nl"),
                  ("Belastingdienst", "Corporate tax, withholding", "belastingdienst.nl"),
                  ("European Central Bank (ECB) / SSM", "Significant Dutch banks", "ecb.europa.eu")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute and authority cited above is real and currently in force in the Netherlands (or, where noted, at EU level and cross-referenced to this programme's European Union bible). This bible does not invent legislation, does not invent a Dutch regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Statute / authority")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as this programme's other regional compliance bibles to real Dutch law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "NETHERLANDS_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# Netherlands Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. Read alongside the EU Banking & Financial Compliance Bible. No named Dutch bank relationship, application or licence exists today.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / authority: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "netherlands_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-netherlands-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED DUTCH BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "NETHERLANDS_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
