"""Local United States Banking & Financial Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real, in-force US federal (and,
where relevant, state) banking, payments, securities, tax and AML/sanctions
law that would apply to any Kore Collective / KoreNation proposed banking,
payments or financial-services relationship in the United States.

Unlike the South Africa Banking Compliance Bible, no dated, bank-specific
sovereign JV proposal for a named US bank exists in this repository at the
time of writing. This bible therefore does not name a specific US bank
counterpart or claim any US banking relationship, application or licence is
in progress; it states what the real US legal and regulatory perimeter is,
so that a specific proposal - if and when one exists - can be checked against
it. Every chapter states what Kore proposes to supply or how a proposed
activity relates to a named, real, in-force US statute or regulator; none
certifies that a licence, registration, exemption or clearance has been
obtained. This is not legal advice.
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
OUT = REPO / "deliverables/us-compliance-bible/2026-09-11"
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
        # Fully self-contained start(): calling a parent start() then drawing a
        # second footer/title on top garbles the page - never call-then-patch.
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 11 SEP 2026 / NOT ISSUED BY ANY US BANK OR REGULATOR")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The Bank Secrecy Act and FinCEN", [
        ("The foundational US AML statute", "The Bank Secrecy Act of 1970 (BSA), as amended, requires US financial institutions to maintain AML programmes, file Currency Transaction Reports (CTRs) for cash transactions over US$10,000 and Suspicious Activity Reports (SARs) for suspicious activity, and keep records supporting law-enforcement investigations. FinCEN (the Financial Crimes Enforcement Network, a bureau of the US Treasury) administers the BSA and can itself designate a business a financial institution subject to these duties, independent of whether it holds a banking charter."),
        ("Money services business registration", "A business that transmits money, exchanges currency or otherwise falls within FinCEN's money services business (MSB) definition must register with FinCEN as an MSB, maintain a BSA compliance programme and file the same CTR/SAR reports as a bank, regardless of whether it also needs state money-transmitter licences (covered in a later chapter). This bible does not represent that Kore, KoreNation or any proposed US entity has registered as an MSB."),
        ("The Anti-Money Laundering Act of 2020", "The AML Act of 2020 (part of the National Defense Authorization Act) expanded BSA whistle-blower protections, created a beneficial-ownership reporting regime under the Corporate Transparency Act, and raised BSA penalties. Any proposed US entity in Kore's wider plans would need its own beneficial-ownership analysis under this regime, which this bible does not perform."),
        ("This is a floor, not a ceiling", "The BSA sets a federal minimum; individual banks' own BSA/AML programmes are typically more conservative than the statute strictly requires, and a bank may decline a relationship for risk reasons even where no BSA violation is alleged. This bible does not represent that any US bank has accepted, or would accept, any relationship described in Kore's wider proposals."),
    ], "Bank Secrecy Act of 1970 (31 U.S.C. §5311 et seq.); Anti-Money Laundering Act of 2020",
    ["CTRs over US$10,000 cash", "SARs for suspicious activity", "FinCEN administers the BSA", "MSB registration is separate"]),
    section("The USA PATRIOT Act", [
        ("Customer Identification Programs", "Section 326 of the USA PATRIOT Act of 2001 requires banks and other covered financial institutions to run a Customer Identification Program (CIP): verifying a customer's identity using documentary or non-documentary methods before opening an account. Kore does not represent that any proposed US entity has completed CIP verification with any bank."),
        ("Enhanced due diligence for correspondent and private banking", "Sections 312 and 319 impose enhanced due diligence on correspondent accounts for foreign banks and private banking accounts for non-US persons, including beneficial-ownership identification and, for certain foreign banks, a prohibition on correspondent accounts for foreign shell banks. Any cross-border structure in Kore's wider proposals touching a US correspondent relationship would be assessed against this regime by the US bank involved, not by this bible."),
        ("Information-sharing under Section 314", "Section 314(a) lets law enforcement request that financial institutions search their records for a suspect's accounts and transactions, while 314(b) permits voluntary information-sharing among institutions about suspected terrorist financing or money laundering, with safe-harbour protection. This bible does not represent that any such request or sharing has occurred concerning Kore or any proposed counterparty."),
        ("Interaction with the BSA", "The PATRIOT Act amended the BSA rather than replacing it; CIP, correspondent-account and information-sharing duties sit alongside (not instead of) the CTR/SAR obligations in the previous chapter, and a US bank's compliance programme would apply all of them together to any account Kore proposes to open."),
    ], "USA PATRIOT Act of 2001, Title III (amending the Bank Secrecy Act)",
    ["Section 326: verify identity (CIP)", "§312/319: correspondent/private banking EDD", "Section 314: info-sharing with safe harbour", "Layered on top of the BSA"]),
    section("OFAC and economic sanctions", [
        ("The Specially Designated Nationals list", "The US Treasury's Office of Foreign Assets Control (OFAC) administers economic and trade sanctions under authorities including the International Emergency Economic Powers Act (IEEPA) and the Trading with the Enemy Act, maintaining the Specially Designated Nationals and Blocked Persons (SDN) List. A US person - and, for US-dollar transactions, often any bank in the payment chain - may not deal with a listed person or blocked country without a licence, and violations carry civil and criminal penalties independent of any BSA or PATRIOT Act question."),
        ("Screening is continuous, not a one-time check", "OFAC compliance is not satisfied by a single onboarding screen: sanctions lists change, and an accountable institution's screening must run against current lists at transaction time, not only at account opening. This bible does not represent that any proposed transaction in Kore's wider materials has been screened, cleared, or found free of OFAC exposure."),
        ("Strict liability and blocking obligations", "OFAC sanctions are generally strict-liability: a violation can occur regardless of intent, though voluntary self-disclosure and a compliance programme can mitigate penalties. Where a blocked transaction is identified, the holding institution must block (freeze) the property and report it to OFAC, not return it to the sender or proceed with the instruction."),
        ("US-dollar clearing exposure applies even to non-US parties", "Because most US-dollar wire transfers clear through the US financial system at some point, a non-US party to a US-dollar transaction can still trigger OFAC exposure for the US correspondent bank in the chain. This is directly relevant to any cross-border US-dollar flow discussed in Kore's wider proposals, independent of where the counterparties are located."),
    ], "International Emergency Economic Powers Act, 50 U.S.C. §1701 et seq.; OFAC sanctions programmes (31 C.F.R. Chapter V)",
    ["SDN list - no dealing without licence", "Continuous screening, not one-time", "Strict liability; must block, not return", "US-dollar clearing creates exposure"]),
    section("The National Bank Act, the OCC and the dual banking system", [
        ("Who may call itself a bank", "Under the National Bank Act of 1864, only an entity chartered by the Office of the Comptroller of the Currency (OCC) may operate as a national bank; state-chartered banks are separately licensed under each state's own banking law. Kore Collective, KoreNation and any proposed US JV entity hold no such charter, and this bible does not represent that any application for one has been made."),
        ("The dual banking system", "The United States has no single 'US banking law': a state bank is supervised by its state banking regulator plus, depending on Federal Reserve membership and deposit insurance, the Federal Reserve or FDIC; a national bank is supervised by the OCC. Any proposed US bank relationship in Kore's wider plans would sit under a specific charter type, not a generic 'US bank' status, and the applicable regulator differs accordingly."),
        ("De novo charters and the alternative of a partner bank", "Obtaining a new bank charter (a 'de novo' bank) is a lengthy, capital-intensive process requiring OCC or state approval, deposit insurance, and often Federal Reserve membership; the more common path for a non-bank proposing banking-adjacent services is a partnership with an already-chartered bank, under that bank's own supervision. This bible does not represent that Kore has pursued either path."),
        ("Preemption questions are for the bank's own counsel", "National banks enjoy certain federal preemption of conflicting state law under the National Bank Act and Dodd-Frank's amendments to it; whether a specific proposed activity is preempted, and to what extent, is a determination for the specific bank's own regulatory counsel, not one this bible makes on any bank's behalf."),
    ], "National Bank Act of 1864 (12 U.S.C. §21 et seq.); Dodd-Frank Act preemption amendments",
    ["OCC charters national banks", "No single 'US banking law' - dual system", "De novo charter vs. partner-bank route", "Preemption is bank counsel's call"]),
    section("The Federal Reserve System and Dodd-Frank", [
        ("The Federal Reserve's dual role", "The Federal Reserve System is both the US central bank (monetary policy, the discount window, Fedwire settlement) and, for bank holding companies and state member banks, a prudential supervisor. Any proposed US bank relationship discussed in Kore's wider materials would be indirectly subject to Federal Reserve oversight of that bank, without Kore itself acquiring any Federal Reserve relationship or status."),
        ("Dodd-Frank's systemic architecture", "The Dodd-Frank Wall Street Reform and Consumer Protection Act of 2010 created the Financial Stability Oversight Council (FSOC) to monitor systemic risk, imposed the Volcker Rule restricting proprietary trading by banking entities, and established enhanced prudential standards for large banks. This bible does not represent that any proposed structure in Kore's wider proposals has been assessed against these provisions."),
        ("Bank holding company status", "A company that controls a bank becomes a bank holding company under the Bank Holding Company Act, subject to Federal Reserve approval and ongoing supervision, with activity restrictions unless it qualifies as a financial holding company. Any proposed JV structure giving Kore or KoreNation control of a US bank would raise this question directly, which this bible does not resolve."),
        ("Living wills and resolution planning", "Dodd-Frank requires large banking organisations to file resolution plans ('living wills') describing an orderly wind-down without taxpayer support; this obligation sits with the bank itself, not with a non-bank counterparty such as Kore, but is noted here because it shapes how conservatively a large US bank will treat a new, unfamiliar counterparty relationship."),
    ], "Federal Reserve Act, 12 U.S.C. §221 et seq.; Dodd-Frank Wall Street Reform and Consumer Protection Act of 2010",
    ["Central bank + prudential supervisor", "FSOC, Volcker Rule, enhanced standards", "Bank holding company approval", "Living wills shape bank risk appetite"]),
    section("The FDIC and deposit insurance", [
        ("Who may take insured deposits", "Only an FDIC-insured depository institution may offer deposit insurance to its customers, and only such an institution (or one otherwise chartered and supervised as a bank) may lawfully describe itself as taking 'deposits' in the regulated sense. Kore Collective, KoreNation and any proposed JV entity are not FDIC-insured institutions, and no deposit-taking status is represented for them anywhere in this bible."),
        ("The FDIC's resolution authority", "Beyond deposit insurance, the FDIC acts as receiver for failed insured banks and, under Dodd-Frank's Orderly Liquidation Authority, can resolve certain large, systemically important non-bank financial companies. This is relevant background for how a US bank counterparty itself is regulated, not a status Kore or any proposed JV holds."),
        ("'Vault' and 'reserve' language does not confer FDIC status", "Any 'vault', 'reserve' or 'treasury' language used elsewhere in Kore's wider AFRA-AID and kingdom-mandate materials describes a proposed operating concept only and confers no FDIC insurance, deposit-taking permission, or federal banking status on Kore or any proposed JV, regardless of which US bank might eventually be a counterparty."),
    ], "Federal Deposit Insurance Act, 12 U.S.C. §1811 et seq.; Dodd-Frank Title II (Orderly Liquidation Authority)",
    ["Only FDIC-insured banks take deposits", "FDIC also resolves failed banks", "OLA covers systemic non-banks too", "'Vault'/'reserve' language confers nothing"]),
    section("The CFPB and consumer financial protection", [
        ("UDAAP and Dodd-Frank's new bureau", "The Consumer Financial Protection Bureau (CFPB), created by Dodd-Frank, supervises consumer-facing financial products and enforces the prohibition on Unfair, Deceptive or Abusive Acts or Practices (UDAAP), alongside older statutes such as the Truth in Lending Act, the Equal Credit Opportunity Act and the Electronic Fund Transfer Act. Any consumer-facing product described in Kore's wider proposals - payroll cards, retail payment rails, consumer credit - would fall within this perimeter at whichever bank or licensed entity ultimately offers it."),
        ("Section 1033 and open banking", "The CFPB's Section 1033 rulemaking (personal financial data rights) is developing a US analogue to open-banking data-access rights; its scope and compliance timeline are evolving and this bible does not assert a settled final position, consistent with the discipline applied to South Africa's FATF status elsewhere in this programme's other compliance bibles - a reader should check the CFPB's own current guidance."),
        ("State attorneys general retain concurrent authority", "Dodd-Frank preserved a role for state attorneys general to enforce federal consumer-financial-protection law concurrently with the CFPB, meaning a consumer product can face both federal and state-level scrutiny; this bible does not represent that any product proposed in Kore's wider materials has been cleared at either level."),
    ], "Dodd-Frank Title X (12 U.S.C. §5481 et seq.); Truth in Lending Act, Equal Credit Opportunity Act, Electronic Fund Transfer Act",
    ["CFPB enforces UDAAP", "Section 1033: evolving open-banking rights", "State AGs have concurrent authority", "Applies to whichever entity serves consumers"]),
    section("Money transmission: state licensing and FinCEN registration", [
        ("Fifty states, fifty licensing regimes", "Transmitting money in the United States generally requires a money transmitter licence in each state where the activity occurs (subject to state-specific exemptions), in addition to federal FinCEN MSB registration covered earlier. There is no single national money-transmitter licence; a business operating across multiple states must typically hold a licence, or qualify for an exemption, in each one."),
        ("New York's BitLicense as a named example", "New York's Department of Financial Services operates a separate virtual-currency licence (the 'BitLicense', 23 NYCRR Part 200) alongside its money-transmitter licence, illustrating how a single state can layer additional, activity-specific licensing on top of the general regime. This bible cites BitLicense only as a worked example of state-level licensing complexity, not as a licence Kore, KoreNation or any proposed US entity holds or has applied for."),
        ("The agent-of-payee and bank-partnership exemptions", "Some states exempt certain agent-of-payee arrangements or entities operating solely as agents of a bank from separate money-transmitter licensing; whether any proposed Kore activity qualifies for such an exemption in a specific state is a determination for that state's regulator and Kore's own licensed counsel, not one this bible makes."),
        ("Unlicensed money transmission is a federal crime, not only a civil matter", "18 U.S.C. §1960 makes operating an unlicensed money transmitting business a federal criminal offence where state licensing is required and not obtained, independent of any state-level civil penalty; this bible does not represent that any activity described in Kore's wider proposals has been assessed against this provision in any state."),
    ], "State money transmitter licensing statutes (varies by state); 18 U.S.C. §1960; N.Y. Comp. Codes R. & Regs. tit. 23, Part 200 (BitLicense, as an example)",
    ["No single US money-transmitter licence", "NY BitLicense: named example only", "Agent-of-payee/bank exemptions vary", "Unlicensed transmission is a federal crime"]),
    section("Securities law: the SEC and FINRA", [
        ("The Securities Act and the Exchange Act", "The Securities Act of 1933 governs the offer and sale of securities (requiring registration or an exemption), and the Securities Exchange Act of 1934 governs secondary trading, broker-dealer registration and ongoing disclosure by public companies. Any instrument described in Kore's wider JV proposals - an NCD, a note, or a structured product - must be assessed against the Howey test and related case law for whether it is itself a security, a determination this bible does not make."),
        ("Broker-dealer and investment-adviser registration", "A person effecting securities transactions for others' accounts, or providing investment advice for compensation, generally must register as a broker-dealer with the SEC and FINRA, or as an investment adviser with the SEC or a state securities regulator, unless an exemption applies. This bible does not represent that Kore, KoreNation or any proposed JV holds any such registration."),
        ("FINRA's self-regulatory role", "The Financial Industry Regulatory Authority (FINRA) is a self-regulatory organisation, not a government agency, that supervises registered broker-dealers under SEC oversight; a broker-dealer relationship a bank counterparty might use to distribute an instrument in Kore's proposals would itself be a FINRA member subject to its own rules, not Kore directly."),
        ("Regulation D and private placement exemptions", "Where a security is offered only to accredited investors under a Regulation D exemption, registration under the Securities Act is not required, but the offering must still comply with the exemption's specific conditions (investor verification, filing a Form D, and restrictions on general solicitation). This bible does not represent that any instrument in Kore's wider proposals has been structured as, or verified against, a Regulation D exemption."),
    ], "Securities Act of 1933; Securities Exchange Act of 1934; Investment Advisers Act of 1940",
    ["Howey test decides if it's a security", "Broker-dealer/adviser registration perimeter", "FINRA is a self-regulatory organisation", "Reg D exemption has its own conditions"]),
    section("UCC Article 4A and wire transfer law", [
        ("The law governing a wire's finality", "Article 4A of the Uniform Commercial Code, adopted with variations by all US states, governs the rights and obligations of banks and customers in wholesale wire transfers - when a payment order is accepted, when it becomes final, and how errors and unauthorised transfers are allocated between bank and customer. Any US-dollar wire transfer contemplated in Kore's wider proposals would be governed by this body of law at whichever bank executes it, not by any term in Kore's own proposal documents."),
        ("Fedwire and CHIPS", "Large-value US-dollar wire transfers are typically settled through Fedwire (operated by the Federal Reserve) or CHIPS (the Clearing House Interbank Payments System, privately operated); access to either system is restricted to participating financial institutions, and a non-bank customer such as Kore accesses them only through an account-holding bank, not directly."),
        ("Article 4A's security-procedure allocation of loss", "Article 4A allocates loss for a fraudulent payment order based on whether the receiving bank followed a commercially reasonable security procedure agreed with its customer; this allocation is a matter between the bank and its customer under the bank's own account agreement, not a term this bible sets."),
    ], "Uniform Commercial Code Article 4A (as adopted by state law)",
    ["Governs wire acceptance and finality", "Fedwire (Fed) and CHIPS (private) rails", "Bank-access only, not direct for Kore", "Loss allocation via security procedures"]),
    section("Federal tax: the IRS and FATCA", [
        ("Withholding and information reporting", "The Internal Revenue Code requires withholding and information reporting (for example, Forms 1099 and W-8/W-9 series) on many US-source payments, administered by the Internal Revenue Service (IRS); any US-sourced payment contemplated in Kore's wider proposals would need its own withholding and reporting analysis by the paying institution, not an assumption carried over from this bible."),
        ("FATCA's cross-border reach", "The Foreign Account Tax Compliance Act (FATCA), enacted in 2010, requires foreign financial institutions to report US-owned accounts to the IRS (directly or via an intergovernmental agreement with their home country) or face 30% withholding on certain US-source payments. Any non-US entity in Kore's wider structures holding US-source income would need its own FATCA classification and compliance determination, which this bible does not perform."),
        ("This is separate from South Africa's own tax chapters", "Where a proposed structure spans both South Africa and the United States - for example, a South African entity receiving US-source payments - both this bible's US tax chapter and the Income Tax Act/Tax Administration Act chapters in the South Africa Banking Compliance Bible apply cumulatively, not as alternatives; neither bible resolves the interaction for a specific proposed structure."),
    ], "Internal Revenue Code; Foreign Account Tax Compliance Act, 26 U.S.C. §1471 et seq.",
    ["IRS withholding/reporting on US-source pay", "FATCA: report US owners or 30% withholding", "Applies cumulatively with other jurisdictions", "No structure assessed against it here"]),
    section("What a US chapter cannot assume", [
        ("No single US banking law to satisfy", "Every chapter above describes a real, distinct federal (and in places, state) regime; there is no single 'US banking licence' or 'US compliance certificate' that satisfies all of them at once, and describing US compliance as a single checkbox would itself misstate the law this bible is trying to reflect accurately."),
        ("Federal and state requirements stack, not substitute", "A federal MSB registration does not substitute for a state money-transmitter licence; OFAC compliance does not substitute for BSA/AML compliance; and Federal Reserve or OCC bank status does not by itself satisfy securities or consumer-protection law. Each regime in this bible applies on its own terms, cumulatively, to whichever entity is actually conducting the regulated activity."),
        ("Kore holds no US banking, money-transmitter or securities licence today", "Nothing in this bible represents that Kore Collective, KoreNation or any proposed US JV entity currently holds a US banking charter, FinCEN MSB registration, state money-transmitter licence, broker-dealer or investment-adviser registration, or CFPB authorisation of any kind. Any specific proposed US relationship would need each applicable determination made fresh, by qualified US counsel, before reliance."),
    ], "Summary chapter - see the statute-specific chapters above for sources",
    ["No single US 'banking licence'", "Federal and state duties stack", "No US licence held by Kore today", "Each proposal needs its own US counsel review"]),
]


def render_chapter(binder, chapter):
    # Chapters carry 4 (heading, body) pairs; split 3 + 1 across a page and a
    # continuation page (matches the South Africa Banking Compliance Bible's
    # established pattern after the single-page overflow found there).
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
    primary = OUT / "US_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | United States Banking & Financial Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("United States\nBanking & Financial Compliance Bible", "US federal and state law reference / 11 September 2026", dark=True)
    binder.text("BSA/FinCEN, USA PATRIOT Act, OFAC, OCC/Fed/FDIC, CFPB, state money transmission, SEC/FINRA, UCC 4A, IRS/FATCA", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / United States legal and regulatory reference - no named US bank relationship exists today", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("No dated, bank-specific US sovereign JV proposal exists in this programme today, unlike the South Africa Banking Compliance Bible's eleven named banks. This bible states the real US legal perimeter so any future proposal can be checked against it.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: AML, sanctions, chartering", "Part Two: consumer protection, money transmission",
        "Part Three: securities, payments law, tax", "Part Four: what this bible does not assume")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 11 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or how a proposed activity relates to a named, real US statute or regulator; none certifies a licence, registration, exemption or clearance already obtained.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible states the real US federal (and, where relevant, state) legal and regulatory perimeter that would apply to any Kore Collective / KoreNation proposed US banking, payments or financial-services relationship. It follows the same discipline as this programme's South Africa Banking Compliance Bible: name the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination to qualified US counsel and the relevant bank or regulator. No named US bank relationship, application or licence is represented as existing today.", 48, 177, 12, width=754) + 18
    binder.table([("Regime", "Primary regulator(s)"),
                  ("AML / BSA", "FinCEN (US Treasury)"),
                  ("Sanctions", "OFAC (US Treasury)"),
                  ("National bank chartering", "OCC"),
                  ("Bank holding companies / systemic oversight", "Federal Reserve, FSOC"),
                  ("Deposit insurance / resolution", "FDIC"),
                  ("Consumer financial protection", "CFPB"),
                  ("Money transmission", "State regulators (per state) + FinCEN"),
                  ("Securities / broker-dealers", "SEC, FINRA"),
                  ("Federal tax / FATCA", "IRS")], [280, 474], top, 10)

    divider(binder, "PART ONE", "AML, sanctions\nand bank chartering",
            "The Bank Secrecy Act and FinCEN, the USA PATRIOT Act, OFAC sanctions, and the National Bank Act/OCC/Federal Reserve framework that decides who may lawfully call itself a US bank.")
    for chapter in CHAPTERS[:5]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Deposit insurance, consumer protection\nand money transmission",
            "The FDIC's deposit-insurance and resolution role, the CFPB's UDAAP and consumer-protection perimeter, and the state-by-state money transmitter licensing regime that sits alongside federal FinCEN registration.")
    for chapter in CHAPTERS[5:8]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Securities, payments law\nand federal tax",
            "The SEC/FINRA securities perimeter, UCC Article 4A's governance of wire transfers, and the IRS/FATCA cross-border tax reporting regime.")
    for chapter in CHAPTERS[8:11]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What this bible\ndoes not assume",
            "Why there is no single US 'banking licence' to obtain, and what Kore does and does not hold today.")
    render_chapter(binder, CHAPTERS[11])

    binder.start("Regulator directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and regulators; it does not itself constitute verification. The table below lists the actual US authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("Financial Crimes Enforcement Network (FinCEN)", "BSA, MSB registration, beneficial ownership", "fincen.gov"),
                  ("Office of Foreign Assets Control (OFAC)", "Sanctions, SDN list", "ofac.treasury.gov"),
                  ("Office of the Comptroller of the Currency (OCC)", "National bank chartering", "occ.gov"),
                  ("Board of Governors of the Federal Reserve System", "Bank holding companies, systemic oversight", "federalreserve.gov"),
                  ("Federal Deposit Insurance Corporation (FDIC)", "Deposit insurance, bank resolution", "fdic.gov"),
                  ("Consumer Financial Protection Bureau (CFPB)", "UDAAP, consumer financial products", "consumerfinance.gov"),
                  ("Securities and Exchange Commission (SEC)", "Securities registration, broker-dealers", "sec.gov"),
                  ("Financial Industry Regulatory Authority (FINRA)", "Broker-dealer self-regulation", "finra.org"),
                  ("Internal Revenue Service (IRS)", "Withholding, reporting, FATCA", "irs.gov")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute cited above is a real, currently in-force US federal law (state money-transmitter law is cited generically, as it varies by state). This bible does not invent legislation, does not invent a US regulatory status for Kore, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Regulator / Act")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 11 September 2026, applying the same evidence discipline as the South Africa Banking Compliance Bible to real US federal and state law. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "US_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# United States Banking & Financial Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 11 September 2026", "",
             "Not legal advice. No named US bank relationship, application or licence exists today.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "us_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-us-banking-compliance-bible-20260911", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO NAMED US BANK RELATIONSHIP",
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "US_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
