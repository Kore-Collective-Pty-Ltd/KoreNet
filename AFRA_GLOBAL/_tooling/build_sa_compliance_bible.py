"""Local South Africa Compliance Bible; no financial execution, no legal advice.

Standalone reference document consolidating the South African legal and
regulatory regimes relevant to the RMB/FNB sovereign JV proposal and the
accompanying urgent payroll/credit-line letter, at more depth than the three
compliance chapters embedded in the proposal itself. Every chapter states
what Kore Collective proposes to supply or undertake, and identifies the
regulator or statute; none certifies that a licence, registration or
clearance has been obtained. Only RMB/FNB's own compliance and legal
functions, and Kore's own South African legal counsel, can make those
determinations. This is not legal advice.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

import brand
import build_rmb_fnb_jv_binder as rmb_fnb

REPO = rmb_fnb.REPO
OUT = rmb_fnb.OUT
NAVY, FOREST, GOLD, WHITE, INK, PAPER = rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK, rmb_fnb.PAPER


def section(title, paragraphs, statute=""):
    return {"title": title, "paragraphs": paragraphs, "statute": statute}


CHAPTERS = [
    section("FICA: the Financial Intelligence Centre Act", [
        ("Accountable institutions and customer due diligence", "RMB and FNB are each accountable institutions under the Financial Intelligence Centre Act 38 of 2001 (FICA), which obliges them to identify and verify their customers, establish beneficial ownership, assess the purpose and nature of the relationship, and conduct ongoing due diligence proportionate to risk. Kore Collective (Pty) Ltd, registration 2020/118214/07, undertakes to supply CIPC registration documents, its memorandum of incorporation, board resolutions, authorised-signatory mandates, beneficial-ownership declarations and source-of-funds information for both the FNB relationship (which already has an internal, unconfirmed account record) and the RMB relationship (which starts from no matching internal record at all)."),
        ("What this undertaking is not", "Supplying documentation is not the same as satisfying FICA - only RMB/FNB's own compliance function can determine whether the customer due diligence threshold is met, whether enhanced due diligence applies given the scale of the amounts discussed elsewhere in this bible, and whether a suspicious-transaction report obligation arises from any aspect of the relationship. Nothing in this bible, the wider JV proposal or the urgent letter represents that FICA clearance has been given, applied for, or is assumed to be a formality."),
    ], "Financial Intelligence Centre Act 38 of 2001"),
    section("The Banks Act and Twin Peaks", [
        ("Deposit-taking and the Banks Act", "Under the Banks Act 94 of 1990, only a registered bank may take deposits from the public in South Africa. RMB and FNB are both registered as divisions of FirstRand Bank Limited; Kore Collective, KoreNation and the proposed joint-venture entity are not registered banks and do not take deposits. Any 'reserve bank', 'treasury' or 'vault' language used elsewhere in the wider AFRA-AID and kingdom-mandate materials describes a proposed operating concept only and confers no Banks Act status, deposit-taking permission or central-bank authority on Kore or the JV."),
        ("The Financial Sector Regulation Act and Twin Peaks", "The Financial Sector Regulation Act 9 of 2017 splits South African financial regulation into the Prudential Authority (housed within SARB, supervising the safety and soundness of RMB and FNB as licensed institutions) and the Financial Sector Conduct Authority (supervising market conduct across the financial sector, covered in its own chapter below). Any proposed JV activity that touches deposit-taking, lending, payments or advice sits within this Twin Peaks perimeter, and RMB/FNB's own prudential and conduct compliance functions - not Kore - determine which authorisations apply to which activity."),
    ], "Banks Act 94 of 1990; Financial Sector Regulation Act 9 of 2017"),
    section("SARB and Exchange Control", [
        ("The South African Reserve Bank's dual role", "SARB is both South Africa's central bank and, through the Prudential Authority described above, the prudential regulator of RMB and FNB. Separately, SARB's Financial Surveillance Department administers the Exchange Control Regulations, which govern the movement of capital into and out of South Africa. Where kingdom assets, the ACE-related portfolio, strategic-partner capital or the proposed credit line involve funds or instruments outside South Africa, Exchange Control approval is a precondition that has not been obtained and is not represented as obtained anywhere in the JV proposal, this bible or the urgent letter."),
        ("Who applies, and to whom", "Exchange Control applications are typically made through an Authorised Dealer - in practice, a bank such as RMB or FNB acting in that capacity - not directly by Kore to SARB. This bible does not assume RMB/FNB will act as Authorised Dealer for any specific proposed flow; that is a request Kore makes to RMB/FNB, for RMB/FNB's own compliance function to accept, decline or condition."),
    ], "Exchange Control Regulations, 1961, as amended; SARB Financial Surveillance Department"),
    section("The FSCA and the FAIS Act", [
        ("Market conduct and financial advisory licensing", "The Financial Sector Conduct Authority licenses and supervises financial advisory and intermediary services under the Financial Advisory and Intermediary Services Act 37 of 2002 (FAIS). The kingdom-mandate advisory relationship, treasury advice and investment-objective work described in the wider JV proposal fall within this perimeter once they constitute financial advice or an intermediary service to an identified client. Kore does not hold, and does not represent that it holds, an FSCA licence today."),
        ("Possible pathways, not a conclusion", "Two pathways are commonly available where a proposed advisory function is not itself licensed: operate only through an already-licensed FSCA entity (potentially an RMB/FNB affiliate, under its own supervision and controls), or pursue Kore's or the JV's own FSCA licence application before offering advice independently. Which pathway applies, and on what conditions, is for RMB/FNB's and Kore's own compliance and legal teams to determine; this bible does not select one for them."),
    ], "Financial Advisory and Intermediary Services Act 37 of 2002"),
    section("PASA and the National Payment System", [
        ("Settlement-system participation", "The Payments Association of South Africa (PASA) manages payment clearing house arrangements and settlement-system participation under the National Payment System Act 78 of 1998. RTGS and EFT access is ordinarily obtained through a PASA-participating bank such as RMB or FNB; a non-bank customer such as Kore accesses those rails through its bank, not as a direct PASA participant."),
        ("An internal label is not a real-world status", "KoreNet's own technical configuration names an internal messaging-rail routing component `PASA` (and a corresponding `RTGS` label) - see config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml - for how payment messages are routed to banking connectors inside KoreNet's own systems. This is an internal routing name chosen for clarity; it is not PASA membership, clearing-house access or settlement-system participation, and this bible does not let the coincidence of naming be read as if it were.")
    ], "National Payment System Act 78 of 1998"),
    section("The Companies Act and King IV", [
        ("Companies Act 71 of 2008", "Kore Collective (Pty) Ltd's board resolution, memorandum of incorporation and signatory records, referenced under the FICA chapter above, are Companies Act instruments. The proposed JV holding company - working title RMB/FNB-Kore Sovereign Financial Holdings Ltd. in the wider proposal, subject to name availability, bank consent and jurisdictional review - does not exist as an incorporated entity today; it would need its own memorandum of incorporation, share structure and board resolutions before it can hold shares, open accounts or contract, and this bible does not represent that incorporation has occurred."),
        ("King IV governance expectations", "The proposed three-plus-three-plus-independent-chair board and reserved-matters design in the wider JV proposal is offered for review against the King IV Report on Corporate Governance - a code of practice, not binding statute, but one RMB/FNB would reasonably expect a counterparty of this kind to follow. Conflicts, recusal and remuneration governance for any FirstRand-side board nominees remain FirstRand's own internal King IV question, not one this bible or the wider proposal can answer on FirstRand's behalf."),
    ], "Companies Act 71 of 2008; King IV Report on Corporate Governance"),
    section("POPIA and payroll data", [
        ("Protection of Personal Information Act", "The 315 employees' payroll data referenced in the accompanying urgent letter is personal information under the Protection of Personal Information Act 4 of 2013 (POPIA), and its processing - collection, storage, transmission to RMB/FNB for payment, and retention - must be limited to those with a legitimate need for the payroll run, secured appropriately, and retained no longer than the payroll and statutory purposes require. No such data is included in this bible, the wider proposal or the urgent letter."),
        ("Cross-border data considerations", "Where payroll or kingdom-mandate data is processed or stored outside South Africa - relevant to the wider KoreNet architecture described elsewhere - POPIA's conditions for cross-border transfer of personal information apply and are not assumed to be satisfied by this bible; that assessment belongs to Kore's own data-protection function and, for any data RMB/FNB itself handles, to RMB/FNB's own POPIA compliance programme."),
    ], "Protection of Personal Information Act 4 of 2013"),
    section("Tax, PAYE and UIF", [
        ("Income Tax Act and the Tax Administration Act", "The salaries described in the urgent payroll letter attract employees' tax (PAYE) under the Income Tax Act 58 of 1962, administered and enforced through the Tax Administration Act 28 of 2011. Kore proposes that RMB/FNB process PAYE remittances to SARS through whichever reference format and channel RMB/FNB itself specifies for third-party statutory payroll remittances, not a format Kore has assumed on SARS's behalf."),
        ("Unemployment Insurance Contributions Act", "UIF contributions for the same 315 employees are payable under the Unemployment Insurance Contributions Act 4 of 2002, alongside the separate Unemployment Insurance Act 63 of 2001 governing benefit entitlement. As with PAYE, Kore asks RMB/FNB to confirm the correct UIF payment channel and filing deadlines rather than building the payroll schedule to an assumption on Kore's side; SARS and the UIF Commissioner, not Kore, are the ultimate recipients of these amounts."),
    ], "Income Tax Act 58 of 1962; Tax Administration Act 28 of 2011; Unemployment Insurance Contributions Act 4 of 2002"),
    section("Anti-corruption law: PRECCA and POCA", [
        ("The government/SARB distribution line", "The wider JV proposal's commercial distribution schedule includes a proposed government/SARB allocation line. That line is scrutinised, not assumed, under the Prevention and Combating of Corrupt Activities Act 12 of 2004 (PRECCA), which criminalises giving or offering any benefit to secure an improper advantage from a public official or public body. This bible does not represent that the line has a lawful basis, an identified proper public-sector recipient, or that it should be paid; it should be excluded from any schedule unless RMB/FNB's own compliance and legal review confirms both."),
        ("Proceeds of Organised Crime Act", "The Prevention of Organised Crime Act 121 of 1998 (POCA) criminalises money laundering and dealing in the proceeds of unlawful activity, and underpins the suspicious-transaction reporting obligations RMB and FNB carry as accountable institutions under FICA. Every source-of-funds question raised elsewhere in this bible and the wider proposal - the FNB internal export figures, the ACE-related asset claims, strategic-partner capital - is relevant to RMB/FNB's own POCA-driven due diligence, not a question this bible resolves on their behalf."),
    ], "Prevention and Combating of Corrupt Activities Act 12 of 2004; Prevention of Organised Crime Act 121 of 1998"),
    section("The National Credit Act and the Competition Act", [
        ("National Credit Act 34 of 2005", "Any drawdown facility RMB or FNB agrees under the 115%-of-D formula described in the wider proposal is a credit agreement. Its coverage under the National Credit Act depends on the borrowing entity and facility size: large-agreement and juristic-person thresholds can exclude a facility of this kind from certain NCA requirements, but that exclusion is RMB/FNB's own determination, not one this bible assumes. No representation is made that the proposed facility has been assessed against the NCA's affordability, disclosure or registration requirements."),
        ("Competition Act 89 of 1998", "A joint venture between Kore Collective/KoreNation and FirstRand's RMB and FNB divisions may constitute a notifiable merger under the Competition Act, depending on the parties' combined turnover/asset thresholds and the nature of control the JV structure creates. This bible does not represent that a Competition Commission filing has been made, has been assessed as unnecessary, or is a formality; that determination sits with RMB/FNB's and Kore's own competition-law advisers before the JV structure is finalised."),
    ], "National Credit Act 34 of 2005; Competition Act 89 of 1998"),
]


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    primary = OUT / "SOUTH_AFRICA_COMPLIANCE_BIBLE.pdf"

    binder = rmb_fnb.Binder(primary)
    binder.canvas.setTitle("KoreNation | South Africa Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("South Africa\nCompliance Bible", "RMB / FNB engagement / 10 September 2026", dark=True)
    binder.text("Companion reference to the RMB/FNB sovereign JV proposal and urgent payroll/credit-line letter", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / South African legal and regulatory reference", 48, 341, 12, GOLD, "Arial-Bold")
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(CHAPTERS)} regimes", 48, 400, 40, GOLD, "Georgia")
    binder.text("FICA, Banks Act/Twin Peaks, SARB/Exchange Control, FSCA/FAIS, PASA/NPS Act, Companies Act/King IV, POPIA, tax/PAYE/UIF, PRECCA/POCA, National Credit Act and Competition Act.", 48, 460, 13, WHITE, width=580)
    binder.text("Executive discussion draft / 10 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or undertake and identifies the applicable regulator or statute; none certifies a licence, registration, exemption or clearance already obtained.", 48, 714, 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    binder.text("Each chapter follows the same discipline used throughout the RMB/FNB proposal: state the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination - licensed or not, cleared or not, notifiable or not - to RMB/FNB's own compliance and legal functions and to Kore's own South African counsel. Nothing here is legal advice, a compliance certificate or a representation that any approval has been obtained.", 48, 177, 14)
    binder.table([("Chapter", "Regulator / Act")] + [(chapter["title"], chapter["statute"]) for chapter in CHAPTERS], [380, 374], 299, 10.5)
    binder.text("This bible was produced alongside RMB_FNB_KORE_EXECUTIVE_PROPOSAL.pdf and URGENT_PAYROLL_EXECUTIVE_REQUEST.pdf in the same folder; cross-references to 'the wider proposal' or 'the urgent letter' point to those two documents.", 48, 703, 11, FOREST)

    for chapter in CHAPTERS:
        binder.start(chapter["title"], "South Africa Compliance Bible")
        top = 179
        for heading, body in chapter["paragraphs"]:
            top = binder.text(heading, 48, top, 15, FOREST, "Arial-Bold") + 6
            top = binder.text(body, 48, top, 13, width=754) + 15
        binder.text("Statute / regulator: " + chapter["statute"] + ". Not legal advice; applicability is for RMB/FNB's and Kore's own compliance and legal functions.", 48, 771, 8, FOREST)

    binder.start("Source register", "Provenance and review")
    binder.text("Every statute cited above is a real, currently in-force South African Act or regulatory instrument named by its correct short title and number. This bible does not invent legislation, and it does not assert that any of the compliance steps it describes has already been completed.", 48, 177, 13)
    rows = [("Chapter", "Regulator / Act")]
    rows.extend((chapter["title"], chapter["statute"]) for chapter in CHAPTERS)
    binder.table(rows, [380, 374], 250, 10)
    binder.text("Prepared from owner instructions in this conversation, 10 September 2026, and the same source register as the wider RMB/FNB proposal (deliverables/rmb-fnb-jv/2026-09-10/BUILD_MANIFEST.json). No external legal opinion was obtained in producing this document.", 48, 700, 11)
    binder.canvas.save()

    editorial = OUT / "SOUTH_AFRICA_COMPLIANCE_BIBLE.md"
    lines = ["# South Africa Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026 / Companion to the RMB/FNB sovereign JV proposal", "",
             "Not legal advice. Each chapter states what Kore proposes to supply or undertake and identifies the applicable regulator or statute; none certifies a licence, registration, exemption or clearance already obtained.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "rmb_fnb.compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-sa-compliance-bible-20260910", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE", "chapters": len(CHAPTERS), "pages": binder.page,
                "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "SOUTH_AFRICA_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
