"""Local Global Institutional Compliance & Alignment Bible; no financial execution, no legal advice.

Standalone, publication-grade reference to the real international standard-
setting bodies - the Bank for International Settlements/Basel Committee, the
International Monetary Fund, the World Bank Group, the Financial Action Task
Force, the Financial Stability Board, IOSCO, the IAIS, the OECD and the UN
Security Council sanctions framework - whose STANDARDS are already
implemented, in whole or in part, by the national statutes and regulators
named across this programme's regional compliance bibles (South Africa,
United States, European Union, Uganda, Zambia, Netherlands, United Kingdom).

This bible makes one distinction its central, load-bearing argument, stated
here and repeated at every chapter: these nine bodies set standards that
NATIONAL regulators adopt into national law; they do not themselves licence,
supervise, certify or admit Kore Collective, KoreNation or any proposed JV to
membership, accreditation or "alignment" status. Separately, this programme
submitted CONDITIONAL, UNFUNDED grant proposals to several of these
institutions (and eighteen others) on 13 August 2026, recorded in
deliverables/institution_grant_proposals/2026-08-13/; those proposals
requested funding, were not accepted, and are not evidence of membership,
partnership, endorsement or compliance alignment. This bible does not
conflate the two. Every chapter cross-references the specific national-bible
chapter(s) that already implement the relevant international standard, so
this manuscript never repeats content the regional bibles already carry -
it maps their common international sources. Not legal advice.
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
OUT = REPO / "deliverables/global-institutional-alignment-bible/2026-09-13"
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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 13 SEP 2026 / NOT ISSUED, ENDORSED OR CERTIFIED BY ANY NAMED INSTITUTION")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("The Bank for International Settlements and the Basel Committee", [
        ("Standards, not supervision", "The Bank for International Settlements (BIS) hosts the Basel Committee on Banking Supervision (BCBS), which publishes the Basel III (and evolving Basel IV/'endgame') framework of internationally agreed capital, liquidity and leverage standards for banks. Neither the BIS nor the BCBS licenses, supervises or directly regulates any bank, Kore Collective, KoreNation or any proposed JV; they set standards that national and regional regulators then adopt, at their own pace and with their own variations, into binding national law."),
        ("Where Basel III already appears in this programme's bibles", "This programme's European Union Banking & Financial Compliance Bible already documents the primary vehicle by which Basel III binds EU banks: the Capital Requirements Directive/Regulation (CRD IV/CRR, as amended by CRD VI). National prudential regulators named elsewhere in this programme's bibles - the Prudential Authority within SARB (South Africa), the Federal Reserve/OCC (United States), DNB (Netherlands) and the PRA (United Kingdom) - each apply their own jurisdiction's Basel-informed capital adequacy framework to the banks they supervise, through their own national instruments, not through any direct BIS or BCBS licensing action."),
        ("This bible does not represent BIS/BCBS involvement", "No named bank, regulator or standard cited in this or any other bible in this programme has been certified, audited or endorsed by the BIS or BCBS as part of producing these documents. Whether a specific bank counterparty's capital position actually meets Basel III standards is a question for that bank's own prudential regulator, not this bible."),
        ("The 13 August 2026 BIS grant proposal is separate", "This programme submitted a conditional, unfunded USD 500 billion grant proposal to the Bank for International Settlements on 13 August 2026 (deliverables/institution_grant_proposals/2026-08-13/institutions/bank-for-international-settlements/), explicitly marked 'no funds committed or disbursed'. That proposal is a funding request, not evidence of BIS membership, technical cooperation, endorsement, or Basel Committee standing of any kind, and this chapter does not treat it as such."),
    ], "Basel III / Basel IV framework (Basel Committee on Banking Supervision, hosted by the Bank for International Settlements)",
    ["BIS/BCBS: standards, not supervision", "Basel III enters via CRD IV/CRR in the EU bible", "No BIS/BCBS certification represented", "Aug 2026 grant proposal is unrelated funding ask"]),
    section("The International Monetary Fund", [
        ("Surveillance, not licensing", "The International Monetary Fund (IMF) conducts Article IV consultations (periodic economic surveillance of member states), operates the Financial Sector Assessment Program (FSAP, jointly with the World Bank for some jurisdictions) evaluating financial-sector stability, and administers the Special Drawing Rights (SDR) framework. The IMF does not licence banks, does not regulate Kore Collective, KoreNation or any proposed JV, and does not itself administer national exchange control law."),
        ("Article VIII/XIV and the exchange control chapters already in this programme", "IMF Article VIII obligates member states (once they accept its obligations) to avoid restrictions on payments for current international transactions absent IMF approval, while Article XIV allows transitional restrictions for members that have not yet accepted Article VIII; this is the international backdrop to the national exchange control regimes this programme's bibles already document in detail - South Africa's Exchange Control Regulations/Currency and Exchanges Act, Uganda's Foreign Exchange Act, Zambia's balance-of-payments monitoring regulations. Whether a specific member state currently operates under Article VIII or Article XIV status, and what its FSAP findings say, are facts that change over time and must be checked against the IMF's own current public country pages, not assumed from this paragraph."),
        ("No IMF programme or arrangement represented", "This bible does not represent that Kore, KoreNation or any proposed JV is party to, referenced in, or affected by any IMF Article IV consultation, FSAP assessment, or lending arrangement with any country named elsewhere in this programme's materials."),
        ("The 13 August 2026 IMF grant proposal is separate", "This programme submitted a conditional, unfunded USD 500 billion grant proposal to the International Monetary Fund on 13 August 2026 (deliverables/institution_grant_proposals/2026-08-13/institutions/international-monetary-fund/), explicitly marked 'no funds committed or disbursed'. That proposal requested funding from the IMF; it is not an IMF programme, quota arrangement, or endorsement, and this chapter does not treat it as one."),
    ], "IMF Articles of Agreement, Article IV and Article VIII/XIV; IMF/World Bank Financial Sector Assessment Program",
    ["Article IV: surveillance, not licensing", "Article VIII/XIV underpins national exchange control", "No IMF arrangement represented here", "Aug 2026 grant proposal is unrelated funding ask"]),
    section("The World Bank Group", [
        ("Development finance and safeguards, not a regulator", "The World Bank Group (comprising IBRD, IDA, IFC, MIGA and ICSID) finances development projects and publishes environmental and social safeguard standards, procurement guidelines and anti-corruption sanctions procedures for projects it finances; it does not licence banks or regulate Kore Collective, KoreNation or any proposed JV in any jurisdiction named in this programme's bibles."),
        ("Anti-corruption sanctions regime, stated carefully", "The World Bank Group operates its own debarment/sanctions system for firms and individuals found to have engaged in fraud or corruption on Bank-financed projects, cross-debarred with other multilateral development banks under the 2010 Agreement for Mutual Enforcement of Debarment Decisions; this bible does not represent that Kore, KoreNation, any proposed JV, or any counterparty named elsewhere in this programme's materials has been assessed against, sanctioned under, or cleared by this regime."),
        ("The August 2026 grant proposal is the only World Bank interaction on record", "This programme's sole documented interaction with the World Bank Group is the conditional, unfunded USD 500 billion grant proposal submitted 13 August 2026 (deliverables/institution_grant_proposals/2026-08-13/institutions/world-bank-group/), explicitly marked 'no funds committed or disbursed'. It is a funding request the World Bank Group has not accepted; it does not establish a financing relationship, technical partnership, safeguards clearance, or any form of endorsement, and no chapter in this programme's other bibles should be read as implying otherwise."),
    ], "World Bank Group Environmental and Social Framework; World Bank Group sanctions/debarment procedures",
    ["Development finance + safeguards, not a regulator", "Own anti-corruption debarment system", "No safeguards clearance represented", "One grant proposal on record; unfunded, unaccepted"]),
    section("The Financial Action Task Force", [
        ("The 40 Recommendations and mutual evaluation", "The Financial Action Task Force (FATF) publishes the 40 Recommendations - the global AML/CFT/counter-proliferation-financing standard - and conducts mutual evaluations of member and FATF-Style Regional Body (FSRB) jurisdictions, placing jurisdictions with strategic deficiencies on its increased-monitoring ('grey') or call-for-action ('black') lists. FATF does not licence banks or directly supervise Kore, KoreNation or any proposed JV; it sets the standard that national AML statutes named throughout this programme's bibles implement."),
        ("Where the 40 Recommendations already appear in this programme's bibles", "This programme's South Africa Banking Compliance Bible (FICA/FIC Amendment Act chapters), Uganda bible (Anti-Money Laundering Act/FIA chapter, noting ESAAMLG - an FSRB - mutual evaluation), Zambia bible (AML Act/FIC chapter, also ESAAMLG), United Kingdom bible (Money Laundering Regulations/POCA chapter) and European Union bible (4th/5th/6th AML Directives chapter) each already document their jurisdiction's transposition of FATF standards into binding domestic law; this chapter does not repeat those statutes, it names the common international standard behind all of them."),
        ("Grey-list and black-list status is a fact to verify, not one this bible asserts", "Consistent with the discipline already applied in the South Africa, Uganda and Zambia bibles, this bible does not assert any jurisdiction's current FATF or FSRB monitoring status; that status changes over time and must be checked against FATF's own current public statements (fatf-gafi.org) at the time a reader relies on this bible."),
    ], "FATF 40 Recommendations; FATF/FSRB mutual evaluation methodology",
    ["40 Recommendations: the global AML/CFT standard", "National AML statutes already implement it", "ESAAMLG (Uganda, Zambia) is an FSRB", "Grey/black-list status: verify independently"]),
    section("The Financial Stability Board", [
        ("Post-crisis systemic-risk coordination", "The Financial Stability Board (FSB), established in 2009 following the G20 London summit, coordinates national financial authorities and international standard-setters on systemic risk, publishing the annual list of Global Systemically Important Banks (G-SIBs), key attributes of effective resolution regimes, and standards for non-bank financial intermediation (including some stablecoin and crypto-asset risk work). The FSB does not itself supervise any bank or regulate Kore, KoreNation or any proposed JV."),
        ("Where FSB-driven reform already appears in this programme's bibles", "The G20/FSB-driven post-2009 reform agenda is the origin of much of the OTC derivatives trade-reporting infrastructure this programme's European Union bible documents under EMIR, and of the resolution-planning ('living wills') requirement this programme's United States bible documents under Dodd-Frank; this chapter names the international coordination body behind those national/regional implementations, which this bible does not re-describe in full."),
        ("No G-SIB designation or FSB assessment represented", "This bible does not represent that any bank counterparty named or implied elsewhere in this programme's materials is, or is not, designated a Global Systemically Important Bank, nor that any FSB standard has been assessed against a specific proposed structure."),
    ], "FSB Key Attributes of Effective Resolution Regimes; FSB G-SIB assessment methodology",
    ["Coordinates post-2009 systemic-risk reform", "Origin of EMIR reporting + Dodd-Frank living wills", "No G-SIB designation represented", "Does not itself supervise any bank"]),
    section("IOSCO: securities regulation principles", [
        ("The Objectives and Principles of Securities Regulation", "The International Organization of Securities Commissions (IOSCO) publishes the Objectives and Principles of Securities Regulation, the global benchmark against which national securities regulators are periodically assessed (including by the IMF/World Bank FSAP referenced earlier in this bible); IOSCO does not itself license broker-dealers, investment firms or securities offerings anywhere."),
        ("Where IOSCO-aligned regulators already appear in this programme's bibles", "The securities regulators already named across this programme's bibles - the SEC and FINRA (United States), ESMA-coordinated national authorities under MiFID II (European Union), the FCA (United Kingdom), the AFM (Netherlands), the Capital Markets Authority (Uganda) and the Securities and Exchange Commission (Zambia) - are all IOSCO members applying IOSCO-informed principles through their own national or regional securities law, which this programme's regional bibles already document; this chapter does not restate those chapters."),
        ("No IOSCO assessment represented", "This bible does not represent that any instrument, offering or securities activity described elsewhere in this programme's materials has been assessed against IOSCO principles or reviewed by IOSCO or any of its member regulators."),
    ], "IOSCO Objectives and Principles of Securities Regulation",
    ["Global securities-regulation benchmark", "Existing bibles' securities regulators are IOSCO members", "IOSCO does not itself license anything", "No IOSCO assessment represented here"]),
    section("The IAIS: insurance core principles", [
        ("Insurance Core Principles", "The International Association of Insurance Supervisors (IAIS) publishes Insurance Core Principles (ICPs), the global standard against which national insurance supervisors are assessed; the IAIS also coordinates group-wide supervision of internationally active insurance groups through the Insurance Capital Standard (ICS) framework. The IAIS does not itself licence any insurer."),
        ("Where ICP-aligned regulators already appear in this programme's bibles", "The insurance regulators already named across this programme's bibles - the FSCA (South Africa, within its Twin Peaks conduct mandate), the Insurance Regulatory Authority (Uganda), and the Pensions and Insurance Authority (Zambia, combined with pensions) - are the IAIS-relevant national supervisors this programme's regional bibles already document; this chapter does not restate their chapters, and separately notes that this programme's 13 August 2026 grant-proposal outreach included a conditional, unfunded proposal to Lloyd's of London, an insurance and reinsurance market rather than a national insurance regulator."),
        ("No ICP assessment or Lloyd's relationship represented", "This bible does not represent that any insurance-adjacent product described elsewhere in this programme's materials has been assessed against IAIS Insurance Core Principles, and the Lloyd's of London grant proposal (deliverables/institution_grant_proposals/2026-08-13/institutions/lloyd-s-of-london/) is a funding request, not a market membership, syndicate capacity, or underwriting relationship."),
    ], "IAIS Insurance Core Principles; IAIS Insurance Capital Standard",
    ["Global insurance-supervision benchmark", "FSCA, IRA (Uganda), PIA (Zambia) are the relevant supervisors", "Lloyd's grant proposal is unrelated funding ask", "No ICP assessment represented here"]),
    section("The OECD: tax transparency and anti-bribery", [
        ("The Common Reporting Standard", "The OECD's Common Reporting Standard (CRS) is the global framework for automatic exchange of financial account information between tax authorities, adopted by most jurisdictions named in this programme's bibles (the Netherlands and the United Kingdom as EU/former-EU CRS-committed jurisdictions; South Africa, Uganda and Zambia as CRS-committed jurisdictions in their own right); the United States instead operates FATCA (already documented in this programme's US bible), a bilateral-agreement model that runs alongside, not through, CRS."),
        ("The OECD Anti-Bribery Convention and BEPS", "The OECD Convention on Combating Bribery of Foreign Public Officials underpins the cross-border anti-corruption enforcement cooperation referenced alongside PRECCA (South Africa) and POCA/the Bribery Act framework (United Kingdom) elsewhere in this programme's bibles; the OECD's Base Erosion and Profit Shifting (BEPS) project also underlies transfer-pricing and substance requirements relevant to the tax chapters this programme's bibles already document for SARS, URA, ZRA, IRS, HMRC and the Belastingdienst."),
        ("No CRS/BEPS compliance status represented", "This bible does not represent that any structure described elsewhere in this programme's materials has been assessed for CRS reportability, BEPS substance requirements, or Anti-Bribery Convention exposure in any jurisdiction."),
    ], "OECD Common Reporting Standard; OECD Anti-Bribery Convention; OECD/G20 Base Erosion and Profit Shifting project",
    ["CRS: automatic exchange, most jurisdictions here", "US uses FATCA instead, runs alongside CRS", "Anti-Bribery Convention + BEPS underpin tax chapters", "No CRS/BEPS assessment represented here"]),
    section("The United Nations Security Council sanctions framework", [
        ("A floor beneath every national sanctions regime in this programme", "United Nations Security Council resolutions under Chapter VII of the UN Charter establish binding sanctions designations (asset freezes, travel bans, arms embargoes) that UN member states must implement in national law; every national and regional sanctions regime already documented in this programme's bibles - OFAC (United States), OFSI (United Kingdom), and the EU's own autonomous and UN-implementing sanctions measures - implements UNSC designations as a floor, then in most cases adds its own autonomous designations on top."),
        ("Three-plus lists, not one, as already flagged in the UK bible", "As the United Kingdom bible's OFSI chapter already notes, a cross-border transaction may need checking against multiple, legally distinct sanctions lists (UNSC, OFSI, the EU's, OFAC's) that do not always designate the same persons; this chapter adds that the UNSC list is the common floor beneath all of them, not a substitute for checking each one."),
        ("The 13 August 2026 United Nations grant proposal is separate", "This programme submitted a conditional, unfunded USD 500 billion grant proposal to the United Nations on 13 August 2026 (deliverables/institution_grant_proposals/2026-08-13/institutions/united-nations/), explicitly marked 'no funds committed or disbursed'. That proposal is a funding request; it is not UN membership, observer status, consultative status, or any form of endorsement, and no chapter in this programme's other bibles should be read as implying otherwise."),
    ], "UN Charter Chapter VII; UN Security Council sanctions resolutions",
    ["UNSC designations bind all UN member states", "Floor beneath OFAC/OFSI/EU sanctions lists", "Three-plus lists to check, not one", "Aug 2026 grant proposal is unrelated funding ask"]),
    section("What 'alignment' means, and does not mean, in this programme", [
        ("Referencing a standard is not holding a status", "Every chapter in this bible follows the same rule: naming a real international standard, and naming the real national law or regulator that implements pieces of it, is not the same as Kore Collective, KoreNation or any proposed JV holding membership, accreditation, certification, endorsement or 'alignment' status with the standard-setting body itself. None of the nine institutions in this bible has reviewed, certified, or endorsed any document in this programme."),
        ("The grant proposals are a separate, unfunded outreach exercise", "This programme's 13 August 2026 grant-proposal collection addressed 25 institutions (deliverables/institution_grant_proposals/2026-08-13/collection-manifest.json), including the BIS, IMF, World Bank Group, United Nations and others named in this bible, requesting a combined USD 4.15 trillion, explicitly marked 'CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED'. No institution has accepted, funded, or responded to these proposals as recorded in this repository at the time of writing; they remain unfunded requests, not a relationship this bible or any other document in this programme may treat as established."),
        ("The honest claim this programme can make", "The honest, checkable claim available to this programme is narrower and more useful than 'alignment': each regional compliance bible names a real national statute or regulator, states what Kore proposes to supply or how a proposed activity relates to it, and this bible shows which international standard that national law happens to implement. A reader can verify each link independently. No stronger claim is made here."),
    ], "Summary chapter - see the institution-specific chapters above, and each regional bible's own chapters, for sources",
    ["Naming a standard != holding a status", "Grant proposals are unfunded, unaccepted requests", "No institution has certified any document here", "Only the narrower, checkable claim is made"]),
]


CROSS_REFERENCE = [
    ("Bank for International Settlements / Basel Committee", "Basel III capital/liquidity", "EU bible ch.2 (CRD IV/CRR/CRD VI)"),
    ("International Monetary Fund", "Article VIII/XIV exchange control", "SA bible ch.3; Uganda bible ch.7; Zambia bible ch.8"),
    ("World Bank Group", "Anti-corruption / safeguards", "SA bible ch.9 (PRECCA/POCA)"),
    ("Financial Action Task Force", "40 Recommendations (AML/CFT)", "SA ch.1/12; Uganda ch.2; Zambia ch.2; UK ch.3; EU ch.4"),
    ("Financial Stability Board", "Derivatives reporting, resolution", "EU bible ch.9 (EMIR); US bible ch.5 (Dodd-Frank)"),
    ("IOSCO", "Securities regulation principles", "US ch.9 (SEC/FINRA); EU ch.7 (MiFID II); UK, NL, Uganda, Zambia securities chapters"),
    ("IAIS", "Insurance core principles", "Uganda ch.5 (IRA); Zambia ch.5 (PIA); SA (FSCA)"),
    ("OECD", "CRS / BEPS / anti-bribery", "SA ch.8 (SARS); US ch.11 (IRS/FATCA); UK ch.8 (HMRC); NL ch.7 (Belastingdienst); Uganda ch.8; Zambia ch.7"),
    ("UN Security Council", "Sanctions floor", "US ch.3 (OFAC); UK ch.4 (OFSI); EU chapters"),
]


def render_chapter(binder, chapter):
    footer = ("Source basis: " + chapter["sources"] +
              " / see source register. Not a claim of membership, accreditation or endorsement.")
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
    primary = OUT / "GLOBAL_INSTITUTIONAL_ALIGNMENT_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | Global Institutional Compliance & Alignment Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("Global Institutional\nCompliance & Alignment Bible", "International standard-setters, mapped to the regional bibles / 13 September 2026", dark=True)
    binder.text("BIS/Basel, IMF, World Bank Group, FATF, FSB, IOSCO, IAIS, OECD, UN Security Council sanctions", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / what standard-setting means, and does not mean, across every regional compliance bible", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} chapters", 48, 400, 36, GOLD, "Georgia")
    binder.text("Naming a standard is not holding a status. This bible maps nine international standard-setters to the national statutes and regulators already documented in the South Africa, US, EU, Uganda, Zambia, Netherlands and UK compliance bibles - and separates that from the unrelated, unfunded 13 August 2026 grant-proposal outreach.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: BIS/Basel, IMF, World Bank Group", "Part Two: FATF, FSB, IOSCO, IAIS",
        "Part Three: OECD, UN sanctions", "Part Four: what alignment does not mean")],
        top=520, kind="layers")
    binder.text("Executive discussion draft / 13 September 2026\nNot legal advice. No institution named in this bible has reviewed, certified or endorsed this document or any other document in this programme.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible does not repeat the regional compliance bibles already produced for South Africa, the United States, the European Union, Uganda, Zambia, the Netherlands and the United Kingdom. It names the international standard-setting bodies whose published standards those bibles' national statutes and regulators already implement, states plainly what each body does and does not do, and cross-references the exact chapter that already carries the national detail. It also draws a hard line between 'a national law implements an international standard' and 'Kore holds a status with the international body' - the second is never true anywhere in this programme.", 48, 177, 12, width=754) + 18
    binder.table([("Institution", "What it does"),
                  ("Bank for International Settlements / Basel Committee", "Sets bank capital/liquidity standards (Basel III/IV)"),
                  ("International Monetary Fund", "Economic surveillance, exchange-arrangement obligations"),
                  ("World Bank Group", "Development finance, safeguards, anti-corruption sanctions"),
                  ("Financial Action Task Force", "Global AML/CFT standard (40 Recommendations)"),
                  ("Financial Stability Board", "Post-2009 systemic-risk coordination"),
                  ("IOSCO", "Global securities-regulation principles"),
                  ("IAIS", "Global insurance-supervision principles"),
                  ("OECD", "Tax transparency (CRS), anti-bribery, BEPS"),
                  ("UN Security Council", "Binding sanctions designations")], [280, 474], top, 10)

    divider(binder, "PART ONE", "BIS/Basel, IMF\nand the World Bank Group",
            "The Basel Committee's capital/liquidity standards, the IMF's Article IV surveillance and exchange-arrangement obligations, and the World Bank Group's development-finance safeguards and anti-corruption regime.")
    for chapter in CHAPTERS[:3]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "FATF, FSB,\nIOSCO and IAIS",
            "The Financial Action Task Force's 40 Recommendations, the Financial Stability Board's post-2009 systemic-risk coordination, IOSCO's securities-regulation principles, and the IAIS's insurance core principles.")
    for chapter in CHAPTERS[3:7]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "OECD and the\nUN Security Council",
            "The OECD's Common Reporting Standard, Anti-Bribery Convention and BEPS project, and the UN Security Council sanctions framework that underlies every national sanctions regime named elsewhere in this programme.")
    for chapter in CHAPTERS[7:9]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "What alignment\ndoes not mean",
            "Why referencing a standard is not the same as holding a status, and why the unfunded 2026 grant-proposal outreach is a separate matter entirely.")
    render_chapter(binder, CHAPTERS[9])

    binder.start("Cross-reference matrix", "Which national-bible chapter already implements which international standard")
    top = binder.text("This table is the single most useful page in this bible: it shows exactly where each international standard already lands in this programme's regional compliance bibles, so a reader never has to guess which chapter to open next.", 48, 177, 12, width=754) + 18
    binder.table([("International standard-setter", "Standard", "Where it already appears")] + CROSS_REFERENCE, [230, 190, 314], top, 9)

    binder.start("The 13 August 2026 grant-proposal outreach", "What it is, and is not")
    top = binder.text("On 13 August 2026 this programme submitted conditional, unfunded institutional development grant proposals to 25 institutions, requesting a combined USD 4.15 trillion, recorded in deliverables/institution_grant_proposals/2026-08-13/collection-manifest.json with the status field literally reading 'CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED'. Nine of those 25 institutions - the Bank for International Settlements, the International Monetary Fund, the World Bank Group, the United Nations, the European Central Bank, and several multilateral development banks and market infrastructures - overlap with the standard-setters named in this bible; the remaining institutions (Binance, SWIFT, DTCC, Euroclear, Clearstream, CLS Bank, Lloyd's of London, the London Stock Exchange Group, NASDAQ and NYSE among them) are market infrastructure and private-sector counterparties, not standard-setters, and are outside this bible's scope.", 48, 177, 11, width=754) + 18
    top = binder.text("No institution in that collection has accepted, funded, responded to, or acknowledged these proposals as recorded anywhere in this repository at the time of writing. They are not evidence of membership, partnership, technical cooperation, safeguards clearance, or compliance alignment with any institution named in this bible, and no chapter in this programme's other bibles should be read as implying otherwise.", 48, top, 11, width=754) + 18
    binder.text("Source: deliverables/institution_grant_proposals/2026-08-13/collection-manifest.json (25 institutions, USD 4,150,000,000,000.00 total proposed, zero funded).", 48, top, 9.5, FOREST)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every institution named above is real and its general public mandate is stated accurately and without over-claiming; this bible does not assert current membership rosters, mutual-evaluation outcomes, or grey/black-list status, all of which change over time and must be checked against each institution's own current public statements. This bible does not invent an institutional relationship, and does not assert that any compliance step it describes has already been completed.", 48, 177, 12, width=754) + 18
    rows = [("Chapter", "Institution / standard")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    top = binder.table(rows, [300, 454], top, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 13 September 2026, applying the same evidence discipline as this programme's regional compliance bibles to nine real international standard-setting bodies. No external legal or institutional opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()

    editorial = OUT / "GLOBAL_INSTITUTIONAL_ALIGNMENT_BIBLE.md"
    lines = ["# Global Institutional Compliance & Alignment Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 13 September 2026", "",
             "Not legal advice. Naming a standard is not holding a status. No institution named here has reviewed, certified or endorsed this document.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Institution / standard: " + chapter["statute"])
    lines.extend(["", "## Cross-reference matrix", ""])
    for setter, standard, where in CROSS_REFERENCE:
        lines.append(f"- {setter} -> {standard} -> {where}")
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "global_institutional_alignment_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-global-institutional-alignment-bible-20260913", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO INSTITUTIONAL MEMBERSHIP OR ENDORSEMENT REPRESENTED",
                "chapters": len(CHAPTERS), "pages": binder.page, "institutions": [chapter["statute"] for chapter in CHAPTERS],
                "grantProposalCollectionReference": "deliverables/institution_grant_proposals/2026-08-13/collection-manifest.json",
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "GLOBAL_INSTITUTIONAL_ALIGNMENT_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
