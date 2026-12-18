"""Local, source-linked Investec executive proposal; no financial execution."""

from __future__ import annotations

import csv
import hashlib
import html
import json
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
from reportlab.platypus import Paragraph, Table, TableStyle

import brand


REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "deliverables/investec-jv/2026-09-09"
DOWNLOADS = Path.home() / "Downloads"
WIDTH = HEIGHT = 850
MARGIN = 48
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = (
    "#062957", "#D4AF37", "#084C91", "#D4AF37", "#14243A", "#FFFFFF", "#F0F4FA"
)
BRAND_ASSETS = {
    "crest": ("assets/branding/korenation_crest.png", (0, 0, 519, 515)),
    "seal": ("assets/branding/korenation_seal.png", (0, 0, 432, 434)),
    # korenation_branding_full.png has no alpha channel - drawing it directly
    # pastes a stark white rectangle over every dark cover. The _transparent
    # variant keys the white background out (see assets/branding/README or
    # the one-off conversion in this PR) so it reads as a lockup, not a sticker.
    "logo": ("assets/branding/korenation_branding_full_transparent.png", (561, 365, 1011, 610)),
}
SOURCES = {
    "U": "Owner instructions and supplied framework/comments in this conversation, 9 September 2026; not independently authenticated Investec correspondence.",
    "C": "deliverables/country_grant_proposals/2026-08-13/collection-manifest.json",
    "A": "AFRA_GLOBAL/00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md",
    "F": "AFRA_GLOBAL/08_Financial_Models/MODEL_GOVERNANCE.md",
    "G": "docs/Genesis_Block_07_Architecture.md",
    "L": "docs/Genesis_Block_07_LIFE_Sovereign_Monetary_Layer_Top100.md",
    "N": "corporate_ncds_pdf_20260524_190529/corporate_ncds_por_annex_20260524_190529.json",
    "P": "deliverables/sa-bank-master-sovereign-proposals/2026-08-27/investec-private-bank/KORENATION_INVESTEC-PRIVATE-BANK_MASTER_SOVEREIGN_PROPOSAL_20260827.md",
    "H": "AFRA_GLOBAL/10_Healthcare/SERVICE_MODEL.md",
    "E": "AFRA_GLOBAL/11_Education/EDUCATION_STRATEGY.md",
    "I": "AFRA_GLOBAL/12_Economic_Development/UBI_IMPLEMENTATION.md",
    "B": "branding/kore_collective_branding.py",
    "K": "AFRA_GLOBAL/_tooling/brand.py",
}
ACE = [
    ("ACE_A_Mine_Concessions_ORIGINAL.pdf", "26.07.04 ACE Global B.V. Portfolio Registered Mine Concessions.pdf"),
    ("ACE_B_Fixed_Assets_ORIGINAL.pdf", "26.07.04 Addendum F-A2 version 6, 04 July 2026.pdf"),
]
ALLOCATIONS = [("Investec", 7), ("SARB / Government", 5), ("Kore Collective", 5),
               ("Perpetual Trade", 5), ("Mandate", 3), ("KoreNation", 3),
               ("Support Staff", 1), ("Everyone Else", 1)]


def section(title, paragraphs, sources="U", diagram=None):
    return {"title": title, "paragraphs": paragraphs, "sources": sources, "diagram": diagram}


CHAPTERS = [
    section("The executive decision", [
        ("A strategic partnership, with an immediate service need", "Kore Collective and KoreNation Sovereign Banking propose a majority-Kore joint venture with Investec to combine asset-management origination, kingdom advisory relationships, development-programme design and financial technology with bank-approved treasury, custody, credit, payments and distribution. The commercial proposition is to evaluate a connected institutional platform, not to treat a sovereign description as a substitute for licensing or to assume that Investec's permissions automatically extend to a new entity."),
        ("The opening request", "We request an authenticated camt.053 or MT940 statement at the outset of engagement, followed by written clarification of availability and restrictions. We ask Investec to prioritise US$10 million on 9 September 2026 for Microsoft licensing and emergency staff relief, and urgent execution of the separately documented payroll run. The wider request is immediate release of US$500 million of funds claimed by Kore as its own, to the extent Investec's independently verified records and authorised mandates support release."),
        ("The decision we ask Investec to make", "Appoint an executive sponsor and bank-operational lead; establish the secure evidence exchange; provide a same-day decision or reasoned processing timetable on the urgent request; and sponsor a joint commercial, regulatory and technical feasibility workstream. No Investec acceptance, bank-confirmed balance, mandate from a kingdom, regulatory approval or release is represented by this document.")
    ], "U P", ("decision", ["Authenticate funds", "Urgent services", "JV feasibility", "Definitive agreement"])),
    section("The immediate liquidity request", [
        ("US$10 million: dated urgent request", "We request release on 9 September 2026 to meet Microsoft licensing obligations and emergency relief for staff. The bank should identify the relevant accounts, account capacity, available balance, value date, holds and documentary requirements. Microsoft invoices, licence contracts and a confidential relief schedule must support the payment purpose; no invoices, staff roster or beneficiary details are fabricated in this binder. If the requested date cannot be achieved, provide the earliest achievable timetable, named escalation contact and precise outstanding requirements."),
        ("US$500 million: cash or existing credit-line availability", "Kore requests US$500 million available for authorised use, either as verified available cash in its account or through an existing Kore Collective credit line that Investec confirms is approved and drawable. These are alternative ways to meet the same request, not two amounts to add. This is separate from the illustrative JV capitalisation. Whether the urgent US$10 million sits within or alongside the US$500 million requires agreement. No cash balance, approved facility or drawdown is established by a proponent register or this proposal."),
        ("Payroll and cards in parallel", "Please nominate a payroll onboarding owner immediately, confirm bank cut-offs, currencies, file/API formats, maker-checker requirements and exception handling, and assess expedited KoreOne corporate and staff card issuance. Payroll execution and card delivery require separate beneficiary, identity, scheme, funding and risk checks. The urgent services workstream should not await commercial agreement on the JV where an existing authorised customer service can lawfully proceed.")
    ], "U P"),
    section("Bank evidence before engagement", [
        ("Non-negotiable opening condition proposed by Kore", "Investec must issue camt.053 or MT940 evidence for the agreed account scope at the start of substantive engagement. NDA, account identification and secure delivery arrangements may precede that exchange. The statement must identify the issuing bank entity, account holder, currency, reporting period, balances and relevant entries. Confirm the message version and profile and authenticate the origin through bank-controlled channels. A forwarded PDF, internal certificate or transport acknowledgement is not sufficient."),
        ("A statement is not unconditional availability", "Written clarification must separately address ownership/capacity, restrictions, pledges, liens, set-off, holds, pending entries and value dates. For the credit-line alternative, obtain a separate bank-issued confirmation of the facility and drawable amount; camt.053 or MT940 account evidence does not itself establish an undrawn commitment. The opening statement condition remains for actual account records, without requiring an undrawn limit to appear as deposited funds. Conflicting records require a written discrepancy response, never a fabricated balance."),
        ("Acceptance and refresh", "Record authentication, schema validation, reconciliation and independent review. Distinguish booked from available funds, a payment status from final credit, and an unresolved case from a zero balance. Refresh evidence after material change and before reliance. The full opening-condition addendum is included after the source register; its terms remain a proposal until accepted by the bank.")
    ], "U P", ("evidence", ["Bank origin", "Validate profile", "Reconcile entries", "Confirm availability"])),
    section("The proposed institution", [
        ("Holding company and regulated perimeter", "Working title: Investec-Kore Sovereign Financial Holdings Ltd., subject to name availability, bank consent and jurisdictional review. Kore proposes a sovereign asset-management company, with a Commonwealth Reserve Bank holding/treasury concept serving participating kingdoms under individually evidenced mandates. The reserve-bank title describes the proposal only; it confers no central-bank authority, deposit-taking permission, monetary sovereignty or public-law status."),
        ("Client assets are not automatically company assets", "The objective is to seek mandates over assets that participating kingdoms lawfully elect to place under management. Beneficial ownership, custody, investment discretion, collateral rights and permitted bank use must be separately documented. Client assets should not be booked as proprietary JV assets simply because they are administered or held in custody. Banking, advice, custody and asset management must operate through the appropriate authorised entities and products."),
        ("Recommended structural workstreams", "Evaluate a holding company, a licensed or appropriately authorised investment/advisory business, a treasury-services arrangement and a technology-services perimeter. Determine consolidation, capital, client-money protection, insolvency, tax, conduct and related-party controls before selecting a legal form. Investec is invited to shape this architecture, not to contribute a transferable banking licence or accept blanket liability for unrelated kingdom obligations.")
    ], "U A", ("layers", ["Joint holding company", "Authorised services", "Mandated client assets", "Independent assurance"])),
    section("Ownership and governance negotiation", [
        ("Kore's current position", "Kore proposes 51% ownership for the Kore side and 49% for Investec. The specific Kore subscribing entity, beneficial ownership, contribution valuation, voting rights and shareholder funding must be agreed. This is an opening commercial position, not a concluded agreement. Majority economics alone does not resolve control where reserved matters, regulatory accountability or equal board representation are proposed."),
        ("Supplied counterparty alternatives", "The user supplied a framework described as Investec comments proposing Option A: Investec 50% / Kore Nation 50%; and Option B: Investec 60% / Kore Nation 40%. Those alternatives are retained as negotiation history, not authenticated correspondence or accepted terms. The proposal requests Investec's written position on 51/49, together with any regulatory/control rationale for a different outcome."),
        ("Board, executive and deadlock design", "The supplied framework proposes three nominees per party plus one independent chair, a jointly selected CEO, and finance, risk, compliance, banking, technology and strategy executives. Reserve decisions on capital, risk appetite, related-party transfers, client-asset use, material debt portfolios and winding-up. Establish conflicts/recusal, independent committees, information rights and a time-bound deadlock process. Do not assume the independent chair has a casting vote; minority protections and regulatory duties need express agreement.")
    ], "U", ("ownership", ["Kore 51%", "Investec 49%", "Shared reserved matters", "Independent chair"])),
    section("What Kore brings to the table", [
        ("A connected proposition", "Kore offers its proposed sovereign-banking framework, KoreNation citizen-services concept, AFRA-AID programme designs, country proposal estate, platform architecture and introductions to asset owners and kingdom networks. Contributions should be assessed as separate deliverables: assignable IP, licensed technology, qualified origination, signed mandates, independently admissible assets and operational capacity. A proposal file or introduction is not capital or a completed delivery programme."),
        ("The asset and relationship opportunity", "The proponent reports interest from 300 kingdoms and an ACE-related portfolio headline of 600 billion in fixed assets and 100 trillion in-ground. These claims are not admitted AUM, bank capital or collateral; currency, perimeter, title, valuation and mandate evidence require reconciliation. We seek an orderly asset-admission process rather than recognition of the headline figures in the opening balance sheet."),
        ("Investec's proposed complementary role", "Invite Investec to provide eligible banking products, regulatory expertise, institutional treasury/FX, corporate and investment banking, custody/risk capability, capital-market structuring and relationship access under agreed contracts. Product availability, licence perimeter, resources, credit appetite and contribution values remain for Investec to confirm. Commercial fees and equity credit should follow valued, deliverable contributions rather than unverified statements of scale.")
    ], "U C G L"),
    section("KoreNation and AFRA-AID", [
        ("The citizen and development layer", "KoreNation is presented as the proponent's proposed economic and citizen-services ecosystem. AFRA-AID is the humanitarian/development offering: income support, healthcare, education and wider housing, food-security, infrastructure, livelihoods, digital-inclusion and climate-resilience workstreams. It is not evidence that every service is funded or available, or that every country or kingdom has accepted participation."),
        ("The proposed benefit package", "The owner proposes US$500 monthly UBI per eligible person, free covered healthcare and education at the point of delivery, and a sovereign programme-passport concept. The passport is not a government travel document. Local eligibility, service coverage, provider capacity and the funded duration require approval. The Charter requires yield-funded UBI with reduction or pause if yield is insufficient; it does not permit a permanent guarantee based solely on corpus or future contributions."),
        ("Why this matters to a banking partner", "An appropriately governed programme could generate demand for transparent grant disbursement, provider payments, participant accounts, reconciled public-purpose flows and treasury services. Banking the programme is distinct from administering beneficiary selection or clinical/educational decisions. The proposed financial-inclusion case should be tested against actual accessibility, safeguarding, cost, privacy and independently measured outcomes, not only account-openings or transaction volume.")
    ], "U A H E I", ("ecosystem", ["Income support", "Care and education", "Housing and livelihoods", "Accountable banking"])),
    section("Kingdom mandates and ACB treasury", [
        ("A proposed network, not a verified mandate book", "The proponent states that 300 kingdoms are willing to bring assets. Request a confidential roster, legal identity and recognition evidence, competent signing authority, beneficial ownership, asset schedules, restrictions and signed expressions of interest or management mandates. Do not infer a kingdom's assets from its population or a ceremonial title. Each legal relationship and asset owner must be established independently."),
        ("Grant access for countries and kingdoms", "The intention is to offer grant-development pathways to countries and kingdoms, subject to lawful participation, funding and delivery readiness. The country-manifest appendix records existing proposal packs, not universal coverage or kingdom membership. Each kingdom proposal needs a competent recipient, specific projects, selection criteria, safeguarding, disbursement conditions, reporting and recovery/continuity provisions. No approval or grant commitment is created here."),
        ("Resolve the ACB role before relying on it", "Internal AFRA documentation uses ACB for African Central Bank. The current Charter expressly excludes ACB from acting as programme treasurer. The requested ACB treasury and Commonwealth Reserve Bank concepts therefore require a documented owner/governance decision, specialist review and appropriate external approvals. This proposal does not amend that Charter or recognise statutory monetary authority. Investec should evaluate a lawful treasury-services structure only after the mandate and institutional perimeter are clear.")
    ], "U A C"),
    section("Priority projects and country pathways", [
        ("A disciplined pipeline", "Prioritise projects with a competent public/private sponsor, documented site or service scope, verified needs, permissions, procurement method, revenue or grant basis, delivery partners and a costed implementation plan. The supplied framework identifies green hydrogen, clean energy, data centres, telecommunications, water, airports, smart cities and transport networks. These are proposed sectors, not a list of contracted projects already under construction."),
        ("Humanitarian themes to raise first", "Recommend a first discussion on Microsoft licensing and staff continuity, accountable payroll/card services, healthcare-provider payments, education access, water and food-security projects, and digital infrastructure supporting audited grant delivery. These are recommendations selected for their connection to the requested relationship, not evidence of Investec appetite or local project approvals."),
        ("Country evidence and Uganda", "The 13 August 2026 collection manifest provides a country-by-country proposal inventory. Uganda's executive pack describes eligible national programmes whose categories, beneficiaries, milestones, procurement and drawdowns remain to be agreed. The full country appendix preserves each proposed USD envelope but omits unsupported local-FX claims. Country-pack presence must not be described as an operating project, executed national mandate or disbursement. Kingdom participation requires a separate verified register.")
    ], "U C", ("pipeline", ["Proposal inventory", "Qualified sponsor", "Funded project case", "Measured delivery"])),
    section("Capital formation and strategic targets", [
        ("Supplied initial capital concept", "The framework describes US$100 million from Investec, US$100 million from Kore Nation and US$300 million from strategic partners, totalling US$500 million. These are proposed contributions, not subscriptions, received funds or commitments by named partners. Strategic-partner capital is not reconciled with a two-party 51/49 shareholding: equity, non-voting equity, debt or another instrument must be specified, including dilution and control effects."),
        ("Growth ambitions, not a forecast", "The supplied framework targets a US$5 billion capital platform within 36 months and, over five years, US$25 billion-plus assets under administration, US$10 billion-plus infrastructure originations, 50-plus sovereign/institutional clients, 10-plus markets and US$500 million-plus annual revenue. They are negotiation ambitions only. No probability, base case, valuation or return forecast is established by them; distinguish AUA, AUM, lending originations, revenue and regulatory capital."),
        ("Market sequencing", "The supplied first-phase priorities are South Africa, the United Kingdom and the United States. Later opportunities include UAE, Saudi Arabia, Switzerland, Singapore, other African jurisdictions and Latin America. Entry must follow local permissions, banking/correspondent access, tax, data and conduct review. A 30/60/90-day discussion plan is not a commitment to obtain licences or commence banking within 90 days.")
    ], "U", ("capital", ["US$100m / bank", "US$100m / Kore", "US$300m / partners", "US$500m / proposed"])),
    section("The 130% placement proposal", [
        ("Confirmed calculation basis", "P = 1.30 x B. Each percentage uses B, not P or the allocation tranche. B = US$500 million is the requested usable amount; the 30% allocation schedule is US$150 million and the fully funded pool would be US$650 million. B may be met by available cash or an existing credit line confirmed drawable by Investec. The cash-pool arithmetic is not a credit approval: an undrawn facility does not fund allocations. Any credit-funded portion, drawdown and additional allocation funding must be separately agreed; the two alternatives must not be double-counted."),
        ("Customer access and bank use", "Kore requires usable access on authorised instructions, not blocked collateral or an unavailable memorandum balance. Investec must confirm cash availability or the actual drawable facility amount, with conditions, restrictions, pricing, permitted uses and expiry. A facility subject to unmet conditions is not described as immediately available. Any bank-use arrangement must be expressly agreed and compatible with customer access. This proposal gives no blanket authority to draw credit, pay a bond demand or use restricted client assets."),
        ("Account balance is not an executed withdrawal", "After allocating US$150 million, US$500 million remains available in Kore Collective's account under the requested terms. Making the balance disposable does not itself spend it or reduce it to zero. Subsequent authorised payments reduce the available balance by their actual amounts. Kore Collective's separate 5% allocation is US$25 million, giving it US$525 million in combined proposed principal and allocation; the allocation's destination and posting must be recorded separately. A complete US$500 million withdrawal would exhaust the principal component only, not establish that any such withdrawal has occurred.")
    ], "U", ("waterfall", ["B / US$500m available", "P / US$650m pool", "US$150m allocated", "B / customer disposal"])),
    section("Distribution controls and counterparties", [
        ("The commercial schedule", "The proposed shares of B are: 7% Investec; 5% SARB/Government; 5% Kore Collective; 5% Perpetual Trade; 3% Mandate; 3% KoreNation; 1% Support Staff; 1% Everyone Else. Together they allocate the additional 30% of B. Each entry needs an identified legal recipient, purpose, fee/tax classification, entitlement trigger, contract, disclosure and appropriate approval. Everyone Else is a collectively capped 1% line, not 1% for each additional party. No distribution is authorised by this publication."),
        ("Government/SARB and intermediary payments", "The government/SARB line is a proponent request, not an assertion that a public body charges, accepts or endorses such a percentage. Do not pay to procure influence, approval or access. Obtain the lawful basis, proper public recipient and independent compliance advice; if absent, exclude the line and renegotiate the schedule expressly. Mandate, support-team and other-party allocations similarly require services, beneficial-owner checks and evidence, not unnamed pass-through commissions."),
        ("Perpetual trade and related parties", "The 5% trade allocation requires a defined strategy, authorised manager, custody, asset eligibility, leverage limits, liquidity, loss controls, fees and audited reporting. It is not a guaranteed-return trading programme. Related-party allocations require conflicts management and independent approval. Distinguish programme-beneficiary money, investment capital, bank fees, distributions and tax liabilities; none is interchangeable merely because it is in one proposed pool.")
    ], "U F"),
    section("Replenishment and liquidity facilities", [
        ("The proposed 40% replenishment uplift", "Kore proposes to replenish utilised funds plus 40% promptly after agreed use. A possible drafting basis is replenishment R = 1.40 x authorised utilisation D, but the base, timing, settlement currency, caps, source, callable amount and consequences of non-performance remain to be agreed. This is an undertaking proposed for negotiation, not proof of immediately available liquidity. Do not confuse this uplift with the initial 130% placement."),
        ("15% cost of capital is not automatically 15% IRR", "Kore also offers to evaluate supplying funding the bank requires at a 15% cost of capital or internal rate of return. Those are different pricing concepts. A flat fee, annual simple rate and cash-flow IRR require different calculations. Agree tenor, drawdown, interest dates, compounding/day-count, fees, principal repayment, security, tax and cash-flow treatment before quoting an enforceable price. No unlimited facility, unconditional liquidity support or accepted credit line exists by virtue of this offer."),
        ("Bond demands and continued deployment", "For any bond presented, determine issuer, beneficiary, governing terms, authenticity, demand compliance, maturity, authority and bank exposure before payment. A request to call a bond is not proof that a payable obligation exists. If independently verified records establish prior bank utilisation of funds attributable to Kore, Kore is willing to discuss leaving agreed funds deployed in exchange for negotiated economic or equity participation; no prior utilisation or equity entitlement is asserted as fact.")
    ], "U P", ("facility", ["Authorised use D", "Evidence + limits", "Proposed 1.40 x D", "Independent reconciliation"])),
    section("Optional debt transfer and write-off", [
        ("Broad invitation, scheduled acceptance", "Investec may propose any debt it wishes Kore Collective or the JV to consider accepting. Broad submission does not equal automatic assumption of every liability. Each portfolio needs a schedule identifying the type of exposure, legal creditor/debtor, principal, currency, interest, security, guarantees, arrears, litigation, jurisdiction, maturity, documentation and transfer restrictions. Loans owned by the bank and debts owed by the bank are legally and economically different propositions."),
        ("The proposed customer-debit mechanism", "Kore asks to evaluate a linked transaction in which a cash amount equivalent to an agreed debt amount is paid to Kore and the relevant debt is transferred or debited to Kore, followed by a properly authorised write-off on Kore's side. This is a commercial structuring request, not a journal-entry instruction. Define consideration, settlement source, who acquires which claim or liability, releases, consents, tax, capital and disclosure; commission independent accounting and legal analysis before any execution."),
        ("Accounting and borrower rights remain separate", "A debit or accounting write-off does not automatically extinguish a borrower's legal obligation or qualify Investec for derecognition, capital relief or tax relief. Preserve borrower/guarantor rights, servicing obligations, data permissions and lawful collection/forbearance processes. Assignment, novation, debt forgiveness and accounting loss recognition each need their own analysis. Keep the urgent US$10 million and US$500 million requests separate unless a specific, documented linkage is expressly accepted by both parties.")
    ], "U", ("debt", ["Portfolio proposed", "Value + legal review", "Documented transfer", "Separate write-off decision"])),
    section("ACE portfolio: scope and admission", [
        ("What is being offered for examination", "The proponent describes 600 billion of fixed assets and 100 trillion of in-ground assets as part of an ACE Global opportunity. Currency and exact beneficial-interest perimeter were not stated with those headlines. The attached originals contain different figures and status categories; none should be blended into an asserted Kore-owned AUM total. The binder offers the source documents for examination, not an independent valuation or an ownership attestation."),
        ("The two supplied originals", "The 4 July 2026 mine-concessions presentation covers concessions in different registration/completion states and a range of minerals and geographies. The F-A2 version 6 presentation covers copper powder, nickel wire, gold wire, gemstones and other stated categories across registered and pending files. Registered-for-processing language in a presentation does not establish regulator-issued mining rights, transferable title, custody, reserves, commercial recoverability or a realizable sale price."),
        ("The admission process", "For each asset obtain competent owner authority, title chain, beneficial interest, encumbrance and sanctions/origin review, custody/physical inspection, quantity and unit reconciliation, independent technical/resource evidence, valuation date/method, costs and transferability. Exploration licences are not proven reserves; in-ground gross estimates are not bankable cash. Admit only the independently accepted interest at the accepted valuation/haircut, separately tracking rejected, pending and restricted assets. The originals are appended unaltered with provenance hashes.")
    ], "U", ("assets", ["Asserted portfolio", "Title + technical evidence", "Independent valuation", "Admitted interest only"])),
    section("Instruments, NCDs and credit lines", [
        ("Instrument programme request", "Kore requests evaluation of its credit lines and a corporate NCD programme, including an NCD that the bank may agree to issue or recognise on its balance sheet. Issuer, holder, underlying consideration, funding, ranking, interest, maturity, transferability, identifiers, register, custody and repayment source must be specified. A proponent cannot create a liability on a bank's balance sheet merely by issuing a document naming the bank."),
        ("A register is not issuer confirmation", "The NCD appendix reproduces safe fields from a specifically identified 24 May 2026 internal snapshot. It contains entries attributed to third-party organisations and internal ISSUED/REGISTERED labels. Those labels do not establish that the named organisation issued, approved, owes or recognises the instrument, or that Kore owns an enforceable claim. Other snapshots differ; the selected appendix is not represented as the unique authoritative list requested by the owner."),
        ("Acceptance and lifecycle", "Require independently obtained issuer/agent/custodian confirmation, executed terms, subscription/payment evidence, legally enforceable ownership and applicable identifier checks. Separate NCDs, notes, bonds, guarantees, balance-sheet entries and digital representations. Tokenisation and internal anchoring do not cure title or create redemption rights. Agree credit assessment, limits, valuation, haircut, maturity, default, servicing and periodic confirmation before accepting a line or instrument as collateral or liquid resources.")
    ], "U N G L"),
    section("Accounts, payroll and KoreOne cards", [
        ("The requested account family", "Open eligible corporate operating, treasury, foreign-currency, collections, payment, payroll and card-settlement accounts, together with appropriate custody, escrow or safeguarding arrangements where lawful. Personal accounts are separate relationships requiring each person's consent and eligibility. Kingdom and company funds need distinct legal ownership, mandates, restrictions and statements, not an undifferentiated common account."),
        ("Urgent payroll operating model", "Confirm an accountable bank delivery team, salary-file/API specification, beneficiary validation, authorisation matrix, funding cutoff, duplicate controls, release receipt and exception/return reports. Agree secure handling of the payroll roster, rejection correction and employee communication. Microsoft licensing and emergency relief may have different recipients and evidence requirements from salary payments; do not disguise them as payroll or invent amounts for individual staff."),
        ("KoreOne issuance request", "Seek an expedited feasibility and onboarding plan for debit, prepaid or corporate cards as agreed, with bank/scheme sponsor responsibilities, permitted branding, BIN/scheme arrangements, funding, limits, fraud controls, customer support, disputes and chargebacks. Agree physical/virtual availability, personalisation security, activation and issuance timelines. A branded prototype is not an issued payment card and this binder promises no unapproved credit, limit or delivery date.")
    ], "U P", ("accounts", ["Corporate + treasury", "Payroll + personal", "Card funding + settlement", "Statements + reconciliation"])),
    section("Full bank integration blueprint", [
        ("Connected channels, controlled permissions", "Propose bank-approved API, host-to-host and secure file channels for accounts, balances, payment status, payroll and statements, with portal fallbacks and named support. Agree OAuth/mTLS or bank-prescribed authentication, separate production/test identities, scoped permissions, key/certificate rotation, request signing where supported and secure secret custody. No credentials are embedded in this document. Full integration is scoped cooperation, not unrestricted access to the bank."),
        ("Bank source to Kore control plane", "Bank-originated statements/advice feed validation, quarantine and exact reconciliation before publication into treasury views, internal ledgers or client dashboards. Select supported ISO 20022 payment/status/advice profiles with the bank; camt.053 and MT940 serve agreed statement roles. Preserve original evidence, correlation/causation IDs, timestamps, currency and source versions. A receipt from an internal API or a blockchain anchor is not final bank settlement."),
        ("Testable acceptance", "Demonstrate authentication failure, replay/duplicate protection, permissions, rejected beneficiary, timeouts, uncertain status, return/reversal, statement duplication, cross-currency reconciliation, outage/recovery and incident escalation. No retry follows a timeout without checking the bank's state. Separate maker, checker and reconciliation reviewer. Adopt service-level objectives, recovery targets, audit retention and launch sign-off only after joint tests. This is a blueprint, not evidence of live integration.")
    ], "U P G", ("integration", ["Investec channels", "Validate + quarantine", "Reconcile + approve views", "Treasury / payroll / cards"])),
    section("Genesis Block 07 and the monetary layer", [
        ("Technology proposed for due diligence", "Internal architecture describes GenesisBlock07.Module for anchoring/signatory functions, MoneySupply.Module for supply accounting, M1TokenDeployment.Module for token lifecycle and ExchangeLiquidity.Module for integration. The LIFE monetary-layer blueprint describes reserve-attested units, eligibility of verified unencumbered assets, supply constraints and settlement evidence. Offer source review, demonstrators, threat models and independent tests before adopting any component."),
        ("What an anchor does and does not prove", "A cryptographic reference can support integrity and traceability of a specific record. It does not establish that an asset exists, belongs to the proponent, has the asserted value, is unencumbered or is accepted by a bank. Digital supply accounting is not statutory monetary authority; a token representation is not cash, a deposit guarantee or a redemption promise without enforceable rights and evidenced reserves."),
        ("Quantum stack and commercial boundaries", "Kore offers a full-stack technical assessment covering identity, policy, integration, observability, custody/signing interfaces and migration planning for cryptographic resilience. The word quantum is a proposed positioning, not a certification, performance result or proof of deployed post-quantum security. Require algorithm/key-management review, independent security testing, SBOM/provenance, licence/IP rights, data-residency review, measured performance, continuity testing and bank acceptance before production use.")
    ], "U G L", ("technology", ["Source evidence", "Identity + policy", "Integrity + traceability", "Independent bank verification"])),
    section("China, correspondents and Ajax", [
        ("China route and quota", "Kore reports an extremely large China route and quota and offers to introduce the opportunity for Investec assessment. No quota amount, approving authority, beneficiary, permitted asset/currency flow, validity period or utilisation evidence is established here. Request original authority-issued documentation, legal rights, counterparty checks and independent bank confirmation. Avoid pricing or committing a route until its precise nature and applicable restrictions are known."),
        ("ABN AMRO and ClearBank", "Kore seeks to leverage any relevant Investec relationships with ABN AMRO and ClearBank for custody, clearing, settlement or treasury opportunities. This is a request for introductions and bank-confirmed capability, not a statement that such relationships or service permissions exist. Each bank must confirm the entity, jurisdiction, permitted products, onboarding, account capacity, settlement finality and contractual responsibilities; no correspondent access is assumed."),
        ("Ajax Amsterdam primary sponsorship", "Offer to explore an Ajax Amsterdam primary-sponsorship opportunity as a separate strategic-marketing discussion. Rights ownership, availability, authorisation to offer those rights, exclusivity, term, territory, brand approvals, category conflicts and price remain unverified. Obtain direct club/rightsholder confirmation before any representation of appointment. Do not use the club crest or imply endorsement, and do not make sponsorship a condition for funds release, banking access or regulatory approval.")
    ], "U"),
    section("Risk, conduct and asset protection", [
        ("An institutional risk perimeter", "Build credit, counterparty, market, liquidity, operational, cyber, conduct, financial-crime and legal-risk controls around the proposed activities. Identify beneficial owners and authorised representatives; review sanctions, politically exposed persons, source of wealth/funds, asset origin and suspicious discrepancies. No claim of sovereign character removes ordinary due-diligence requirements or permits unverified funds to be booked as available."),
        ("Conflicts and restricted-purpose funds", "Related-party distributions, the government/SARB line, intermediary fees, debt portfolios and bank use of client assets require independent review and explicit contracts. Separate grant funds, client assets, proprietary capital and operating liquidity. Record restrictions and reconcile them before use. The proposed 20% of global recapitalisation for Africa needs a defined denominator, eligible purposes, legal recipient, timing and funding source; it is not a verified allocation or government commitment."),
        ("Insurance, data and failure response", "Assess professional, crime/cyber and custody coverage as appropriate rather than asserting existing insurance. Establish privacy, complaints, incident reporting, recovery and independent assurance. Stop affected new commitments when evidence or controls fail, while preserving lawful continuity for existing obligations. Security or compliance claims must be backed by current, scope-specific evidence; this binder does not certify any institution or system.")
    ], "U A F"),
    section("A practical engagement programme", [
        ("At the outset: evidence and urgent response", "Complete secure counterpart identification/NDA, the mandatory bank-issued statement exchange, restriction/availability clarification and discrepancy handling. Ask Investec to decide the dated US$10 million request and provide a route for the broader US$500 million, payroll and KoreOne services. Record approvals, outstanding documents, bank cutoffs and accountable owners; do not condition existing lawful service delivery on agreeing unrelated JV economics."),
        ("Days 1-30 and 31-60: proposed milestones", "First 30 days: joint steering committee, regulatory-perimeter assessment, source-room verification, commercial term comparison, selected client/project qualification and integration discovery. By 60 days: draft term sheet, contribution/instrument design, operating model, custody/asset-admission standards, statement/payment specifications and a test plan. These are proposed review milestones, not assured licence or onboarding dates."),
        ("Days 61-90 and beyond", "Target negotiated definitive documents, required consents, selected pilot approval and controlled technical/service rehearsal where feasible. Production release follows actual legal, bank, funding, security and operational acceptance; it is not promised merely because 90 days elapsed. Establish regular board/steering reporting, risk reviews and measurable service outcomes, with a staged expansion decision for each jurisdiction and product.")
    ], "U P", ("timeline", ["Opening evidence", "30-day feasibility", "60-day design", "90-day decision gates"])),
    section("Term sheet: decisions to conclude", [
        ("Economics and ownership", "Agree 51/49 or another expressly accepted split; reconcile the proposed 3+3+1 board with control and reserved matters; value each contribution; determine the US$300 million strategic-partner capital instrument and dilution; set capital calls, dividends, transfer rights, exit and deadlock. Confirm P = 130% of B with 30% of B allocated and B = US$500 million available for disposal in Kore Collective's account. Leaving funds at Investec does not require them to be blocked. Agree customer access and any bank-use terms expressly, without confusing availability with an executed withdrawal."),
        ("Facilities and services", "Separate contracts for accounts/payroll/cards, asset management/advice/custody, bank liquidity use, 40% replenishment, 15% pricing, bonds, NCDs, accepted credit lines, debt transfers and any equity-for-continued-use arrangement. Define parties, rights, limits, tenor, pricing, reporting, tax, default, security, governing law and dispute forum. Do not treat a signed umbrella proposal as authority for all transactions."),
        ("Evidence and communications", "Authenticate supplied bank comments and obtain Investec's current authorised position. Reconcile ACE headline claims to original schedules; obtain kingdom mandates and country project dossiers; review the supplied Sovereign Licenses & Registrations Compendium (DOC-20260528-WA0032.pdf) and AFRA's public directory at https://afra.korenet.cloud/directory.html; confirm the authoritative NCD list, China and sponsorship rights. Publication is not independent statutory verification. This is a confidential executive discussion proposal for professional review, not a prospectus, bank instruction or certificate of funds.")
    ], "U C N"),
]


CHAPTERS.insert(2, section("Existing credit-line alternative", [
    ("An alternative source of usable liquidity", "Kore Collective is willing for Investec to meet the US$500 million availability request by making one of Kore's existing credit lines available for authorised drawdown instead of requiring an immediate outward cash transfer. Identify the exact borrower, lender, facility agreement and approved purpose. If another lender provides the line, agree Investec's role and obtain direct lender confirmation and any necessary consents; do not treat a third-party commitment as Investec cash."),
    ("What the bank must confirm", "Require a dated, authenticated bank or lender confirmation stating the approved limit, currency, amount already utilised, available drawable amount, expiry, tenor, conditions precedent, security, guarantees, permitted uses, fees, interest basis, repayment, drawdown notice, cancellation rights and restrictions. A headline limit of US$500 million is insufficient if utilisation or unmet conditions reduce access. Confirm whether Microsoft licensing, staff relief and payroll are permitted uses and establish their drawdown and payment sequence."),
    ("Keep the balances and economics separate", "An undrawn facility is borrowing capacity, not deposited cash, ownership of funds or proof of completed release. Record facility availability, actual drawdowns, credited cash, repayments and charges separately. P = US$650 million and US$150 million allocations remain the proposed fully funded cash schedule, not an assumption that a US$500 million facility also finances the allocation tranche. If the entire pool were borrowed, the bank would need to approve that scope expressly; no US$650 million facility is requested as already approved. Pricing for this bank-to-Kore line is separately negotiated and is not automatically the 15% proposed for Kore funding the bank.")
], "U P", ("facility", ["Identify facility", "Confirm drawable limit", "Authorised drawdown", "Reconcile credited cash"])))

CHAPTERS.insert(6, section("Four complementary operating divisions", [
    ("I / Sovereign banking and treasury", "Serve appropriately verified governments, kingdoms, indigenous entities, sovereign investors, public authorities and development agencies. Proposed services include treasury operations, reserve and liquidity management, custody, settlement and strategic advice. Each client's competent authority, legal status and product eligibility must be determined independently; the description sovereign is not an exemption from the bank's ordinary duties."),
    ("II / Infrastructure and project finance", "Assess green hydrogen, energy, water, data centres, telecommunications, airports, smart-city and transport projects. Potential products include project and syndicated finance, structured facilities, credit enhancement, export-finance arrangements and public-private partnerships. Require an actual sponsor, feasibility, permits, procurement, environmental/social review and a supportable repayment or grant basis before a project becomes an origination opportunity."),
    ("III / Institutional banking", "Target eligible pension funds, family offices, asset managers, private equity, sovereign investors and enterprises. Consider corporate accounts, treasury/FX, custody, trade finance and appropriately distributed structured products. Suitability, disclosure, exposure limits, fees and conflicts need product-specific controls. A market opportunity is not a mandate or a bank commitment to extend credit."),
    ("IV / Digital financial infrastructure", "Offer the identity, integration, settlement-evidence, asset-representation and observability stack for technical and commercial review. Digital custody, tokenisation and smart-contract functions require their own permissions, enforceable rights, custody controls and bank-approved interfaces. The technology division supplies demonstrable systems and supported services, not a new legal source of money or a substitute for verified reserves.")
], "U P G L"))

CHAPTERS.insert(9, section("Kingdom financial advisory service", [
    ("A mandate-led advisory relationship", "Offer participating kingdoms a dedicated relationship team and access to appropriately qualified and authorised financial advisers. The scope would cover asset mapping, treasury policy, investment objectives, liquidity planning, risk, project prioritisation and financing alternatives. Name the client and competent instructing authority first; advice to a legal entity is distinct from personal advice to its representatives and from advice to citizens."),
    ("Suitability, custody and control", "Agree objectives, constraints, time horizon, risk tolerance, spending requirements, restrictions and permitted investments in a documented mandate. Separate advice-only, discretionary management and custody powers. Verify adviser permissions and disclose fees, commissions, bank product incentives, related-party interests and any referral payments. Client funds remain in the agreed legal custody and ownership structure; no adviser may infer unrestricted transfer authority from a broad relationship letter."),
    ("Service and reporting standards", "Propose a named lead, service schedule, periodic portfolio and risk reporting, fee transparency, valuation policy, independent review and a complaint/escalation route. Tailor language and decision materials to each competent client body. Review mandates and valuations after material changes and preserve termination and asset-transfer rights under the agreements. The 300-kingdom statement is a proponent relationship claim, not evidence that advisers are appointed or that those assets are already under management.")
], "U A", ("advisory", ["Competent client", "Defined objectives", "Authorised advisers", "Independent reporting"])))


def money(value):
    return f"{Decimal(str(value)):,.2f}"


class Binder:
    def __init__(self, path):
        self.canvas = Canvas(str(path), pagesize=(WIDTH, HEIGHT))
        self.canvas.setTitle("KoreNation | Investec Strategic JV Proposal | Kore Collective")
        self.canvas.setAuthor("KoreNation / Kore Collective - executive discussion draft")
        self.page = 0
        self.contents = []
        self.checks = []

    def mark(self, name, left, top, width, height):
        source, crop = BRAND_ASSETS[name]
        with Image.open(REPO / source) as image:
            # .convert("RGB") here previously dropped the alpha channel before
            # drawImage(mask="auto") ever saw it, so every transparent asset
            # (including the just-fixed logo) still painted its old white box.
            has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
            artwork = image.crop(crop).convert("RGBA" if has_alpha else "RGB")
            self.canvas.drawImage(ImageReader(artwork), left, HEIGHT - top - height,
                                  width, height, preserveAspectRatio=True, anchor="c", mask="auto")

    def text(self, value, left, top, size=11, color=INK, font="Arial", width=754):
        style = ParagraphStyle("text", fontName=font, fontSize=size, leading=size * 1.4,
                               textColor=HexColor(color), spaceAfter=0)
        paragraph = Paragraph(html.escape(value).replace("\n", "<br/>"), style)
        _, height = paragraph.wrap(width, HEIGHT)
        assert top + height < HEIGHT - 44, (self.page, value[:65], top, height)
        paragraph.drawOn(self.canvas, left, HEIGHT - top - height)
        self.checks.append({"page": self.page, "text": value[:45], "bottom": top + height})
        return top + height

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
        self.canvas.drawString(48, 27, "CONFIDENTIAL / DISCUSSION DRAFT / 09 SEP 2026 / NOT INVESTEC-ISSUED")
        self.canvas.drawRightString(802, 27, f"{self.page:02d}")
        self.mark("seal", 813, 10, 30, 30)

    def diagram(self, labels, top=175, kind="process"):
        if kind in {"ownership", "capital", "waterfall"}:
            if kind == "ownership":
                parts = [(Decimal("0.51"), "Kore / 51%", FOREST), (Decimal("0.49"), "Investec / 49%", NAVY)]
                caption = "Proposed economics. Board composition and reserved matters are negotiated separately."
            elif kind == "capital":
                parts = [(Decimal("0.2"), "Bank / US$100m", NAVY), (Decimal("0.2"), "Kore / US$100m", FOREST),
                         (Decimal("0.6"), "Strategic partners / US$300m", NAVY)]
                caption = "US$500m proposed capitalisation. Contributions and the partner instrument are not committed."
            else:
                parts = [(Decimal(30) / 130, "Allocated / 30% of B", NAVY),
                         (Decimal(100) / 130, "Available balance / 100% of B", FOREST)]
                caption = "P = 1.30 x B. Widths show 30:100 parts of P; B remains in the account, available for disposal."
            left = 48.0
            for fraction, label, color in parts:
                segment = float(fraction) * 754
                self.canvas.setFillColor(HexColor(color))
                self.canvas.rect(left, HEIGHT - top - 72, segment, 72, fill=1, stroke=0)
                self.text(label, left + 12, top + 24, 12, WHITE, "Arial-Bold", segment - 24)
                left += segment
            self.text(caption, 48, top + 82, 9, FOREST)
            return top + 123
        if kind in {"layers", "integration", "technology", "accounts"}:
            for index, label in enumerate(labels):
                left = 48 + (index % 2) * 390
                row = top + (index // 2) * 54
                self.canvas.setFillColor(HexColor(PAPER))
                self.canvas.rect(left, HEIGHT - row - 43, 364, 43, fill=1, stroke=0)
                self.canvas.setFillColor(HexColor(NAVY if index % 2 == 0 else FOREST))
                self.canvas.rect(left, HEIGHT - row - 43, 42, 43, fill=1, stroke=0)
                self.text(f"{index + 1:02d}", left + 9, row + 10, 15, WHITE, "Georgia", 28)
                self.text(label, left + 55, row + 10, 12, NAVY, "Arial-Bold", 295)
            self.canvas.setStrokeColor(HexColor(GOLD))
            self.canvas.setLineWidth(2)
            self.canvas.line(427, HEIGHT - top - 8, 427, HEIGHT - top - 96)
            return top + 123
        width, gap = 177, 15
        for index, label in enumerate(labels):
            left = 48 + index * (width + gap)
            self.canvas.setFillColor(HexColor(NAVY if index % 2 == 0 else FOREST))
            self.canvas.rect(left, HEIGHT - top - 101, width, 101, fill=1, stroke=0)
            self.text(f"0{index + 1}", left + 14, top + 10, 21, GOLD, "Georgia", width - 28)
            self.text(label, left + 14, top + 48, 12, WHITE, "Arial-Bold", width - 28)
            if index < 3:
                self.canvas.setStrokeColor(HexColor(GOLD))
                self.canvas.setLineWidth(2)
                middle = HEIGHT - top - 50
                self.canvas.line(left + width + 2, middle, left + width + gap - 2, middle)
        return top + 123

    def table(self, rows, widths, top, size=10):
        styles = [ParagraphStyle("body", fontName="Arial", fontSize=size, leading=size * 1.35,
                                 textColor=HexColor(INK)),
                  ParagraphStyle("head", fontName="Arial-Bold", fontSize=size, leading=size * 1.35,
                                 textColor=HexColor(WHITE))]
        cells = [[Paragraph(html.escape(str(cell)), styles[1 if row == 0 else 0]) for cell in values]
                 for row, values in enumerate(rows)]
        table = Table(cells, colWidths=widths)
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)),
                                  ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor(PAPER), HexColor(WHITE)]),
                                  ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 9),
                                  ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                                  ("TOPPADDING", (0, 0), (-1, -1), 8),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        _, height = table.wrap(sum(widths), HEIGHT)
        assert top + height < 790, (self.page, "table overflow", height)
        table.drawOn(self.canvas, 48, HEIGHT - top - height)
        return top + height

    def chapter(self, chapter):
        self.start(chapter["title"])
        top = self.diagram(chapter["diagram"][1], kind=chapter["diagram"][0]) if chapter["diagram"] else 179
        for heading, body in chapter["paragraphs"]:
            top = self.text(heading, 48, top, 15, FOREST, "Arial-Bold") + 6
            top = self.text(body, 48, top, 13, width=754) + 15
        self.text("Source basis: " + chapter["sources"] + " / see source register. Proposed terms are not bank acceptance.",
                  48, 771, 8, FOREST)

    def plate(self, kind):
        if kind == "structure":
            self.start("One partnership. Distinct responsibilities.", "Visual brief 01 / proposed institutional design", dark=True)
            self.text("51%", 48, 191, 77, GOLD, "Georgia", 330)
            self.text("KORE SIDE", 52, 306, 13, WHITE, "Arial-Bold", 330)
            self.text("49%", 460, 191, 77, GOLD, "Georgia", 330)
            self.text("INVESTEC", 464, 306, 13, WHITE, "Arial-Bold", 330)
            panels = [
                ("ASSET MANAGEMENT + ADVICE", "Kingdom and institutional mandates; individually established title, custody, discretion and advisory obligations."),
                ("BANKING + TREASURY", "Bank-approved accounts, liquidity, FX, payments, payroll and KoreOne services within an agreed permission perimeter."),
                ("DEVELOPMENT + GRANTS", "AFRA-AID country and kingdom proposals; local eligibility, funded commitments and accountable providers."),
                ("TECHNOLOGY + ASSURANCE", "KoreNet and Genesis architecture; source evidence, secure integration, reconciliation and independent testing.")]
            for index, (heading, body) in enumerate(panels):
                left, top = 48 + (index % 2) * 390, 369 + (index // 2) * 158
                self.canvas.setStrokeColor(HexColor(GOLD))
                self.canvas.line(left, HEIGHT - top, left + 364, HEIGHT - top)
                self.text(heading, left, top + 18, 12, GOLD, "Arial-Bold", 354)
                self.text(body, left, top + 51, 12.5, WHITE, width=354)
            self.text("Proposed economics are not governance consent or a licence. Client assets remain distinct from JV capital and bank-owned resources. All operating authority and contributions require documented agreement. Sources: U A P G.", 48, 737, 10, WHITE)
        elif kind == "economics":
            self.start("US$500m available. US$150m allocated.", "Visual brief 02 / available principal and allocations")
            self.text("The additional 30% of B funds the agreed allocation schedule.", 48, 168, 20, FOREST, "Georgia")
            self.text("Kore Collective available principal B", 48, 228, 12, NAVY, "Arial-Bold", 340)
            self.text("US$500m", 48, 253, 43, NAVY, "Georgia", 360)
            self.text("Initial pool P = 1.30 x B", 452, 228, 12, FOREST, "Arial-Bold", 345)
            self.text("US$650m", 452, 253, 43, FOREST, "Georgia", 360)
            self.diagram([], top=346, kind="waterfall")
            self.text("US$150m", 48, 497, 34, NAVY, "Georgia", 350)
            self.text("30% of B / proposed allocations", 48, 552, 12, NAVY, "Arial-Bold", 350)
            self.text("US$500m", 452, 497, 34, FOREST, "Georgia", 350)
            self.text("100% of B / available in Kore Collective's account", 452, 552, 12, FOREST, "Arial-Bold", 350)
            self.canvas.setStrokeColor(HexColor(GOLD))
            self.canvas.line(48, HEIGHT - 603, 802, HEIGHT - 603)
            self.text("Funds can stay at Investec and remain disposable", 48, 626, 23, NAVY, "Georgia")
            self.text("US$650m - US$150m allocations = US$500m available principal. No immediate outward payment is assumed. Kore Collective's separate 5% allocation is US$25m: US$525m combined proposed principal and allocation. Actual payments reduce availability; the bank must confirm that funds are usable and disclose restrictions. Source: U; independent Decimal arithmetic, not a bank balance confirmation.", 48, 677, 12)
        elif kind == "integration":
            self.start("Evidence travels with every transaction.", "Visual brief 03 / proposed full-bank integration")
            self.text("Four controlled boundaries, from bank record to citizen or institutional service.", 48, 174, 16, FOREST, "Georgia")
            for index, (heading, body) in enumerate([
                ("BANK-ORIGINATED CHANNELS", "API / host-to-host / secure files / portal. Agreed statement and payment profiles; authenticated origin and timestamps."),
                ("VALIDATE AND QUARANTINE", "Schema, identity, permission, duplicate and replay checks. Preserve originals; reject or quarantine unsupported and conflicting evidence."),
                ("RECONCILE AND AUTHORISE", "Separate maker, checker and reviewer. Match account, currency, amount, value date and source status; a timeout remains unknown."),
                ("DELIVER AND ASSURE", "Treasury, payroll, cards and reporting. Role-limited views, accountable exceptions, incident response and tested continuity.")]):
                top = 246 + index * 114
                self.canvas.setFillColor(HexColor(NAVY if index % 2 == 0 else FOREST))
                self.canvas.rect(48, HEIGHT - top - 92, 59, 92, fill=1, stroke=0)
                self.text(f"{index + 1:02d}", 59, top + 28, 26, WHITE, "Georgia", 45)
                self.text(heading, 127, top + 4, 13, FOREST, "Arial-Bold", 667)
                self.text(body, 127, top + 32, 13, width=667)
                self.canvas.setStrokeColor(HexColor(GOLD))
                self.canvas.line(127, HEIGHT - top - 92, 802, HEIGHT - top - 92)
            self.text("An internal receipt or Genesis anchor can preserve evidence integrity; it cannot replace bank confirmation of funds or final credit. No production credentials, transaction instructions or live-system claims appear in this blueprint. Sources: U P G L.", 48, 725, 11)
        else:
            self.start("An asset claim is the beginning, not AUM.", "Visual brief 04 / independent asset admission")
            self.text("Admit only the legally owned, transferable interest accepted after independent review.", 48, 174, 16, FOREST, "Georgia")
            self.table([("Evidence layer", "Required question", "Do not substitute"),
                        ("Identity and mandate", "Who owns the interest and who may instruct?", "A title, introduction or unsigned mandate."),
                        ("Rights and restrictions", "Are title, scope, expiry and transfer rights verified?", "Registration-for-processing language."),
                        ("Physical / technical", "Are existence, location, quality and quantities evidenced?", "Mixed-unit totals or unverified custody claims."),
                        ("Value and economics", "What independent valuation and restrictions apply?", "Certificate face value or gross in-ground estimate."),
                        ("Bank acceptance", "What interest and haircut has the bank actually approved?", "A token, internal balance or portfolio headline."),
                        ("Ongoing monitoring", "Are ownership, condition and eligibility still current?", "A past approval treated as perpetual.")], [159, 300, 295], 248, 12)
            self.text("The 600-billion fixed / 100-trillion in-ground headlines and the two ACE originals are proponent/source claims with different perimeters and values. Reconcile them asset by asset. Pending, restricted and rejected items remain separate from admitted assets; custody, AUA, AUM, collateral and regulatory capital are not interchangeable. Sources: U; ACE originals appended.", 48, 692, 12)


def source_record(path):
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def build():
    brand.register_fonts()
    assert brand.SERIF == "Georgia" and brand.SANS == "Arial"
    OUT.mkdir(parents=True, exist_ok=True)
    originals = OUT / "original_annexures"
    originals.mkdir(exist_ok=True)
    primary = OUT / "INVESTEC_KORE_EXECUTIVE_PROPOSAL.pdf"
    manifest_path = REPO / SOURCES["C"]
    country = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    packs = country["packs"]
    assert len(packs) == country["countryCount"] == len({pack["iso2"] for pack in packs})
    grants = sum((Decimal(pack["proposedGrantUsd"]) for pack in packs), Decimal(0))
    assert grants == Decimal(country["totalProposedGrantUsd"])
    remaining = Decimal(country["totalProposedGrantUsd"])
    for pack in reversed(packs):
        remaining -= Decimal(pack["proposedGrantUsd"])
    assert remaining == 0 and not country["fundsCommitted"] and not country["fundsDisbursed"]
    ncd_path = REPO / SOURCES["N"]
    ncd_data = json.loads(ncd_path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    instruments = ncd_data["instruments"]
    assert len(instruments) == ncd_data["total_instruments"]
    base = Decimal("500000000")
    pool = base * Decimal("1.30")
    distributed = sum((base * Decimal(rate) / 100 for _, rate in ALLOCATIONS), Decimal(0))
    residual = pool - distributed
    assert sum(rate for _, rate in ALLOCATIONS) == 30
    assert distributed == base * Decimal("0.30") == Decimal("150000000")
    assert residual == base == Decimal("500000000")
    assert distributed + residual == pool
    available_principal = residual
    kore_allocation = base * Decimal(dict(ALLOCATIONS)["Kore Collective"]) / 100
    assert available_principal == base
    assert available_principal + kore_allocation == Decimal("525000000")
    letter_path = OUT / "URGENT_USD10M_EXECUTIVE_REQUEST.pdf"
    letter = Binder(letter_path)
    letter.start("Urgent request: US$10 million", "To Investec Executive Leadership / 9 September 2026")
    top = letter.text("Dear Investec Executive Leadership,", 48, 177, 15, NAVY, "Georgia") + 22
    for paragraph in [
        "Kore Collective and KoreNation request an urgent release of US$10 million on 9 September 2026 to meet Microsoft licensing obligations and provide emergency relief for staff. Please nominate a responsible executive and operational contact immediately, confirm the evidence and authorisation requirements, and provide a same-day decision or the earliest achievable processing timetable with reasons for any delay.",
        "At the start of substantive engagement, we require an authenticated, Investec-issued camt.053 or MT940 statement for the agreed account scope, together with written clarification of restrictions and availability. This is a non-negotiable opening condition proposed by Kore. The bank must state its actual records; where those records do not support a claimed balance, please provide an accountable discrepancy response rather than an unsupported acknowledgement.",
        "We will supply the appropriate Microsoft invoice/licence evidence and confidential staff-relief and payroll schedules through an agreed secure channel. No bank details or staff personal information are included in this general executive request. Please also prioritise payroll onboarding and the feasibility of expedited KoreOne card services, subject to the relevant account, mandate, funding, scheme and compliance requirements.",
        "The US$500 million availability request may be met by verified available cash or an existing Kore Collective credit line confirmed drawable by the bank. These are alternatives, not cumulative amounts. Facility terms and permitted uses require bank confirmation; undrawn credit is not deposited cash. Please agree whether the urgent US$10 million is within or additional to that request. The separate illustrative JV capitalisation is not this liquidity request.",
        "The proposed 51% Kore / 49% Investec JV, asset-management opportunity and full integration design are set out in the accompanying binder. Existing lawful customer service should not be delayed solely pending agreement of unrelated JV economics. This letter is a request for an urgent bank decision, not a payment instruction, debt transfer, balance confirmation or representation that funds have already been released."]:
        top = letter.text(paragraph, 48, top, 12.5) + 16
    letter.text("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.", 48, top + 4, 12, FOREST)
    letter.canvas.save()
    binder = Binder(primary)
    binder.start("A partnership for\nsovereign asset stewardship", "Prepared for Investec Executive Leadership", dark=True)
    binder.text("Strategic joint venture / institutional treasury / financial inclusion", 48, 233, 18, GOLD, "Georgia")
    binder.text("KoreNation Sovereign Banking", 48, 286, 30, WHITE, "Georgia")
    binder.text("Kore Collective / institutional partnership proposal", 48, 341, 12, GOLD, "Arial-Bold")
    binder.mark("logo", 647, 261, 152, 83)
    binder.mark("crest", 647, 350, 152, 151)
    binder.text("51% Kore / 49% Investec", 48, 390, 43, GOLD, "Georgia")
    binder.text("Proposed ownership. Alternative structures supplied as Investec comments remain open for negotiation.", 48, 460, 13, WHITE, width=565)
    binder.text("FIRST PRIORITIES", 48, 554, 12, GOLD, "Arial-Bold")
    binder.text("Bank-originated funds acknowledgement at the outset.\nUS$10 million dated urgent request for licensing and staff relief.\nUS$500 million wider release request, urgent payroll and KoreOne services.", 48, 587, 17, WHITE)
    binder.text("Executive discussion draft / 9 September 2026\nPrepared from proponent instructions and identified source documents. Not an agreement, balance confirmation, bank instrument or regulatory approval.", 48, 714, 11, WHITE)
    binder.start("How to use this binder", "Reader's guide")
    binder.text("Read the executive case and immediate requirements first. The commercial chapters distinguish proposed economics from open structuring decisions. Country and NCD appendices are source inventories, not proof of operating projects or enforceable instruments. The combined binder includes the opening-condition addendum and both ACE originals after labelled divider pages.", 48, 177, 14)
    binder.table([("Section", "Reading purpose"),
                  ("Executive proposal", "Urgent requests, mandatory statements, structure, governance and contributions."),
                  ("Commercial design", "Placement pool, allocation arithmetic, liquidity, debt and instrument terms."),
                  ("Programme and integration", "KoreNation, AFRA-AID, kingdom mandates, bank interfaces and technology diligence."),
                  ("Country appendix", "All manifest-listed conditional proposals, without claiming grants or live projects."),
                  ("NCD appendix", "Selected internal corporate snapshot with explicit provenance and unverified status."),
                  ("Annexure status", "Missing sovereign-licences/projects original, source conflicts and required evidence."),
                  ("Attached originals", "Opening condition and two ACE presentations preserved without alteration.")], [180, 574], 299, 11)
    binder.text("The proposal is a discussion draft; supporting evidence is incomplete. KoreNation logos, crest and seal identify the proponent only: they do not certify sovereign status or bank/regulatory approval. No asset total is independently verified AUM and no bank acceptance or signature is represented.", 48, 703, 12, FOREST)
    for chapter in CHAPTERS:
        binder.chapter(chapter)
        if chapter["title"] in {"Ownership and governance negotiation", "The 130% placement proposal", "Full bank integration blueprint", "ACE portfolio: scope and admission"}:
            graphic = {"Ownership and governance negotiation": "structure", "The 130% placement proposal": "economics",
                       "Full bank integration blueprint": "integration", "ACE portfolio: scope and admission": "assets"}[chapter["title"]]
            binder.plate(graphic)
        if chapter["title"] == "The 130% placement proposal":
            binder.start("Allocation arithmetic, made explicit", "Calculated illustration / not a funding confirmation")
            binder.text("B = US$500,000,000 available for disposal in Kore Collective's account at Investec. P = 130% x B = US$650,000,000. The eight splits allocate the additional 30% of B (US$150,000,000). The principal need not be transferred outside the bank immediately. This is not the separate JV capitalisation.", 48, 177, 13)
            rows = [("Proposed recipient / purpose", "% of B", "Illustrative USD")]
            rows.extend((name, f"{rate}%", money(base * Decimal(rate) / 100)) for name, rate in ALLOCATIONS)
            rows.extend([("Total proposed distributions", "30%", money(distributed)),
                         ("Kore Collective available principal", "100%", money(available_principal))])
            end = binder.table(rows, [425, 85, 244], 257, 11)
            binder.text("All percentages use B. After allocations, US$500,000,000 remains available principal; no outward payment is assumed. Kore Collective's additional US$25,000,000 allocation makes US$525,000,000 combined proposed principal and allocation, with separate posting. Availability requires bank confirmation; this schedule does not authorise payment.", 48, end + 20, 12, FOREST)
    binder.start("ACE evidence reconciliation", "Portfolio claims and document boundaries")
    binder.table([("Source / claim", "Treatment in this proposal"),
                  ("Proponent: 600 billion fixed; 100 trillion in-ground", "Headline claims. Currency, asset perimeter and Kore's legally owned interest require confirmation. Not verified AUM."),
                  ("Mine portfolio / 4 July 2026", "Includes registered and pending concession categories; its estimated-value summary differs from the proponent headline. Preserve the original figures, units and statuses."),
                  ("F-A2 v6 / 4 July 2026", "Includes metals/wire/powder and gemstone schedules, with registered-ready and pending categories. Do not add units of mass and length or equate certificate values to market realizability."),
                  ("Independent admission", "Require title, custody, technical reports, valuations, restrictions and transferable interest before any asset supports AUM, collateral, capital or distributions.")], [240, 514], 177, 12)
    binder.text("The two supplied originals are included in full for controlled review. Their inclusion does not endorse the financial claims or certify mining rights, reserves, custody or ownership. A separate internal AI-authored review exists but is not privileged legal advice and has not been used as primary asset evidence or attached as counsel's opinion.", 48, 573, 13)
    binder.text("For fixed assets: obtain lot/serial identification, quantities with consistent units, assay/specification, custodian verification, insurance and a credible market valuation. For concessions: obtain authority-issued rights, expiry/transfer terms, geographic scope, technical/resource status, development economics and environmental obligations.", 48, 687, 12)
    sorted_packs = sorted(packs, key=lambda pack: pack["country"])
    for offset in range(0, len(sorted_packs), 15):
        binder.start(f"Country proposal inventory / {offset // 15 + 1:02d}", "Appendix A / conditional proposals, not funded projects")
        binder.text(f"Source C records {len(packs)} distinct country entries and a total proposed USD envelope of {money(grants)}. The manifest states NO FUNDS COMMITTED OR DISBURSED. Amounts below are its proposals, not asset values, grants awarded, cash, bank exposure or verified national commitments.", 48, 171, 10.5)
        rows = [("Country / source ISO2", "Proposed grant USD", "Evidence status")]
        rows.extend((pack["country"] + " / " + pack["iso2"], money(pack["proposedGrantUsd"]), "Conditional pack; project dossier required")
                    for pack in sorted_packs[offset:offset + 15])
        binder.table(rows, [255, 210, 289], 252, 10)
        binder.text("Programme themes: health, education, income support, housing, food systems, infrastructure, livelihoods, digital inclusion and climate resilience. These themes are not proven country-specific projects. Project names, sites, milestones and delivery evidence require separate country dossiers. Source classifications are preserved, not a sovereignty determination.", 48, 738, 8.5)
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
        binder.text(f"Selected candidate: source N, generated {ncd_data['generated_at']}. {len(instruments)} entries. This is not confirmed as the owner's intended authoritative list. Source principals and status labels are reproduced without validating issuance, holder title, identifiers, bank acceptance, credit quality or enforceability. No aggregate collateral value is calculated.", 48, 174, 11)
        rows = [("Row / attributed issuer / type", "Source principal", "Issue / maturity / source status")]
        rows.extend((f"{row['source_row']:02d} / {row['issuer_as_recorded']} / {row['type_as_recorded']}",
                     f"{row['currency']} {money(row['principal_as_recorded'])}",
                     f"{row['issue_date']} / {row['maturity_date']} / {row['status_as_recorded']}")
                    for row in safe_rows[offset:offset + 7])
        binder.table(rows, [315, 205, 234], 282, 11)
        binder.text("Third-party issuer names are internal attributions, not acknowledgements by those organisations. The owner must identify the intended list and obtain independent issuer/agent/custodian evidence. Personal holder information, account identifiers and sensitive registry details are intentionally excluded from this discussion copy.", 48, 704, 11, FOREST)
    with (OUT / "CORPORATE_NCD_CANDIDATE_INVENTORY.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(safe_rows[0]))
        writer.writeheader()
        writer.writerows(safe_rows)
    binder.start("Requested annexures: actual status", "Appendix C / no substitute certificates")
    binder.table([("Requested item", "Included evidence / outstanding requirement"),
                  ("Sovereign licences and projects document", "Exact original not identified in the targeted Downloads/repository searches. No replacement licence or invented project schedule has been produced. Owner to provide exact filename or original."),
                  ("Corporate NCD list", "A clearly labelled candidate internal snapshot is rendered in Appendix B and CSV. Multiple snapshots differ; authoritative selection and issuer verification remain outstanding."),
                  ("ACE mine portfolio", "Exact original dated 4 July 2026 appended to the combined binder and copied byte-for-byte to original_annexures."),
                  ("ACE F-A2 version 6", "Exact original dated 4 July 2026 appended to the combined binder and copied byte-for-byte to original_annexures."),
                  ("Opening bank acknowledgement condition", "Existing four-page proposal addendum appended unchanged. It is not an Investec acknowledgement."),
                  ("Supplied executive framework / bank comments", "Material terms incorporated in the main proposal. Source is user-supplied text; attribution to Investec is not independently authenticated.")], [245, 509], 177, 11)
    binder.text("The sovereign-licences dossier should identify the issuing competent authority, instrument number, holder, scope, territory, dates, validity, transfer limits and an independently verifiable source. The projects dossier should identify country/site, sponsor, approvals, funding and actual status. A proponent designation or portfolio presentation is not a substitute.", 48, 681, 11.5)
    binder.start("Source register and preparation limits", "Appendix D / provenance and review")
    top = 176
    for key, reference in SOURCES.items():
        top = binder.text(f"{key} / {reference}", 48, top, 9, width=754) + 10
    binder.text("File hashes and attachment page counts are supplied in BUILD_MANIFEST.json. The source register is not an endorsement of every assertion in a source. Internal ledger flags, source-generated statements and blockchain anchors are not independent bank or issuer evidence. No external messages, payments, securities or account changes were performed during document production.", 48, 690, 11)
    binder.canvas.save()
    editorial = OUT / "INVESTEC_PROPOSAL_EDITABLE_SOURCE.md"
    lines = ["# KoreNation / Investec executive proposal", "", "Kore Collective / sub-brand", "", "CONFIDENTIAL DISCUSSION DRAFT / 9 September 2026", ""]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], ""])
        for heading, body in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.append("Source basis: " + chapter["sources"])
    editorial.write_text("\n".join(lines), encoding="utf-8")
    annexes = []
    for filename, original_name in ACE:
        source = DOWNLOADS / original_name
        assert source.is_file(), f"Original annexure missing: {source}"
        target = originals / filename
        shutil.copy2(source, target)
        assert source_record(source)["sha256"] == source_record(target)["sha256"]
        with pymupdf.open(source) as document:
            annexes.append({"file": target, "title": original_name, "pages": len(document), **source_record(source)})
    merged = pymupdf.open(primary)
    outline = [[1, title, page] for page, title in binder.contents]
    ack_path = OUT / "OPENING_FUNDS_ACKNOWLEDGEMENT_ADDENDUM.pdf"
    assert ack_path.is_file()
    for title, path, note in [
        ("Opening funds acknowledgement condition", ack_path, "Kore-authored requirement, not a bank-issued statement or acknowledgement."),
        ("ACE A / original mine-concessions presentation", annexes[0]["file"], "Unverified source presentation. Registration categories and values are claims of its authors, not confirmed title, AUM or collateral."),
        ("ACE B / original F-A2 v6 fixed-asset presentation", annexes[1]["file"], "Unverified source presentation. No endorsement of custody, quantity, valuation or beneficial ownership is implied by inclusion.")]:
        divider = OUT / ("divider_" + str(len(merged)) + ".pdf")
        cover = Binder(divider)
        cover.start(title, "Source annexure / original pages follow", dark=True)
        cover.text(note, 48, 243, 21, WHITE, width=754)
        cover.text("The original file is preserved separately. Its pages, logos, signatures, identifiers and assertions remain source material, not newly issued or verified evidence. Distribute through a controlled confidential channel only after owner and professional review.", 48, 406, 17, WHITE)
        cover.text("SHA-256\n" + source_record(path)["sha256"], 48, 602, 12, GOLD)
        cover.canvas.save()
        outline.append([1, title, len(merged) + 1])
        with pymupdf.open(divider) as document:
            merged.insert_pdf(document)
        with pymupdf.open(path) as document:
            merged.insert_pdf(document)
        divider.unlink()
    merged.set_toc(outline)
    merged.set_metadata({"title": "KoreNation / Investec - Sovereign JV Executive Binder | Kore Collective",
                         "author": "KoreNation / Kore Collective", "subject": "Confidential proposal with unverified supporting source annexures"})
    final = OUT / "KORENATION_INVESTEC_SOVEREIGN_BINDER_BLUE_GOLD.pdf"
    merged.save(final, garbage=4, deflate=True)
    merged.close()
    manifest = {"eventType": "investec.proposal.local_build", "correlationId": str(uuid4()),
                "causationId": "owner-investec-jv-proposal-20260909", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": "COMPLETE DISCUSSION DRAFT / EVIDENCE ANNEXURES PARTLY UNRESOLVED",
                "proposal_pages": binder.page, "country_entries": len(packs), "candidate_ncd_entries": len(instruments),
                "branding": {"primary": "KoreNation", "sub_brand": "Kore Collective", "palette": "KoreNation blue and gold - owner correction",
                             "colors": {"navy": NAVY, "blue": FOREST, "gold": GOLD},
                             "assets": {name: {**source_record(REPO / source), "crop": crop} for name, (source, crop) in BRAND_ASSETS.items()}},
                "calculations": {"allocation_percent": 30, "allocation_base": "B", "pool_factor": "1.30", "retained_fraction_of_base": "1.00",
                                 "balance_treatment": "Proposed principal available in Kore Collective's account at Investec; no immediate outward payment assumed",
                                 "liquidity_alternatives": ["Verified available cash", "Existing credit line confirmed drawable by the bank or lender"],
                                 "allocation_funding": "Requires actual funding; an undrawn line does not fund the 30% allocations",
                                 "proposed_available_principal_usd": str(available_principal),
                                 "kore_collective_combined_principal_and_allocation_usd": str(available_principal + kore_allocation),
                                 "allocations": [{"recipient": name, "percent_of_B": rate, "illustrative_usd": str(base * Decimal(rate) / 100)} for name, rate in ALLOCATIONS],
                                 "illustrative_base_usd": str(base), "pool_usd": str(pool), "distributions_usd": str(distributed),
                                 "residual_usd": str(residual), "manifest_proposed_grants_usd": str(grants)},
                "sources": {key: source_record(REPO / value) if key != "U" else {"reference": value} for key, value in SOURCES.items()},
                "annexures": [{**item, "file": str(item["file"])} for item in annexes],
                "unresolved": ["Exact sovereign licences/projects original not located", "Authoritative corporate NCD list selection unconfirmed",
                               "US$10m treatment within/additional to US$500m unagreed", "Independent title, valuation, mandates and bank confirmation absent from this review"],
                "outputs": {path.name: source_record(path) for path in [primary, final, letter_path, editorial, OUT / "CORPORATE_NCD_CANDIDATE_INVENTORY.csv"]}}
    (OUT / "BUILD_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"proposal_pages": binder.page, "full_binder": str(final), "country_entries": len(packs), "candidate_ncd_entries": len(instruments)}))


if __name__ == "__main__":
    build()