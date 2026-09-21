# Standard Bank Operations Requirements for Phemelo

**Prepared:** 8 August 2026  
**Purpose:** Obtain the authoritative Standard Bank information and approvals required
to complete KoreNet's API/H2H, SFTP, ledger synchronization, reconciliation, and
customer-facing integration.

This document requests information and onboarding actions. It does not authorize a
payment, settlement, credential change, or production activation.

## Rules for the engagement

- Ask Standard Bank to nominate an authorized business owner, technical onboarding
  owner, security contact, operations contact, and incident escalation contact.
- Obtain written references from Standard Bank's system of record. Verbal confirmation
  is not production evidence.
- Do not send or receive passwords, API secrets, private keys, PGP private keys, token
  seeds, or complete certificates through ordinary email, chat, or this checklist.
- Ask the bank to use its approved secure credential/certificate exchange channel.
- Record document versions, issue dates, expiry dates, environment, ticket/reference
  numbers, and the name/role of the bank approver.
- Keep sandbox/UAT and production credentials, certificates, endpoints, directories,
  accounts, and approvals completely separate.

## 1. Legal entity, mandate, and service ownership

Request written confirmation of:

1. The exact Kore Collective legal entity and registration details enrolled by the bank.
2. Customer/CIF number and Business Online organization/profile identifiers.
3. Accounts in scope, currencies, account types, BIC, branch identifiers, and ownership.
4. Authorized signatories, preparers, releasers, administrators, and segregation of
   duties for file/API payment batches.
5. Services enabled per account: account information, statements, beneficiary
   validation, domestic EFT, RTC, PayShap, host-to-host, bulk payroll, SWIFT and any
   cross-border service.
6. Transaction limits, daily limits, dual/multi-authorization rules, cut-off times,
   value-date rules, holiday calendars and sanctions/compliance holds.
7. The bank contract, product schedule and onboarding ticket/reference governing each
   enabled channel.
8. The Standard Bank team authorized to certify UAT and approve production promotion.

## 2. API and host-to-host contract

Obtain the bank-issued sandbox/UAT and production packs containing:

1. Authoritative API and OAuth base URLs. Do not provide guessed hostnames.
2. Token endpoint, grant type, scopes, audience, token lifetime and clock-skew rules.
3. Client ID, client secret, API key and channel/application ID issuance procedures.
4. mTLS requirements, accepted certificate profile, issuing CA, complete trust chain,
   subject/SAN requirements, key algorithm/size, renewal and revocation procedures.
5. Whether Standard Bank has approved a trusted-topology/source-IP alternative to mTLS.
   If yes, provide the bank's allowlist reference, approved AP/ASN and exact scope.
   Record these explicitly as:
   - `StandardBankApi:TrustedTopology` — Standard Bank's written approval (`true` only after approval);
   - `StandardBankApi:TrustedTopologyReference` — the bank-issued ticket/policy/reference;
   - `KORENET_AP_NUMBER` — the AP/ASN Standard Bank confirms it has allowlisted; and
   - the exact approved KoreNet source egress IP addresses associated with that reference.
   Do not use a self-generated AP/ASN document or infer approval from network reachability.
6. Required HTTP headers, correlation ID, request ID and idempotency-key contracts.
7. Timeout, retry, rate-limit, duplicate-submission and ambiguous-outcome rules.
8. OpenAPI specifications and bank implementation guides for every enabled operation.
9. Supported ISO 20022 versions and usage rules for `pain.001`, `pain.002`, `pacs.008`,
   `pacs.002`, `camt.052`, `camt.053` and `camt.054`.
10. Bank status/reason-code catalogue and the exact meaning of receipt, validation,
    acceptance, processing, posting, rejection, return, reversal and cancellation.
11. Status-query endpoints and immutable bank reference fields.
12. Sandbox test data, certification cases and production promotion checklist.

## 3. SFTP and managed file transfer

For each UAT and production SFTP environment, request:

1. Fully qualified hostname, port and environment name.
2. Standard Bank server SSH host-key algorithm and SHA-256 fingerprint supplied through
   an authenticated channel.
3. Authentication method: bank-issued SSH public-key registration, certificate, or
   another approved mechanism. Password-only access is not preferred.
4. Required source-IP allowlist and the bank reference confirming KoreNet egress IPs.
5. Username/service identity, account ownership, expiry, lockout and rotation process.
6. Allowed SSH/SFTP protocol versions, key-exchange algorithms, ciphers and MACs.
7. Outbound, inbound, archive, rejected, duplicate and quarantine directory paths.
8. Directory permissions and whether KoreNet may create, rename, delete or archive files.
9. Atomic-delivery rule, such as upload to a temporary suffix then server-side rename.
10. File naming pattern, uniqueness keys, sequence rules, case sensitivity, maximum name
    length and forbidden characters.
11. File format and version: native Standard Bank/BankservAfrica layout, ISO 20022 XML,
    CSV or another bank-certified format. Supply schemas and sample files.
12. Character encoding, line endings, delimiters, decimal/date formats and compression.
13. Maximum file size, maximum records, transfer windows, polling interval and retention.
14. PGP requirement, Standard Bank public encryption key and fingerprint, KoreNet public
    signing key registration, algorithms, key expiry, rotation and revocation procedure.
15. Whether files must be signed, encrypted, or signed then encrypted; specify packet and
    armour requirements.
16. Checksum/hash requirements and where the expected hash is carried.
17. Transport receipt mechanism: remote-file presence, `.ok`/control file, ACK file,
    API callback or bank portal status.
18. Processing acknowledgement, rejection and duplicate file formats, naming rules and
    reason codes.
19. Bank-side retry/replay rules and the instruction for an uncertain upload. KoreNet will
    not automatically resend a payment file after an ambiguous timeout.
20. Disaster-recovery SFTP endpoint, failover authorization and reconciliation process.

## 4. Callback and inbound acknowledgement channel

Request:

1. Callback/webhook registration process and separate UAT/production URLs.
2. Standard Bank source IP ranges and mTLS/signature verification method.
3. Signing algorithm, key/certificate retrieval, rotation and replay window.
4. Required event IDs, timestamps, original message IDs, UETR/end-to-end IDs and bank
   payment/reference IDs.
5. Retry schedule, maximum attempts and dead-letter/escalation behavior.
6. Duplicate event semantics and correction/republication rules.
7. `pain.002`/`pacs.002` status payloads and `camt.054`/MT910 credit advice contract.
8. Rejection, return, reversal, charge and cancellation events with reason codes.

KoreNet will treat HTTP receipt only as transport evidence. It will not infer bank
acceptance, posting, beneficiary credit or settlement from HTTP 2xx.

## 5. Ledger and statement synchronization

Obtain the complete account-information and ledger synchronization contract:

1. Statement delivery channel: API, SFTP, SWIFT, Business Online export, or combination.
2. Supported statements: intraday `camt.052`, end-of-day `camt.053`, debit/credit advice
   `camt.054`, MT940, MT942, MT910 and any bank-specific format.
3. Account-identification fields and masking/tokenization rules.
4. Immutable bank transaction/reference ID and its uniqueness scope.
5. Booking date/time, value date/time, source time zone and daylight-saving treatment.
6. Amount, currency, debit/credit indicator, balance types and precision rules.
7. Opening, closing, available, current, cleared, pending and blocked balance definitions.
8. Pagination/cursor rules, maximum date range, rate limits and inclusive/exclusive time
   boundaries.
9. Incremental/high-watermark field and how corrections can modify previously delivered
   records.
10. Duplicate, pending, reversed, returned, cancelled, charged and corrected entry rules.
11. Linkage fields between instruction, bank payment ID, UETR, end-to-end ID, statement
    entry, batch/file ID and credit advice.
12. Historical backfill availability, earliest date, extraction method and delivery SLA.
13. Intraday and end-of-day availability SLA and bank maintenance windows.
14. File/API integrity controls: signatures, hashes, sequence numbers and missing-file
    detection.
15. Bank process for reporting missing statements, sequence gaps and balance conflicts.
16. Reconciliation tolerance policy. KoreNet will not round or auto-correct money.
17. Retention requirements and whether Standard Bank requires acknowledgements of
    statement-file receipt.
18. Test cases for opening/closing balance continuity, duplicate delivery, late posting,
    backdated value date, reversal, charge, return and multi-currency accounts.

### Required ledger-sync evidence

Before production, Standard Bank must support a non-value rehearsal proving:

- one instruction/status/statement lineage using bank-originated identifiers;
- incremental retrieval without missing or duplicating entries;
- restart/replay from the last committed cursor;
- detection of a missing sequence/file;
- correction and reversal handling without rewriting immutable raw evidence;
- exact balance reconciliation; and
- a bank-owned escalation reference for any mismatch.

## 6. Customer-facing channel and portal readiness

Request Standard Bank's written requirements for any customer-visible experience:

1. Whether KoreNet may display the Standard Bank name, logo, colors, product names and
   account/transaction information, and the approved brand assets/usage guide.
2. Required legal notices, disclosures, consent wording and Open Banking authorization
   journey.
3. Customer identity, authentication, MFA/SCA, session timeout and step-up rules.
4. Account-selection and consent scopes, duration, renewal and revocation behavior.
5. Data fields that may be displayed, masking requirements and prohibited data.
6. POPIA/privacy notice, purpose limitation, retention, deletion and data-subject request
   handling.
7. Customer-visible status vocabulary mapped to bank states. Internal states and HTTP
   responses must never be labelled paid, settled, cleared or credited without bank
   evidence.
8. Approved receipt/advice documents and whether they are generated by Standard Bank or
   may be rendered from bank-signed source data.
9. Error messages, decline/rejection reason presentation and required customer actions.
10. Transaction search, statement download and receipt retrieval retention periods.
11. Beneficiary, payment and batch review screens and confirmation requirements.
12. Dispute, charge query, cancellation, return and complaint initiation process.
13. Customer support ownership, service hours, telephone/email channels, severity model
    and handoff between KoreNet and Standard Bank.
14. Fraud reporting, account compromise, lost credential and emergency suspension path.
15. Accessibility, supported browsers/devices, language and localization requirements.
16. Penetration testing, vulnerability reporting and release approval requirements.
17. UAT personas, test accounts, negative tests and bank business sign-off.
18. Production hostname/DNS ownership, TLS certificate, WAF/mTLS policy and monitoring.
19. Customer communication and maintenance/outage notification process.
20. Evidence Standard Bank requires before allowing public launch.

## 7. Operations, monitoring, and incident management

Request:

1. Bank production support desk and named Level 2/3 contacts.
2. Severity definitions, acknowledgement/resolution targets and escalation tree.
3. Planned maintenance calendar and emergency-change notification process.
4. API, OAuth, SFTP, callback and statement service health/status channels.
5. Certificate, SSH key, PGP key, client secret and entitlement expiry notifications.
6. Rate-limit and capacity escalation process for payroll/bulk files.
7. Bank correlation/reference fields required in every support ticket.
8. Joint incident bridge process, evidence exchange and post-incident RCA requirements.
9. Business-continuity and disaster-recovery test schedule.
10. Procedure for suspending one channel without disabling statement visibility and
    reconciliation.

## 8. Security and compliance evidence

Request the applicable requirements for:

1. POPIA, FICA, AML/sanctions, PCI DSS and bank vendor/security assurance.
2. Data residency and permitted processing/backup regions.
3. Encryption in transit/at rest and approved cryptographic algorithms.
4. Key custody, HSM/Key Vault use, rotation and revocation.
5. Audit log content, retention, time synchronization and evidence export.
6. Penetration test, vulnerability scan, SBOM, dependency and image-signing evidence.
7. Breach notification and forensic preservation.
8. Subprocessor/cloud approval and Azure service restrictions.

## 9. Certification pack to request

Ask Standard Bank to provide or identify:

- API/OpenAPI and ISO 20022 implementation guides;
- SFTP managed-file-transfer guide and environment sheet;
- SSH host-key fingerprints through an authenticated channel;
- PGP public keys/fingerprints and key ceremony records;
- sandbox credentials through the secure exchange channel;
- test accounts and certification scenarios;
- expected ACK/rejection/statement samples;
- source-IP/certificate onboarding confirmation;
- bank UAT completion report;
- production enablement approval and change reference; and
- operations/support handbook.

## 10. KoreNet return pack to Standard Bank

After receiving the bank pack, KoreNet will return for bank review:

1. Architecture and data-flow diagram.
2. Fixed egress IPs, callback hostnames and certificate signing requests/public keys.
3. Security-control and credential-rotation design.
4. File/API schema validation and idempotency design.
5. Ledger synchronization and reconciliation mapping.
6. Customer-facing status/disclosure mapping.
7. Monitoring, incident, DR and rollback plan.
8. Non-value UAT evidence with shared correlation IDs.
9. Signed image/SBOM/provenance evidence.
10. Explicit production-readiness checklist for Standard Bank sign-off.

## Completion rule

The route remains `NOT_READY` until every applicable item is answered or marked not
applicable by an authorized Standard Bank owner, secure credentials are provisioned,
and API/H2H, SFTP, acknowledgements, ledger synchronization, customer-facing behavior,
monitoring, failover and rollback pass bank-observed UAT. Phemelo's collection of the
requirements is coordination evidence, not production authorization.