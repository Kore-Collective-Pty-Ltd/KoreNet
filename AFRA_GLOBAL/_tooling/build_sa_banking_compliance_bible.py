"""Local South Africa Banking Compliance Bible; no financial execution, no legal advice.

Standalone, publication-grade reference consolidating the South African legal
and regulatory regimes relevant to Kore Collective/KoreNation's proposed
banking relationships across all eleven South African banks this programme
has already prepared bespoke proposals for (RMB, FNB, Standard Bank, Absa,
Access Bank SA, Bidvest, Capitec, Capitec Business, Investec, Nedbank and
TymeBank), not RMB/FNB alone. Every chapter states what Kore proposes to
supply or how a proposed activity relates to a named, real, in-force statute
or regulator; none certifies that a licence, registration, exemption or
clearance has been obtained. Only each bank's own compliance and legal
functions, and Kore's own South African legal counsel, can make those
determinations. This is not legal advice.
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
OUT = REPO / "deliverables/sa-compliance-bible/2026-09-10"
WIDTH, HEIGHT = rmb_fnb.WIDTH, rmb_fnb.HEIGHT
NAVY, FOREST, GOLD, WHITE, INK, PAPER = rmb_fnb.NAVY, rmb_fnb.FOREST, rmb_fnb.GOLD, rmb_fnb.WHITE, rmb_fnb.INK, rmb_fnb.PAPER


def fit_label(text, size=12, font="Arial-Bold", max_width=290):
    """Truncate a diagram box label so it never wraps inside its fixed-height box."""
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    while text and pdfmetrics.stringWidth(text + "...", font, size) > max_width:
        text = text[:-1]
    return text.rstrip(", ") + "..."

# Real BICs, taken from each bank's own dated master sovereign proposal in
# deliverables/sa-bank-master-sovereign-proposals/2026-08-27/<bank>/ - not
# invented for this bible. Capitec Business shares Capitec's BIC (division,
# not a separate legal entity); RMB and FNB share FIRNZAJJ (both FirstRand
# Bank Limited divisions) - see the "shared BIC" note in the RMB/FNB chapter.
BANKS = [
    ("Absa Bank Limited", "ABSAZAJJ", "absa"),
    ("Access Bank South Africa Limited", "BATHZAJJ", "access-bank-sa"),
    ("Bidvest Bank Limited", "BIDBZAJJ", "bidvest"),
    ("Capitec Bank Limited", "CABLZAJJ", "capitec"),
    ("Capitec Bank Limited (Business division)", "CABLZAJJ", "capitec-business"),
    ("First National Bank (FirstRand Bank Limited division)", "FIRNZAJJ", "fnb"),
    ("Investec Bank Limited", "IVESZAJJ", "investec-private-bank"),
    ("Nedbank Limited", "NEDSZAJJ", "nedbank"),
    ("Rand Merchant Bank (FirstRand Bank Limited division)", "FIRNZAJJ", "rmb"),
    ("The Standard Bank of South Africa Limited", "SBZAZAJJ", "standard-bank"),
    ("TymeBank Limited", "CBZAZAJJ", "tymebank"),
]


def section(title, paragraphs, statute="", diagram=None):
    return {"title": title, "paragraphs": paragraphs, "statute": statute, "sources": statute,
            "diagram": ("layers", diagram) if diagram else None}


class Binder(rmb_fnb.Binder):
    def start(self, title, category="Executive proposal", dark=False):
        # inv.Binder.start() and rmb_fnb.Binder.start() each hardcode their own
        # footer text; reimplemented fully here rather than calling either and
        # drawing a second footer on top of it (which produced garbled text).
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
        self.canvas.setFillColor(HexColor(rmb_fnb.GREEN))
        self.canvas.rect(0, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.canvas.setFillColor(HexColor(GOLD))
        self.canvas.rect(WIDTH / 2, HEIGHT - 59, WIDTH / 2, 4, fill=1, stroke=0)
        self.text(category.upper(), 48, 82, 9, GOLD if dark else FOREST, "Arial-Bold")
        self.text(title, 48, 107, 30, WHITE if dark else NAVY, "Georgia", 754)
        self.canvas.setStrokeColor(HexColor(GOLD))
        self.canvas.line(48, 42, 802, 42)
        self.canvas.setFont("Arial", 8)
        self.canvas.setFillColor(HexColor(WHITE if dark else INK))
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 10 SEP 2026 / NOT ISSUED BY ANY OF THE ELEVEN BANKS")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)


CHAPTERS = [
    section("FICA: the Financial Intelligence Centre Act", [
        ("Accountable institutions and customer due diligence", "Each of the eleven banks in scope - Absa, Access Bank SA, Bidvest, Capitec, Capitec Business, FNB, Investec, Nedbank, RMB, Standard Bank and TymeBank - is an accountable institution under the Financial Intelligence Centre Act 38 of 2001 (FICA), obliged to identify and verify its customers, establish beneficial ownership, assess the purpose and nature of the relationship, and conduct ongoing due diligence proportionate to risk. Kore Collective (Pty) Ltd, registration 2020/118214/07, undertakes to supply the same core FICA pack to any of them: CIPC registration documents, its memorandum of incorporation, board resolutions, authorised-signatory mandates, beneficial-ownership declarations and source-of-funds information."),
        ("Why the pack cannot be one-size-fits-all", "FICA due diligence is bank-specific, not programme-wide: each bank's Risk Management and Compliance Programme sets its own risk rating, enhanced-due-diligence triggers and documentary thresholds, and Kore's existing relationship status differs materially by bank - FNB already has an internal, unconfirmed account record; RMB and every other bank in this list currently has no matching internal record at all. The FICA pack supplied to each bank must be assembled to that bank's own request, not assumed identical across all eleven."),
        ("What this undertaking is not", "Supplying documentation is not the same as satisfying FICA. Only each bank's own compliance function can determine whether its customer due diligence threshold is met, whether enhanced due diligence applies given the scale of amounts discussed elsewhere in this bible, and whether a suspicious-transaction report obligation arises from any aspect of the relationship. No chapter in this bible represents that FICA clearance has been given, applied for, or is assumed to be a formality at any of the eleven banks."),
        ("Record-keeping and reporting obligations", "FICA requires accountable institutions to keep identity, verification and transaction records for at least five years after a business relationship ends, and to report suspicious or unusual transactions and cash threshold transactions to the FIC through its goAML channel. Non-compliance can draw administrative sanctions - financial penalties and directives - from the FIC or the Prudential Authority, and in serious cases criminal liability. These are ongoing duties of whichever bank holds the account, applied to its own transaction data; this bible does not represent any of them as triggered or discharged."),
    ], "Financial Intelligence Centre Act 38 of 2001",
    ["Identify + verify customer", "Beneficial ownership", "Risk-based due diligence", "Suspicious-transaction reporting"]),
    section("The Banks Act and Twin Peaks", [
        ("Deposit-taking and the Banks Act", "Under the Banks Act 94 of 1990, only a registered bank may take deposits from the public in South Africa. All eleven banks in scope are registered banks (or, for RMB and FNB, divisions of a registered bank, FirstRand Bank Limited); Kore Collective, KoreNation and any proposed joint-venture entity discussed with any of them are not registered banks and do not take deposits. Any 'reserve bank', 'treasury' or 'vault' language used elsewhere in the wider AFRA-AID and kingdom-mandate materials describes a proposed operating concept only and confers no Banks Act status, deposit-taking permission or central-bank authority on Kore or any proposed JV, regardless of which of the eleven banks is the counterparty."),
        ("The Financial Sector Regulation Act and Twin Peaks", "The Financial Sector Regulation Act 9 of 2017 splits South African financial regulation into the Prudential Authority (housed within SARB, supervising the safety and soundness of every one of the eleven banks) and the Financial Sector Conduct Authority (supervising market conduct, covered in its own chapter below). Whether the counterparty is a large diversified bank such as Standard Bank or Nedbank, a specialist bank such as Investec or Bidvest, or a digital-first bank such as TymeBank or Capitec, the same Twin Peaks perimeter applies; only the specific prudential and conduct requirements differ by licence and business model."),
        ("Licence scope differs across the eleven", "Bank Act registration is not uniform in scope: some of the eleven hold a full banking licence covering retail, corporate and treasury activity; others (for example a digital or mutual bank) may hold a more limited authorisation. This bible does not assume every one of the eleven can offer every product discussed in Kore's proposals to them - RMB's institutional/treasury/FX focus, for example, is a different licensed activity set from TymeBank's digital retail focus - and that scope is each bank's own to confirm."),
        ("Cross-border and group supervision", "Where a bank's holding company or group extends beyond South Africa, as with several of the eleven, the Prudential Authority's supervision extends to consolidated group risk under the Banks Act's group-supervision provisions. A proposed JV or credit facility touching more than one jurisdiction may accordingly draw scrutiny at both the South African entity and its group level - a question this bible does not resolve for any specific bank."),
    ], "Banks Act 94 of 1990; Financial Sector Regulation Act 9 of 2017",
    ["Only a registered bank deposits", "Prudential Authority (SARB)", "Financial Sector Conduct Authority", "Licence scope differs by bank"]),
    section("SARB and Exchange Control", [
        ("The South African Reserve Bank's dual role", "SARB is both South Africa's central bank and, through the Prudential Authority described above, the prudential regulator of all eleven banks. Separately, SARB's Financial Surveillance Department administers the Exchange Control Regulations, which govern the movement of capital into and out of South Africa. Where kingdom assets, the ACE-related portfolio, strategic-partner capital or a proposed credit line involve funds or instruments outside South Africa, Exchange Control approval is a precondition that has not been obtained through any of the eleven banks and is not represented as obtained anywhere in this bible."),
        ("Authorised Dealer status varies by bank", "Exchange Control applications are typically made through an Authorised Dealer - in practice, a bank acting in that capacity - not directly by Kore to SARB. Authorised Dealer status, and the specific cross-border product set each bank offers under it, is not identical across the eleven banks in scope; this bible does not assume any specific bank will act as Authorised Dealer for any specific proposed flow. That is a request Kore makes to each bank individually, for that bank's own compliance function to accept, decline or condition."),
        ("Corporate allowances, not individual ones", "SARB's framework separates individual foreign capital allowances from corporate cross-border investment and loan approvals. A flow at the scale discussed in Kore's wider proposals falls to be assessed under the corporate/institutional framework, not an individual allowance, and typically needs a formal Authorised Dealer application supported by evidence of the transaction's nature and source of funds."),
        ("Reporting through the bank's own regulatory channel", "Cross-border transactions an Authorised Dealer processes are reported to SARB through the required balance-of-payments and exchange control reporting system. This is an operational duty of the bank acting as Authorised Dealer; it is not a clearance Kore can supply, complete or pre-arrange on any bank's behalf."),
    ], "Exchange Control Regulations, 1961, as amended; SARB Financial Surveillance Department",
    ["Central bank + Prudential Authority", "Financial Surveillance Department", "Authorised Dealer status varies", "No cross-border clearance assumed"]),
    section("The FSCA and the FAIS Act", [
        ("Market conduct and financial advisory licensing", "The Financial Sector Conduct Authority licenses and supervises financial advisory and intermediary services under the Financial Advisory and Intermediary Services Act 37 of 2002 (FAIS). The kingdom-mandate advisory relationship, treasury advice and investment-objective work described in Kore's wider proposals fall within this perimeter once they constitute financial advice or an intermediary service to an identified client, at whichever of the eleven banks such a mandate is eventually placed. Kore does not hold, and does not represent that it holds, an FSCA licence today."),
        ("Possible pathways, not a conclusion", "Two pathways are commonly available where a proposed advisory function is not itself licensed: operate only through an already-licensed FSCA entity (potentially an affiliate of whichever bank is the counterparty, under that bank's own supervision and controls), or pursue Kore's or the JV's own FSCA licence application before offering advice independently. Which pathway applies, and on what conditions, is for each bank's own compliance and legal team and Kore's own legal counsel to determine; this bible does not select one for them, and does not assume the same pathway suits every bank relationship."),
        ("The direction of travel toward COFI", "South Africa's conduct regime is moving toward a single Conduct of Financial Institutions framework intended eventually to consolidate FAIS and related sector laws under one licensing model. COFI has not yet fully replaced FAIS; any advisory arrangement in Kore's proposals should anticipate its licensing basis may need revisiting if COFI commences during the life of an agreement - a timing question this bible does not resolve."),
        ("Fit-and-proper requirements apply personally", "Anyone providing financial advice or intermediary services under a bank's or affiliate's FSCA licence must meet fit-and-proper requirements and can be debarred from the industry for specified conduct. This applies personally to any adviser Kore or a proposed JV puts forward under a bank-supervised mandate, independent of Kore's own corporate standing."),
    ], "Financial Advisory and Intermediary Services Act 37 of 2002",
    ["FSCA licenses market conduct", "Advice/intermediary perimeter", "No FSCA licence held today", "Pathway is bank/Kore's to choose"]),
    section("PASA and the National Payment System", [
        ("Settlement-system participation", "The Payments Association of South Africa (PASA) manages payment clearing house arrangements and settlement-system participation under the National Payment System Act 78 of 1998. RTGS and EFT access is ordinarily obtained through a PASA-participating bank; a non-bank customer such as Kore accesses those rails through whichever of the eleven banks holds the relevant account, not as a direct PASA participant in its own right."),
        ("An internal label is not a real-world status", "KoreNet's own technical configuration names an internal messaging-rail routing component `PASA` (and a corresponding `RTGS` label) - see config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml - for how payment messages are routed to banking connectors inside KoreNet's own systems, regardless of which bank the message is ultimately destined for. This is an internal routing name chosen for clarity; it is not PASA membership, clearing-house access or settlement-system participation at any of the eleven banks, and this bible does not let the coincidence of naming be read as if it were."),
        ("Payment streams are separately arranged", "Access to specific streams - RTGS, EFT credit, EFT debit, card - runs through separate PASA-recognised Payment Clearing House Agreements, each with its own participation criteria. A bank's own PASA participation does not mean every stream Kore's proposals assume, such as real-time low-value clearing, is automatically available through that bank to a non-bank corporate customer."),
        ("Settlement finality sits in SAMOS, not with Kore", "Interbank settlement finality for RTGS payments occurs in SAMOS, the SARB-operated real-time settlement system. Kore has no direct SAMOS access and relies entirely on its account-holding bank's settlement position, so any large or time-sensitive payment discussed in Kore's proposals depends on that bank's own liquidity and settlement arrangements, not on Kore's instruction alone."),
    ], "National Payment System Act 78 of 1998",
    ["PASA runs clearing/settlement", "Access via a participating bank", "KoreNet's own routing label 'PASA'", "Internal name, not real status"]),
    section("The Companies Act and King IV", [
        ("Companies Act 71 of 2008", "Kore Collective (Pty) Ltd's board resolution, memorandum of incorporation and signatory records, referenced under the FICA chapter above, are Companies Act instruments and are the same set supplied to every bank Kore approaches. Any proposed JV holding company discussed with a specific bank - such as the RMB/FNB-Kore Sovereign Financial Holdings working title used in Kore's proposal to FirstRand - does not exist as an incorporated entity today; it would need its own memorandum of incorporation, share structure and board resolutions before it can hold shares, open accounts or contract with any bank, and no such incorporation is represented as having occurred with any of the eleven."),
        ("King IV governance expectations", "The three-plus-three-plus-independent-chair board and reserved-matters design proposed in Kore's bank-specific JV discussions is offered for review against the King IV Report on Corporate Governance - a code of practice, not binding statute, but one every one of the eleven banks would reasonably expect a counterparty of this kind to follow. Conflicts, recusal and remuneration governance for any bank-side board nominees remain that specific bank's own internal King IV question, not one this bible can answer on any bank's behalf."),
        ("Beneficial ownership register", "The Companies Act's beneficial ownership amendments require a company to identify and record beneficial owners above the prescribed threshold and file this with CIPC. Kore Collective's own beneficial ownership disclosure, referenced under the FICA chapter, is the same underlying record required here, not a separate exercise; any proposed JV entity would carry its own filing obligation once incorporated."),
        ("The solvency and liquidity test for distributions", "Any dividend or distribution from a proposed JV entity would need to satisfy the Companies Act's solvency and liquidity test under section 4 before the board may approve it. This is a standing constraint on the commercial schedules discussed elsewhere in Kore's wider proposals, and this bible does not determine that any specific proposed distribution would pass it."),
    ], "Companies Act 71 of 2008; King IV Report on Corporate Governance",
    ["Kore Collective (Pty) Ltd instruments", "JV entity not yet incorporated", "King IV board expectations", "Bank-side King IV is bank's own"]),
    section("POPIA and payroll data", [
        ("Protection of Personal Information Act", "Payroll data for Kore's 315 employees, referenced in the urgent payroll letters addressed to specific banks, is personal information under the Protection of Personal Information Act 4 of 2013 (POPIA), and its processing - collection, storage, transmission to whichever bank ultimately runs the payroll, and retention - must be limited to those with a legitimate need for the payroll run, secured appropriately, and retained no longer than the payroll and statutory purposes require. No such data is included in this bible or in any of the bank-specific letters."),
        ("Cross-border data considerations", "Where payroll or kingdom-mandate data is processed or stored outside South Africa - relevant to the wider KoreNet architecture described elsewhere - POPIA's conditions for cross-border transfer of personal information apply and are not assumed to be satisfied by this bible; that assessment belongs to Kore's own data-protection function and, for any data a specific bank itself handles, to that bank's own POPIA compliance programme."),
        ("Information Officer and prior authorisation", "POPIA requires every responsible party - including a payroll processor - to register an Information Officer with the Information Regulator, and in some cases to obtain prior authorisation before processing special personal information. Kore's own POPIA compliance posture for payroll processing is a matter for its own Information Officer, not a status this bible certifies."),
        ("Data subject rights and breach notification", "POPIA gives the 315 employees referenced elsewhere the right to access, correct and object to processing of their personal information, and requires notifying the Information Regulator and affected data subjects where personal information may have reached an unauthorised person. No such breach is represented as having occurred; the duty would fall on whichever party, Kore or a processing bank, experiences one."),
    ], "Protection of Personal Information Act 4 of 2013",
    ["315 employees' payroll data", "Access limited to legitimate need", "Cross-border transfer conditions", "No data in this bible or letters"]),
    section("Tax, PAYE and UIF", [
        ("Income Tax Act and the Tax Administration Act", "Salaries described in Kore's urgent payroll letters attract employees' tax (PAYE) under the Income Tax Act 58 of 1962, administered and enforced through the Tax Administration Act 28 of 2011, regardless of which bank ultimately processes the payroll run. Kore proposes that whichever bank accepts the payroll relationship process PAYE remittances to SARS through that bank's own specified reference format and channel for third-party statutory payroll remittances, not a format Kore has assumed on SARS's behalf."),
        ("Unemployment Insurance Contributions Act", "UIF contributions for the same 315 employees are payable under the Unemployment Insurance Contributions Act 4 of 2002, alongside the separate Unemployment Insurance Act 63 of 2001 governing benefit entitlement. As with PAYE, Kore asks whichever bank is engaged to confirm the correct UIF payment channel and filing deadlines rather than building the payroll schedule to an assumption on Kore's side; SARS and the UIF Commissioner, not Kore or any bank, are the ultimate recipients of these amounts."),
        ("Skills Development Levy", "Employers with annual payroll above the prescribed threshold are also liable for the Skills Development Levy under the Skills Development Levies Act 9 of 1999, collected by SARS alongside PAYE. Kore's payroll obligations referenced elsewhere in this bible would ordinarily include this levy if the threshold is met; this bible does not perform that calculation."),
        ("Employer registration and monthly filings", "An employer must be registered with SARS for PAYE, UIF and SDL and must submit monthly EMP201 payment declarations plus a biannual EMP501 reconciliation. A payroll run processed through any of the eleven banks does not substitute for Kore's own SARS employer registration and filing obligations, which remain Kore's regardless of which bank moves the funds."),
    ], "Income Tax Act 58 of 1962; Tax Administration Act 28 of 2011; Unemployment Insurance Contributions Act 4 of 2002",
    ["PAYE via the Income Tax Act", "Tax Administration Act enforcement", "UIF Contributions Act", "Bank's own remittance channel"]),
    section("Anti-corruption law: PRECCA and POCA", [
        ("The government/SARB distribution line", "Kore's wider JV proposals include a proposed government/SARB commercial allocation line, wherever that schedule appears. That line is scrutinised, not assumed, under the Prevention and Combating of Corrupt Activities Act 12 of 2004 (PRECCA), which criminalises giving or offering any benefit to secure an improper advantage from a public official or public body. This bible does not represent that the line has a lawful basis, an identified proper public-sector recipient, or that it should be paid at any bank; it should be excluded from any schedule unless that bank's own compliance and legal review confirms both."),
        ("Proceeds of Organised Crime Act", "The Prevention of Organised Crime Act 121 of 1998 (POCA) criminalises money laundering and dealing in the proceeds of unlawful activity, and underpins the suspicious-transaction reporting obligations every one of the eleven banks carries as an accountable institution under FICA. Every source-of-funds question raised elsewhere in this bible - the FNB internal export figures, the ACE-related asset claims, strategic-partner capital - is relevant to each bank's own POCA-driven due diligence, not a question this bible resolves on any bank's behalf."),
        ("PRECCA also reaches private-sector corruption", "PRECCA is not limited to public-official corruption: its general corruption offence and specific private-sector provisions also criminalise corrupt conduct between private parties. Any inducement or improper benefit offered to secure a bank's cooperation on the schedules or facilities discussed in Kore's wider proposals would fall within scope, independent of the government/SARB line addressed above."),
        ("POCA's civil forfeiture exposure", "Beyond the money-laundering offences already noted, POCA's civil forfeiture provisions allow the state to restrain and ultimately forfeit property that is the proceeds of, or an instrumentality used in, a crime, without requiring a criminal conviction first. Any asset referenced in Kore's wider proposals whose provenance cannot be evidenced carries this exposure independently of whether a criminal charge is ever brought."),
    ], "Prevention and Combating of Corrupt Activities Act 12 of 2004; Prevention of Organised Crime Act 121 of 1998",
    ["Government/SARB line scrutinised", "PRECCA improper-advantage test", "POCA proceeds-of-crime offence", "Underpins FICA STR duty"]),
    section("The National Credit Act and the Competition Act", [
        ("National Credit Act 34 of 2005", "Any drawdown facility a bank agrees under the 115%-of-D formula used across Kore's bank-specific proposals is a credit agreement. Its coverage under the National Credit Act depends on the borrowing entity and facility size: large-agreement and juristic-person thresholds can exclude a facility of this kind from certain NCA requirements, but that exclusion is each bank's own determination, not one this bible assumes. No representation is made that any proposed facility, at any of the eleven banks, has been assessed against the NCA's affordability, disclosure or registration requirements."),
        ("Competition Act 89 of 1998", "A joint venture between Kore Collective/KoreNation and any of the eleven banks may constitute a notifiable merger under the Competition Act, depending on the parties' combined turnover/asset thresholds and the nature of control the JV structure creates. This bible does not represent that a Competition Commission filing has been made, has been assessed as unnecessary, or is a formality for any bank; that determination sits with each bank's and Kore's own competition-law advisers before any specific JV structure is finalised."),
        ("The NCA's affordability assessment", "Where the NCA applies, the credit provider must conduct an affordability assessment before extending credit, considering the borrower's repayment history and financial means. This bible does not represent that such an assessment has been performed for any facility discussed in Kore's wider proposals; it remains the lending bank's own statutory obligation, not a step Kore can waive by agreement."),
        ("Merger notification timelines", "Where a proposed JV structure meets the Competition Act's notifiable-merger thresholds, the parties must notify the Competition Commission before implementation and may not implement the transaction until approval, or the applicable waiting period, has passed. Implementing a notifiable merger without clearance is itself an offence, independent of whether the underlying transaction is otherwise lawful."),
    ], "National Credit Act 34 of 2005; Competition Act 89 of 1998",
    ["NCA: is the drawdown a credit agreement?", "Large-agreement thresholds may exclude", "Competition Act merger-control test", "Neither assessment made here"]),
    section("The Currency and Exchanges Act", [
        ("The enabling Act behind Exchange Control", "The Exchange Control Regulations cited in the SARB chapter above are made under the Currency and Exchanges Act 9 of 1933, the enabling statute that gives SARB's Financial Surveillance Department its authority over cross-border capital movement. Citing the Regulations without their parent Act understates how long-standing and structurally embedded this control regime is; it is not a recent or discretionary administrative practice, and it applies to every one of the eleven banks and to Kore equally, regardless of which bank is asked to process a specific cross-border flow."),
        ("Criminal, not only administrative, consequences", "Contravention of the Currency and Exchanges Act or the Regulations made under it can carry criminal penalties, not merely a declined transaction or a compliance query. This bible does not represent that any flow discussed in Kore's wider proposals - kingdom assets, the ACE-related portfolio, strategic-partner capital - has been assessed against this Act; that assessment must occur before, not after, any of the eleven banks is asked to process such a flow."),
        ("The loop-structure restriction", "SARB's Exchange Control framework has historically restricted South African residents from holding an interest in an offshore structure that in turn holds South African assets - a 'loop structure' - without specific approval. Any cross-border JV or holding structure in Kore's wider proposals involving a South African resident party and an offshore vehicle would need to be assessed against this restriction, a review this bible does not perform."),
        ("Blocked and non-resident accounts", "Certain restricted funds may be required to sit in a blocked Rand account or a designated non-resident account pending SARB approval for release or repatriation. Whether any asset referenced elsewhere in Kore's wider proposals is subject to such a restriction is a question for the holding bank's own Exchange Control desk, not one this bible answers."),
    ], "Currency and Exchanges Act 9 of 1933",
    ["Enabling Act for Exchange Control", "Applies to all eleven banks equally", "Criminal, not only administrative", "No flow assessed against it here"]),
    section("AML/CFT posture: the FIC Amendment Act and FATF", [
        ("The FIC Amendment Act 2017 and risk-based supervision", "The Financial Intelligence Centre Amendment Act 1 of 2017 moved South Africa's AML/CFT regime toward risk-based supervision, requiring accountable institutions - every one of the eleven banks - to apply due diligence proportionate to assessed risk rather than a fixed checklist, and empowering the FIC and sector supervisors (including the Prudential Authority and FSCA) to issue directives and impose administrative sanctions. This is the same legal foundation as the FICA chapter above; it is repeated here because South Africa's broader AML/CFT posture, not just one bank's onboarding form, is what any of the eleven banks will weigh against the scale of amounts discussed in Kore's proposals."),
        ("FATF status is a fact to verify, not one this bible asserts", "South Africa was placed on the Financial Action Task Force's increased-monitoring ('grey') list in February 2023 following a mutual evaluation that identified strategic AML/CFT deficiencies, prompting the FIC Amendment Act 2022 and related legislative reforms as part of an action plan. Whether South Africa remains grey-listed, has exited the list, or sits at some other stage of that action plan as at the date a reader relies on this bible is a fact that changes over time and must be checked against FATF's own current public statements (fatf-gafi.org) and the FIC's own guidance, not assumed from this paragraph. Grey-list status, current or historical, is directly relevant to how conservatively any of the eleven banks will treat large or cross-border amounts in Kore's proposals."),
        ("Targeted financial sanctions screening", "The FIC Amendment Act also requires accountable institutions to screen customers and transactions against targeted financial sanctions lists, including United Nations Security Council designations, and to freeze and report any linked property without delay. This screening applies to Kore's own counterparties and any proposed JV partners at whichever bank conducts it, independent of Kore's own representations about them."),
        ("Administrative sanctions and directives", "The FIC and the Prudential Authority may issue administrative sanctions - financial penalties, directives and, in serious cases, restriction of accountable-institution status - for FICA/FIC Amendment Act non-compliance. This bible does not represent that any of the eleven banks or Kore has been the subject of such a sanction or directive."),
    ], "Financial Intelligence Centre Amendment Act 1 of 2017; FATF mutual evaluation and action-plan status (verify current status independently)",
    ["Risk-based AML/CFT supervision", "FATF grey-list, Feb 2023 onward", "Status changes - verify at fatf-gafi.org", "Shapes bank caution on scale"]),
    section("Labour law and the overdue payroll", [
        ("Basic Conditions of Employment Act 75 of 1997", "The urgent payroll letters addressed to specific banks describe salary payments that are several months overdue for Kore's 315 employees. The Basic Conditions of Employment Act sets minimum standards for the timing and particulars of remuneration; late payment of wages is a matter the Act, and the Department of Employment and Labour's enforcement mechanisms, treat as a compliance failure by the employer, not a banking question. Resolving the payroll relationship with any of the eleven banks addresses the payment channel; it does not itself cure Kore's own BCEA exposure for the period the payroll was already overdue before that bank was approached."),
        ("Labour Relations Act 66 of 1995 and employee remedies", "Employees owed overdue wages may have remedies under the Labour Relations Act, including referral to the CCMA (Commission for Conciliation, Mediation and Arbitration) or, in some circumstances, constructive dismissal claims founded on non-payment of remuneration. This bible does not represent that any such referral has occurred, is threatened, or is resolved by the payroll run described in Kore's urgent letters; it notes the exposure so that whichever bank ultimately processes the payroll understands the letters describe remedying an existing legal shortfall, not a routine, on-time payroll cycle."),
        ("Interest on late payment and the minimum wage floor", "Unpaid or late wages can attract mora interest under the common law, and any eventual payment must still meet National Minimum Wage Act 9 of 2018 thresholds for the periods concerned. Resolving the payroll relationship with a bank corrects the payment channel going forward; it does not itself quantify or discharge any interest or shortfall already accrued."),
        ("Employment equity reporting is a separate obligation", "Independent of the overdue payroll, an employer of Kore's stated size is a designated employer under the Employment Equity Act 55 of 1998 and carries its own annual reporting obligation to the Department of Employment and Labour. This is unrelated to which bank processes payroll and is noted only because it is part of the same employer's statutory footprint."),
    ], "Basic Conditions of Employment Act 75 of 1997; Labour Relations Act 66 of 1995",
    ["Months-overdue payroll, per the letters", "BCEA: employer's own exposure", "LRA: CCMA / constructive dismissal", "Banking channel doesn't cure it"]),
    section("The Financial Markets Act and instruments", [
        ("Securities services and market infrastructure", "The Financial Markets Act 19 of 2012 regulates securities exchanges, central securities depositories, clearing houses and trade repositories, and governs who may provide securities services in South Africa. The corporate NCDs and other instruments discussed in Kore's wider JV proposals - and the question of whether any of the eleven banks might issue, hold or recognise such an instrument on its own balance sheet - fall to be assessed against this Act's perimeter, in addition to the Companies Act and FAIS considerations covered in earlier chapters; a document naming a bank does not itself create a regulated security or a balance-sheet liability for that bank."),
        ("Market abuse provisions apply regardless of counterparty", "The Financial Markets Act's market-abuse provisions - insider trading and market manipulation - apply to conduct in relation to any listed or regulated instrument regardless of which of the eleven banks is involved or how a proposal describes an instrument's status. This bible does not represent that any instrument discussed elsewhere in Kore's materials is listed, regulated, or has been assessed against these provisions."),
        ("Central Securities Depository Participant status", "Holding or transferring a dematerialised security in South Africa ordinarily requires acting through a Central Securities Depository Participant, typically a bank or licensed custodian. Any NCD or similar instrument in Kore's wider proposals intended to be held in dematerialised form would need a CSDP relationship, which this bible does not represent as arranged with any of the eleven banks."),
        ("OTC derivative reporting", "Where any proposed instrument or hedging arrangement constitutes an over-the-counter derivative, South Africa's OTC derivatives reporting framework under the Financial Markets Act requires trade reporting to a licensed trade repository. This bible does not represent that any such instrument has been structured, reported, or assessed against this requirement."),
    ], "Financial Markets Act 19 of 2012",
    ["Securities services perimeter", "NCDs/instruments assessed against it", "A document ≠ a regulated security", "Market-abuse rules apply regardless"]),
    section("Directors' duties under the Companies Act", [
        ("Sections 76 and 77: standards of conduct and personal liability", "The Companies Act's directors'-duties provisions (principally sections 76 and 77) require a director to act in good faith, for a proper purpose, and with the degree of care, skill and diligence reasonably expected of someone in that position, and expose a director to personal liability for breach. This is directly relevant to the board structure proposed in Kore's wider JV materials - the three-plus-three-plus-independent-chair design discussed with FirstRand and referenced elsewhere - because any nominee, whether from Kore or from a specific bank, takes on these statutory duties personally once appointed, not merely a seat at a negotiating table."),
        ("This bible does not pre-clear any nominee", "Kore does not represent that any proposed director nominee, from Kore's side or any bank's side, has been assessed for fitness, conflicts, or capacity to discharge these statutory duties; that assessment belongs to the proposed JV's own incorporation process and to each nominating party's own governance function, once a specific JV entity and board are actually being formed with a specific bank."),
        ("The business judgement rule is not a shield", "Section 76(4) gives a director some protection where a decision was informed, made in good faith, for a proper purpose and reasonably believed to serve the company's best interests. It does not immunise a director who approves a facility or JV structure without adequate information, and this bible does not represent any board decision in Kore's wider proposals as meeting this standard."),
        ("Reckless trading and delinquency", "Section 22 prohibits reckless, grossly negligent or fraudulent trading, and section 162 lets a court declare a director delinquent for serious breaches. A proposed JV board approving a facility or distribution described elsewhere in Kore's materials while insolvent, or without a reasonable basis for solvency, would engage these provisions independently of any other question addressed in this bible."),
    ], "Companies Act 71 of 2008, ss 76-77",
    ["Good faith, proper purpose, care/skill", "Personal liability for breach", "Applies to any nominee, any side", "No nominee pre-cleared here"]),
    section("Published licence directories and their limits", [
        ("AFRA's public directory as a worked example", "AFRA Global operates a public service surface at afra.korenet.cloud, including a published directory at afra.korenet.cloud/directory.html that lists licence and registration information supplied by the programme. This bible cites that directory as a worked example of the transparency practice a central bank or financial regulator's own published licence register performs for regulated entities - a public, checkable list of what is claimed to be licensed, by whom, and under what reference. It is not offered as, and does not become, a substitute for a bank's own regulator-facing licence verification, and afra.korenet.cloud is not a central bank; its Commonwealth Reserve Bank / treasury-holding language elsewhere in this programme's materials remains a proposed operating concept, not a statutory monetary authority, as stated throughout this bible."),
        ("Reading any published directory, including this one's sources", "Publication on a website - AFRA's or a regulator's - is a starting point for verification, not the end of it: a reader should still confirm the licence number or reference against the issuing regulator's own register (for South Africa, principally SARB's Prudential Authority register, the FSCA's register of licensed financial services providers, and PASA's list of settlement participants), check the effective and expiry dates, and treat a directory entry that cannot be independently confirmed as unresolved rather than as evidence of licensed status. The same discipline applies to every claim in this bible: a named statute is a real, in-force law; whether Kore or any bank has satisfied it is a separate question this bible leaves open."),
        ("What a directory entry can and cannot prove", "A published directory entry can establish that an institution has made a public claim to hold a particular licence or registration reference. It cannot, by itself, establish that the licence is current, was validly issued, has not been suspended, or covers the specific activity in question - each of those requires checking the issuing regulator's own register, not the directory alone."),
        ("Why AFRA's directory does not answer this bible's questions", "Nothing published at afra.korenet.cloud/directory.html licenses Kore, KoreNation or any proposed JV to conduct banking, payments, financial advisory or credit business in South Africa. Those permissions, where required, would need to come from SARB, the FSCA, PASA or the relevant regulator directly, following the statutory process described in the earlier chapters of this bible, not from publication on Kore's own site."),
    ], "afra.korenet.cloud/directory.html (Kore/AFRA's own published directory, not a regulator); SARB Prudential Authority, FSCA and PASA registers (the actual regulator sources)",
    ["AFRA's directory as a worked example", "Not itself a central bank", "Publication starts verification", "Check the regulator's own register"]),
]


def divider(binder, part_label, title, body):
    binder.start(title, part_label, dark=True)
    binder.text(body, 48, 233, 16, WHITE, width=700)
    binder.canvas.setStrokeColor(HexColor(GOLD))
    binder.canvas.setLineWidth(2)
    binder.canvas.line(48, HEIGHT - 320, 802, HEIGHT - 320)


def render_chapter(binder, chapter):
    # Each chapter now carries 4 (heading, body) pairs, not 2 - inherited
    # Binder.chapter() overflows a single page at that depth, so split
    # 2 + 2 across a page and a continuation page instead.
    footer = ("Source basis: " + chapter["sources"] +
              " / see source register. Proposed terms are not bank acceptance.")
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


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    primary = OUT / "SOUTH_AFRICA_BANKING_COMPLIANCE_BIBLE.pdf"

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | South Africa Banking Compliance Bible | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")

    binder.start("South Africa\nBanking Compliance Bible", "All eleven South African bank relationships / 10 September 2026", dark=True)
    binder.text("FICA, Banks Act/Twin Peaks, SARB, FSCA, PASA, Companies Act/King IV, POPIA, tax, PRECCA/POCA, NCA and Competition Act", 48, 233, 15, GOLD, "Georgia", 700)
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / South African legal and regulatory reference, across all eleven bank relationships", 48, 341, 12, GOLD, "Arial-Bold", 700)
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text(f"{len(BANKS)} banks / {len(CHAPTERS)} regimes", 48, 400, 36, GOLD, "Georgia")
    binder.text("Absa, Access Bank SA, Bidvest, Capitec, Capitec Business, FNB, Investec, Nedbank, RMB, Standard Bank and TymeBank - the same statutes and regulators apply to each; only bank-specific facts differ.", 48, 460, 13, WHITE, width=580)
    parts_top = binder.diagram([fit_label(label) for label in (
        "Part One: who regulates the relationship", "Part Two: governance and data",
        "Part Three: money, tax, enforcement", "Part Four: exchange, AML, labour, markets",
        "Part Five: directories and verification")], top=520, kind="layers")
    binder.text("Executive discussion draft / 10 September 2026\nNot legal advice. Each chapter states what Kore proposes to supply or undertake and identifies the applicable regulator or statute; none certifies a licence, registration, exemption or clearance already obtained, at any of the eleven banks.", 48, max(parts_top + 30, 714), 11, WHITE)

    binder.start("How to use this bible", "Reader's guide")
    top = binder.text("This bible generalises the compliance chapters first written for the RMB/FNB sovereign JV proposal to all eleven South African banks Kore Collective has already prepared a bespoke master sovereign proposal for. Each chapter follows the same discipline: state the real statute and regulator, state what Kore proposes to supply or how a proposed activity relates to it, and leave the actual applicability determination - licensed or not, cleared or not, notifiable or not - to each bank's own compliance and legal functions and to Kore's own South African counsel. Nothing here is legal advice, a compliance certificate, or a representation that any approval has been obtained at any bank.", 48, 177, 12, width=754) + 18
    top = binder.table([("Bank", "BIC", "Proposal folder (27 Aug 2026)")] +
                 [(name, bic, slug + "/") for name, bic, slug in BANKS],
                 [370, 90, 294], top, 9.5) + 16
    binder.text("BICs and folder names are taken from each bank's own dated proposal in deliverables/sa-bank-master-sovereign-proposals/2026-08-27/<folder>/, not invented for this bible. RMB and FNB share FIRNZAJJ as FirstRand Bank Limited divisions; Capitec and Capitec Business share CABLZAJJ as one legal entity's divisions - both flagged in their own chapters above as requiring separated treatment, not a combined balance or corridor.", 48, top, 9.5, width=754)

    divider(binder, "PART ONE", "Who regulates a South\nAfrican bank relationship",
            "FICA, the Banks Act and Twin Peaks, SARB and Exchange Control, the FSCA/FAIS Act, and PASA/the National Payment System Act - the regulators and statutes that apply before any account, mandate or payment exists.")
    for chapter in CHAPTERS[:5]:
        render_chapter(binder, chapter)

    divider(binder, "PART TWO", "Corporate law,\ngovernance and data",
            "The Companies Act and King IV for how the counterparty entities and any proposed JV are structured and governed, and POPIA for how payroll and kingdom-mandate data already discussed in Kore's bank-specific letters is handled.")
    for chapter in CHAPTERS[5:7]:
        render_chapter(binder, chapter)

    divider(binder, "PART THREE", "Money, tax\nand enforcement",
            "PAYE, UIF and SARS filing for the payroll already requested at specific banks; PRECCA and POCA scrutiny of any distribution schedule; and the National Credit Act and Competition Act questions a credit facility or JV structure raises at any of the eleven banks.")
    for chapter in CHAPTERS[7:10]:
        render_chapter(binder, chapter)

    divider(binder, "PART FOUR", "Deeper obligations:\nexchange, AML, labour, markets",
            "The Currency and Exchanges Act behind SARB's Exchange Control powers, South Africa's FIC Amendment Act/FATF AML-CFT posture, labour law consequences of the overdue payroll, the Financial Markets Act perimeter around instruments, and directors' personal duties under the proposed JV board.")
    for chapter in CHAPTERS[10:15]:
        render_chapter(binder, chapter)

    divider(binder, "PART FIVE", "Published directories\nand verification",
            "What a published licence directory - AFRA's own, or a regulator's - can and cannot establish, and where to check a claim independently before relying on it.")
    render_chapter(binder, CHAPTERS[15])

    binder.start("Regulator and authority directory", "Where to verify every claim in this bible independently")
    top = binder.text("This bible names statutes and regulators; it does not itself constitute verification. The table below lists the actual South African authorities relevant to the chapters above, for a reader - or a bank's own compliance function - to check independently rather than rely on this bible's description of what each requires.", 48, 177, 12, width=754) + 18
    binder.table([("Authority", "Relevant to", "Public reference"),
                  ("South African Reserve Bank (SARB)", "Prudential Authority, Exchange Control", "resbank.co.za"),
                  ("Financial Sector Conduct Authority (FSCA)", "Market conduct, FAIS licensing", "fsca.co.za"),
                  ("Financial Intelligence Centre (FIC)", "FICA, AML/CFT directives", "fic.gov.za"),
                  ("Payments Association of South Africa (PASA)", "Settlement-system participation", "pasa.org.za"),
                  ("Information Regulator (South Africa)", "POPIA", "inforegulator.org.za"),
                  ("Companies and Intellectual Property Commission (CIPC)", "Companies Act registration", "cipc.co.za"),
                  ("Competition Commission South Africa", "Competition Act merger control", "compcom.co.za"),
                  ("South African Revenue Service (SARS)", "PAYE, Income Tax Act, Tax Administration Act", "sars.gov.za"),
                  ("Department of Employment and Labour", "BCEA enforcement", "labour.gov.za"),
                  ("Commission for Conciliation, Mediation and Arbitration (CCMA)", "Labour Relations Act referrals", "ccma.org.za"),
                  ("Financial Action Task Force (FATF)", "Grey-list / action-plan status", "fatf-gafi.org")], [280, 262, 212], top, 9)

    binder.start("Source register", "Provenance and review")
    top = binder.text("Every statute cited above is a real, currently in-force South African Act or regulatory instrument named by its correct short title and number. Every bank name and BIC is taken from that bank's own dated master sovereign proposal. This bible does not invent legislation, does not invent a bank's regulatory status, and does not assert that any of the compliance steps it describes has already been completed at any of the eleven banks.", 48, 177, 12, width=754) + 18
    half = (len(CHAPTERS) + 1) // 2
    top = binder.table([("Chapter", "Regulator / Act")] +
                 [(chapter["title"], chapter["statute"]) for chapter in CHAPTERS[:half]], [300, 454], top, 8.5)
    binder.start("Source register (continued)", "Provenance and review")
    top = binder.table([("Chapter", "Regulator / Act")] +
                 [(chapter["title"], chapter["statute"]) for chapter in CHAPTERS[half:]], [300, 454], 177, 8.5) + 16
    binder.text("Prepared from owner instructions in this conversation, 10 September 2026, generalising the RMB/FNB compliance chapters in deliverables/rmb-fnb-jv/2026-09-10/RMB_FNB_KORE_EXECUTIVE_PROPOSAL.pdf to all eleven banks in deliverables/sa-bank-master-sovereign-proposals/2026-08-27/. No external legal opinion was obtained in producing this document.", 48, top, 9.5)
    binder.canvas.save()


    editorial = OUT / "SOUTH_AFRICA_BANKING_COMPLIANCE_BIBLE.md"
    lines = ["# South Africa Banking Compliance Bible", "", "Kore Collective / KoreNation Sovereign Banking", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026 / Covers all eleven South African bank relationships", "",
             "Not legal advice. Each chapter states what Kore proposes to supply or undertake and identifies the applicable regulator or statute; none certifies a licence, registration, exemption or clearance already obtained, at any bank.", "",
             "## Banks in scope", ""]
    lines.append("| Bank | BIC | Master sovereign proposal |")
    lines.append("|---|---|---|")
    for name, bic, slug in BANKS:
        lines.append(f"| {name} | `{bic}` | deliverables/sa-bank-master-sovereign-proposals/2026-08-27/{slug}/ |")
    lines.append("")
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Statute / regulator: " + chapter["statute"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    manifest = {"eventType": "sa_compliance_bible.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-sa-banking-compliance-bible-20260910", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / ALL ELEVEN SA BANKS",
                "banks": [{"name": name, "bic": bic, "proposalSlug": slug} for name, bic, slug in BANKS],
                "chapters": len(CHAPTERS), "pages": binder.page, "statutes": [chapter["statute"] for chapter in CHAPTERS],
                "outputs": {path.name: rmb_fnb.inv.source_record(path) for path in [primary, editorial]}}
    (OUT / "SOUTH_AFRICA_BANKING_COMPLIANCE_BIBLE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": binder.page, "chapters": len(CHAPTERS), "banks": len(BANKS), "primary": str(primary), "editorial": str(editorial)}))


if __name__ == "__main__":
    build()
