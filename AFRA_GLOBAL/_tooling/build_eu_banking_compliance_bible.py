"""Local European Union Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force EU-level (and,
where relevant, member-state) banking, payments, data-protection and
AML/crypto-asset law that would apply to any Kore Collective / KoreNation
proposed banking, payments or financial-services relationship inside the
European Union. The United Kingdom left the EU on 31 January 2020 and is
treated separately in this bible; its own FCA/PRA regime is not the same as
the EU regime described here.

No dated, bank-specific sovereign JV proposal for a named EU bank exists in
this repository at the time of writing. This bible therefore does not name a
specific EU bank counterpart or claim any EU banking relationship,
application or licence is in progress; it states what the real EU legal
perimeter is, so that a specific proposal - if and when one exists - can be
checked against it. Every chapter states what Kore proposes to supply or how
a proposed activity relates to a named, real, in-force EU regulation,
directive or authority; none certifies that a licence, registration,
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
OUT = REPO / "deliverables/eu-compliance-bible/2026-09-11"
WIDTH, HEIGHT = rmb_fnb.WIDTH, rmb_fnb.HEIGHT
NAVY, FOREST, GOLD, WHITE, INK, PAPER, GREEN = (
    rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK, rmb_fnb.PAPER, rmb_fnb.GREEN
)


def fit_label(text, size=12, font="Arial-Bold", max_width=290):
    """Truncate a diagram box label so it never wraps inside its fixed-height box."""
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
        # Fully self-contained start(): never call-then-patch a parent start().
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY ANY EU BANK OR AUTHORITY")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The Single Supervisory Mechanism and the ECB", [
        ("Who actually supervises a Eurozone bank", "Since November 2014, the Single Supervisory Mechanism (SSM) gives the European Central Bank (ECB) direct prudential supervision of 'significant' euro-area banks (broadly, the largest by assets), while national competent authorities (for example Germany's BaFin, France's ACPR, or the Netherlands' DNB) directly supervise smaller, 'less significant' banks under ECB oversight. There is no single 'EU banking regulator' with the same relationship to every bank; which authority applies depends on the specific bank's size and euro-area membership."),
        ("The EU is 27 member states, not one licensing regime", "EU-level regulations (directly applicable law) and directives (requiring national transposition, often with member-state variation) coexist with genuinely national law - company law, tax and parts of AML enforcement remain member-state competences. A proposed EU banking relationship in Kore's wider plans would sit under a specific member state's transposition of EU law, not a single uniform 'EU banking law'."),
        ("The euro area is not the whole EU", "Not every EU member state uses the euro or falls under the SSM; several EU members retain their own currency and their own national banking supervisor without ECB involvement. This bible does not assume every EU jurisdiction has identical banking supervision; the SSM chapter applies specifically to euro-area significant banks."),
        ("The United Kingdom is not in scope here", "The UK left the EU on 31 January 2020 and is regulated separately by the Financial Conduct Authority (FCA) and Prudential Regulation Authority (PRA), under UK domestic law that has diverged from - though it originated in - EU law. Any proposed UK relationship in Kore's wider plans would need its own UK-specific compliance analysis, which this bible does not provide."),
    ], "Council Regulation (EU) No 1024/2013 (SSM Regulation); Treaty on the Functioning of the European Union",
    ["ECB supervises 'significant' euro banks", "National authorities supervise the rest", "27 member states, not one regime", "UK is separate (FCA/PRA), not EU"]),
    section("Capital Requirements: CRD IV/CRR and CRD VI", [
        ("The prudential rulebook", "The Capital Requirements Directive (2013/36/EU, as amended) and the directly applicable Capital Requirements Regulation ((EU) No 575/2013, as amended) together set capital, liquidity, leverage and governance requirements for EU banks and investment firms, implementing the Basel III framework at EU level. Any proposed EU bank counterparty in Kore's wider plans would be bound by this framework, independent of any term in Kore's own proposal documents."),
        ("Authorisation as a credit institution", "Taking deposits or other repayable funds from the public and granting credit for one's own account generally requires authorisation as a credit institution under CRD IV, granted by the relevant national competent authority (or, for significant banks, involving the ECB). Kore Collective, KoreNation and any proposed EU JV entity hold no such authorisation, and none is represented as sought or pending anywhere in this bible."),
        ("CRD VI and third-country branch rules", "The CRD VI reforms (entering into application from 2025-2026 on a phased basis) tighten rules on third-country groups' branches operating in the EU, among other changes; because this framework is still phasing in, this bible does not assert a final, settled compliance position and a reader should check the current state of transposition in any specific member state before relying on this chapter."),
    ], "Directive 2013/36/EU (CRD IV, as amended by CRD VI); Regulation (EU) No 575/2013 (CRR, as amended)",
    ["Basel III at EU level: capital, liquidity", "Credit-institution authorisation required", "No EU credit-institution licence held", "CRD VI phasing in 2025-2026"]),
    section("PSD2 and payment services", [
        ("Payment institution authorisation", "The revised Payment Services Directive (EU) 2015/2366 (PSD2) lets a non-bank obtain authorisation as a payment institution (or the lighter-touch registration as a small payment institution, where volume thresholds allow) to provide payment services - money remittance, payment-account services, payment initiation - without becoming a full credit institution. This is a materially different, and generally faster, route than full bank authorisation, and this bible does not represent that Kore or any proposed EU entity holds such authorisation."),
        ("Open banking: AISPs and PISPs", "PSD2 created two new licensed categories relevant to any proposed EU payments product in Kore's wider plans: Account Information Service Providers (AISPs), which read account data with customer consent, and Payment Initiation Service Providers (PISPs), which initiate payments from a customer's account at another bank. Both require authorisation or registration and strong customer authentication (SCA) compliance; neither status is represented as held by Kore or any proposed entity."),
        ("Strong Customer Authentication", "PSD2's regulatory technical standards on strong customer authentication require multi-factor authentication for most electronic payments and account access, implemented via the EBA's regulatory technical standards; any proposed payment product in Kore's wider materials would need its own SCA-compliant authentication design, assessed by the licensed payment institution actually operating it."),
        ("Passporting across the EEA", "A payment institution authorised in one EU/EEA member state can generally 'passport' its authorisation to operate in other member states without a fresh licence in each one - a materially different structure from the fifty-separate-licences US money-transmission regime described in this programme's US Banking & Financial Compliance Bible. This bible does not represent that any such passporting has occurred for any proposed Kore entity."),
    ], "Directive (EU) 2015/2366 (PSD2); Commission Delegated Regulation (EU) 2018/389 (SCA RTS)",
    ["Payment institution: lighter than a bank", "AISP/PISP: open-banking categories", "Strong Customer Authentication required", "EEA passporting, unlike US state-by-state"]),
    section("The EU Anti-Money Laundering Directives", [
        ("A directive framework, not a single regulation", "Unlike PSD2 (a directive that still allows some member-state variation) or CRR (a directly applicable regulation), the EU's AML framework has evolved through successive Anti-Money Laundering Directives (AMLD) - the Fourth AMLD (2015/849), Fifth AMLD (2018/843, extending scope to virtual-currency exchanges and custodian wallet providers) and Sixth AMLD (2018/1673, harmonising predicate offences and criminal liability) - each transposed into national law with some member-state variation, meaning AML obligations are not word-for-word identical across the EU."),
        ("Customer due diligence and beneficial ownership", "The AMLD framework requires obliged entities (including banks and, since the Fifth AMLD, virtual-asset service providers) to conduct customer due diligence, identify beneficial owners against national beneficial-ownership registers, and apply enhanced due diligence for higher-risk relationships including certain non-EU counterparties. This bible does not represent that any proposed Kore entity has completed such due diligence with any EU bank."),
        ("The move toward a single EU AML rulebook", "The EU adopted a new Anti-Money Laundering Regulation (AMLR) and established a new Anti-Money Laundering Authority (AMLA), intended to harmonise AML rules directly (rather than through directives requiring national transposition) and centralise supervision of the highest-risk entities; AMLA's operations are being phased in, and this bible does not assert a final, settled position on its scope or timeline - a reader should check the current state of implementation."),
    ], "Directive (EU) 2015/849 (4AMLD); Directive (EU) 2018/843 (5AMLD); Directive (EU) 2018/1673 (6AMLD); Anti-Money Laundering Regulation and AMLA (phasing in)",
    ["Directives, not one regulation - varies by state", "CDD + beneficial-ownership registers", "5AMLD added crypto-asset providers", "AMLR/AMLA: harmonisation still phasing in"]),
    section("MiCA: the Markets in Crypto-Assets Regulation", [
        ("The first comprehensive EU crypto-asset regime", "Regulation (EU) 2023/1114, the Markets in Crypto-Assets Regulation (MiCA), entered into application in stages through 2024, creating EU-wide authorisation regimes for crypto-asset service providers (CASPs) and issuers of asset-referenced tokens and e-money tokens, directly applicable across all member states without national transposition variance (unlike the AMLD framework). Any crypto-asset or stablecoin-adjacent instrument discussed in Kore's wider proposals would fall to be assessed against MiCA if offered to EU persons, a determination this bible does not make."),
        ("CASP authorisation and the EEA passport", "A crypto-asset service provider must be authorised by a national competent authority under MiCA before offering custody, exchange, trading-platform or advisory services on crypto-assets in the EU, with the resulting authorisation passportable across the EEA in the same manner as a PSD2 payment institution. This bible does not represent that Kore, KoreNation or any proposed EU entity holds, or has applied for, CASP authorisation."),
        ("Asset-referenced and e-money tokens are separately regulated", "MiCA imposes additional, stricter requirements - including reserve-asset and redemption rules - on issuers of asset-referenced tokens (backed by a basket of assets) and e-money tokens (referencing a single fiat currency); any stablecoin-style instrument in Kore's wider materials would need its own MiCA classification analysis before any EU offering, which this bible does not perform."),
    ], "Regulation (EU) 2023/1114 (Markets in Crypto-Assets Regulation, MiCA)",
    ["CASP authorisation, EU-wide from 2024", "Directly applicable - no transposition gap", "EEA passport, like PSD2", "ART/EMT tokens: extra reserve rules"]),
    section("The GDPR and cross-border data", [
        ("The General Data Protection Regulation", "Regulation (EU) 2016/679 (GDPR) governs the processing of personal data of individuals in the EU, requiring a lawful basis for processing, data-subject rights (access, rectification, erasure, portability), breach notification within 72 hours, and appointment of a Data Protection Officer where thresholds are met. Any payroll, KYC or kingdom-mandate data referenced elsewhere in Kore's wider proposals that touches an EU data subject would be subject to GDPR, independent of where Kore itself is based."),
        ("Cross-border transfer restrictions", "GDPR restricts transfers of personal data outside the EU/EEA unless an adequacy decision, appropriate safeguards (such as Standard Contractual Clauses) or a specific derogation applies; any proposed EU-linked data flow in Kore's wider architecture would need its own transfer-mechanism analysis, which this bible does not perform. This sits alongside, and does not replace, the POPIA cross-border transfer discipline in this programme's South Africa Banking Compliance Bible for any data that also touches South Africa."),
        ("GDPR fines are separate from, and can exceed, AML penalties", "GDPR fines can reach the higher of €20 million or 4% of a group's total worldwide annual turnover for the most serious infringements, a materially different penalty structure from the AML/sanctions fines discussed elsewhere in this bible; this bible does not represent that any proposed data-processing activity in Kore's wider materials has been assessed against GDPR."),
    ], "Regulation (EU) 2016/679 (General Data Protection Regulation)",
    ["Lawful basis + data-subject rights", "Cross-border transfer restrictions", "72-hour breach notification", "Fines up to 4% global turnover"]),
    section("MiFID II and investment services", [
        ("The EU securities and investment-services perimeter", "Directive 2014/65/EU (MiFID II) and the accompanying Markets in Financial Instruments Regulation ((EU) No 600/2014, MiFIR) regulate the provision of investment services (dealing, advice, portfolio management) and trading venues across the EU. Any instrument or advisory relationship described in Kore's wider JV proposals - an NCD, a note, or investment advice to a kingdom-mandate counterparty - would need its own MiFID II classification analysis before being offered to an EU person, which this bible does not perform."),
        ("Investment firm authorisation", "Providing MiFID II investment services generally requires authorisation as an investment firm from a national competent authority, with prudential requirements now aligned to the EU's Investment Firms Regulation and Directive; this bible does not represent that Kore, KoreNation or any proposed EU entity holds such authorisation."),
        ("Product governance and suitability", "MiFID II imposes product-governance obligations on manufacturers and distributors of financial instruments (defining a target market and distribution strategy) and suitability/appropriateness assessment duties before advice or discretionary management; any instrument proposed for EU distribution in Kore's wider materials would need these determinations made by the licensed firm actually distributing it."),
    ], "Directive 2014/65/EU (MiFID II); Regulation (EU) No 600/2014 (MiFIR)",
    ["Investment-services perimeter (EU-wide)", "Investment firm authorisation required", "Product governance + suitability duties", "No instrument assessed against it here"]),
    section("SEPA and euro payments infrastructure", [
        ("The Single Euro Payments Area", "SEPA harmonises euro-denominated credit transfers and direct debits across 36 European countries (the EU/EEA plus a small number of additional participants) using a common IBAN-based format and rulebook maintained by the European Payments Council, under the legal underpinning of Regulation (EU) No 260/2012. Any euro payment contemplated in Kore's wider proposals to or from an EU counterparty would typically move via SEPA rails at whichever bank or payment institution executes it, not directly by Kore."),
        ("TARGET2 and settlement finality", "Large-value euro payments and interbank settlement occur through TARGET2 (the Eurosystem's real-time gross settlement system, operated by the ECB and national central banks) or its successor TARGET services; access is restricted to participating institutions, and a non-bank customer accesses it only through an account-holding bank, mirroring the Fedwire/CHIPS access restriction described in this programme's US Banking & Financial Compliance Bible."),
        ("Settlement Finality Directive protection", "The Settlement Finality Directive (98/26/EC, as amended) protects payment and securities settlement instructions entered into a designated system (such as TARGET2) from being unwound by a participant's later insolvency; this is background on how EU payment finality works, not a status Kore or any proposed entity holds directly."),
    ], "Regulation (EU) No 260/2012 (SEPA); Directive 98/26/EC (Settlement Finality Directive, as amended)",
    ["SEPA: harmonised euro transfers, 36 countries", "TARGET2: Eurosystem RTGS, bank-access only", "Settlement Finality Directive protects instructions", "Mirrors the US Fedwire/CHIPS access model"]),
    section("EMIR and derivatives reporting", [
        ("Trade reporting for OTC derivatives", "The European Market Infrastructure Regulation ((EU) No 648/2012, EMIR, as amended by EMIR Refit and EMIR 3.0) requires counterparties to over-the-counter derivative contracts to report trades to a registered trade repository, and imposes central clearing and risk-mitigation obligations on many derivative types. Any hedging or derivative-style instrument in Kore's wider proposals touching an EU counterparty would fall within this perimeter, a determination this bible does not make."),
        ("Non-financial counterparty thresholds", "EMIR distinguishes financial counterparties (banks, investment firms) from non-financial counterparties, applying full clearing and reporting obligations only once a non-financial counterparty exceeds specified notional-value clearing thresholds by asset class; whether any proposed Kore structure would qualify as a financial or non-financial counterparty, and whether thresholds are exceeded, is not assessed in this bible."),
    ], "Regulation (EU) No 648/2012 (EMIR, as amended)",
    ["OTC derivative trade reporting", "Central clearing for many derivative types", "Financial vs non-financial counterparty test", "No instrument assessed against it here"]),
    section("What an EU chapter cannot assume", [
        ("The EU is not a single jurisdiction", "Every chapter above describes a real EU-level regime, but 'EU compliance' is not a single checkbox: directly applicable regulations (CRR, MiCA, GDPR, EMIR) apply uniformly, while directives (CRD, PSD2, the AMLDs, MiFID II) are transposed into 27 (soon fewer, pending any future accession or exit) different national legal systems with some variation. A specific proposed EU relationship must be checked against the specific member state's own transposition, not this bible's EU-level summary alone."),
        ("Regulations and directives stack, not substitute", "A MiCA CASP authorisation does not substitute for GDPR compliance; a PSD2 payment-institution authorisation does not substitute for AML due diligence; and passporting a licence across the EEA does not exempt a firm from a host member state's remaining national requirements. Each regime in this bible applies on its own terms, cumulatively, to whichever entity is actually conducting the regulated activity."),
        ("Kore holds no EU banking, payment or crypto-asset authorisation today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed EU JV entity currently holds a CRD IV credit-institution authorisation, PSD2 payment-institution authorisation, MiCA CASP authorisation, MiFID II investment-firm authorisation, or any EU member-state licence of any kind. Any specific proposed EU relationship would need each applicable determination made fresh, by qualified EU (and relevant member-state) counsel, before reliance."),
    ], "Summary chapter - see the regulation/directive-specific chapters above for sources",
    ["27 member states, not one jurisdiction", "EU regimes stack, not substitute", "No EU authorisation held by Kore today", "Each proposal needs its own EU counsel review"]),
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
    primary = OUT / "EU_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | European Union Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("European Union\nBanking & Financial Compliance Bible", "EU regulation, directive and authority reference / 11 September 2026", dark=True)
    binder.text("SSM/ECB, CRD IV/CRR, PSD2, AMLD 4-6, MiCA, GDPR, MiFID II, SEPA/TARGET2, EMIR", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / European Union legal and regulatory reference - no named EU bank relationship exists today", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("No dated, bank-specific EU sovereign JV proposal exists in this programme today, unlike the South Africa Banking Compliance Bible's eleven named banks. This bible states the real EU legal perimeter so any future proposal can be checked against it. The UK left the EU in 2020 and is out of scope.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: who supervises an EU bank", "Part Two: payments, AML and crypto-assets",
        "Part Three: data, securities and market infrastructure", "Part Four: what this bible does not assume")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real EU regulation, directive or authority; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real EU-level (and, where directives require it, member-state) legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed EU banking, payments or financial-services relationship. It follows the same discipline as this programme's South Africa and United States compliance bibles: name the real regulation, directive and authority, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified EU (and member-state) counsel and the relevant bank or authority. No named EU bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Primary authority"),
                  ("Prudential supervision (significant banks)", "European Central Bank (SSM)"),
                  ("Prudential supervision (other banks)", "National competent authority (e.g. BaFin, ACPR, DNB)"),
                  ("Payment institutions / PSD2", "National competent authority, EEA passportable"),
                  ("AML (4th/5th/6th AMLD, AMLR)", "National FIUs; AMLA (phasing in)"),
                  ("Crypto-assets (MiCA)", "National competent authority, EEA passportable"),
                  ("Data protection", "National data protection authority; European Data Protection Board"),
                  ("Investment services (MiFID II)", "National competent authority; ESMA (coordination)"),
                  ("Euro payments infrastructure", "European Payments Council (SEPA); Eurosystem (TARGET2)")], [280, 474], top, 10)

    divider(binder, "PART ONE", "Who supervises\nan EU bank",
            "The Single Supervisory Mechanism and the ECB, and the Capital Requirements Directive/Regulation framework that decides who may lawfully take deposits in the EU.")
    for chapter in CHAPTERS[:2]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Payments, AML\nand crypto-assets",
            "PSD2 payment institutions and open banking, the EU's Anti-Money Laundering Directives, and MiCA's new EU-wide crypto-asset service provider regime.")
    for chapter in CHAPTERS[2:5]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Data, securities\nand market infrastructure",
            "GDPR's data-protection regime, MiFID II's investment-services perimeter, SEPA/TARGET2 euro payments infrastructure, and EMIR derivatives reporting.")
    for chapter in CHAPTERS[5:9]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What this bible\ndoes not assume",
            "Why the EU is not one licensing regime, and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[9])

    binder.start("Authority directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names regulations, directives and authorities; it does not itself constitute verification. The table below lists the actual EU-level authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("European Central Bank (ECB) / SSM", "Prudential supervision of significant banks", "ecb.europa.eu"),
                  ("European Banking Authority (EBA)", "Banking/payments technical standards", "eba.europa.eu"),
                  ("European Securities and Markets Authority (ESMA)", "MiFID II, MiCA coordination", "esma.europa.eu"),
                  ("European Data Protection Board (EDPB)", "GDPR coordination", "edpb.europa.eu"),
                  ("Anti-Money Laundering Authority (AMLA)", "AML supervision (phasing in)", "amla.europa.eu"),
                  ("European Payments Council", "SEPA rulebook", "europeanpaymentscouncil.eu"),
                  ("BaFin (Germany, as an example national authority)", "National bank/payments/crypto supervision", "bafin.de"),
                  ("UK Financial Conduct Authority (out of EU scope)", "UK regime, post-Brexit, separate from this bible", "fca.org.uk")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every regulation and directive cited above is real and currently in force at EU level (member-state transposition of directives varies, as noted in each chapter). This bible does not invent legislation, does not invent an EU regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Regulation / Directive / Authority")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as the South Africa and United States compliance bibles to real EU law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "EU_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# European Union Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. No named EU bank relationship, application or licence exists today. The UK is out of scope.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Regulation / directive / authority: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "eu_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-eu-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED EU BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "EU_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
