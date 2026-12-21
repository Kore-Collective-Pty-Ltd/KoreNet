"""Local, source-linked RMB/FNB executive proposal; no financial execution.

Same sovereign asset-management JV proposal prepared for Investec
(build_investec_jv_binder.py), re-addressed to Rand Merchant Bank (RMB) and
First National Bank (FNB) - both divisions of FirstRand Bank Limited, sharing
BIC FIRNZAJJ - and tailored to their own already-documented trigger points
from the 27 August 2026 master sovereign proposals, rather than reusing
Investec's US$10m/US$500m urgent-liquidity narrative, which was specific to
that conversation and has no evidenced counterpart for RMB/FNB.
"""

from __future__ import annotations

import copy
import html
import json
import re
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pymupdf
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

import brand
import build_investec_jv_binder as inv

REPO = inv.REPO
OUT = REPO / "deliverables/rmb-fnb-jv/2026-09-10"
WIDTH, HEIGHT, MARGIN = inv.WIDTH, inv.HEIGHT, inv.MARGIN
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = inv.NAVY, inv.GREEN, inv.FOREST, inv.GOLD, inv.INK, inv.WHITE, inv.PAPER
BRAND_ASSETS = inv.BRAND_ASSETS

SOURCES = dict(inv.SOURCES)
SOURCES["P"] = "deliverables/sa-bank-master-sovereign-proposals/2026-08-27/rmb/KORENATION_RMB_MASTER_SOVEREIGN_PROPOSAL_20260827.md"
SOURCES["Q"] = "deliverables/sa-bank-master-sovereign-proposals/2026-08-27/fnb/KORENATION_FNB_MASTER_SOVEREIGN_PROPOSAL_20260827.md"
SOURCES["U"] = "Owner instructions in this conversation, 10 September 2026, requesting the Investec sovereign JV proposal re-addressed to RMB/FNB; not independently authenticated RMB or FNB correspondence."

# Ownership shares against F (the RMB/FNB proposals' own operational-funding base), replacing
# the Investec-specific 8-way split against B. RMB and FNB each proposed 15%+15% independently
# on 27 August 2026; this JV binder keeps that split rather than importing Investec's schedule.
ALLOCATIONS = [("RMB / FNB (Bank)", 15), ("Kore Collective", 15)]


def rebrand(text: str) -> str:
    """Retarget Investec-specific institutional language to RMB/FNB, leaving
    every disclaiming/hedging clause and every numeric fact untouched."""
    text = re.sub(r"\bInvestec's\b", "RMB/FNB's", text)
    text = re.sub(r"\bInvestec\b", "RMB/FNB", text)
    return text


def carry(titles):
    """Deep-copy named chapters unchanged in structure from the Investec binder,
    retargeting only institution references. Used only for chapters whose
    substance (governance, four divisions, KoreNation/AFRA-AID, kingdom
    mandates, ACE assets, instruments, risk, term sheet) does not depend on
    which bank is being addressed."""
    by_title = {chapter["title"]: chapter for chapter in inv.CHAPTERS}
    out = []
    for title in titles:
        chapter = copy.deepcopy(by_title[title])
        chapter["paragraphs"] = [(rebrand(h), rebrand(b)) for h, b in chapter["paragraphs"]]
        if chapter["diagram"]:
            kind, labels = chapter["diagram"]
            chapter["diagram"] = (kind, [rebrand(label) for label in labels])
        out.append(chapter)
    return out


def section(title, paragraphs, sources="U", diagram=None):
    return {"title": title, "paragraphs": paragraphs, "sources": sources, "diagram": diagram}


CHAPTERS = [
    section("The executive decision", [
        ("A strategic partnership, addressed to one banking group's two divisions",
         "Kore Collective and KoreNation Sovereign Banking propose a majority-Kore joint venture with FirstRand Bank Limited, engaging Rand Merchant Bank (RMB, institutional and investment banking) and First National Bank (FNB, corporate and enterprise banking) as the two operating counterparts under a single strategic instrument. The commercial proposition is to evaluate a connected institutional platform, not to treat a sovereign description as a substitute for licensing, or to assume either division's permissions automatically extend to a new entity."),
        ("Why one proposal, two banks", "RMB and FNB are both FirstRand Bank Limited divisions and share the same BIC, FIRNZAJJ. Kore Collective already holds a proposed, partly evidenced relationship with FNB and a separately proposed, presently unevidenced relationship with RMB. Treating them as one JV counterpart under FirstRand, with two clearly separated operating corridors, avoids duplicated commercial terms while respecting that RMB and FNB are different businesses with different products, connectors and account records."),
        ("The decision we ask RMB/FNB to make", "Appoint an executive sponsor and bank-operational lead for each division; confirm which FirstRand legal entity contracts for which service; establish the secure evidence exchange; and sponsor a joint commercial, regulatory and technical feasibility workstream covering both the RMB and FNB trigger points set out below. No FirstRand, RMB or FNB acceptance, bank-confirmed balance, mandate from a kingdom, regulatory approval or release is represented by this document.")
    ], "U P Q"),
    section("Trigger points: RMB and FNB, side by side", [
        ("Same BIC, two different starting positions", "RMB and FNB share BIC FIRNZAJJ, but the two 27 August 2026 master sovereign proposals record materially different starting evidence. FNB has an internal, KoreNet-side account export naming specific ZAR balances against identifiers such as `FNB-OPS-ZAR-001`, `FNB-SETTLE-EFT-001` and `FNB-TREAS-ZAR-LIQUIDITY`, each flagged internally as reconciled - a flag that does not itself prove reconciliation against an FNB-issued statement. RMB's proposal instead records, verbatim, that 'No bank-matching row was found in the 26 August internal nostro/vostro export' - a clean slate, not a smaller balance. Any JV evidence workstream must treat these as two separate reconciliation problems, not one shared account position."),
        ("A shared BIC does not mean a shared corridor", "RMB's own proposal already states the requirement plainly: a dedicated logical corridor is needed for RMB despite the shared FIRNZAJJ BIC with FNB. In practice this means separate connector code, separate credentials, separate allowlisted egress and separate reconciliation, even where a payment message ultimately carries the same bank BIC. Collapsing RMB and FNB into a single technical integration because of the shared BIC would misattribute transactions between an institutional-banking counterparty and a retail/enterprise-banking counterparty."),
        ("Connectivity readiness is asymmetric", "FNB's proposal names a working integration target: connector `korenet_infrastructure/banking_rails/fnb_connector.py`, proposed edge `fnb.edge.korenet.cloud`, a verified dedicated Azure static IP (`20.87.27.19`, attachment and allowlisting still to be confirmed by the Bank), and named OAuth/API base endpoints. RMB's proposal records no approved connector path, no confirmed API base and no confirmed OAuth endpoint - only the same shared UAT egress IP pool and the same Entra tenant as a starting point. FNB is further along a real integration path than RMB; the JV workstream should reflect that rather than assume parity.")
    ], "P Q", ("layers", ["FNB: internal records exist", "RMB: no matching record", "Shared BIC, separate corridors", "FNB ahead on connectivity"])),
    section("The funding model already on the table", [
        ("F, not B: the model already proposed to both banks", "Unlike the Investec discussion, which used an illustrative available principal B of US$500 million, the RMB and FNB proposals of 27 August 2026 already define their own base: F, the operational amount Kore Collective proposes to keep available at each bank. Both proposals independently state the same structure - 15% of F as a proposed Bank commercial allocation, 15% of F as a proposed Kore allocation, for a total initial funding of 130% of F. This JV binder adopts that existing model rather than importing the Investec allocation schedule, because F is what RMB and FNB have already been asked to review."),
        ("Two banks, two values of F", "F is set per bank, per currency and per account scope; it is not one combined FirstRand-wide number unless FirstRand, RMB and FNB expressly agree to treat it that way. No benefit - Bank allocation, Kore allocation, treasury placement, card issuance or vault-subledger use - activates until the relevant bank issues authenticated MT940 or camt.053 evidence and the position reconciles exactly to that bank's own F. FNB's internal export and RMB's absence of a matching record both remain internal KoreNet-side figures until each bank returns its own statement."),
        ("Optional drawdown, same formula both proposals already state", "Each bank may separately evaluate a documented drawdown facility for its own operational purposes. If a flat 15% cost is agreed on a drawdown D, the illustrative repayment on that formula is 115% of D, exactly as both the RMB and FNB proposals already record. The definitive facility for either bank must state pricing basis, tenor, repayment, security, priority, set-off, prudential, accounting and tax treatment; this proposal grants no drawdown authority to either bank or to Kore.")
    ], "P Q", ("waterfall", ["F / operational base", "115%-130% pool per bank", "15% Bank + 15% Kore", "Activates only on bank statement"])),
    section("Bank evidence before engagement", [
        ("The same non-negotiable opening condition, applied per bank", "FNB and RMB must each issue camt.053 or MT940 evidence for the agreed account scope at the start of substantive engagement, exactly as separately requested in each bank's 27 August 2026 proposal. NDA, account identification and secure delivery arrangements may precede that exchange. Each statement must identify the issuing FirstRand entity/division, account holder, currency, reporting period, balances and relevant entries, delivered through a bank-controlled channel; a forwarded PDF or internal certificate is not sufficient for either bank."),
        ("FNB's internal figures are not FNB's confirmation", "The ZAR balances recorded against FNB account identifiers in Kore's internal export - including the two entries exceeding ZAR 500 billion and ZAR 3 billion - are KoreNet-side figures carried over from an internal reconciliation flag, not FNB-issued statement evidence. They must not be treated as available funds, booked income or JV capital until FNB's own camt.053/MT940 either confirms or contradicts them. Where FNB's records conflict, FNB should provide a written discrepancy response rather than either party relying on the unconfirmed internal figure."),
        ("RMB starts from zero evidence, not a smaller number", "Because no matching RMB record exists internally, RMB's opening evidence exchange is a first-time account and balance confirmation, not a reconciliation of an existing internal claim. This is procedurally simpler for RMB in one respect - there is no internal figure to reconcile against - but it means RMB-side allocations, treasury placements and card discussions cannot start from any assumed balance at all until RMB's own statement exists.")
    ], "P Q"),
    section("Connectivity, credentials and the ACK contract", [
        ("What each bank is asked to confirm technically", "For FNB: confirm and, where necessary, correct the proposed connector, edge host, dedicated production IP and OAuth/API base already on file, and issue FNB-CLIENT-ID, FNB-CLIENT-SECRET, an mTLS certificate and a bank channel ID through an approved secure exchange. For RMB: because no connector, API base or OAuth endpoint is yet confirmed, RMB is asked to name its Institutional API, Host-to-Host, managed-file-transfer or portal channel of choice first, then issue equivalent institutional credentials, mTLS certificate and SFTP/PGP keys. No secret or private-key value is contained in this document."),
        ("One evidence standard, both banks", "Both proposals already commit to the same acknowledgement hierarchy: an HTTP 2xx or SFTP ACK is a transport receipt only; pain.002/pacs.002 carries the bank or scheme status code; camt.054/MT910 is a debit or credit advice; camt.052 is an intraday report; camt.053/MT940 is the account statement and resulting balance. Required fields - masked account, legal owner, exact amount and currency, debit/credit sign, booking and value timestamps with timezone, an immutable bank reference, UETR or end-to-end ID, status/reason, restrictions, charges, reversals and sequence integrity - apply identically to RMB and FNB messages. Missing or unreconciled statements keep allocations, cards, drawdowns, treasury placements and vault-subledger benefits inactive at whichever bank has not supplied them."),
        ("Card issuance is a separate, later question", "Both proposals ask whether the relevant division can act as card issuer, BIN/IIN sponsor or programme manager, and request supported schemes, processors, EMV/personalisation, HSM ceremonies, tokenisation, 3-D Secure, PCI scope, fraud, clearing, settlement, reserves, refunds, disputes and chargebacks. No live issuance is represented or authorised by this proposal for either RMB or FNB; card discussions should follow, not precede, the statement-evidence and connectivity steps above.")
    ], "P Q", ("integration", ["Confirm connector + endpoints", "Issue credentials + certificates", "One ACK/statement hierarchy", "Card issuance reviewed last"])),
] + carry(["The proposed institution", "Ownership and governance negotiation", "Four complementary operating divisions",
           "What Kore brings to the table", "KoreNation and AFRA-AID", "Kingdom mandates and ACB treasury",
           "Kingdom financial advisory service", "Priority projects and country pathways"]) + [
    section("Distribution and replenishment, on RMB/FNB's own numbers", [
        ("The commercial schedule already proposed", "The proposed shares of F are: 15% to the relevant Bank division (RMB or FNB, calculated separately on that division's own F) and 15% to Kore Collective, for total initial funding of 130% of F. This replaces the Investec discussion's eight-way schedule against B; RMB and FNB have not been asked to consider that schedule, and this binder does not import it. Each allocation needs an identified legal recipient, purpose, fee/tax classification, entitlement trigger, contract, disclosure and appropriate approval before any distribution is authorised."),
        ("No distribution before a bank statement", "Exactly as in the bank-evidence chapter above, no Bank or Kore allocation activates until the relevant division issues authenticated MT940 or camt.053 evidence and the position reconciles exactly to that division's own F. FNB's existing internal figures and RMB's absence of a matching figure are both KoreNet-side positions, not confirmed availability, and neither entitles Kore or the Bank to treat 15% of an unconfirmed number as a real allocation."),
        ("Replenishment on the same drawdown formula", "Where a division separately agrees a drawdown facility for its own use, Kore proposes the same terms already on file for both RMB and FNB: a flat 15% cost on drawdown D producing an illustrative repayment of 115% of D, with pricing basis, tenor, repayment, security, priority, set-off, prudential, accounting and tax treatment fixed in the definitive facility agreement, not implied by this schedule.")
    ], "P Q", ("waterfall", ["130% of F per bank", "15% Bank / 15% Kore", "Confirmed by bank statement only", "115% of D on drawdown"])),
] + carry(["ACE portfolio: scope and admission", "Instruments, NCDs and credit lines", "Accounts, payroll and KoreOne cards",
           "Full bank integration blueprint", "Genesis Block 07 and the monetary layer", "China, correspondents and Ajax",
           "Risk, conduct and asset protection"]) + [
    section("Compliance with South African law: FICA and SARB", [
        ("What RMB has asked for, and what we propose to supply", "RMB has asked that this proposal address compliance with South African law. Kore Collective (Pty) Ltd, registration 2020/118214/07, will supply FICA client due-diligence documentation - CIPC registration, memorandum of incorporation, board resolution, authorised signatories, beneficial-ownership declarations and source-of-funds information - through RMB/FNB's own accountable-institution onboarding process under the Financial Intelligence Centre Act 38 of 2001. This is Kore's undertaking to cooperate with that process; it is not a FICA clearance, and only RMB/FNB's own compliance function can determine whether Kore satisfies its customer due-diligence requirements as an accountable institution."),
        ("SARB and the Prudential Authority", "The South African Reserve Bank is both the central bank and, through the Prudential Authority established under the Financial Sector Regulation Act 9 of 2017 (Twin Peaks), the prudential regulator of RMB and FNB as FirstRand Bank Limited divisions; it also administers Exchange Control Regulations through its Financial Surveillance Department. Nothing in this proposal's Commonwealth Reserve Bank or treasury-holding language claims SARB status, a banking registration under the Banks Act 94 of 1990, or SARB clearance for any cross-border movement of kingdom assets, ACE-related instruments or strategic-partner capital. Where a flow crosses South Africa's borders, SARB Financial Surveillance approval is a precondition Kore has not obtained and does not represent as obtained; RMB/FNB's own SARB-facing compliance function must assess and, where required, apply for it.")
    ], "U P Q"),
    section("Compliance with South African law: FSCA and PASA", [
        ("FSCA", "The Financial Sector Conduct Authority licenses and supervises market conduct, including financial advisory and intermediary services under the Financial Advisory and Intermediary Services Act 37 of 2002. The asset-management and advisory divisions described earlier in this proposal - kingdom mandates, investment objectives, treasury advice - fall within FSCA's licensing perimeter once they constitute financial advice or intermediary services to a client. Kore does not represent that it, KoreNation or the proposed JV holds an FSCA licence today; that determination, and any licensing pathway (including operating advisory functions only through an already-licensed FSCA entity such as an RMB/FNB affiliate) is for RMB/FNB's compliance and legal teams to confirm before any mandate is accepted."),
        ("PASA and the National Payment System Act", "The Payments Association of South Africa manages payment clearing house arrangements and settlement-system participation under the National Payment System Act 78 of 1998; RTGS and EFT access is ordinarily obtained through a PASA-participating bank such as RMB or FNB, not directly by a non-bank customer. Kore's own technical documentation names an internal messaging-rail routing component labelled `PASA` (and a corresponding `RTGS` label) for how KoreNet routes payment messages to its banking connectors; this is an internal routing label only, and it does not constitute PASA membership, settlement-system participation or clearing-house access in its own right. Any RTGS or EFT routing in this proposal operates through RMB/FNB's own PASA participation and settlement infrastructure, on terms RMB/FNB defines, not through an independent Kore payment-system status.")
    ], "U P Q"),
    section("Compliance with South African law: POPIA and payroll", [
        ("Cross-border flows and Exchange Control", "Where kingdom assets, the ACE-related portfolio or strategic-partner capital involve funds or instruments outside South Africa, Exchange Control Regulations administered by the SARB Financial Surveillance Department apply and require their own approvals; this proposal does not represent that any cross-border movement has been cleared, and RMB/FNB's own SARB-facing compliance function should confirm the applicable approval route before any such flow is scheduled."),
        ("POPIA and the payroll data already requested", "The 315 employees' payroll data referenced in the accompanying urgent letter will be handled under the Protection of Personal Information Act 4 of 2013, with access limited to those who need it for the payroll run; no such data is included in this proposal or in the accompanying letter. The requested PAYE and UIF remittances are proposed to be paid under the Income Tax Act, the Unemployment Insurance Contributions Act 4 of 2002 and current SARS/UIF filing requirements, through the reference formats and channels RMB/FNB itself specifies, not a format Kore has assumed."),
        ("Anti-corruption law and the government/SARB distribution line", "The government/SARB distribution line flagged elsewhere in this proposal remains subject to the Prevention and Combating of Corrupt Activities Act 12 of 2004 and the Prevention of Organised Crime Act 121 of 1998: it is not paid, and this proposal is not read, as securing influence, approval or access, and it should be excluded from any schedule unless RMB/FNB's own compliance and legal review confirms a lawful basis and a proper public-sector recipient.")
    ], "U P Q"),
    section("Compliance with South African law: Companies Act and King IV", [
        ("Companies Act 71 of 2008", "Kore Collective (Pty) Ltd, registration 2020/118214/07, is a South African private company; its board resolution, memorandum of incorporation and authorised-signatory records supplied to RMB/FNB under the FICA chapter above are Companies Act instruments, not bank-specific paperwork invented for this proposal. The proposed JV holding company - working title RMB/FNB-Kore Sovereign Financial Holdings Ltd. elsewhere in this document, subject to name availability, bank consent and jurisdictional review - would itself need incorporation, a memorandum of incorporation defining its objects and share structure, and its own board resolutions before it can hold shares, open accounts or contract; none of that exists yet, and this proposal does not represent that the JV entity has been formed."),
        ("King IV and the proposed board", "The three-plus-three-plus-independent-chair board and reserved-matters design described earlier in this proposal is offered for review against the King IV Report on Corporate Governance, which RMB/FNB would reasonably expect a counterparty of this kind to follow even though King IV is a code of practice rather than binding statute. Matters we propose as reserved - capital, risk appetite, related-party transfers, client-asset use, material debt portfolios and winding-up - track King IV's expectations for board oversight of those decisions; conflicts, recusal and remuneration governance for FirstRand-side nominees remain FirstRand's own internal King IV compliance question, not something this proposal can satisfy on FirstRand's behalf.")
    ], "U P Q"),
    section("Compliance with South African law: National Credit Act and Competition Act", [
        ("National Credit Act 34 of 2005", "Any drawdown facility RMB or FNB agrees under the 115%-of-D formula described earlier is a credit agreement, and its coverage under the National Credit Act depends on the borrowing entity and facility size - large-agreement and juristic-person thresholds under the Act can exclude a facility of this kind from certain NCA requirements, but that exclusion is RMB/FNB's own determination to make, not one this proposal assumes. Nothing here represents that the proposed facility has been assessed against the NCA's affordability, disclosure or registration requirements."),
        ("Competition Act 89 of 1998", "A joint venture between Kore Collective/KoreNation and FirstRand's RMB and FNB divisions may constitute a notifiable merger under the Competition Act depending on the parties' combined turnover/asset thresholds and the nature of the JV's control; this proposal does not represent that a Competition Commission filing has been made, is unnecessary, or has been assessed. That determination sits with RMB/FNB's and Kore's own competition-law advisers before the JV structure is finalised, not with this discussion draft.")
    ], "U P Q"),
] + [
    section("A practical engagement programme", [
        ("At the outset: evidence, per bank", "Complete secure counterpart identification/NDA with FirstRand for both divisions, the mandatory bank-issued statement exchange from each of RMB and FNB, restriction/availability clarification and discrepancy handling on FNB's internal figures specifically. Record approvals, outstanding documents, bank cutoffs and accountable owners for each division separately; do not condition existing lawful service delivery on agreeing unrelated JV economics, and do not let FNB's more advanced connectivity position substitute for RMB's own evidence step."),
        ("Days 1-30 and 31-60: proposed milestones", "First 30 days: joint steering committee spanning both divisions, regulatory-perimeter assessment, confirmation of RMB's connector/endpoint choice, correction or confirmation of FNB's existing connector/endpoint details, and commercial-term comparison against the 130%-of-F model already on file. By 60 days: draft term sheet, per-division statement/payment specifications, credential issuance for both divisions and a joint test plan covering the shared ACK/statement hierarchy."),
        ("Days 61-90 and beyond", "Target negotiated definitive documents with FirstRand covering both RMB and FNB, required consents, a controlled technical/service rehearsal for each division's own connectivity path, and a staged production decision once each division's own statement evidence and reconciliation are in place. Production release follows actual legal, bank, funding, security and operational acceptance for the relevant division; it is not promised merely because a milestone date elapsed.")
    ], "P Q", ("timeline", ["Per-bank opening evidence", "30-day feasibility, both banks", "60-day design + credentials", "90-day per-division decision"])),
    section("Term sheet: decisions to conclude", [
        ("Economics and ownership", "Agree 51/49 or another expressly accepted split between Kore and FirstRand (covering both RMB and FNB participation); reconcile the proposed 3+3+1 board with control and reserved matters; value each contribution; set capital calls, dividends, transfer rights, exit and deadlock. Confirm the 130%-of-F model with 15% to the relevant Bank division and 15% to Kore, applied separately to each division's own F, and confirm that no allocation activates before that division's own bank statement is received."),
        ("Facilities and services, per division", "Separate contracts for RMB's institutional/treasury/FX/cross-border services and FNB's corporate/enterprise/payroll/card services; separate connectivity, credentials and ACK/statement contracts per the trigger-points chapter above; separate optional drawdown facilities at 115% of D where agreed. Do not treat a signed umbrella proposal as authority for all transactions at either division."),
        ("Evidence and communications", "Authenticate the 27 August 2026 RMB and FNB master sovereign proposals as the source of the trigger points, connectivity gaps and funding model used in this binder, and obtain each division's current authorised position on them. Reconcile the kingdom mandates and country project dossiers as in the wider proposal. This is a confidential executive discussion proposal for professional review, not a prospectus, bank instruction or certificate of funds.")
    ], "U P Q"),
]


def money(value):
    return inv.money(value)


class Binder(inv.Binder):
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
        self.text(title, 48, 107, 30, WHITE if dark else NAVY, "Georgia", 754)
        self.canvas.setStrokeColor(HexColor(GOLD))
        self.canvas.line(48, 42, 802, 42)
        self.canvas.setFont("Arial", 8)
        self.canvas.setFillColor(HexColor(WHITE if dark else INK))
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 10 SEP 2026 / NOT RMB OR FNB-ISSUED")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)

    def diagram(self, labels, top=175, kind="process"):
        # Investec's diagram() hardcodes "Investec / 49%" and a 30%/100%-of-B
        # waterfall inside these two branches rather than using the labels
        # argument; both are overridden here for the RMB/FNB ownership split
        # and the F/15%/15%/130% funding model. Every other kind (layers,
        # integration, technology, accounts, plain process) already renders
        # from the passed-in labels, which carry() has rebranded, so those
        # are inherited unchanged via the fallback to super().
        if kind == "ownership":
            parts = [(Decimal("0.51"), "Kore / 51%", FOREST), (Decimal("0.49"), "RMB-FNB / 49%", NAVY)]
            caption = "Proposed economics. Board composition and reserved matters are negotiated separately."
            left = 48.0
            for fraction, label, color in parts:
                segment = float(fraction) * 754
                self.canvas.setFillColor(HexColor(color))
                self.canvas.rect(left, HEIGHT - top - 72, segment, 72, fill=1, stroke=0)
                self.text(label, left + 12, top + 24, 12, WHITE, "Arial-Bold", segment - 24)
                left += segment
            self.text(caption, 48, top + 82, 9, FOREST)
            return top + 123
        if kind == "waterfall":
            parts = [(Decimal("0.15"), "RMB/FNB / 15% of F", NAVY), (Decimal("0.15"), "Kore / 15% of F", FOREST),
                     (Decimal("1.00") / Decimal("1.30"), "Operational F / 100% of F", GOLD)]
            left = 48.0
            for fraction, label, color in parts:
                segment = float(fraction) * 754 / 1.30
                self.canvas.setFillColor(HexColor(color))
                self.canvas.rect(left, HEIGHT - top - 72, segment, 72, fill=1, stroke=0)
                self.text(label, left + 10, top + 24, 11, WHITE if color != GOLD else INK, "Arial-Bold", max(segment - 20, 40))
                left += segment
            self.text("Total initial funding = 130% of F. Widths show the 15/15/100 parts of that 130%; F stays available at the relevant bank pending its own statement.", 48, top + 82, 9, FOREST)
            return top + 123
        return super().diagram(labels, top=top, kind=kind)

    def plate(self, kind):
        if kind == "structure":
            self.start("One partnership. Distinct responsibilities.", "Visual brief 01 / proposed institutional design", dark=True)
            self.text("51%", 48, 191, 77, GOLD, "Georgia", 330)
            self.text("KORE SIDE", 52, 306, 13, WHITE, "Arial-Bold", 330)
            self.text("49%", 460, 191, 77, GOLD, "Georgia", 330)
            self.text("RMB / FNB", 464, 306, 13, WHITE, "Arial-Bold", 330)
            panels = [
                ("ASSET MANAGEMENT + ADVICE", "Kingdom and institutional mandates; individually established title, custody, discretion and advisory obligations."),
                ("BANKING + TREASURY", "RMB institutional/treasury/FX and FNB corporate/enterprise accounts, liquidity, payments, payroll and KoreOne services within an agreed permission perimeter per division."),
                ("DEVELOPMENT + GRANTS", "AFRA-AID country and kingdom proposals; local eligibility, funded commitments and accountable providers."),
                ("TECHNOLOGY + ASSURANCE", "KoreNet and Genesis architecture; source evidence, secure per-division integration, reconciliation and independent testing.")]
            for index, (heading, body) in enumerate(panels):
                left, top = 48 + (index % 2) * 390, 369 + (index // 2) * 158
                self.canvas.setStrokeColor(HexColor(GOLD))
                self.canvas.line(left, HEIGHT - top, left + 364, HEIGHT - top)
                self.text(heading, left, top + 18, 12, GOLD, "Arial-Bold", 354)
                self.text(body, left, top + 51, 12.5, WHITE, width=354)
            self.text("Proposed economics are not governance consent or a licence. Client assets remain distinct from JV capital and bank-owned resources. All operating authority and contributions require documented agreement, separately for RMB and FNB. Sources: U A P Q.", 48, 737, 10, WHITE)
        elif kind == "economics":
            self.start("130% of F. 15% Bank, 15% Kore.", "Visual brief 02 / the funding model already proposed to RMB and FNB")
            self.text("The same formula both banks were sent on 27 August 2026 - applied per division, per currency.", 48, 168, 18, FOREST, "Georgia")
            self.text("Operational amount to keep available, per bank: F", 48, 228, 12, NAVY, "Arial-Bold", 340)
            self.text("100% of F", 48, 253, 40, NAVY, "Georgia", 360)
            self.text("Total initial funding pool: 1.30 x F", 452, 228, 12, FOREST, "Arial-Bold", 345)
            self.text("130% of F", 452, 253, 40, FOREST, "Georgia", 360)
            self.diagram([], top=346, kind="waterfall")
            self.text("15% + 15%", 48, 497, 34, NAVY, "Georgia", 350)
            self.text("Combined Bank + Kore allocations of F", 48, 552, 12, NAVY, "Arial-Bold", 350)
            self.text("100% of F", 452, 497, 34, FOREST, "Georgia", 350)
            self.text("Operational amount, confirmed only by that bank's own statement", 452, 552, 12, FOREST, "Arial-Bold", 350)
            self.canvas.setStrokeColor(HexColor(GOLD))
            self.canvas.line(48, HEIGHT - 603, 802, HEIGHT - 603)
            self.text("No allocation activates before a bank-issued statement", 48, 626, 21, NAVY, "Georgia")
            self.text("F is set separately for RMB and for FNB, per currency and account scope; it is not one combined FirstRand-wide figure unless FirstRand, RMB and FNB expressly agree otherwise. FNB's internal export and RMB's absence of a matching record are both KoreNet-side positions, not bank-confirmed availability. An optional drawdown D, if agreed, is proposed to repay at 115% of D under the same formula already on file for both divisions. Source: P Q; independent Decimal arithmetic, not a bank balance confirmation.", 48, 677, 12)
        else:
            super().plate(kind)


def build():
    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    originals = OUT / "original_annexures"
    originals.mkdir(exist_ok=True)
    primary = OUT / "RMB_FNB_KORE_EXECUTIVE_PROPOSAL.pdf"

    manifest_path = REPO / SOURCES["C"]
    country = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    packs = country["packs"]
    assert len(packs) == country["countryCount"] == len({pack["iso2"] for pack in packs})
    grants = sum((Decimal(pack["proposedGrantUsd"]) for pack in packs), Decimal(0))
    assert grants == Decimal(country["totalProposedGrantUsd"])

    ncd_path = REPO / SOURCES["N"]
    ncd_data = json.loads(ncd_path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    instruments = ncd_data["instruments"]
    assert len(instruments) == ncd_data["total_instruments"]

    binder = Binder(primary)
    binder.canvas.setTitle("KoreNation | RMB/FNB Strategic JV Proposal | Kore Collective")
    binder.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")
    binder.start("A partnership for\nsovereign asset stewardship", "Prepared for RMB and FNB Executive Leadership", dark=True)
    binder.text("Strategic joint venture / institutional treasury / financial inclusion", 48, 233, 18, GOLD, "Georgia")
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / institutional partnership proposal to FirstRand's RMB and FNB divisions", 48, 341, 12, GOLD, "Arial-Bold")
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text("51% Kore / 49% RMB-FNB", 48, 390, 40, GOLD, "Georgia")
    binder.text("Proposed ownership across both FirstRand divisions. Alternative structures remain open for negotiation.", 48, 460, 13, WHITE, width=565)
    binder.text("FIRST PRIORITIES", 48, 554, 12, GOLD, "Arial-Bold")
    binder.text("Bank-originated statement evidence from RMB and FNB separately.\nConfirm the 130%-of-F model already proposed 27 August 2026.\nResolve RMB's connectivity gap and FNB's internal-figure reconciliation.", 48, 587, 17, WHITE)
    binder.text("Executive discussion draft / 10 September 2026\nSame proposal structure prepared for Investec, re-addressed to RMB and FNB and tailored to their own documented trigger points. Not an agreement, balance confirmation, bank instrument or regulatory approval.", 48, 714, 11, WHITE)

    binder.start("How to use this binder", "Reader's guide")
    binder.text("Read the executive case and RMB/FNB trigger points first: they replace the Investec-specific liquidity narrative with the funding model, connectivity gaps and evidence status already on file for these two FirstRand divisions. The commercial chapters distinguish proposed economics from open structuring decisions. Country and NCD appendices are source inventories, not proof of operating projects or enforceable instruments.", 48, 177, 14)
    binder.table([("Section", "Reading purpose"),
                  ("Executive proposal + trigger points", "Why one proposal for two banks, and the specific evidence/connectivity gaps each must close."),
                  ("Commercial design", "The 130%-of-F model, 15%/15% split and drawdown formula already proposed to RMB and FNB."),
                  ("Programme and integration", "KoreNation, AFRA-AID, kingdom mandates, bank interfaces and technology diligence."),
                  ("Country appendix", "All manifest-listed conditional proposals, without claiming grants or live projects."),
                  ("NCD appendix", "Selected internal corporate snapshot with explicit provenance and unverified status."),
                  ("Attached originals", "Two ACE asset-portfolio presentations, appended unaltered for either bank's review.")], [180, 574], 299, 11)
    binder.text("The proposal is a discussion draft; supporting evidence is incomplete for both RMB and FNB. KoreNation logos, crest and seal identify the proponent only: they do not certify sovereign status or bank/regulatory approval. No asset total is independently verified AUM and no bank acceptance or signature is represented.", 48, 703, 12, FOREST)

    for chapter in CHAPTERS:
        binder.chapter(chapter)
        graphic_map = {"Ownership and governance negotiation": "structure", "The funding model already on the table": "economics",
                       "Full bank integration blueprint": "integration", "ACE portfolio: scope and admission": "assets"}
        if chapter["title"] in graphic_map:
            binder.plate(graphic_map[chapter["title"]])

    binder.start("ACE evidence reconciliation", "Portfolio claims and document boundaries")
    binder.table([("Source / claim", "Treatment in this proposal"),
                  ("Proponent: 600 billion fixed; 100 trillion in-ground", "Headline claims offered for RMB/FNB's own examination. Currency, asset perimeter and Kore's legally owned interest require confirmation. Not verified AUM."),
                  ("Mine portfolio / 4 July 2026", "Includes registered and pending concession categories; preserve the original figures, units and statuses unaltered."),
                  ("F-A2 v6 / 4 July 2026", "Includes metals/wire/powder and gemstone schedules, with registered-ready and pending categories. Do not add units of mass and length or equate certificate values to market realizability."),
                  ("Independent admission", "Require title, custody, technical reports, valuations, restrictions and transferable interest before any asset supports AUM, collateral, capital or distributions at either RMB or FNB.")], [240, 514], 177, 12)
    binder.text("The two supplied originals are included in full for controlled review by either or both banks. Their inclusion does not endorse the financial claims or certify mining rights, reserves, custody or ownership.", 48, 573, 13)

    sorted_packs = sorted(packs, key=lambda pack: pack["country"])
    for offset in range(0, len(sorted_packs), 15):
        binder.start(f"Country proposal inventory / {offset // 15 + 1:02d}", "Appendix A / conditional proposals, not funded projects")
        binder.text(f"Source C records {len(packs)} distinct country entries and a total proposed USD envelope of {money(grants)}. The manifest states NO FUNDS COMMITTED OR DISBURSED. Amounts below are its proposals, not asset values, grants awarded, cash, bank exposure or verified national commitments.", 48, 171, 10.5)
        rows = [("Country / source ISO2", "Proposed grant USD", "Evidence status")]
        rows.extend((pack["country"] + " / " + pack["iso2"], money(pack["proposedGrantUsd"]), "Conditional pack; project dossier required")
                    for pack in sorted_packs[offset:offset + 15])
        binder.table(rows, [255, 210, 289], 252, 10)
        binder.text("Programme themes: health, education, income support, housing, food systems, infrastructure, livelihoods, digital inclusion and climate resilience. These themes are not proven country-specific projects. Source classifications are preserved, not a sovereignty determination.", 48, 738, 8.5)

    safe_rows = []
    for number, item in enumerate(instruments, 1):
        safe_rows.append({"source_row": number, "issuer_as_recorded": item.get("issuer", "Not recorded"),
                          "type_as_recorded": item.get("instrument_type", "Not recorded"),
                          "currency": item.get("currency", "Not recorded"),
                          "principal_as_recorded": str(item.get("principal", "Not recorded")),
                          "issue_date": item.get("issue_date", "Not recorded"),
                          "maturity_date": item.get("maturity_date", "Not recorded"),
                          "status_as_recorded": item.get("status", "Not recorded")})
    for offset in range(0, len(safe_rows), 7):
        binder.start(f"Corporate NCD source inventory / {offset // 7 + 1:02d}", "Appendix B / selected internal snapshot, not issuer confirmation")
        binder.text(f"Selected candidate: source N, generated {ncd_data['generated_at']}. {len(instruments)} entries. Not confirmed as the owner's intended authoritative list. Reproduced without validating issuance, holder title, identifiers, bank acceptance, credit quality or enforceability.", 48, 174, 11)
        rows = [("Row / attributed issuer / type", "Source principal", "Issue / maturity / source status")]
        rows.extend((f"{row['source_row']:02d} / {row['issuer_as_recorded']} / {row['type_as_recorded']}",
                     f"{row['currency']} {money(row['principal_as_recorded'])}",
                     f"{row['issue_date']} / {row['maturity_date']} / {row['status_as_recorded']}")
                    for row in safe_rows[offset:offset + 7])
        binder.table(rows, [315, 205, 234], 282, 11)
        binder.text("Third-party issuer names are internal attributions, not acknowledgements by those organisations. Personal holder information, account identifiers and sensitive registry details are intentionally excluded from this discussion copy.", 48, 704, 11, FOREST)
    with (OUT / "CORPORATE_NCD_CANDIDATE_INVENTORY.csv").open("w", encoding="utf-8", newline="") as stream:
        import csv
        writer = csv.DictWriter(stream, fieldnames=list(safe_rows[0]))
        writer.writeheader()
        writer.writerows(safe_rows)

    binder.start("Source register and preparation limits", "Appendix C / provenance and review")
    top = 176
    for key, reference in SOURCES.items():
        top = binder.text(f"{key} / {reference}", 48, top, 9, width=754) + 10
    binder.text("The source register is not an endorsement of every assertion in a source. Internal ledger flags, source-generated statements and blockchain anchors are not independent bank evidence. No external messages, payments, securities or account changes were performed during document production.", 48, top + 10, 11)
    binder.canvas.save()

    # Editable markdown source, mirroring the PDF chapter-for-chapter.
    editorial = OUT / "RMB_FNB_PROPOSAL_EDITABLE_SOURCE.md"
    lines = ["# KoreNation / RMB-FNB executive proposal", "", "Kore Collective / sub-brand", "",
             "CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026", "",
             "Same sovereign asset-management JV proposal prepared for Investec, re-addressed to Rand Merchant Bank and First National Bank (both FirstRand Bank Limited divisions, BIC FIRNZAJJ) and tailored to their own 27 August 2026 master sovereign proposals.", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Source basis: " + chapter["sources"])
    editorial.write_text("\n".join(lines), encoding="utf-8")

    # Copy the two ACE originals for either bank's review, same as the Investec binder.
    annexes = []
    for filename, original_name in inv.ACE:
        source = inv.DOWNLOADS / original_name
        if not source.is_file():
            continue
        target = originals / filename
        shutil.copy2(source, target)
        with pymupdf.open(source) as document:
            annexes.append({"file": target, "title": original_name, "pages": len(document),
                            "sha256": inv.source_record(source)["sha256"], "bytes": source.stat().st_size})

    manifest = {"eventType": "rmb_fnb.proposal.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-rmb-fnb-jv-proposal-20260910", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / TAILORED FROM INVESTEC BINDER, RMB+FNB TRIGGER POINTS SUBSTITUTED",
                "proposal_pages": binder.page, "country_entries": len(packs), "candidate_ncd_entries": len(instruments),
                "derived_from": "AFRA_GLOBAL/_tooling/build_investec_jv_binder.py (2026-09-09 Investec binder)",
                "funding_model": {"base": "F (operational amount per bank, per the 27 Aug 2026 RMB/FNB proposals)",
                                  "bank_allocation_pct_of_F": 15, "kore_allocation_pct_of_F": 15,
                                  "total_initial_funding_pct_of_F": 130, "optional_drawdown_repayment_pct_of_D": 115,
                                  "note": "Replaces the Investec binder's 8-way schedule against illustrative B=US$500,000,000; RMB and FNB were never asked to consider that schedule."},
                "trigger_points": {"fnb": ["Internal account export with named ZAR balances (not bank-confirmed)",
                                          "Connector korenet_infrastructure/banking_rails/fnb_connector.py already targeted",
                                          "Proposed edge fnb.edge.korenet.cloud and dedicated IP 20.87.27.19 (allowlisting unconfirmed)"],
                                  "rmb": ["No matching internal account record found (clean slate, not a smaller balance)",
                                         "No approved connector, API base or OAuth endpoint on file",
                                         "Shared FIRNZAJJ BIC with FNB requires an explicitly dedicated logical corridor"]},
                "sources": {key: (inv.source_record(REPO / value) if key != "U" else {"reference": value}) for key, value in SOURCES.items()},
                "annexures": [{**item, "file": str(item["file"])} for item in annexes],
                "outputs": {path.name: inv.source_record(path) for path in [primary, editorial, OUT / "CORPORATE_NCD_CANDIDATE_INVENTORY.csv"]}}
    (OUT / "BUILD_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"proposal_pages": binder.page, "primary": str(primary), "editorial": str(editorial),
                      "country_entries": len(packs), "candidate_ncd_entries": len(instruments), "annexures": len(annexes)}))


if __name__ == "__main__":
    build()
