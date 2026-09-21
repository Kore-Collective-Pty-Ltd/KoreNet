from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import matilda_console as console


BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
OUT = BASE / "releases" / STAMP
CREST = ROOT / "assets/branding/korenation_crest.png"
BLUE = colors.HexColor("#003366")
GREEN = colors.HexColor("#00876B")
GOLD = colors.HexColor("#B58C23")
SOURCES = {
    "S1": "AGENTS.md",
    "S2": "config/fleet/hybrid-shared-contract.option3.yaml",
    "S3": "config/runbooks/RB-BANK-VAULT-CREATE-001.yaml",
    "S4": "config/runbooks/rb-global-vault-pair-mirror-001.yaml",
    "S5": "config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml",
    "S6": "Tools/mcp-sovereign-signing-server/src/crypto-core.ts",
    "S7": "Tools/mcp-sovereign-signing-server/src/index.ts",
    "S8": "generate_bidvest_bca_vault_pdfs.py",
}


def section(title: str, *paragraphs: str) -> tuple:
    return title, list(paragraphs)


DOCUMENTS = [
    ("00_START_HERE", "Welcome to Matilda", "Melanie Wagner | Development Partner", [
        section("Dear Melanie,",
                "Welcome to the Matilda onboarding programme. This KoreNation pack is your working guide to establishing the tenant, documenting bank connectivity and preparing two EUR vault proposals for independent approval. Your requested Microsoft 365 sign-in is melanie@korenet.cloud. Account existence, licence assignment, tenant membership and permissions have not been checked in this document-production session.",
                "Your role, as described by the sponsor, is development partner providing connectivity for 31 banks. The bank list, mandates, integration specifications and institutional acceptance records still need to be supplied. Matilda is described by the sponsor as a private bank linked to the Vatican. That description is not independently verified here and this pack is not evidence of licensing, ownership, endorsement or affiliation.",
                "Vault A is requested in EUR with an allocation request of EUR 10,000,000,000 and an eventual verified bank-account link. Vault B is requested in EUR for association with Matilda's common ledger; no separate amount has been specified for Vault B. Neither vault is created or funded by this pack. The additional request is 10,000 M1 tokens and 5,000 other tokens; token identity, network, destination and the meaning of 'other tokens' remain unresolved.",
                "Start with document 01 and run the local wizard in document 12. Submit evidence through a platform-approved secure channel. Await verified access and signed approvals before bank onboarding or production activation. No acceptance signature is pre-applied to this letter. Prepared for sponsor review by the KoreNet engineering workspace; no named officer has signed it."),
        section("Access and credential handover",
                "Requested user: Melanie Wagner. Requested sign-in: melanie@korenet.cloud. Requested tenant label: Matilda. These are supplied onboarding details, not provisioned identifiers. Tenant GUID, user object ID, application registrations, workload identities, verified domains, operator-console URL and support contacts remain to be assigned and independently confirmed.",
                "No initial password is set or included. The sponsor-supplied shared password is not suitable for inclusion in a distributable ZIP. The identity administrator should use the organisation's approved one-time bootstrap method, such as a Temporary Access Pass where policy permits, or a unique expiring password delivered separately with mandatory change. Do not reuse it across M365, bank services, JWT or LICK.",
                "Open the Microsoft 365 sign-in through the organisation's verified bookmark (https://www.microsoft365.com/ is a public Microsoft entry point, not a Matilda tenant console). Confirm the directory and account with the administrator, enrol approved MFA, then confirm tenant-scoped roles. Never enter a bank password into the local console. Bank credentials go only into the approved per-environment secret store.",
                "This ZIP contains public documentation, empty intake templates and local evidence tooling, not private keys, JWTs, issued mTLS certificates or live credentials. A secretless pack is safe to share with the named onboarding participants through the approved document channel; verify the delivery recipient before distribution."),
        section("Reading order and deliverables",
                "01 Onboarding Wizard: the initial workflow and evidence needed at each stage. 02 Tenant Handbook: roles, access and responsibilities. 03 Vault and Common Ledger: the two approvals, account link, mapping and reconciliation. 04 Treasury Operations: EUR allocation and token handling. 05 Rails and Bank Workloads: all 31 intake slots, H2H and acceptance tests.",
                "06 Technical Bible: architecture, contracts, tenancy and deployment design. 07 Security Handbook: JWT, mTLS signing, secret upload and LICK. 08 Tenant Orchestrator: stage ownership, state transitions and handoffs. 09 Runbooks: scoped local procedures and existing repository constraints. 10 Playbooks: operational failure responses. 11 Operations Manual: monitoring, continuity and support. 12 Tools Manual: console, signer and verification commands. 13 Approval Forms: review records. 14 Evidence and Sources: scope, limitations and source hashes.",
                "Machine-readable material accompanies the PDFs: tenant request, wizard state, credential reference register, trusted topology register, bank intake CSV, token request CSV, approval register CSV, source register and SHA-256 inventory. Empty fields mean unknown, not zero or approved. The console is a command-line operator console, not a deployed web portal.",
                "Completion means a validated document/tool bundle. It does not mean tenant provisioning, legal approval, network activation, funding, token issuance or ledger merger. The release validation report records only local artefact checks."),
    ]),
    ("01_ONBOARDING_WIZARD", "Onboarding Wizard", "Fifteen evidence-led steps", []),
    ("02_TENANT_HANDBOOK", "Tenant Handbook", "People, responsibilities and access", [
        section("Tenant charter and operating boundaries",
                "Matilda is the requested tenant name. The legal entity, registration, jurisdiction, regulated status, beneficial ownership, institutional affiliation and contracting party require independently checked evidence before external-facing claims are made. The 31-bank development programme is a sponsor request, not a confirmed integration estate. [U1]",
                "Melanie's proposed role is development partner and onboarding submitter. Proposed access is tenant-scoped development, sandbox evidence preparation and permitted operational observation. Do not infer treasury release authority, superadmin status, ledger ownership or bank representation from the email address or job description.",
                "The onboarding sponsor assigns separate identity, platform, bank connectivity, compliance, treasury maker, treasury checker and operations owners. Record named people and delegated limits in the approval register. Melanie must not be both maker and checker for the same financial change. Platform administrators do not automatically acquire bank-signing authority.",
                "Human dashboard actions use authenticated RBAC and delegated-value maker/checker approval. AI runbook confirmation and PNR controls are separate; they are not applied to ordinary authenticated human dashboard use. Agent-driven financial or infrastructure actions follow the applicable governed executor route. [S1]"),
        section("Access lifecycle and daily use",
                "Before access: confirm sponsor, UPN, verified user object, tenant membership, agreement, device controls and MFA. Assign the minimum role set; do not grant directory-wide or cross-tenant permissions to accelerate onboarding. Use named identities and separate noninteractive workload identities for connectors.",
                "First sign-in: verify the organisation and device, activate the securely delivered bootstrap credential, enrol MFA, change any temporary password where applicable and confirm the exact tenant displayed. Test read access and an allowed sandbox action; confirm that unrelated tenants and production changes are denied.",
                "Change of role: record the request, approver, scope, reason and expiry. Deprovisioning: revoke sessions and delegated grants, remove groups, rotate credentials the departing operator could access, transfer evidence ownership and retain audit records under the approved schedule.",
                "Use the assigned service desk and Teams channel only after the administrator has independently confirmed their identities. This pack does not invent contacts, phone numbers, domains or Teams IDs. Provide correlation ID, environment, affected bank slot, observed result and redacted evidence with every request."),
        section("Information handling and responsibility matrix",
                "Melanie supplies contracts, bank contacts, API/SFTP specifications, public trust chains and certification evidence. Compliance validates legal claims, ownership, mandates, sanctions/KYC applicability, data transfer and retention obligations. Treasury validates account ownership, funds, asset classification and financial approvals.",
                "Platform operations provisions the tenant, workloads, approved topology and observability. Identity/security administers Entra, workload identity, CA policy, secret-store access and signing profiles. Independent checkers review scoped evidence and outcomes, rather than trusting screenshots or a completed checkbox alone.",
                "Store personal, bank and account documents in the approved restricted repository; put only evidence reference IDs in the supplied wizard. The ZIP may contain Melanie's requested name and sign-in, but must not accumulate bank credentials, full account data, private keys or session tokens.",
                "Periodic review frequencies, incident response targets, RTO, RPO and retention periods must be agreed with the actual institutions and operators. None are asserted as contracted service levels in this pack. Each policy decision needs an owner, effective date and review date."),
    ]),
    ("03_VAULT_AND_COMMON_LEDGER", "Vault & Common Ledger", "Two EUR proposals, distinct approvals", [
        section("Vault A: Melanie allocation and bank-account link",
                "Proposed label: MATILDA-VAULT-A, a documentation alias, not a minted vault ID. Currency: EUR. Requested allocation: EUR 10,000,000,000. Actual funded balance: unknown. Legal owner, custodian, beneficial rights, source account, linked bank account and contractual purpose must be confirmed. Do not represent the request as Melanie's personal beneficial ownership unless the legal mandate establishes that.",
                "Melanie submits a vault purpose and ownership declaration, independently verified account ownership record, bank mandate and account-link proposal. Treasury identifies whether the 10B is a funding request, capacity, credit line, internal allocation or another legal arrangement. These classifications are not interchangeable and cannot be inferred from the amount.",
                "A reviewed declaration with exact vault ID and EUR currency is a prerequisite to the repository's RB-BANK-VAULT-CREATE-001. Its documented result is a locked zero-balance vault with zero limits; it cannot fund, unlock, raise limits or pair an account. Its live registration and Matilda eligibility have not been checked. [S3]",
                "Separate decisions are required for creation, account association, funding and any change in limits. After any authorised action, independently read the persisted record, owner, currency, balance, lock state and audit receipt. A local proposal or a runbook dry-run is not proof of a created or funded vault."),
        section("Vault B: EUR common-ledger association",
                "Proposed label: MATILDA-VAULT-B, also a documentation alias. Currency: EUR. No amount is specified for this vault; do not duplicate Vault A's 10B request here. The term 'merge' must first be resolved into an approved operation: a reference link, reporting consolidation, subledger mapping, balance migration or legal account merger. Each has different consequences.",
                "Recommended initial design for review is a non-destructive reference mapping between Vault B and the verified Matilda common-ledger account. It preserves original account IDs, ownership, history and provenance. This is a design recommendation, not an approved mapping or an instruction to overwrite balances.",
                "Melanie supplies both account identifiers through the restricted channel, ownership authority, currency, account purpose, bank/custodian statements, ledger schema, mapping version and effective timestamp. The ledger owner independently confirms the target common ledger and that it belongs to the same authorised tenant.",
                "The repository's RB-GLOBAL-VAULT-PAIR-MIRROR-001 is BLOCKED_PENDING_CREDENTIALED_ADAPTERS in the examined source. Do not call its anonymous pair-and-initialize endpoint or run another tenant's procedure as a shortcut. A reviewed tenant-specific adapter and approved workflow are required. [S4]"),
        section("Melanie's common-ledger walkthrough",
                "1. Record the intended meaning of merge and obtain the ledger owner's written agreement. 2. Confirm the legal owner and exact source/target identifiers independently. 3. Register both in the trusted topology with tenant, environment, purpose, evidence reference and validity dates. 4. Provide a versioned account mapping with currencies and debit/credit conventions.",
                "5. Capture complete source and destination snapshots at an agreed cutoff, including pending items, holds and reserved balances. 6. Use exact decimal arithmetic to reconcile opening balance plus authorised movements to closing balance. 7. Demonstrate that reporting consolidation does not count a source asset twice. 8. Run the mapping in sandbox on approved test data and record exceptions, duplicates and replay results.",
                "9. Submit distinct maker/checker approvals for vault creation, account link and ledger association. 10. Have operations validate the deployed adapter, authenticated endpoint, tenant isolation, idempotency, rollback and audit path. 11. Schedule the approved cutover through the appropriate human financial workflow or governed automation path. 12. Independently compare persisted mapping, counts, currency totals and audit receipts after cutover.",
                "Do not physically merge or delete account histories by default. On mismatch stop advancement, retain both source records, quarantine the proposed mapping and obtain a reviewed correction. Any posted financial correction must be a separately authorised compensating entry, never deletion of evidence."),
        section("Reconciliation and acceptance evidence",
                "Control equation per currency and cutoff: opening balance + authorised credits - authorised debits = closing balance. Available, reserved, pending and booked amounts must remain distinct. EUR token quantities are not EUR cash and must not be added to a cash total. Unknown balances stay null rather than zero.",
                "Include mapping version/hash; exact tenant and environment; vault and account identifiers; timestamp and timezone; source/target statement hashes; record counts; duplicate identifiers; unpaired items; maker/checker decisions; execution receipt; and independent reread receipt. Full account identifiers belong only in the restricted evidence repository.",
                "Acceptance requires all intended references mapped once, no unauthorised cross-tenant edge, complete provenance, no duplicated economic asset, exact per-currency agreement and reconciled exceptions. Establish numeric tolerances only through policy; money values are never auto-rounded to force agreement.",
                "Vault creation success alone does not prove the account association, ledger merge or funding. Every stage has a separate evidence record and must remain pending until its own outcome is independently verified."),
    ]),
    ("04_TREASURY_OPERATIONS", "Treasury Operations Manual", "EUR allocation, token custody and control", [
        section("Opening position and allocation request",
                "Requested Vault A allocation is EUR 10,000,000,000. Vault B is denominated in EUR with allocation amount unspecified. Both actual balances are unavailable. No assets are assigned, booked, transferred, minted, credited or reserved by this pack. [U1, U2]",
                "Treasury must record source of wealth/funds evidence, economic and legal owner, source/custodian statements, authority, asset type, availability and any encumbrance before approving a funding plan. An internal number, generated certificate, vault capacity or screenshot is not proof of bank funds.",
                "Separate create-vault, associate-account, fund-vault and enable-limits decisions. Identify the treasury maker and an independent checker with authority for the actual amount and legal entity. Compliance review, limits, sanctions and other mandatory checks must be satisfied using institution-approved processes.",
                "Treat the 10B as a proposed allocation until the classification and backing are approved. Do not publish account confirmations or proof-of-funds letters from this welcome pack. Neither KoreNation branding nor a LICK evidence signature establishes solvency, funding or institutional endorsement."),
        section("Requested token allocation",
                "Sponsor request: 10,000 M1 tokens plus 5,000 'other tokens'. M1 is a supplied label only; this session has not verified its issuer, contract, network, chain ID, decimals, legal rights or transfer restrictions. The other token names and whether 5,000 means each token or an aggregate remain unresolved. The receiving vault/wallet and whether the request applies once or per vault also remain unresolved.",
                "For each asset Melanie must supply the official issuer/network identity, chain ID, contract or native-asset identifier, canonical metadata, decimals, audited restrictions, custody model, allowlist requirements, beneficiary address through the secure channel and independent source-of-assets evidence. Never select a contract from a symbol search alone.",
                "Use token_requests.csv to record the quantity request without inventing asset identities. Token amounts remain separate from EUR and are not assigned a price or cash-equivalent value here. If a conversion or mark-to-market is later needed, use an approved price source, timestamp and reproducible decimal calculation.",
                "Any mint, transfer or allocation from a live treasury requires the separate authorised financial process. The included signer cannot sign blockchain transactions and the console cannot book token balances. Sandbox fixtures are not evidence that production tokens exist or are available."),
        section("Daily treasury controls and exceptions",
                "At the approved daily cutoff, obtain authenticated bank/custodian statements and ledger positions. Reconcile cash, reserves, holds, pending settlement and token custody independently. Preserve source timestamps and distinguish stale data from observed zero. Do not rely only on a dashboard health badge.",
                "Review exceptions by cause: missing bank acknowledgement, mismatched account identity, duplicate reference, currency mismatch, unexpected reserve or finality discrepancy. Assign each exception to a named owner and record the evidence, ageing and resolution approval. Do not retry a financial operation blindly after a timeout.",
                "Before retrying, query the existing instruction/idempotency key through the approved read route and establish whether an external commitment occurred. If status cannot be determined, stop and escalate to the bank/treasury operator. Keep original instructions and bank evidence unchanged.",
                "Emergency response may halt automation and revoke exposed credentials under the authorised incident process. Reversal, release of holds, adjustment of limits, balance migration or compensating entries require distinct approvals. Preserve all audit trails and notify the assigned treasury checker."),
    ]),
    ("05_RAILS_BANK_WORKLOADS_H2H", "Rails, Bank Workloads & H2H", "31-bank intake and delivery specification", [
        section("The 31-bank programme",
                "The sponsor requested 31 bank connections; no list of institutions was supplied. The CSV contains exactly 31 numbered intake slots, not invented bank identities or claims of connectivity. Each row is explicitly NOT_SUPPLIED until Melanie supplies and independently validates institution-specific evidence. [U1]",
                "For every slot collect: legal bank name, regulatory jurisdiction, identifier issued by the bank, authorised contact, signed mandate, rail/message specification, supported currencies, sandbox and production endpoints, H2H protocol, certificate policy, authentication scheme, source IP allowlist, service window, cutoff/timezone, incident route and acceptance evidence.",
                "Agree per-bank workload boundaries: read account information, receive statements, ingest acknowledgements, transform validated messages, reconcile evidence and monitor status. Any outbound payment instruction is a separate bank-authorised workflow, not something the development partner or this toolkit can automatically activate.",
                "Do not assume every bank supports SEPA, SWIFT, RTGS, API, SFTP or a common message version. Capture actual contracted rails, schema versions, country/currency constraints and institution approval. Progress is measured by evidence per bank and environment, not by filling all rows."),
        section("H2H connection and credential onboarding",
                "Confirm the actual protocol with the bank: HTTPS/mTLS API, SFTP with pinned SSH host keys, or another contracted transport. For SFTP, SSH host identity and SSH user keys are distinct from X.509 mTLS certificates. If file encryption/signing is required, register the bank's public encryption/signature keys separately.",
                "Obtain endpoints and fingerprints through the bank's independently verified channel. Record DNS, port, source/destination allowlists, TLS versions, certificate chain and SAN, message/file naming, encoding, line endings, maximum size, acknowledgement and duplicate-detection rules. Never accept a new SSH fingerprint or TLS issuer solely because the connection otherwise fails.",
                "Melanie submits credentials only via the approved secret-upload workflow in document 07. Platform security provides per-bank, per-environment secret references and workload identity grants. Keep production material out of sandbox and out of CI artifacts. Validate credential expiry and rotation with the bank before launch.",
                "Run connectivity and authentication tests first; then schema validation, statement ingestion, duplicate handling, acknowledgement correlation and failure recovery. Positive tests alone are insufficient: wrong tenant, wrong certificate, expired token, duplicate sequence and stale signing nonce must be denied. Record bank acceptance independently."),
        section("Pipeline stages and edge workloads",
                "Proposed flow: bank-approved transport -> tenant edge adapter -> identity/trust validation -> schema validation -> idempotency check -> tenant event stream -> read/observe or authorised business workflow -> reconciliation evidence -> audit and operations notification. This is the requested design, not deployed topology.",
                "Each bank adapter owns protocol and schema differences; shared core owns tenant isolation, correlation, structured logging, health and error routing. Build candidate artifacts with dependency locks, tests, SBOM, provenance and immutable image digest. Promote the same reviewed artifact from sandbox to production only after configuration and trust review. [S2]",
                "Edge server inventory must identify host or service, region, network boundary, tenant, environment, owner, service account, image digest, egress destinations, DNS and health probes. No server names, IP addresses, replicas or provisioned capacity are invented here. Encrypt transport and restrict ingress/egress to documented peers.",
                "Define controlled retries, timeout budgets, poison-message handling, capacity limits and backpressure for each adapter. Data-plane delivery and control-plane approval must be separately observable. A retry must retain business idempotency and audit lineage; a new correlation ID must not accidentally create a new instruction."),
        section("Bank-by-bank sandbox and production acceptance",
                "Sandbox acceptance: verified test identity; no production secrets or real funds; trust chain validation; expected schema and negative cases; duplicate/replay rejection; complete status propagation; reconciliation; outage recovery; bank acknowledgement fixtures or bank-certified test responses. Label all synthetic test data explicitly.",
                "Production acceptance: bank mandate; approved verified endpoints; separate production identity and certificates; minimum roles; environment-scoped keys; approved financial limits; successful read-only probe; agreed service window; operational ownership; tested rollback; bank sign-off and independently validated evidence.",
                "A bank slot is not production-ready merely because a host responds or a sandbox login works. Record evidence date, approver, contract version and operating scope. If the institution supports only statements initially, report that exact read-only scope rather than 'all rails active'.",
                "Retain an explicit go/no-go decision for each bank. A ready bank does not unlock the other 30. Operations must be able to pause one bank adapter without revoking unrelated bank identities or disabling tenant-wide observability."),
    ]),
    ("06_TECHNICAL_BIBLE", "Matilda Technical Bible", "Target architecture and implementation contracts", [
        section("Architecture and system boundaries",
                "The target tenant plane consists of a human operator surface, tenant orchestration workflow, identity/trust services, protocol-specific edge adapters, pipeline/event processing, vault/account reference records, common-ledger mapping, reconciliation and audited operational telemetry. No live Matilda deployment has been inspected or changed.",
                "Use the repository's hybrid shared-core plus service-specific adapter approach. Shared observability, tenant isolation and rollout controls are defined in the fleet contract; protocols and authentication entry points remain service-specific. Do not clone a whole stack for every bank or point Matilda at another tenant's domains. [S2]",
                "Control-plane commands describe intent and approved state transitions. Data-plane reads ingest statements and status. Financial execution belongs only to explicitly authorised human-owned financial workflows. Local pack tooling has no network transport, bank submission, ledger-write or payment capability.",
                "Proposed trust flow: Melanie -> Entra sign-in and RBAC -> verified tenant console -> authenticated service/adapter -> bank-approved H2H endpoint. Each boundary validates tenant, environment, principal, allowed operation and destination. LICK authenticates a signing profile; it does not replace JWT authorisation, mTLS or maker/checker approval."),
        section("Tenant identity and trusted topology contract",
                "Required registry fields: immutable tenant ID; human-readable slug; environment; legal owner reference; service ID; approved DNS and port; protocol; workload identity; issuer/audience; CA and public certificate fingerprints; signing profile/key identifier; scopes; registry version; approver; validity interval; and evidence reference.",
                "Populate templates/trusted_topology.json only with verified values. A null field is unresolved. The template is not a runtime deployment manifest and must not be auto-imported to activate routes. Melanie proposes entries; platform and security owners independently validate them before publication.",
                "Tenant context headers in the examined shared contract are X-Tenant-Id, X-Tenant-Slug and X-Correlation-ID. Servers must derive authority from authenticated claims and registry bindings, not trust a caller-supplied header alone. Test header/claim disagreement, wrong environment and cross-tenant object IDs. [S2]",
                "Bind source account, vault and common-ledger target only after ownership and tenant equality are verified. A matching display name, email domain or token symbol is not identity evidence. Remove or expire obsolete registry versions through controlled change and preserve the historical mapping used for each event."),
        section("Data and event contracts",
                "Every operational event needs eventType, correlationId, causationId, timestampUtc, source and severity. Add authenticated tenant and environment context, schema version, idempotency reference and evidence references without including credentials or unnecessary personal data. Preserve original external message identifiers and timestamps. [S1, S2]",
                "Use exact decimal representations for EUR and explicit decimal quantities for tokens. Carry currency and token identity in different fields. The intake templates use strings for requested quantities and null for unknown booked balances; null is not zero and a requested quantity is not an observed holding.",
                "Define schema validation at ingestion, reject unknown or malformed mandatory fields and preserve the rejected record in the approved restricted evidence path. Do not create synthetic bank references, UETRs, account identifiers, finality receipts or ledger entries to make a workflow pass.",
                "Idempotency must bind tenant, environment, business operation and stable source reference. Correlation traces a flow; it is not automatically a business deduplication key. Specify duplicate retention, transactional commit boundaries and reconciliation for uncertain delivery."),
        section("Infrastructure, edges and environment isolation",
                "Provisioning design requires separate sandbox and production identities, secret-store access, certificates, queues/subscriptions, connector configurations and network policies. Human users may access both only through explicit role assignments; production bank credentials must never be mounted in sandbox.",
                "Kubernetes-based workloads should use non-root identities, read-only filesystems where supported, explicit resource limits, scoped service accounts and controlled egress. Use Workload Identity for Azure service access and OIDC for approved CI. Do not grant cluster-admin or fetch private keys into the pack to solve deployment problems.",
                "The shared contract requires startup, liveness and readiness probes, with standard health paths /health, /health/ready and /health/live subject to service-adapter definitions. Verify the actual service paths and required authentication; do not claim readiness based on an unauthenticated root page alone. [S2]",
                "Agree measured capacity, regional residency, RTO/RPO, backups and failover with bank and tenant owners. No capacity or SLA numbers are invented in this pack. Record deployment digest, registry version and configuration hash in the release evidence."),
        section("CI/CD pipeline and release evidence",
                "Candidate stages: schema/static validation; unit and contract tests; secret scanning; dependency/SBOM review; build and immutable image digest; sandbox deployment; authenticated tenant-isolation tests; bank certification evidence; operations and security review; controlled production promotion; independent post-release verification.",
                "Test wrong-tenant reads/writes, token issuer/audience failures, expired and untrusted mTLS chains, LICK replay, partial H2H delivery, malformed acknowledgements, duplicate messages, stale source data and rollback. A passing unit test cannot substitute for bank certification or live service acceptance.",
                "Use the same immutable candidate for both environments but distinct configuration and credentials. Review the actual deployment target and owner, especially when similarly named services exist. Capture prior image digest/configuration and reversible rollout steps before promotion.",
                "A production release is accepted only when the approved scope is live, authenticated probes pass, observed behavior matches the contract and monitoring reaches the assigned operations channel. Report FAIL, MISSING and UNKNOWN explicitly; none count as PASS. [S2]"),
        section("Interfaces, versions and known limitations",
                "Existing tenant onboarding examples are not generic tenant APIs: the inspected TygenPay runbook is explicitly bound to TygenPay IDs, domains and workload. It excludes legal-entity assertion, bank account creation, currency/limit assignment, certificate issuance and financial execution. Do not execute it for Matilda. [S5]",
                "The documented bank-vault creation contract is narrower than treasury onboarding, and the pair/mirror workflow has missing adapters. This pack supplies review procedures and data intake, not a new registered executor handler. Platform engineering must resolve those implementation dependencies before promising automatic merger. [S3, S4]",
                "The sandbox signer matches the sovereign-signing timestamp.nonce.canonical-json HMAC profile only for its fixed string-valued evidence schema. Other LICK consumers may bind methods, paths or bodies differently. Target compatibility requires actual contract and replay tests; production must use the approved signing service. [S6, S7]",
                "The console is offline. It cannot synchronise with the tenant orchestrator, upload evidence, publish EventBus events or post Teams messages. It emits local JSON with explicit delivery status on errors. The operator must attach relevant events to the approved support process; no remote delivery is asserted."),
    ]),
    ("07_SECURITY_CREDENTIALS_MTLS_JWT_LICK", "Security & Credential Handbook", "Trust setup without distributing secrets", [
        section("Credential register and secure upload walkthrough",
                "1. Ask the verified tenant security administrator for the approved upload location, secret-store name, environment and your scoped permission. Independently confirm the hostname; this pack does not invent a credentials portal. 2. Use your named M365 identity and required MFA. 3. Select Matilda and the correct environment.",
                "4. Upload each bank credential directly into the approved store using the institution's documented format. Use distinct names/versions for bank, environment and purpose. 5. Set owner, expiry and rotation metadata. 6. Grant only the intended workload identity access. 7. Record the returned reference/version and an evidence ID, never the value, in the intake register.",
                "8. Have a second operator review the secret reference, principal and environment. 9. Run an authenticated nonfinancial probe from the approved workload. 10. Capture only redacted status, correlation and audit references. If the probe fails, do not export secrets to the desktop or paste them into chat to troubleshoot.",
                "Expected secret categories include bank client authentication, SSH client identity where applicable, optional file-encryption material, TLS client private key custody and signing-service configuration. Human passwords, JWT signing keys, mTLS keys and LICK HMAC keys are separate credentials. No shared password is a substitute for these."),
        section("mTLS certificate request and signing walkthrough",
                "First agree the institution's CA profile, subject/SAN, client-auth EKU, key algorithm/size, validity, renewal, revocation and delivery format. The bank or platform security owner must confirm those fields; do not generate a self-signed production certificate and call it trusted.",
                "Generate the private key inside the approved non-exportable store/HSM or permitted key-custody mechanism. Generate the CSR from that key, review subject and SAN, and submit only the CSR and required proof-of-control to the authorised CA. The CA signs the certificate; Melanie does not sign it with a JWT secret or a LICK HMAC key.",
                "After issuance, import the public certificate and chain against the original private key. Confirm the public-key match, SAN, EKU, chain, time validity, policy and revocation status. Store the fingerprint and issuer reference in the trusted topology. Deliver only the public certificate/CA material to the bank as required.",
                "Perform a real handshake from the approved workload to the verified bank endpoint. Prove that wrong, expired and revoked client identities are rejected. The local inspect-cert command reports metadata only, not certificate trust or successful mTLS. No CSR, issued certificate or key is generated in this pack because issuer/profile and custody are not yet assigned."),
        section("JWT and Entra configuration walkthrough",
                "Security must register or confirm the Matilda application identities, user/workload principals, tenant binding, API resource audience, issuer, allowed algorithms, signing-key discovery and scopes/roles. No tenant GUID, client ID or token endpoint is manufactured here. Validate the actual target service contract rather than copying an audience from another service.",
                "For human access use the approved interactive Entra flow with MFA. For Azure-hosted workloads prefer managed/workload identity; approved CI uses federated OIDC. Do not embed client secrets in scripts. Never construct a production access token locally from the sponsor's password.",
                "Validate token signature with the trusted issuer keys, algorithm allowlist, exact issuer and audience, expiry/not-before, tenant, subject and required permissions. Safely handle signing-key rotation through the verified discovery path. Decoding a JWT payload is not verification.",
                "Test missing token, altered signature, wrong audience, wrong issuer, expired token, missing role, disabled identity, mismatched tenant header and sandbox token against production. Record redacted failures and correlation IDs. Do not paste full JWTs into tickets, spreadsheets, screenshots or this ZIP."),
        section("LICK signing and key lifecycle",
                "The examined sovereign-signing service uses HMAC-SHA256 over timestamp + '.' + nonce + '.' + canonical JSON and emits X-Kore-LICK-Signature, X-Kore-LICK-Timestamp and X-Kore-LICK-Nonce. Payload keys are recursively sorted in its TypeScript implementation. It checks clock skew and replay. [S6, S7]",
                "The included CLI signs only a Matilda sandbox onboarding-evidence envelope containing a document hash. A separately provisioned sandbox key is injected through MATILDA_SANDBOX_LICK_KEY_HEX by the approved secret manager; the tool neither prints nor writes the key. It cannot sign a payment, blockchain transaction, arbitrary body or production envelope.",
                "For production, use the authorised sovereign signing service with authenticated identity, key custody, correct profile, audit and target verification. Do not transport a production HMAC key to Melanie's laptop. HMAC verification shares a secret and is not a public-key certificate signature or proof of non-repudiation; request the required hybrid profile if the institution requires it.",
                "Agree clock skew and replay-cache policy with the deployed verifier, verify distributed replay behavior and reject any stale or repeated nonce. Record key identifier/version, owner, rotation and revocation evidence. A new key version needs overlap/retirement testing; never weaken timestamp or nonce checks to make integration succeed."),
        section("Rotation, compromise and recovery",
                "On suspected exposure, stop use of the affected credential and notify the assigned security owner. Preserve redacted audit evidence and scope affected banks, environments, principals and sessions. Revoke/rotate through the approved platform and bank process; do not distribute replacements in email or the welcome bundle.",
                "mTLS rotation requires new key custody/CSR, CA issuance, peer trust update, overlapping validity if permitted, successful handshake and old-certificate retirement. LICK rotation requires key-version agreement and replay tests. JWT recovery may require session revocation, identity repair or signing-key incident handling depending on the source.",
                "Bank H2H rotation may have its own cutover window and host/client key exchange rules. A sandbox success does not prove production rollover. Perform a rollback rehearsal that restores service without re-enabling a compromised credential.",
                "Record who approved the change, exactly what identity/material was affected, audit references and independent validation. Certificates, public fingerprints and evidence IDs can appear in controlled records; private keys, passwords, bearer tokens and full secret values cannot."),
    ]),
    ("08_TENANT_ORCHESTRATOR", "Tenant Orchestrator Guide", "Review-state design and operational handoff", [
        section("Orchestrator scope and state model",
                "This bundle includes an offline evidence wizard and a proposed tenant orchestration workflow. It does not deploy a Matilda orchestrator, register an AI agent, grant tools or configure production endpoints. Platform operations must identify the live owning service and approved API contract before integration.",
                "Proposed stages: DRAFT -> IDENTITY_REVIEW -> SECURITY_REVIEW -> BANK_INTAKE -> VAULT_REVIEW -> MAPPING_REVIEW -> SANDBOX_VALIDATION -> PRODUCTION_APPROVAL -> CONTROLLED_CUTOVER -> INDEPENDENT_ACCEPTANCE. Any stage can enter BLOCKED or REWORK. References recorded locally are not approvals or authoritative transitions.",
                "The tenant orchestrator coordinates evidence collection, assigns review tasks, monitors acceptance and produces auditable status. It may not infer approvals, bypass the owner kill switch, auto-fund a vault or perform ledger/financial changes just because the wizard is complete.",
                "Use an existing shared orchestrator and service-specific adapters if they meet the contract. Keep human financial approval separate from AI/automation gates. A production adapter needs explicit scope, identity, schema, error handling, idempotency and approved runtime ownership. [S1, S2]"),
        section("Evidence review and approval routing",
                "Identity -> identity administrator and compliance. Security -> tenant security and bank certificate owner. Bank intake -> connectivity owner plus authorised bank representative. Vault creation -> declaration owner and authorised checker. Account/common-ledger mapping -> ledger owner, treasury maker and independent checker.",
                "Production readiness -> operations, security, bank owner and relevant financial approvers. Every decision records exact scope, evidence hashes, expiry, approver identity, independence, result and rationale. A stale approval or changed destination/amount/contract must return to the relevant review stage.",
                "The offline console writes only reference IDs and emits execute=false and productionAuthorized=false. Even a complete set of references yields REFERENCES_RECORDED_AWAITING_INDEPENDENT_REVIEW. Export the request through the approved document workflow; do not treat local JSON as a signed authorisation.",
                "Where automation uses the governed executor, verify registered capability and scope, preflight state, owner controls, fresh signed approval envelope and the exact confirmation phrase required by that runbook. Do not use a runbook belonging to another tenant or substitute an unregistered local procedure ID. [S1, S3, S5]"),
        section("Events, recovery and tenant boundaries",
                "Publish operational outcomes and errors through the platform's mapped EventBus and Teams integrations with correlation and causation. Do not send private material in events. The local console intentionally has no remote publisher; its output must be handed to the owning operational system.",
                "Handlers must have bounded retry, idempotency and explicit dead-letter behavior. Replaying an onboarding task must not duplicate a vault, secret version, account mapping or bank instruction. For peek-lock consumers, use exactly one completion, abandon or dead-letter decision within the lock lifecycle. [S1]",
                "On partial success, independently query persisted state before retrying. Pause only the affected stage/bank when possible. Keep a recovery ledger of action, intent, observed state and reviewer. Do not label a timeout as failure or success until external state is known.",
                "Orchestration history must remain tenant-scoped and immutable or tamper-evident under the actual platform contract. Parent workflow IDs and evidence hashes link stages; no platform UI should imply vault funding or ledger merger from a successful task submission alone."),
    ]),
    ("09_TENANT_RUNBOOKS", "Tenant Runbook Handbook", "Scoped procedures, not registered execution grants", []),
    ("10_OPERATIONAL_PLAYBOOKS", "Operational Playbooks", "Recognise, contain, verify, recover", []),
    ("11_OPERATIONS_MANUAL", "Operations Manual", "Day-two service and continuity", [
        section("Start-of-day operations",
                "Confirm the actual tenant/environment and authenticated operator identity. Review service health, edge reachability, bank connection states, certificate/secret expiry, token validation failures, queue age/dead-letter volume, last good bank statement, reconciliation exceptions and deployment/configuration drift.",
                "Check telemetry freshness before reporting health. MISSING and UNKNOWN are not healthy. Root HTTP 200 can be a login page; 401/403 can be an expected guard. Verify the authenticated workflow and service-specific health contract. [S2]",
                "For each bank record the allowed operating scope, latest successful read/acknowledgement, exception owner and service-window constraints. Do not assume 31 slots equal 31 connected banks. Confirm read-only monitoring remains available when a financial path is halted.",
                "Review outstanding approvals and expiring mandates. Check that scheduled jobs use correct environment-scoped identities and that recent key rotations completed on both sides. Report discrepancies with correlation IDs and evidence references, not raw payloads containing bank data."),
        section("Monitoring and incident routing",
                "Infrastructure/network errors route to korenet-infrastructure-errors; vault/auth/token errors to korenet-vault-errors; compliance to korenet-compliance-errors; payment to korenet-payment-errors; settlement to korenet-settlement-errors. Use the assigned Teams operations channel and structured JSON logs with correlation. [S1, S2]",
                "Set operational thresholds from measured baselines and agreed SLAs. This pack does not invent latency budgets, availability percentages, retention periods, RTO/RPO or certificate renewal lead times. Record each threshold's owner, measurement source and approved action.",
                "An incident record needs onset time/timezone, tenant, environment, bank/service, detection source, business impact, last known good state, redacted evidence, incident owner and update cadence. Preserve source logs before changing configuration. Use the playbooks for triage and escalate outside your authority.",
                "After remediation, prove the original symptom is resolved with the same scoped check and an independent observation. Validate audit delivery and monitor recurrence. Close the incident only with owner acceptance; a successful redeploy is not alone proof of recovery."),
        section("Backup, disaster recovery and release rollback",
                "Inventory authoritative tenant configuration, topology versions, vault/account references, workflow history, ledger evidence and secret/certificate custody separately. Backups of metadata must not cause production private keys to enter an ordinary archive. Follow the approved retention and recovery design.",
                "Recovery rehearsals should use isolated environments, prove restoration of ownership and tenant isolation, and validate consistency of mapping and audit lineage. Keep bank sequence numbers and idempotency state consistent to prevent duplicate external operations after recovery.",
                "For application rollback, retain the previous immutable image and configuration, assess schema compatibility and follow the approved deployment workflow. Configuration rollback cannot reverse a completed financial transfer; those cases require treasury/bank-led compensating action.",
                "Record measured recovery times and data-loss boundary, compare them with agreed RTO/RPO and assign gaps. Do not report resilience readiness until a witnessed rehearsal and independent evidence review have completed."),
    ]),
    ("12_TOOLS_AND_OPERATOR_CONSOLE", "Tools & Operator Console", "Local wizard, LICK signer and verification", [
        section("Installation and first use on Windows",
                "Extract the ZIP to a controlled working folder. Use Python 3.11 or later. The wizard, status, export and ZIP verification use the standard library. Public certificate inspection additionally requires cryptography; tooling/requirements.txt pins the version used to validate this release.",
                "From the extracted root run: python -m venv .venv ; then .\\.venv\\Scripts\\python.exe -m pip install -r tooling/requirements.txt. Use a trusted Python/package source and the organisation's normal workstation controls. No elevated shell is needed for the local workflow.",
                "Run the test suite: .\\.venv\\Scripts\\python.exe -m unittest discover -s tooling -p test_matilda.py -v. Run the wizard: .\\.venv\\Scripts\\python.exe tooling/matilda_console.py wizard --state work/onboarding.json. At each prompt enter an EVID- reference from the approved evidence register or press Enter to retain an unanswered step.",
                "The wizard stores reference IDs only. It does not ask for passwords, keys, bank account numbers or tokens. Local state is editable draft evidence, not authoritative approval. Rerun the wizard to resume and replace a reference; delete a mistaken reference from the draft JSON only, without altering any official evidence record."),
        section("Status, handoff and package integrity",
                "Check progress: python tooling/matilda_console.py status --state work/onboarding.json. Export a review request: python tooling/matilda_console.py export-request --state work/onboarding.json > work/review-request.json. Redirection writes a local request, not a server submission. Use your active virtual-environment Python when installed.",
                "Output includes missing steps, evidence references, correlation metadata and explicit no-execution flags. Even if every reference is entered, the output remains awaiting independent review. The console validates the fixed EUR/token request and rejects authority flags, unknown state fields and values outside the evidence-ID format.",
                "Verify the original archive before sharing: python tooling/matilda_console.py verify-bundle --zip PATH_TO_ORIGINAL_ZIP. It checks CRC, unique safe paths, exact inventory, sizes and SHA-256 against manifest.json. A changed file or added member must fail verification. Do not extract an untrusted ZIP before checking its source through your organisation's secure delivery process.",
                "Manifest hashes prove internal consistency, not who authored or approved the archive. Compare the separately delivered ZIP SHA-256 through an independently trusted channel. The manifest is not an institutional signature. The release includes no pre-signed approval or financial certificate."),
        section("Sandbox LICK signer CLI",
                "Ask security to provision a sandbox-only key and inject its 32-byte hexadecimal value into MATILDA_SANDBOX_LICK_KEY_HEX through the approved secret manager. Do not type it in a command line, put it in a script, or paste it into the wizard. No key is bundled. Missing or malformed key input fails closed.",
                "Run: python tooling/matilda_console.py lick-sign --document documents/00_START_HERE.pdf. The tool hashes the document and signs a fixed Matilda/sandbox/onboarding.evidence envelope, binding timestamp and a new nonce. Output contains only the payload hash, header trio, profile and local authority marker.",
                "This is a functional sandbox evidence signer, not a production bank client. The server-side verifier still needs the approved key, freshness and replay enforcement. The fixed string-only payload avoids cross-language numeric canonicalisation ambiguity. Test compatibility against the intended service; other LICK profiles are not assumed equivalent.",
                "For production signing use the authorised signing service and workload identity; never put a production HMAC key in this environment variable. The CLI does not send a network request, persist signing keys, produce a JWT, issue certificates, approve a vault or sign blockchain transactions."),
        section("Certificate inspection and local errors",
                "Run: python tooling/matilda_console.py inspect-cert --certificate PATH_TO_PUBLIC_CLIENT_CERT.pem. It reads a PEM public certificate and reports SHA-256 fingerprint, issuer, subject and validity timestamps. It explicitly reports trust NOT_VERIFIED.",
                "Do not pass a private key or a PKCS#12/PFX bundle to inspect-cert. This tool does not build a CSR, issue a certificate, validate a chain/revocation response, verify SAN/EKU or test a live handshake. Those steps belong to the reviewed CA workflow in document 07.",
                "Errors emit a redacted local JSON event to stderr and return nonzero. They are not automatically published to EventBus/Teams, because the pack has no network configuration or remote credentials. Attach the error event and command name, without secret arguments, to the approved support request.",
                "The tools use local files only. No provision/deploy/fund/merge/transfer command exists. The tenant orchestrator described in document 08 is a separate platform integration dependency, not a hidden service started by these scripts."),
    ]),
    ("13_APPROVAL_AND_HANDOVER_FORMS", "Approval & Handover Forms", "Complete through the approved review system", [
        section("Form A: vault creation and account association",
                "Tenant legal entity / verified ID: ____________________. Requested vault alias: A / B. Minted vault ID (after approval): ____________________. Currency: EUR. Purpose and legal owner evidence ID: ____________________. Custodian and bank declaration evidence ID: ____________________.",
                "For Vault A: requested allocation EUR 10,000,000,000; actual funded balance UNKNOWN. Classify the allocation: funding / capacity / credit / other (specify in restricted evidence). For Vault B: amount NOT SPECIFIED. The creation decision itself does not fund either vault.",
                "Decision scope: creation / account association / limits / funding (separate decisions). Account ownership evidence ID: ____________________. Maker identity and mandate: ____________________. Independent checker and delegated authority: ____________________. Decision / timestamp / expiry: ____________________.",
                "Execution mechanism and exact reviewed parameters hash: ____________________. Receipt ID: ____________________. Independent persisted-state check: ____________________. Unresolved exceptions: ____________________. Do not use a typed name on this uncompleted form as an approval."),
        section("Form B: common-ledger association or merger definition",
                "Intended operation: reference link / reporting consolidation / subledger mapping / balance migration / legal merger. Legal owner and ledger owner approvals: ____________________. Source and target immutable IDs stored at evidence reference: ____________________. Environment: ____________________.",
                "Mapping version/hash: ____________________. Effective cutoff/timezone: ____________________. EUR reconciliation source references: ____________________. Opening/closing comparison: ____________________. Pending/held amounts: ____________________. Duplicate-account or duplicate-asset check: ____________________.",
                "Sandbox results / failure tests / rollback rehearsal references: ____________________. Reviewed authenticated adapter and endpoint reference: ____________________. Maker: ____________________. Independent checker: ____________________. Approval scope, timestamp and expiry: ____________________.",
                "Production cutover receipt: ____________________. Independent mapping and balance verification: ____________________. Audit/notification receipt: ____________________. No-go conditions or exceptions: ____________________. No blank field may be interpreted as approved."),
        section("Form C: tokens, credentials and service handover",
                "Token request: M1 quantity 10,000. Confirm issuer, chain, contract/native identifier, decimals, legal classification and custody evidence: ____________________. Other token request quantity 5,000: names and EACH/TOTAL interpretation: ____________________. Receiving vault/wallet and ONCE/PER-VAULT interpretation: ____________________.",
                "Do not estimate EUR equivalence. Source-of-assets / beneficiary ownership evidence: ____________________. Treasury maker/checker: ____________________. Financial approval and actual custody receipt, if subsequently executed: ____________________. Until then status remains REQUESTED_ONLY.",
                "Credential handover: verified M365 user object and MFA reference; approved console URL; secret-store access; public certificate fingerprint and CA acceptance; JWT issuer/audience contract; LICK profile/key identifier; 31-bank intake owner; support contacts. Record references only: ____________________.",
                "Production service owner / operations owner / security owner: ____________________. Accepted banks and exact scope: ____________________. Remaining blockers: ____________________. Handover date: ____________________. Independent acceptance: ____________________. No secrets or private keys may be attached to this form."),
    ]),
    ("14_EVIDENCE_AND_SOURCE_REGISTER", "Evidence & Source Register", "Provenance, limitations and unresolved items", []),
]


WIZARD_DETAILS = [
    ("Identity and first sign-in", "Melanie + identity administrator", "Legal-entity and sponsor records; requested UPN.",
     "Independently verify Matilda's legal identity and the sponsor-described affiliation. Confirm Melanie's actual Entra user object, licence, tenant membership and permitted role. Use separately delivered one-time bootstrap access; enrol MFA and verify tenant-scoped access.",
     "Identity evidence, MFA and role review recorded; unverified affiliation remains unverified."),
    ("Partner and 31-bank mandate", "Melanie + compliance", "Verified identity and signed partner agreement.",
     "Supply the 31 actual bank names, authorised contacts and mandates. Complete each bank intake row and identify the exact permitted read/integration scope. Obtain data-sharing and processing approval before providing bank records.",
     "Each bank has independently reviewed authority, or remains NOT_SUPPLIED / BLOCKED."),
    ("EUR and token request review", "Melanie + treasury", "Sponsor allocation request and asset evidence.",
     "Confirm both vault currencies as EUR. Classify Vault A's 10B request; do not assume funds exist. Resolve the issuer/network/contract for M1, the other token names, 5,000 each versus total, and destination/once-versus-per-vault interpretation.",
     "Treasury-reviewed request with exact assets and no invented balance or valuation."),
    ("Funding provenance", "Treasury + independent checker", "Defined allocation purpose and verified account/custodian identity.",
     "Obtain authoritative source-of-funds/assets evidence directly from the approved institution. Reconcile statements and ownership against the request. Keep original records and unresolved restrictions; do not generate proof-of-funds from internal numbers.",
     "Independent review supports the precise proposed funding scope; otherwise no funding step advances."),
    ("Vault A and account approval", "Vault owner + treasury checker", "Reviewed ownership and bank declaration.",
     "Submit the EUR Vault A creation proposal, obtain exact identifiers via the platform process and review the independent bank-account ownership evidence. Keep create, account-link and 10B funding decisions separate. Use the locked-zero-balance creation contract only where eligible.",
     "Creation/account-link decisions and persisted results each have their own receipt; funding remains separate."),
    ("Vault B and ledger approval", "Ledger owner + treasury checker", "Verified EUR common ledger and ownership authority.",
     "Define merge precisely. Request Vault B in EUR without copying Vault A's amount. Identify the verified common ledger and preserve source identities. Obtain a reviewed association proposal and authenticated adapter; do not use the blocked pair-and-initialize shortcut.",
     "Approved exact scope and feasible implementation, not a local checkbox or an unregistered runbook."),
    ("Mapping and reconciliation", "Melanie + reconciliation owner", "Source/target IDs and approved merge definition.",
     "Record mapping version, cutoff, account ownership, EUR opening balances, holds and pending items. Prove no duplicate economic asset and no cross-tenant edge. Test the mapping and error handling on approved sandbox evidence.",
     "Exact per-currency reconciliation, complete provenance and reviewer acceptance."),
    ("Trusted topology", "Platform + security", "Approved service and environment inventory.",
     "Register actual tenant IDs, domains, workloads, bank endpoints, identity scopes, CA anchors and signing profile. Verify endpoint ownership independently and bind each route to the correct tenant and environment. Record approvals and validity dates.",
     "Reviewed topology with no unresolved security-critical fields; no copied cross-tenant endpoints."),
    ("Credential upload", "Melanie + credential custodian", "Verified secret-store URL and least-privilege access.",
     "Follow document 07 to submit bank credentials directly to the approved store. Record references/versions only, bind the intended workload identity, review expiry/rotation and test through the approved workload. Keep production credentials out of sandbox.",
     "Scoped reference and redacted probe/audit evidence; no values in this pack or wizard."),
    ("mTLS CSR and CA signing", "Security + bank/CA", "Agreed certificate profile and key custody.",
     "Generate a key/CSR in approved custody, submit only the CSR to the authorised CA, import issued public chain, validate key match/SAN/EKU/trust/revocation and prove the real handshake. Register public fingerprints and renewal ownership.",
     "Valid target-approved certificate with negative handshake tests; self-signing is not CA approval."),
    ("JWT and authorisation", "Identity + service owner", "Actual issuer/audience and role contract.",
     "Configure approved interactive/workload flows, trusted key discovery and tenant binding. Verify signature, issuer, audience, time validity and permissions; test wrong tenant, missing scope and expired identity rejection.",
     "Positive and negative authentication evidence for the actual service/environment."),
    ("LICK signing profile", "Security + adapter owner", "Verified target profile, key identifier and replay policy.",
     "Use the bundled evidence signer only in sandbox with separately injected sandbox key. Validate the payload/base against the target verifier, including freshness and replay. Use the authorised signing service for production and document rotation.",
     "Target-compatible evidence signature and replay rejection; not payment or funding authority."),
    ("Bank pipelines and edge tests", "Melanie + bank connectivity", "Per-bank mandates, endpoints, trust and credentials.",
     "Complete each bank's H2H, schema, acknowledgement, duplicates, timeouts, read/status and operational tests. Check edge identity, egress and tenant isolation. Obtain bank acceptance for the exact supported scope, not generic all-rail claims.",
     "Per-bank acceptance records; incomplete banks remain independently blocked."),
    ("Sandbox rehearsal", "QA + operations + independent reviewer", "Integrated candidate and approved test data.",
     "Rehearse end-to-end onboarding, evidence handoff, reference association, reconciliation, failed auth, replay, outage, partial delivery and rollback. Use no real funds, production credentials or bank submissions. Capture candidate/config hashes.",
     "Reviewed results and closed blocking defects; sandbox success is not production approval."),
    ("Production handover", "Operations + security + bank + treasury approvers", "All scoped approvals and deployable reviewed adapters.",
     "Confirm separate production identities, endpoints, credentials, bank certification, monitoring, support and rollback. Execute only the approved scope through its authorised human workflow or governed automation. Independently read outcomes and retain evidence.",
     "Signed acceptance for each live capability; no open blocker silently treated as complete."),
]

RUNBOOKS = [
    ("MAT-01 Identity onboarding", "Verify sponsor and user; enrol MFA; propose scoped roles; record independent identity review.", "Wrong directory, unsupported legal claim or missing mandate.", "Identity administrator revokes erroneous access; preserve audit."),
    ("MAT-02 Bank intake", "Collect institution authority/specifications and assign one verified institution per intake slot.", "Unverified contact, absent mandate, duplicate or unsupported rail.", "Return the affected row to review; do not disable unrelated banks."),
    ("MAT-03 Trusted topology", "Review tenant/environment bindings, endpoints, public trust and workload identities.", "Unowned endpoint, unresolved CA or cross-tenant route.", "Retire the proposed registry version; restore prior approved routing through operations."),
    ("MAT-04 Credential and certificate enrolment", "Use secure upload and authorised CA CSR workflow; record references and negative tests.", "Private material in documents, mismatched key/cert or unknown issuer.", "Revoke affected material and repeat the approved enrolment process."),
    ("MAT-05 Vault A creation review", "Submit reviewed EUR declaration; evaluate RB-BANK-VAULT-CREATE-001 eligibility and exact proposed parameters.", "Missing declaration/owner, wrong currency or any attempt to set a nonzero creation balance.", "Do not run the script directly; use authorised executor and independent post-check where approved. [S3]"),
    ("MAT-06 Vault B creation review", "Submit separate EUR declaration and common-ledger purpose; no amount inherited from Vault A.", "Missing target-ledger owner, ambiguous merger definition or missing adapter.", "Return to ledger review; no account history deletion or balancing shortcut."),
    ("MAT-07 Account and ledger association", "Review mapping, exact cutoff, ownership, no-double-count proof and authenticated implementation.", "Any mismatch, unapproved financial migration or blocked pair/mirror capability.", "Keep original mapping and evidence; separately approve any compensating change. [S4]"),
    ("MAT-08 Treasury allocation review", "Review EUR 10B provenance/classification and exact token request; assign maker/checker.", "Unsupported assets, undefined other tokens or unknown beneficiary/custodian.", "Retain REQUESTED_ONLY; no funding, mint or transfer command is supplied."),
    ("MAT-09 Sandbox certification", "Run scoped per-bank positive/negative tests and record immutable candidate/config references.", "Production data/keys present, replay accepted or unreconciled results.", "Quarantine the test candidate and repair before repeating the same tests."),
    ("MAT-10 Production release handoff", "Collect scoped approvals, bank certification, observability and rollback evidence; operations selects governed mechanism.", "Missing tenant-specific handler, unknown live registration, invalid preflight or absent signed approval.", "Pause rollout; do not substitute another tenant's runbook. [S1, S5]"),
    ("MAT-11 Rotation and incident recovery", "Scope affected identity; revoke through approved channels; rotate and independently retest.", "Unverified replacement identity, undisclosed exposure or unsupported recovery state.", "Use the institution's incident owner; preserve evidence and avoid reusing compromised material."),
    ("MAT-12 Offboarding", "Confirm authority; revoke access and bank integrations, preserve evidence and transfer operational ownership.", "Open financial obligations, legal hold or unassigned successor.", "Financial closure is a separate treasury/legal process; never delete ledger history."),
]

PLAYBOOKS = [
    ("Sign-in or JWT rejection", "Record the real HTTP/error code and correlation. Check directory, issuer, audience, time, roles and tenant binding using redacted logs.", "Do not disable signature checking, reuse another user's token or print secrets.", "Identity/service owner proves both the allowed login and wrong-tenant rejection."),
    ("mTLS handshake failure", "Check expiry, CA chain, key match, SAN/EKU, revocation and server identity using approved tooling and public metadata.", "Do not use insecure TLS flags, trust an arbitrary certificate or export the production key.", "Security/bank owner confirms trusted handshake plus wrong-client denial."),
    ("LICK mismatch or replay", "Compare the exact profile, canonical payload hash, key version, timestamp, nonce and server clock without exposing key material.", "Do not disable freshness/replay or assume all LICK implementations share a base string.", "Adapter owner produces a verified fresh signature and rejection of the same nonce replay."),
    ("H2H timeout or uncertain acknowledgement", "Determine whether the bank accepted the original reference before retrying. Check transport, file sequence, acknowledgement and cutoff.", "Do not submit a fresh bank instruction merely because the first response timed out.", "Bank/operations owner reconciles external state and authorises any subsequent action."),
    ("Ledger mismatch or duplicate asset", "Pause mapping advancement and retain snapshots, currency totals, record IDs, mapping version and pending/held items.", "Do not round differences away, overwrite balances or delete duplicate-looking histories without review.", "Ledger owner and independent checker accept exact reconciliation and authorised corrections."),
    ("Cross-tenant exposure or credential leak", "Stop affected access under incident authority, preserve redacted evidence, scope users/routes and notify security immediately.", "Do not paste exposed secrets into alerts or keep using them while investigation proceeds.", "Security validates revocation, tenant isolation, replacement material and audited recovery."),
    ("Stale monitoring or silent event flow", "Check source timestamps, actual service health, event publication, subscription state and consumer errors with correlation lineage.", "Do not interpret missing telemetry as zero activity or healthy operation.", "Operations proves fresh source-to-consumer evidence and successful alert delivery."),
    ("Production rollout regression", "Record affected image/config digest, exact tenant target, failing probe and last known good evidence. Pause further promotion.", "Do not bypass approved rollout gates or assume application rollback reverses financial state.", "Operations completes authorised rollback and independent service verification; treasury reviews external commitments separately."),
]


def populate_dynamic_sections() -> None:
    DOCUMENTS[1][3].extend(section(f"{index:02d} | {title}", f"Owner: {owner}. Entry evidence: {entry}",
                                  f"Melanie / owner actions: {actions}", f"Exit evidence: {exit_rule}",
                                  f"Local console key: {console.STEPS[index - 1][0]}. Enter only an EVID- register ID. Missing or rejected evidence leaves this step incomplete; return to the named owner. No local reference grants production or financial authority.")
                             for index, (title, owner, entry, actions, exit_rule) in enumerate(WIZARD_DETAILS, 1))
    DOCUMENTS[9][3].append(section("How to use this handbook",
        "MAT-01 through MAT-12 are local documentation procedure labels, not registered runbook IDs. They describe review and handoff actions and cannot be passed to runbooks_execute. No Matilda-specific production handler has been created or verified in this session.",
        "Existing repository runbooks are described only where their actual scope was read. Before any automated state change, the owner must verify live registration, supported exact tenant scope, approval envelope, confirmation requirement and PNR/kill-switch controls. Human dashboard maker/checker approval remains a separate path. [S1]",
        "Each procedure needs an owner, input evidence, exact scope, stop conditions, post-check and recovery plan. Store all decisions in the approved system, not just a local PDF form. Ordinary document preparation and sandbox evidence collection do not themselves execute these production operations."))
    DOCUMENTS[9][3].extend(section(title, f"Procedure: {procedure}", f"Stop conditions: {stop}",
                                  f"Recovery / handoff: {recovery}",
                                  "Required record: tenant/environment, request and evidence hashes, named owner/checker, decision timestamp/expiry, correlation ID, observed postcondition and unresolved exceptions. Local scope: review only; no registered executor authority is created.")
                            for title, procedure, stop, recovery in RUNBOOKS)
    DOCUMENTS[10][3].extend(section(title, f"Triage: {triage}", f"Do not: {avoid}", f"Recovery proof: {proof}",
                                   "Escalation: use the assigned incident owner and approved Teams/service-desk channel. Include redacted error evidence, correlation, tenant, environment and affected bank/service. Preserve originals; local tool output is not automatically sent to the remote event bus.")
                             for title, triage, avoid, proof in PLAYBOOKS)
    DOCUMENTS[14][3].extend([
        section("Scope and data examined",
                "U1: sponsor brief in this conversation dated 2026-09-10, naming Matilda, Melanie Wagner, requested M365 sign-in, 31-bank programme, two vaults, 10B request and desired package. U2: sponsor follow-up requesting EUR for both vaults, 10k M1 tokens and 5k other tokens. The user-supplied password is deliberately omitted from files.",
                "S1-S8 are repository source files examined for workflow, scope, architecture and branding. Their paths and exact SHA-256 values appear in templates/source_register.json. They are repository evidence, not live deployment observations. There was no live tenant, Entra, bank, account, vault, balance, token, certificate or ledger verification in this session."),
        section("Data limitations and verified findings",
                "Verified from U1/U2: requested name, sign-in, two EUR vaults, EUR 10B allocation request for Vault A, 31-bank scope, 10,000 M1 request and 5,000 unspecified other-token request. Confidence HIGH as a transcription of the supplied request, not proof of funds, user existence, legal status or asset ownership.",
                "Verified from S3: the examined bank-vault creation declaration specifies locked zero-balance creation and excludes funding/account pairing. Verified from S4: the examined pair/mirror runbook is marked blocked pending credentialed adapters. Confidence HIGH for source content; live runtime status and eligibility UNKNOWN.",
                "No data supports a current funded balance or active Matilda tenant. No independent evidence supports the stated Vatican affiliation. These cannot be determined from the available data. Source fields that are missing are null or explicitly unresolved, never estimated."),
        section("Calculated results, patterns and inferences",
                "Notation expansion only: 10B -> 10,000,000,000; 10k -> 10,000; 5k -> 5,000. No FX conversion, token valuation or balance calculation is performed. The builder uses exact integer/string representations and independently checks those values in templates and PDF extraction.",
                "No operational dataset was supplied, so no statistical trends, anomaly rankings, causation or predictive conclusions are reported. The recommended initial non-destructive ledger reference mapping is an engineering proposal to preserve provenance, not an inference that the existing ledger supports it.",
                "The 31 CSV rows are requested intake slots, not observations of 31 banks. Local PDF, ZIP and test counts are computed by the release verifier. Hash checks establish artifact consistency; they do not attest institutional authorship or financial authenticity."),
        section("Unknowns, method and conclusion",
                "Required next inputs: verified Matilda legal entity and mandate; actual Entra identity; names/mandates of 31 banks; legal ownership of both vaults; exact account/common-ledger IDs; approved merge definition; source-of-funds; token issuer/network/contract/decimals, destination and quantity interpretation; tenant endpoints; CA/key custody; operational owners; and deployed adapter eligibility.",
                "Method: transcribe supplied requests; inspect scoped repository contracts; generate only local documentation and sandbox evidence tooling; run unit tests; extract every PDF page for content/layout checks; validate templates and inventories; recompute ZIP hashes independently; and inspect representative rendered pages. High-impact legal/funding/merger decisions are reserved for human review.",
                "Conclusion: this is a review-ready onboarding bundle with actionable local tools and explicit implementation handoffs, not a production credential package or completed provisioning/funding/merger. Any live capability remains unverified until the named owner provides independent evidence."),
        section("Repository source index", *[f"{key}: {value}" for key, value in SOURCES.items()]),
    ])


def footer(canvas, doc) -> None:
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(BLUE)
    canvas.rect(0, height - 19 * mm, width, 19 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(19 * mm, height - 12 * mm, "KORENATION  |  MATILDA")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 19 * mm, height - 12 * mm, "ONBOARDING / REVIEW EDITION")
    canvas.setStrokeColor(GOLD)
    canvas.line(19 * mm, 20 * mm, width - 19 * mm, 20 * mm)
    canvas.setFillColor(GREEN)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(19 * mm, 14 * mm, "Confidential | No funding, issuance or production activation attested")
    canvas.drawRightString(width - 19 * mm, 14 * mm, f"{doc.page}")
    canvas.restoreState()


def render_pdf(path: Path, title: str, subtitle: str, sections: list) -> None:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PackTitle", fontName="Helvetica-Bold", fontSize=29, leading=34, textColor=BLUE, spaceAfter=18))
    styles.add(ParagraphStyle(name="PackSub", fontName="Helvetica", fontSize=13, leading=19, textColor=GREEN, spaceAfter=16))
    styles.add(ParagraphStyle(name="PackBody", fontName="Helvetica", fontSize=10.5, leading=16, spaceAfter=13, textColor=colors.HexColor("#243238"), splitLongWords=True))
    styles.add(ParagraphStyle(name="PackHeading", fontName="Helvetica-Bold", fontSize=19, leading=25, textColor=BLUE, spaceAfter=19))
    flow = [Spacer(1, 12 * mm), Image(str(CREST), width=40 * mm, height=44 * mm), Spacer(1, 13 * mm),
            Paragraph(escape(title), styles["PackTitle"]), Paragraph(escape(subtitle), styles["PackSub"]),
            Paragraph("MATILDA / MELANIE WAGNER", styles["PackBody"]),
            Paragraph("EUR vault proposals | 31-bank development programme", styles["PackBody"]),
            Paragraph("Prepared " + STAMP + " | Version 1.0 | Sponsor review required", styles["PackBody"]),
            Spacer(1, 10 * mm),
            Paragraph("REQUESTED, NOT PROVISIONED", styles["PackSub"]),
            Paragraph("This edition contains documentation and offline evidence tools. It is not proof of funds, an issued credential, a signed bank mandate or a production approval.", styles["PackBody"])]
    for heading, paragraphs in sections:
        flow.extend([PageBreak(), Paragraph(escape(heading), styles["PackHeading"])])
        flow.extend(Paragraph(escape(text), styles["PackBody"]) for text in paragraphs)
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=21 * mm, leftMargin=21 * mm,
                            topMargin=30 * mm, bottomMargin=28 * mm, title=title,
                            author="KoreNation | Matilda onboarding documentation")
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_csv(path: Path, headers: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def build() -> None:
    import cryptography

    OUT.mkdir(parents=True, exist_ok=False)
    for folder in ("documents", "templates", "tooling"):
        (OUT / folder).mkdir()
    populate_dynamic_sections()
    for name, title, subtitle, sections in DOCUMENTS:
        render_pdf(OUT / "documents" / f"{name}.pdf", title, subtitle, sections)
    for name in ("matilda_console.py", "test_matilda.py"):
        shutil.copyfile(BASE / "tooling" / name, OUT / "tooling" / name)
    (OUT / "tooling/requirements.txt").write_text(f"cryptography=={cryptography.__version__}\n", encoding="utf-8")
    state = console.initial_state()
    write_json(OUT / "templates/onboarding_state.json", state)
    write_json(OUT / "templates/tenant_request.json", {
        **console.event("tenant.onboarding.request.documented"), "tenantLabel": "Matilda",
        "requestedOperator": {"displayName": "Melanie Wagner", "upn": "melanie@korenet.cloud", "role": "Development partner", "existenceVerified": False},
        "institutionDescription": {"supplied": "Private bank linked to the Vatican", "independentlyVerified": False},
        "requestedBankCount": 31, "requestedAllocation": state["requestedAllocation"],
        "execute": False, "provisioned": False, "credentialDelivery": "SEPARATE_APPROVED_SECURE_CHANNEL",
        "vaultAliases": {"A": "MATILDA-VAULT-A", "B": "MATILDA-VAULT-B"}, "aliasesAreMintedIds": False,
        "liveTenantId": None, "operatorConsoleUrl": None, "orchestratorEndpoint": None,
    })
    write_json(OUT / "templates/trusted_topology.json", {
        "purpose": "INTAKE_ONLY_NOT_RUNTIME_CONFIGURATION", "tenantLabel": "Matilda", "tenantId": None,
        "registryVersion": None, "approved": False, "services": [
            {"environment": environment, "serviceId": None, "endpoint": None, "bankSlot": None,
             "protocol": None, "workloadIdentityId": None, "jwtIssuer": None, "jwtAudience": None,
             "caReference": None, "certificateFingerprint": None, "lickProfile": None, "keyId": None,
             "ownerEvidence": None, "approver": None, "validUntil": None}
            for environment in ("sandbox", "production")],
    })
    write_json(OUT / "templates/credential_references.json", {
        "purpose": "REFERENCE_ONLY_NEVER_INSERT_SECRET_VALUES", "tenantLabel": "Matilda",
        "records": [{"environment": environment, "bankSlot": None, "purpose": None,
                     "secretStoreReference": None, "version": None, "workloadIdentityId": None,
                     "ownerEvidence": None, "expiresAt": None, "probeEvidence": None}
                    for environment in ("sandbox", "production")],
    })
    write_json(OUT / "templates/source_register.json", {
        "generatedAt": STAMP, "userSources": {"U1": "Sponsor request in conversation 2026-09-10; password omitted",
                                               "U2": "Sponsor EUR and token follow-up in conversation 2026-09-10"},
        "repositorySources": [{"id": key, "path": value, "sha256": hashlib.sha256((ROOT / value).read_bytes()).hexdigest()}
                              for key, value in SOURCES.items()],
        "liveVerification": False,
    })
    bank_headers = ["slot", "status", "legal_bank_name", "jurisdiction", "bank_identifier", "mandate_evidence",
                    "contact_evidence", "rail", "message_version", "currencies", "h2h_protocol", "sandbox_endpoint",
                    "production_endpoint", "mtls_profile", "ssh_host_fingerprint", "credential_reference",
                    "source_ip_allowlist", "cutoff_timezone", "ack_rules", "sandbox_acceptance", "production_approval", "owner"]
    write_csv(OUT / "templates/bank_intake_31.csv", bank_headers,
              [{"slot": str(number).zfill(2), "status": "NOT_SUPPLIED"} for number in range(1, 32)])
    write_csv(OUT / "templates/token_requests.csv",
              ["label", "requested_quantity", "status", "issuer", "network", "contract", "decimals", "destination", "quantity_basis", "evidence"],
              [{"label": "M1", "requested_quantity": "10000", "status": "REQUESTED_ONLY", "quantity_basis": "DESTINATION_AND_ONCE_OR_PER_VAULT_UNRESOLVED"},
               {"label": "OTHER_TOKENS_UNSPECIFIED", "requested_quantity": "5000", "status": "REQUESTED_ONLY", "quantity_basis": "EACH_OR_TOTAL_UNRESOLVED"}])
    write_csv(OUT / "templates/approval_register.csv",
              ["decision_scope", "status", "evidence_id", "maker", "checker", "authority_evidence", "parameters_hash", "approved_at", "expires_at", "receipt", "independent_check"],
              [{"decision_scope": scope, "status": "NOT_APPROVED"} for scope in
               ("LEGAL_IDENTITY", "PARTNER_MANDATE", "VAULT_A_CREATE", "VAULT_B_CREATE", "VAULT_A_ACCOUNT_LINK",
                "VAULT_B_LEDGER_ASSOCIATION", "EUR_ALLOCATION", "TOKEN_ALLOCATION", "TRUST_SECURITY", "BANK_ACCEPTANCE", "PRODUCTION_RELEASE")])
    texts = []
    pdf_results = []
    for path in sorted((OUT / "documents").glob("*.pdf")):
        with pymupdf.open(path) as document:
            text = "\n".join(page.get_text() for page in document)
            if "KORENATION" not in text or "REQUESTED, NOT PROVISIONED" not in text:
                raise ValueError("Required branding or status missing")
            for page in document:
                if not page.get_text().strip():
                    raise ValueError("Blank PDF page")
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            rect = pymupdf.Rect(span["bbox"])
                            if not page.rect.contains(rect):
                                raise ValueError(f"Text outside page in {path.name}")
            texts.append(text)
            pdf_results.append({"file": path.name, "pages": len(document), "textBounds": "PASS"})
    combined = "\n".join(texts)
    for required in ("melanie@korenet.cloud", "10,000,000,000", "10,000 M1", "5,000", "EUR", "31-bank", "common-ledger", "mTLS", "JWT", "H2H"):
        if required not in combined:
            raise ValueError(f"Missing required content: {required}")
    for forbidden in ("-----BEGIN PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----"):
        if forbidden in combined:
            raise ValueError("Private material in PDF")
    with (OUT / "templates/bank_intake_31.csv").open(encoding="utf-8-sig", newline="") as handle:
        banks = list(csv.DictReader(handle))
    if len(banks) != 31 or any(row["legal_bank_name"] for row in banks):
        raise ValueError("Bank intake must contain 31 unclaimed slots")
    console.validate_state(json.loads((OUT / "templates/onboarding_state.json").read_text()))
    write_json(OUT / "validation.json", {
        **console.event("bundle.local.validation"), "pdfs": pdf_results,
        "pdfCount": len(pdf_results), "pageCount": sum(item["pages"] for item in pdf_results),
        "bankSlots": len(banks), "requiredContent": "PASS", "textBounds": "PASS",
        "noLiveProvisioning": True, "financialStateChanged": False,
        "visualReview": "SEPARATE_RENDERED_SPOT_CHECK_REQUIRED", "signatureAuthenticity": "NOT_ATTESTED",
    })
    render_pdf(OUT / "documents/15_RELEASE_VALIDATION.pdf", "Release Validation", "Local artefact checks only", [
        section("Machine-checked bundle results",
                f"Generated manuals before this report: {len(pdf_results)}. Total pages before this report: {sum(item['pages'] for item in pdf_results)}. Bank intake slots: {len(banks)}. PDF text extraction, status wording, required topic checks and page-boundary checks passed during generation.",
                "Console unit tests are run separately. Archive inventory and member hashes are checked immediately after ZIP creation and again in the final independent validation. A rendered visual spot check is performed separately; machine bounds checks alone do not prove polished layout.",
                "No live identity, tenant, bank connection, vault, ledger, token, certificate, credential delivery, signing-service access or orchestrator deployment was tested. No financial action was performed. Local artifact validation is not production acceptance.",
                "The adjacent ZIP checksum must be compared through a trusted delivery channel. The internal manifest is unsigned; it proves content consistency, not institutional authenticity. All financial and legal claims remain subject to the evidence and approvals described in document 14."),
    ])
    files = [{"path": path.relative_to(OUT).as_posix(), "bytes": path.stat().st_size,
              "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for path in sorted(OUT.rglob("*")) if path.is_file()]
    write_json(OUT / "manifest.json", {"package": "KoreNation Matilda Melanie Welcome Pack", "version": "1.0",
                                      "createdAt": STAMP, "execute": False, "files": files})
    archive_path = BASE / f"KoreNation_Matilda_Melanie_Welcome_Pack_{STAMP}.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(OUT).as_posix())
    console.verify_archive(archive_path)
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    archive_path.with_suffix(".zip.sha256").write_text(f"{digest}  {archive_path.name}\n", encoding="ascii")
    write_json(BASE / "latest_release.json", {"zip": str(archive_path), "folder": str(OUT), "sha256": digest})
    print(json.dumps({"zip": str(archive_path), "folder": str(OUT), "sha256": digest,
                      "pdfCount": len(list((OUT / "documents").glob("*.pdf"))), "status": "BUILT_AND_HASH_VERIFIED"}, indent=2))


if __name__ == "__main__":
    build()