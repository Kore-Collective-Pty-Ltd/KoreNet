# KoreNation / RMB-FNB executive proposal

Kore Collective / sub-brand

CONFIDENTIAL DISCUSSION DRAFT / 10 September 2026

Same sovereign asset-management JV proposal prepared for Investec, re-addressed to Rand Merchant Bank and First National Bank (both FirstRand Bank Limited divisions, BIC FIRNZAJJ) and tailored to their own 27 August 2026 master sovereign proposals.

## The executive decision

### A strategic partnership, addressed to one banking group's two divisions

Kore Collective and KoreNation Sovereign Banking propose a majority-Kore joint venture with FirstRand Bank Limited, engaging Rand Merchant Bank (RMB, institutional and investment banking) and First National Bank (FNB, corporate and enterprise banking) as the two operating counterparts under a single strategic instrument. The commercial proposition is to evaluate a connected institutional platform, not to treat a sovereign description as a substitute for licensing, or to assume either division's permissions automatically extend to a new entity.

### Why one proposal, two banks

RMB and FNB are both FirstRand Bank Limited divisions and share the same BIC, FIRNZAJJ. Kore Collective already holds a proposed, partly evidenced relationship with FNB and a separately proposed, presently unevidenced relationship with RMB. Treating them as one JV counterpart under FirstRand, with two clearly separated operating corridors, avoids duplicated commercial terms while respecting that RMB and FNB are different businesses with different products, connectors and account records.

### The decision we ask RMB/FNB to make

Appoint an executive sponsor and bank-operational lead for each division; confirm which FirstRand legal entity contracts for which service; establish the secure evidence exchange; and sponsor a joint commercial, regulatory and technical feasibility workstream covering both the RMB and FNB trigger points set out below. No FirstRand, RMB or FNB acceptance, bank-confirmed balance, mandate from a kingdom, regulatory approval or release is represented by this document.

Source basis: U P Q
## Trigger points: RMB and FNB, side by side

### Same BIC, two different starting positions

RMB and FNB share BIC FIRNZAJJ, but the two 27 August 2026 master sovereign proposals record materially different starting evidence. FNB has an internal, KoreNet-side account export naming specific ZAR balances against identifiers such as `FNB-OPS-ZAR-001`, `FNB-SETTLE-EFT-001` and `FNB-TREAS-ZAR-LIQUIDITY`, each flagged internally as reconciled - a flag that does not itself prove reconciliation against an FNB-issued statement. RMB's proposal instead records, verbatim, that 'No bank-matching row was found in the 26 August internal nostro/vostro export' - a clean slate, not a smaller balance. Any JV evidence workstream must treat these as two separate reconciliation problems, not one shared account position.

### A shared BIC does not mean a shared corridor

RMB's own proposal already states the requirement plainly: a dedicated logical corridor is needed for RMB despite the shared FIRNZAJJ BIC with FNB. In practice this means separate connector code, separate credentials, separate allowlisted egress and separate reconciliation, even where a payment message ultimately carries the same bank BIC. Collapsing RMB and FNB into a single technical integration because of the shared BIC would misattribute transactions between an institutional-banking counterparty and a retail/enterprise-banking counterparty.

### Connectivity readiness is asymmetric

FNB's proposal names a working integration target: connector `korenet_infrastructure/banking_rails/fnb_connector.py`, proposed edge `fnb.edge.korenet.cloud`, a verified dedicated Azure static IP (`20.87.27.19`, attachment and allowlisting still to be confirmed by the Bank), and named OAuth/API base endpoints. RMB's proposal records no approved connector path, no confirmed API base and no confirmed OAuth endpoint - only the same shared UAT egress IP pool and the same Entra tenant as a starting point. FNB is further along a real integration path than RMB; the JV workstream should reflect that rather than assume parity.

Source basis: P Q
## The funding model already on the table

### F, not B: the model already proposed to both banks

Unlike the Investec discussion, which used an illustrative available principal B of US$500 million, the RMB and FNB proposals of 27 August 2026 already define their own base: F, the operational amount Kore Collective proposes to keep available at each bank. Both proposals independently state the same structure - 15% of F as a proposed Bank commercial allocation, 15% of F as a proposed Kore allocation, for a total initial funding of 130% of F. This JV binder adopts that existing model rather than importing the Investec allocation schedule, because F is what RMB and FNB have already been asked to review.

### Two banks, two values of F

F is set per bank, per currency and per account scope; it is not one combined FirstRand-wide number unless FirstRand, RMB and FNB expressly agree to treat it that way. No benefit - Bank allocation, Kore allocation, treasury placement, card issuance or vault-subledger use - activates until the relevant bank issues authenticated MT940 or camt.053 evidence and the position reconciles exactly to that bank's own F. FNB's internal export and RMB's absence of a matching record both remain internal KoreNet-side figures until each bank returns its own statement.

### Optional drawdown, same formula both proposals already state

Each bank may separately evaluate a documented drawdown facility for its own operational purposes. If a flat 15% cost is agreed on a drawdown D, the illustrative repayment on that formula is 115% of D, exactly as both the RMB and FNB proposals already record. The definitive facility for either bank must state pricing basis, tenor, repayment, security, priority, set-off, prudential, accounting and tax treatment; this proposal grants no drawdown authority to either bank or to Kore.

Source basis: P Q
## Bank evidence before engagement

### The same non-negotiable opening condition, applied per bank

FNB and RMB must each issue camt.053 or MT940 evidence for the agreed account scope at the start of substantive engagement, exactly as separately requested in each bank's 27 August 2026 proposal. NDA, account identification and secure delivery arrangements may precede that exchange. Each statement must identify the issuing FirstRand entity/division, account holder, currency, reporting period, balances and relevant entries, delivered through a bank-controlled channel; a forwarded PDF or internal certificate is not sufficient for either bank.

### FNB's internal figures are not FNB's confirmation

The ZAR balances recorded against FNB account identifiers in Kore's internal export - including the two entries exceeding ZAR 500 billion and ZAR 3 billion - are KoreNet-side figures carried over from an internal reconciliation flag, not FNB-issued statement evidence. They must not be treated as available funds, booked income or JV capital until FNB's own camt.053/MT940 either confirms or contradicts them. Where FNB's records conflict, FNB should provide a written discrepancy response rather than either party relying on the unconfirmed internal figure.

### RMB starts from zero evidence, not a smaller number

Because no matching RMB record exists internally, RMB's opening evidence exchange is a first-time account and balance confirmation, not a reconciliation of an existing internal claim. This is procedurally simpler for RMB in one respect - there is no internal figure to reconcile against - but it means RMB-side allocations, treasury placements and card discussions cannot start from any assumed balance at all until RMB's own statement exists.

Source basis: P Q
## Connectivity, credentials and the ACK contract

### What each bank is asked to confirm technically

For FNB: confirm and, where necessary, correct the proposed connector, edge host, dedicated production IP and OAuth/API base already on file, and issue FNB-CLIENT-ID, FNB-CLIENT-SECRET, an mTLS certificate and a bank channel ID through an approved secure exchange. For RMB: because no connector, API base or OAuth endpoint is yet confirmed, RMB is asked to name its Institutional API, Host-to-Host, managed-file-transfer or portal channel of choice first, then issue equivalent institutional credentials, mTLS certificate and SFTP/PGP keys. No secret or private-key value is contained in this document.

### One evidence standard, both banks

Both proposals already commit to the same acknowledgement hierarchy: an HTTP 2xx or SFTP ACK is a transport receipt only; pain.002/pacs.002 carries the bank or scheme status code; camt.054/MT910 is a debit or credit advice; camt.052 is an intraday report; camt.053/MT940 is the account statement and resulting balance. Required fields - masked account, legal owner, exact amount and currency, debit/credit sign, booking and value timestamps with timezone, an immutable bank reference, UETR or end-to-end ID, status/reason, restrictions, charges, reversals and sequence integrity - apply identically to RMB and FNB messages. Missing or unreconciled statements keep allocations, cards, drawdowns, treasury placements and vault-subledger benefits inactive at whichever bank has not supplied them.

### Card issuance is a separate, later question

Both proposals ask whether the relevant division can act as card issuer, BIN/IIN sponsor or programme manager, and request supported schemes, processors, EMV/personalisation, HSM ceremonies, tokenisation, 3-D Secure, PCI scope, fraud, clearing, settlement, reserves, refunds, disputes and chargebacks. No live issuance is represented or authorised by this proposal for either RMB or FNB; card discussions should follow, not precede, the statement-evidence and connectivity steps above.

Source basis: P Q
## The proposed institution

### Holding company and regulated perimeter

Working title: RMB/FNB-Kore Sovereign Financial Holdings Ltd., subject to name availability, bank consent and jurisdictional review. Kore proposes a sovereign asset-management company, with a Commonwealth Reserve Bank holding/treasury concept serving participating kingdoms under individually evidenced mandates. The reserve-bank title describes the proposal only; it confers no central-bank authority, deposit-taking permission, monetary sovereignty or public-law status.

### Client assets are not automatically company assets

The objective is to seek mandates over assets that participating kingdoms lawfully elect to place under management. Beneficial ownership, custody, investment discretion, collateral rights and permitted bank use must be separately documented. Client assets should not be booked as proprietary JV assets simply because they are administered or held in custody. Banking, advice, custody and asset management must operate through the appropriate authorised entities and products.

### Recommended structural workstreams

Evaluate a holding company, a licensed or appropriately authorised investment/advisory business, a treasury-services arrangement and a technology-services perimeter. Determine consolidation, capital, client-money protection, insolvency, tax, conduct and related-party controls before selecting a legal form. RMB/FNB is invited to shape this architecture, not to contribute a transferable banking licence or accept blanket liability for unrelated kingdom obligations.

Source basis: U A
## Ownership and governance negotiation

### Kore's current position

Kore proposes 51% ownership for the Kore side and 49% for RMB/FNB. The specific Kore subscribing entity, beneficial ownership, contribution valuation, voting rights and shareholder funding must be agreed. This is an opening commercial position, not a concluded agreement. Majority economics alone does not resolve control where reserved matters, regulatory accountability or equal board representation are proposed.

### Supplied counterparty alternatives

The user supplied a framework described as RMB/FNB comments proposing Option A: RMB/FNB 50% / Kore Nation 50%; and Option B: RMB/FNB 60% / Kore Nation 40%. Those alternatives are retained as negotiation history, not authenticated correspondence or accepted terms. The proposal requests RMB/FNB's written position on 51/49, together with any regulatory/control rationale for a different outcome.

### Board, executive and deadlock design

The supplied framework proposes three nominees per party plus one independent chair, a jointly selected CEO, and finance, risk, compliance, banking, technology and strategy executives. Reserve decisions on capital, risk appetite, related-party transfers, client-asset use, material debt portfolios and winding-up. Establish conflicts/recusal, independent committees, information rights and a time-bound deadlock process. Do not assume the independent chair has a casting vote; minority protections and regulatory duties need express agreement.

Source basis: U
## Four complementary operating divisions

### I / Sovereign banking and treasury

Serve appropriately verified governments, kingdoms, indigenous entities, sovereign investors, public authorities and development agencies. Proposed services include treasury operations, reserve and liquidity management, custody, settlement and strategic advice. Each client's competent authority, legal status and product eligibility must be determined independently; the description sovereign is not an exemption from the bank's ordinary duties.

### II / Infrastructure and project finance

Assess green hydrogen, energy, water, data centres, telecommunications, airports, smart-city and transport projects. Potential products include project and syndicated finance, structured facilities, credit enhancement, export-finance arrangements and public-private partnerships. Require an actual sponsor, feasibility, permits, procurement, environmental/social review and a supportable repayment or grant basis before a project becomes an origination opportunity.

### III / Institutional banking

Target eligible pension funds, family offices, asset managers, private equity, sovereign investors and enterprises. Consider corporate accounts, treasury/FX, custody, trade finance and appropriately distributed structured products. Suitability, disclosure, exposure limits, fees and conflicts need product-specific controls. A market opportunity is not a mandate or a bank commitment to extend credit.

### IV / Digital financial infrastructure

Offer the identity, integration, settlement-evidence, asset-representation and observability stack for technical and commercial review. Digital custody, tokenisation and smart-contract functions require their own permissions, enforceable rights, custody controls and bank-approved interfaces. The technology division supplies demonstrable systems and supported services, not a new legal source of money or a substitute for verified reserves.

Source basis: U P G L
## What Kore brings to the table

### A connected proposition

Kore offers its proposed sovereign-banking framework, KoreNation citizen-services concept, AFRA-AID programme designs, country proposal estate, platform architecture and introductions to asset owners and kingdom networks. Contributions should be assessed as separate deliverables: assignable IP, licensed technology, qualified origination, signed mandates, independently admissible assets and operational capacity. A proposal file or introduction is not capital or a completed delivery programme.

### The asset and relationship opportunity

The proponent reports interest from 300 kingdoms and an ACE-related portfolio headline of 600 billion in fixed assets and 100 trillion in-ground. These claims are not admitted AUM, bank capital or collateral; currency, perimeter, title, valuation and mandate evidence require reconciliation. We seek an orderly asset-admission process rather than recognition of the headline figures in the opening balance sheet.

### RMB/FNB's proposed complementary role

Invite RMB/FNB to provide eligible banking products, regulatory expertise, institutional treasury/FX, corporate and investment banking, custody/risk capability, capital-market structuring and relationship access under agreed contracts. Product availability, licence perimeter, resources, credit appetite and contribution values remain for RMB/FNB to confirm. Commercial fees and equity credit should follow valued, deliverable contributions rather than unverified statements of scale.

Source basis: U C G L
## KoreNation and AFRA-AID

### The citizen and development layer

KoreNation is presented as the proponent's proposed economic and citizen-services ecosystem. AFRA-AID is the humanitarian/development offering: income support, healthcare, education and wider housing, food-security, infrastructure, livelihoods, digital-inclusion and climate-resilience workstreams. It is not evidence that every service is funded or available, or that every country or kingdom has accepted participation.

### The proposed benefit package

The owner proposes US$500 monthly UBI per eligible person, free covered healthcare and education at the point of delivery, and a sovereign programme-passport concept. The passport is not a government travel document. Local eligibility, service coverage, provider capacity and the funded duration require approval. The Charter requires yield-funded UBI with reduction or pause if yield is insufficient; it does not permit a permanent guarantee based solely on corpus or future contributions.

### Why this matters to a banking partner

An appropriately governed programme could generate demand for transparent grant disbursement, provider payments, participant accounts, reconciled public-purpose flows and treasury services. Banking the programme is distinct from administering beneficiary selection or clinical/educational decisions. The proposed financial-inclusion case should be tested against actual accessibility, safeguarding, cost, privacy and independently measured outcomes, not only account-openings or transaction volume.

Source basis: U A H E I
## Kingdom mandates and ACB treasury

### A proposed network, not a verified mandate book

The proponent states that 300 kingdoms are willing to bring assets. Request a confidential roster, legal identity and recognition evidence, competent signing authority, beneficial ownership, asset schedules, restrictions and signed expressions of interest or management mandates. Do not infer a kingdom's assets from its population or a ceremonial title. Each legal relationship and asset owner must be established independently.

### Grant access for countries and kingdoms

The intention is to offer grant-development pathways to countries and kingdoms, subject to lawful participation, funding and delivery readiness. The country-manifest appendix records existing proposal packs, not universal coverage or kingdom membership. Each kingdom proposal needs a competent recipient, specific projects, selection criteria, safeguarding, disbursement conditions, reporting and recovery/continuity provisions. No approval or grant commitment is created here.

### Resolve the ACB role before relying on it

Internal AFRA documentation uses ACB for African Central Bank. The current Charter expressly excludes ACB from acting as programme treasurer. The requested ACB treasury and Commonwealth Reserve Bank concepts therefore require a documented owner/governance decision, specialist review and appropriate external approvals. This proposal does not amend that Charter or recognise statutory monetary authority. RMB/FNB should evaluate a lawful treasury-services structure only after the mandate and institutional perimeter are clear.

Source basis: U A C
## Kingdom financial advisory service

### A mandate-led advisory relationship

Offer participating kingdoms a dedicated relationship team and access to appropriately qualified and authorised financial advisers. The scope would cover asset mapping, treasury policy, investment objectives, liquidity planning, risk, project prioritisation and financing alternatives. Name the client and competent instructing authority first; advice to a legal entity is distinct from personal advice to its representatives and from advice to citizens.

### Suitability, custody and control

Agree objectives, constraints, time horizon, risk tolerance, spending requirements, restrictions and permitted investments in a documented mandate. Separate advice-only, discretionary management and custody powers. Verify adviser permissions and disclose fees, commissions, bank product incentives, related-party interests and any referral payments. Client funds remain in the agreed legal custody and ownership structure; no adviser may infer unrestricted transfer authority from a broad relationship letter.

### Service and reporting standards

Propose a named lead, service schedule, periodic portfolio and risk reporting, fee transparency, valuation policy, independent review and a complaint/escalation route. Tailor language and decision materials to each competent client body. Review mandates and valuations after material changes and preserve termination and asset-transfer rights under the agreements. The 300-kingdom statement is a proponent relationship claim, not evidence that advisers are appointed or that those assets are already under management.

Source basis: U A
## Priority projects and country pathways

### A disciplined pipeline

Prioritise projects with a competent public/private sponsor, documented site or service scope, verified needs, permissions, procurement method, revenue or grant basis, delivery partners and a costed implementation plan. The supplied framework identifies green hydrogen, clean energy, data centres, telecommunications, water, airports, smart cities and transport networks. These are proposed sectors, not a list of contracted projects already under construction.

### Humanitarian themes to raise first

Recommend a first discussion on Microsoft licensing and staff continuity, accountable payroll/card services, healthcare-provider payments, education access, water and food-security projects, and digital infrastructure supporting audited grant delivery. These are recommendations selected for their connection to the requested relationship, not evidence of RMB/FNB appetite or local project approvals.

### Country evidence and Uganda

The 13 August 2026 collection manifest provides a country-by-country proposal inventory. Uganda's executive pack describes eligible national programmes whose categories, beneficiaries, milestones, procurement and drawdowns remain to be agreed. The full country appendix preserves each proposed USD envelope but omits unsupported local-FX claims. Country-pack presence must not be described as an operating project, executed national mandate or disbursement. Kingdom participation requires a separate verified register.

Source basis: U C
## Distribution and replenishment, on RMB/FNB's own numbers

### The commercial schedule already proposed

The proposed shares of F are: 15% to the relevant Bank division (RMB or FNB, calculated separately on that division's own F) and 15% to Kore Collective, for total initial funding of 130% of F. This replaces the Investec discussion's eight-way schedule against B; RMB and FNB have not been asked to consider that schedule, and this binder does not import it. Each allocation needs an identified legal recipient, purpose, fee/tax classification, entitlement trigger, contract, disclosure and appropriate approval before any distribution is authorised.

### No distribution before a bank statement

Exactly as in the bank-evidence chapter above, no Bank or Kore allocation activates until the relevant division issues authenticated MT940 or camt.053 evidence and the position reconciles exactly to that division's own F. FNB's existing internal figures and RMB's absence of a matching figure are both KoreNet-side positions, not confirmed availability, and neither entitles Kore or the Bank to treat 15% of an unconfirmed number as a real allocation.

### Replenishment on the same drawdown formula

Where a division separately agrees a drawdown facility for its own use, Kore proposes the same terms already on file for both RMB and FNB: a flat 15% cost on drawdown D producing an illustrative repayment of 115% of D, with pricing basis, tenor, repayment, security, priority, set-off, prudential, accounting and tax treatment fixed in the definitive facility agreement, not implied by this schedule.

Source basis: P Q
## ACE portfolio: scope and admission

### What is being offered for examination

The proponent describes 600 billion of fixed assets and 100 trillion of in-ground assets as part of an ACE Global opportunity. Currency and exact beneficial-interest perimeter were not stated with those headlines. The attached originals contain different figures and status categories; none should be blended into an asserted Kore-owned AUM total. The binder offers the source documents for examination, not an independent valuation or an ownership attestation.

### The two supplied originals

The 4 July 2026 mine-concessions presentation covers concessions in different registration/completion states and a range of minerals and geographies. The F-A2 version 6 presentation covers copper powder, nickel wire, gold wire, gemstones and other stated categories across registered and pending files. Registered-for-processing language in a presentation does not establish regulator-issued mining rights, transferable title, custody, reserves, commercial recoverability or a realizable sale price.

### The admission process

For each asset obtain competent owner authority, title chain, beneficial interest, encumbrance and sanctions/origin review, custody/physical inspection, quantity and unit reconciliation, independent technical/resource evidence, valuation date/method, costs and transferability. Exploration licences are not proven reserves; in-ground gross estimates are not bankable cash. Admit only the independently accepted interest at the accepted valuation/haircut, separately tracking rejected, pending and restricted assets. The originals are appended unaltered with provenance hashes.

Source basis: U
## Instruments, NCDs and credit lines

### Instrument programme request

Kore requests evaluation of its credit lines and a corporate NCD programme, including an NCD that the bank may agree to issue or recognise on its balance sheet. Issuer, holder, underlying consideration, funding, ranking, interest, maturity, transferability, identifiers, register, custody and repayment source must be specified. A proponent cannot create a liability on a bank's balance sheet merely by issuing a document naming the bank.

### A register is not issuer confirmation

The NCD appendix reproduces safe fields from a specifically identified 24 May 2026 internal snapshot. It contains entries attributed to third-party organisations and internal ISSUED/REGISTERED labels. Those labels do not establish that the named organisation issued, approved, owes or recognises the instrument, or that Kore owns an enforceable claim. Other snapshots differ; the selected appendix is not represented as the unique authoritative list requested by the owner.

### Acceptance and lifecycle

Require independently obtained issuer/agent/custodian confirmation, executed terms, subscription/payment evidence, legally enforceable ownership and applicable identifier checks. Separate NCDs, notes, bonds, guarantees, balance-sheet entries and digital representations. Tokenisation and internal anchoring do not cure title or create redemption rights. Agree credit assessment, limits, valuation, haircut, maturity, default, servicing and periodic confirmation before accepting a line or instrument as collateral or liquid resources.

Source basis: U N G L
## Accounts, payroll and KoreOne cards

### The requested account family

Open eligible corporate operating, treasury, foreign-currency, collections, payment, payroll and card-settlement accounts, together with appropriate custody, escrow or safeguarding arrangements where lawful. Personal accounts are separate relationships requiring each person's consent and eligibility. Kingdom and company funds need distinct legal ownership, mandates, restrictions and statements, not an undifferentiated common account.

### Urgent payroll operating model

Confirm an accountable bank delivery team, salary-file/API specification, beneficiary validation, authorisation matrix, funding cutoff, duplicate controls, release receipt and exception/return reports. Agree secure handling of the payroll roster, rejection correction and employee communication. Microsoft licensing and emergency relief may have different recipients and evidence requirements from salary payments; do not disguise them as payroll or invent amounts for individual staff.

### KoreOne issuance request

Seek an expedited feasibility and onboarding plan for debit, prepaid or corporate cards as agreed, with bank/scheme sponsor responsibilities, permitted branding, BIN/scheme arrangements, funding, limits, fraud controls, customer support, disputes and chargebacks. Agree physical/virtual availability, personalisation security, activation and issuance timelines. A branded prototype is not an issued payment card and this binder promises no unapproved credit, limit or delivery date.

Source basis: U P
## Full bank integration blueprint

### Connected channels, controlled permissions

Propose bank-approved API, host-to-host and secure file channels for accounts, balances, payment status, payroll and statements, with portal fallbacks and named support. Agree OAuth/mTLS or bank-prescribed authentication, separate production/test identities, scoped permissions, key/certificate rotation, request signing where supported and secure secret custody. No credentials are embedded in this document. Full integration is scoped cooperation, not unrestricted access to the bank.

### Bank source to Kore control plane

Bank-originated statements/advice feed validation, quarantine and exact reconciliation before publication into treasury views, internal ledgers or client dashboards. Select supported ISO 20022 payment/status/advice profiles with the bank; camt.053 and MT940 serve agreed statement roles. Preserve original evidence, correlation/causation IDs, timestamps, currency and source versions. A receipt from an internal API or a blockchain anchor is not final bank settlement.

### Testable acceptance

Demonstrate authentication failure, replay/duplicate protection, permissions, rejected beneficiary, timeouts, uncertain status, return/reversal, statement duplication, cross-currency reconciliation, outage/recovery and incident escalation. No retry follows a timeout without checking the bank's state. Separate maker, checker and reconciliation reviewer. Adopt service-level objectives, recovery targets, audit retention and launch sign-off only after joint tests. This is a blueprint, not evidence of live integration.

Source basis: U P G
## Genesis Block 07 and the monetary layer

### Technology proposed for due diligence

Internal architecture describes GenesisBlock07.Module for anchoring/signatory functions, MoneySupply.Module for supply accounting, M1TokenDeployment.Module for token lifecycle and ExchangeLiquidity.Module for integration. The LIFE monetary-layer blueprint describes reserve-attested units, eligibility of verified unencumbered assets, supply constraints and settlement evidence. Offer source review, demonstrators, threat models and independent tests before adopting any component.

### What an anchor does and does not prove

A cryptographic reference can support integrity and traceability of a specific record. It does not establish that an asset exists, belongs to the proponent, has the asserted value, is unencumbered or is accepted by a bank. Digital supply accounting is not statutory monetary authority; a token representation is not cash, a deposit guarantee or a redemption promise without enforceable rights and evidenced reserves.

### Quantum stack and commercial boundaries

Kore offers a full-stack technical assessment covering identity, policy, integration, observability, custody/signing interfaces and migration planning for cryptographic resilience. The word quantum is a proposed positioning, not a certification, performance result or proof of deployed post-quantum security. Require algorithm/key-management review, independent security testing, SBOM/provenance, licence/IP rights, data-residency review, measured performance, continuity testing and bank acceptance before production use.

Source basis: U G L
## China, correspondents and Ajax

### China route and quota

Kore reports an extremely large China route and quota and offers to introduce the opportunity for RMB/FNB assessment. No quota amount, approving authority, beneficiary, permitted asset/currency flow, validity period or utilisation evidence is established here. Request original authority-issued documentation, legal rights, counterparty checks and independent bank confirmation. Avoid pricing or committing a route until its precise nature and applicable restrictions are known.

### ABN AMRO and ClearBank

Kore seeks to leverage any relevant RMB/FNB relationships with ABN AMRO and ClearBank for custody, clearing, settlement or treasury opportunities. This is a request for introductions and bank-confirmed capability, not a statement that such relationships or service permissions exist. Each bank must confirm the entity, jurisdiction, permitted products, onboarding, account capacity, settlement finality and contractual responsibilities; no correspondent access is assumed.

### Ajax Amsterdam primary sponsorship

Offer to explore an Ajax Amsterdam primary-sponsorship opportunity as a separate strategic-marketing discussion. Rights ownership, availability, authorisation to offer those rights, exclusivity, term, territory, brand approvals, category conflicts and price remain unverified. Obtain direct club/rightsholder confirmation before any representation of appointment. Do not use the club crest or imply endorsement, and do not make sponsorship a condition for funds release, banking access or regulatory approval.

Source basis: U
## Risk, conduct and asset protection

### An institutional risk perimeter

Build credit, counterparty, market, liquidity, operational, cyber, conduct, financial-crime and legal-risk controls around the proposed activities. Identify beneficial owners and authorised representatives; review sanctions, politically exposed persons, source of wealth/funds, asset origin and suspicious discrepancies. No claim of sovereign character removes ordinary due-diligence requirements or permits unverified funds to be booked as available.

### Conflicts and restricted-purpose funds

Related-party distributions, the government/SARB line, intermediary fees, debt portfolios and bank use of client assets require independent review and explicit contracts. Separate grant funds, client assets, proprietary capital and operating liquidity. Record restrictions and reconcile them before use. The proposed 20% of global recapitalisation for Africa needs a defined denominator, eligible purposes, legal recipient, timing and funding source; it is not a verified allocation or government commitment.

### Insurance, data and failure response

Assess professional, crime/cyber and custody coverage as appropriate rather than asserting existing insurance. Establish privacy, complaints, incident reporting, recovery and independent assurance. Stop affected new commitments when evidence or controls fail, while preserving lawful continuity for existing obligations. Security or compliance claims must be backed by current, scope-specific evidence; this binder does not certify any institution or system.

Source basis: U A F
## Compliance with South African law: FICA and SARB

### What RMB has asked for, and what we propose to supply

RMB has asked that this proposal address compliance with South African law. Kore Collective (Pty) Ltd, registration 2020/118214/07, will supply FICA client due-diligence documentation - CIPC registration, memorandum of incorporation, board resolution, authorised signatories, beneficial-ownership declarations and source-of-funds information - through RMB/FNB's own accountable-institution onboarding process under the Financial Intelligence Centre Act 38 of 2001. This is Kore's undertaking to cooperate with that process; it is not a FICA clearance, and only RMB/FNB's own compliance function can determine whether Kore satisfies its customer due-diligence requirements as an accountable institution.

### SARB and the Prudential Authority

The South African Reserve Bank is both the central bank and, through the Prudential Authority established under the Financial Sector Regulation Act 9 of 2017 (Twin Peaks), the prudential regulator of RMB and FNB as FirstRand Bank Limited divisions; it also administers Exchange Control Regulations through its Financial Surveillance Department. Nothing in this proposal's Commonwealth Reserve Bank or treasury-holding language claims SARB status, a banking registration under the Banks Act 94 of 1990, or SARB clearance for any cross-border movement of kingdom assets, ACE-related instruments or strategic-partner capital. Where a flow crosses South Africa's borders, SARB Financial Surveillance approval is a precondition Kore has not obtained and does not represent as obtained; RMB/FNB's own SARB-facing compliance function must assess and, where required, apply for it.

Source basis: U P Q
## Compliance with South African law: FSCA and PASA

### FSCA

The Financial Sector Conduct Authority licenses and supervises market conduct, including financial advisory and intermediary services under the Financial Advisory and Intermediary Services Act 37 of 2002. The asset-management and advisory divisions described earlier in this proposal - kingdom mandates, investment objectives, treasury advice - fall within FSCA's licensing perimeter once they constitute financial advice or intermediary services to a client. Kore does not represent that it, KoreNation or the proposed JV holds an FSCA licence today; that determination, and any licensing pathway (including operating advisory functions only through an already-licensed FSCA entity such as an RMB/FNB affiliate) is for RMB/FNB's compliance and legal teams to confirm before any mandate is accepted.

### PASA and the National Payment System Act

The Payments Association of South Africa manages payment clearing house arrangements and settlement-system participation under the National Payment System Act 78 of 1998; RTGS and EFT access is ordinarily obtained through a PASA-participating bank such as RMB or FNB, not directly by a non-bank customer. Kore's own technical documentation names an internal messaging-rail routing component labelled `PASA` (and a corresponding `RTGS` label) for how KoreNet routes payment messages to its banking connectors; this is an internal routing label only, and it does not constitute PASA membership, settlement-system participation or clearing-house access in its own right. Any RTGS or EFT routing in this proposal operates through RMB/FNB's own PASA participation and settlement infrastructure, on terms RMB/FNB defines, not through an independent Kore payment-system status.

Source basis: U P Q
## Compliance with South African law: POPIA and payroll

### Cross-border flows and Exchange Control

Where kingdom assets, the ACE-related portfolio or strategic-partner capital involve funds or instruments outside South Africa, Exchange Control Regulations administered by the SARB Financial Surveillance Department apply and require their own approvals; this proposal does not represent that any cross-border movement has been cleared, and RMB/FNB's own SARB-facing compliance function should confirm the applicable approval route before any such flow is scheduled.

### POPIA and the payroll data already requested

The 315 employees' payroll data referenced in the accompanying urgent letter will be handled under the Protection of Personal Information Act 4 of 2013, with access limited to those who need it for the payroll run; no such data is included in this proposal or in the accompanying letter. The requested PAYE and UIF remittances are proposed to be paid under the Income Tax Act, the Unemployment Insurance Contributions Act 4 of 2002 and current SARS/UIF filing requirements, through the reference formats and channels RMB/FNB itself specifies, not a format Kore has assumed.

### Anti-corruption law and the government/SARB distribution line

The government/SARB distribution line flagged elsewhere in this proposal remains subject to the Prevention and Combating of Corrupt Activities Act 12 of 2004 and the Prevention of Organised Crime Act 121 of 1998: it is not paid, and this proposal is not read, as securing influence, approval or access, and it should be excluded from any schedule unless RMB/FNB's own compliance and legal review confirms a lawful basis and a proper public-sector recipient.

Source basis: U P Q
## Compliance with South African law: Companies Act and King IV

### Companies Act 71 of 2008

Kore Collective (Pty) Ltd, registration 2020/118214/07, is a South African private company; its board resolution, memorandum of incorporation and authorised-signatory records supplied to RMB/FNB under the FICA chapter above are Companies Act instruments, not bank-specific paperwork invented for this proposal. The proposed JV holding company - working title RMB/FNB-Kore Sovereign Financial Holdings Ltd. elsewhere in this document, subject to name availability, bank consent and jurisdictional review - would itself need incorporation, a memorandum of incorporation defining its objects and share structure, and its own board resolutions before it can hold shares, open accounts or contract; none of that exists yet, and this proposal does not represent that the JV entity has been formed.

### King IV and the proposed board

The three-plus-three-plus-independent-chair board and reserved-matters design described earlier in this proposal is offered for review against the King IV Report on Corporate Governance, which RMB/FNB would reasonably expect a counterparty of this kind to follow even though King IV is a code of practice rather than binding statute. Matters we propose as reserved - capital, risk appetite, related-party transfers, client-asset use, material debt portfolios and winding-up - track King IV's expectations for board oversight of those decisions; conflicts, recusal and remuneration governance for FirstRand-side nominees remain FirstRand's own internal King IV compliance question, not something this proposal can satisfy on FirstRand's behalf.

Source basis: U P Q
## Compliance with South African law: National Credit Act and Competition Act

### National Credit Act 34 of 2005

Any drawdown facility RMB or FNB agrees under the 115%-of-D formula described earlier is a credit agreement, and its coverage under the National Credit Act depends on the borrowing entity and facility size - large-agreement and juristic-person thresholds under the Act can exclude a facility of this kind from certain NCA requirements, but that exclusion is RMB/FNB's own determination to make, not one this proposal assumes. Nothing here represents that the proposed facility has been assessed against the NCA's affordability, disclosure or registration requirements.

### Competition Act 89 of 1998

A joint venture between Kore Collective/KoreNation and FirstRand's RMB and FNB divisions may constitute a notifiable merger under the Competition Act depending on the parties' combined turnover/asset thresholds and the nature of the JV's control; this proposal does not represent that a Competition Commission filing has been made, is unnecessary, or has been assessed. That determination sits with RMB/FNB's and Kore's own competition-law advisers before the JV structure is finalised, not with this discussion draft.

Source basis: U P Q
## A practical engagement programme

### At the outset: evidence, per bank

Complete secure counterpart identification/NDA with FirstRand for both divisions, the mandatory bank-issued statement exchange from each of RMB and FNB, restriction/availability clarification and discrepancy handling on FNB's internal figures specifically. Record approvals, outstanding documents, bank cutoffs and accountable owners for each division separately; do not condition existing lawful service delivery on agreeing unrelated JV economics, and do not let FNB's more advanced connectivity position substitute for RMB's own evidence step.

### Days 1-30 and 31-60: proposed milestones

First 30 days: joint steering committee spanning both divisions, regulatory-perimeter assessment, confirmation of RMB's connector/endpoint choice, correction or confirmation of FNB's existing connector/endpoint details, and commercial-term comparison against the 130%-of-F model already on file. By 60 days: draft term sheet, per-division statement/payment specifications, credential issuance for both divisions and a joint test plan covering the shared ACK/statement hierarchy.

### Days 61-90 and beyond

Target negotiated definitive documents with FirstRand covering both RMB and FNB, required consents, a controlled technical/service rehearsal for each division's own connectivity path, and a staged production decision once each division's own statement evidence and reconciliation are in place. Production release follows actual legal, bank, funding, security and operational acceptance for the relevant division; it is not promised merely because a milestone date elapsed.

Source basis: P Q
## Term sheet: decisions to conclude

### Economics and ownership

Agree 51/49 or another expressly accepted split between Kore and FirstRand (covering both RMB and FNB participation); reconcile the proposed 3+3+1 board with control and reserved matters; value each contribution; set capital calls, dividends, transfer rights, exit and deadlock. Confirm the 130%-of-F model with 15% to the relevant Bank division and 15% to Kore, applied separately to each division's own F, and confirm that no allocation activates before that division's own bank statement is received.

### Facilities and services, per division

Separate contracts for RMB's institutional/treasury/FX/cross-border services and FNB's corporate/enterprise/payroll/card services; separate connectivity, credentials and ACK/statement contracts per the trigger-points chapter above; separate optional drawdown facilities at 115% of D where agreed. Do not treat a signed umbrella proposal as authority for all transactions at either division.

### Evidence and communications

Authenticate the 27 August 2026 RMB and FNB master sovereign proposals as the source of the trigger points, connectivity gaps and funding model used in this binder, and obtain each division's current authorised position on them. Reconcile the kingdom mandates and country project dossiers as in the wider proposal. This is a confidential executive discussion proposal for professional review, not a prospectus, bank instruction or certificate of funds.

Source basis: U P Q