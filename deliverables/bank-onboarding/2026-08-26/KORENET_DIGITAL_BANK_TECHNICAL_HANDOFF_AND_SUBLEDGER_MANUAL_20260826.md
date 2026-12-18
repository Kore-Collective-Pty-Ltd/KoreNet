# KoreNet Digital Bank Technical Handoff and Subledger Manual

**Document reference:** KRN-DBANK-TECH-SUBLEDGER-20260826-001  
**Evidence captured:** 26 August 2026 at approximately 07:11 UTC  
**Prepared for:** Prospective participating digital bank  
**Prepared by:** Kore Collective Pty Ltd (KCPL)  
**Brand source:** `Payslip_Template.docx`  
**Classification:** Confidential technical onboarding material; no secret values included

This consolidated document contains network coordinates, IP allowlisting requirements,
edge and ingestion topology, Entra and AKS identifiers, credential handoff requirements,
bank workloads, acknowledgement contracts, statement activation conditions, runbooks,
handbooks, operating playbooks, technical procedures, and an advisory sample permission
for a vault to be represented as a segregated subledger beneath a bank common account.

It is not a payment instruction, proof of funds, bank acknowledgement, account-opening
approval, production credential, card-program approval, common-account designation,
subledger authorization, or authority to move value.

## 1. Evidence status and critical limitations

| Item | Verified status | Limitation |
| --- | --- | --- |
| Azure tenant and subscription | Verified by live Azure CLI | Identifiers are not credentials or authority |
| Shared AKS ingress | `172.191.98.135` verified | Shared ingress; not dedicated bank egress |
| Six AKS outbound IPs | Verified from AKS effective outbound IP resources | Bank must approve and record the exact allowlist |
| Five dedicated bank-edge public IP resources | Verified Azure resources | Resource existence does not prove DNS routing, workload attachment or bank allowlisting |
| Seven bank-edge DNS names | Resolve to shared ingress | HTTPS HEAD did not return a valid response; not bank-ready ingestion proof |
| Bank workloads | Live Kubernetes metadata captured | Readiness does not prove genuine bank connectivity or financial authority |
| Credential object names | CSI/Key Vault references verified | Secret values, validity and bank issuance were not inspected or represented |
| Standard Bank common account | Not verified | Bank-issued designation and account identifier remain required |
| Production bank credentials | Not verified | Bank-issued credentials, mTLS enrolment and authenticated receipt remain required |
| Vault subledger permission | Sample only | Requires executed bank and KCPL authorization |

The bank must independently validate every coordinate before production onboarding.

## 2. Organization, tenant and platform coordinates

| Field | Verified value |
| --- | --- |
| Azure tenant ID | `c44685be-fd01-4433-a3b6-c46d3e11b82c` |
| Azure subscription ID | `5ebb02ce-71f3-409b-91d3-e33bd7352b03` |
| Subscription name | Microsoft Azure Sponsorship |
| Primary observed AKS cluster | `akskoreneet` |
| Resource group | `korenetprod` |
| Azure region | `eastus` |
| AKS API FQDN | `akskorenee-korenetprod-5ebb02-z4laedmz.hcp.eastus.azmk8s.io` |
| AKS managed identity principal ID | `2613027d-3b35-401c-b8ae-fde9f73f2203` |
| AKS identity type | SystemAssigned |
| OIDC issuer | `https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/` |
| Network plugin / outbound type | Azure CNI / Standard Load Balancer |
| Shared public ingress IPv4 | `172.191.98.135` |

The AKS API FQDN is an administration endpoint and must not be used as a bank ingestion
address. The tenant, subscription, principal and client identifiers are public identity
coordinates only; they are not passwords, tokens or proof of authorization.

## 3. IP allowlisting matrix

### 3.1 Shared AKS outbound IPs

If temporary shared-cluster connectivity is expressly approved, the bank must allowlist
all six current effective outbound addresses and bind them to a bank-issued reference:

| IPv4 | Allocation | SKU | Purpose/status |
| --- | --- | --- | --- |
| `48.216.145.180` | Static | Standard | Current shared AKS egress |
| `48.216.137.226` | Static | Standard | Current shared AKS egress |
| `13.92.69.153` | Static | Standard | Current shared AKS egress |
| `135.237.67.215` | Static | Standard | Current shared AKS egress |
| `4.156.232.176` | Static | Standard | Current shared AKS egress |
| `128.203.68.11` | Static | Standard | Current shared AKS egress |

Shared-cluster allowlisting is not the preferred final production pattern. Any change to
AKS effective outbound resources requires revalidation and bank approval.

### 3.2 Dedicated bank-edge public IP resources

| Bank | Dedicated IPv4 resource | Azure resource group | Evidence status |
| --- | --- | --- | --- |
| Absa | `102.133.227.11` | `rg-korenet-edge-absa-production` | Static resource verified; attachment and bank allowlist not verified |
| First National Bank | `20.87.27.19` | `rg-korenet-edge-fnb-production` | Static resource verified; attachment and bank allowlist not verified |
| Investec | `40.123.249.25` | `rg-korenet-edge-investec-production` | Static resource verified; attachment and bank allowlist not verified |
| Nedbank | `102.133.161.247` | `rg-korenet-edge-nedbank-production` | Static resource verified; attachment and bank allowlist not verified |
| Standard Bank | `20.164.209.200` | `rg-korenet-edge-standard-bank-production` | Static resource verified; attachment and bank allowlist not verified |
| Capitec | Pending verified dedicated resource | Pending | Must be supplied and independently verified |
| Bidvest | Pending verified dedicated resource | Pending | Must be supplied and independently verified |

### 3.3 Bank information required for bilateral allowlisting

The bank must provide:

- UAT and production source IP addresses or CIDR ranges.
- Destination IPs, FQDNs, ports and protocols for API, OAuth, SFTP and callbacks.
- Bank-issued allowlist ticket/reference, environment, expiry and approved scope.
- VPN, private link, AP/ASN, DNS, proxy, WAF and disaster-recovery requirements.
- Client mTLS certificate or approved issuing CA for inbound bank calls.
- Bank TLS server chain, SSH host-key fingerprint and PGP public-key fingerprint.
- Named network owner and 24x7 incident escalation route.

KoreNet must return the final selected egress IP and client-certificate fingerprint
through the bank-approved secure onboarding channel. Network reachability alone is not
proof of bank approval.

## 4. Edge servers and declared gateway hosts

| Bank | Declared gateway host | DNS observed 26 August 2026 | HTTPS HEAD observation |
| --- | --- | --- | --- |
| Absa | `absa.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| Standard Bank | `standardbank.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| FNB | `fnb.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| Capitec | `capitec.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| Investec | `investec.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| Nedbank | `nedbank.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |
| Bidvest | `bidvest.edge.korenet.cloud` | `172.191.98.135` | No valid response obtained |

These hosts are declared topology and DNS coordinates. They are not currently certified
as credential-ingestion endpoints or authenticated bank integration endpoints.

The canonical seven-bank rollout target is a separate cluster declaration:

- Cluster: `aks-korenet-banks-southafricanorth`
- Resource group: `rg-korenet-banks-southafricanorth`
- Region: `southafricanorth`
- Per-bank design: edge observer, read-only bank MCP server and mTLS gateway.
- Required minimum: two replicas per workload and three workloads per bank.

That target is defined by runbook but is not represented here as deployed or bank-ready.

## 5. Ingestion and callback addresses

### 5.1 Currently observable shared routes

| Function | Address | Status and boundary |
| --- | --- | --- |
| General API ingress | `https://api.korenet.cloud` | Resolves to `172.191.98.135`; HEAD returned HTTP 405, showing route presence only |
| Banking portal | `https://korebank.korenet.cloud` | Resolves to shared ingress; not a credential-ingestion channel |
| Bank settlement control | `https://forcesettlement.korenet.cloud` | Live ingress metadata observed; authenticated financial UI, not credential exchange |
| Ledger evidence | `https://ledger-core.korenet.cloud` | Live ingress metadata observed; not a bank write endpoint |
| Vault ledger | `https://korevault-ledger.korenet.cloud` | Live ingress metadata observed; not proof of bank subledger authority |

### 5.2 Secure ingestion rule

No mutually approved external credential/document ingestion URL is certified in this
pack. The bank must nominate its secure exchange channel. KCPL will return public
certificates, CSRs, public keys, endpoint metadata and source-IP coordinates only through
that authenticated process.

Do not send passwords, client secrets, API keys, bearer tokens, private keys, PFX files,
PGP private keys, token seeds or complete private certificates by email, chat, Teams,
ordinary file sharing, or within this document.

### 5.3 Callback contract to agree

- Separate UAT and production callback URLs and registration references.
- Bank source IPs plus mTLS and message-signature verification.
- Event ID, timestamp, original message ID, UETR, end-to-end ID and bank reference.
- Retry schedule, maximum attempts, replay window and duplicate semantics.
- Dead-letter and escalation handling.
- Correction, republication, rejection, return, reversal and cancellation events.

## 6. Credential and cryptographic handoff

### 6.1 Credentials required from the bank

| Credential or configuration | Required bank input |
| --- | --- |
| OAuth | Client ID, client secret, token URL, API base URL, scopes, audience and grant type |
| API gateway | API key or application/channel ID where applicable |
| mTLS | Accepted profile, CSR process, signed client certificate, issuing CA chain, SAN rules and revocation process |
| SFTP | Host, port, service username, authentication method and authenticated SHA-256 SSH host-key fingerprint |
| PGP | Bank public encryption key and fingerprint; registration of KCPL public signing key |
| Callbacks | Signing public key/certificate, algorithm, key ID, replay window and rotation process |
| File contract | Directories, naming, schema, encoding, checksum, sequence and ACK/rejection format |
| Support | Bank onboarding case, credential owner, expiry notifications and emergency revocation contact |

### 6.2 Verified non-secret Azure credential references

| Namespace | CSI object | Key Vault | Mirrored Kubernetes Secret/reference |
| --- | --- | --- | --- |
| default | `korenet-api-standardbank-credentials` | `koreconfigsa` | `korenet-api-standardbank-credentials` |
| default | `korenet-bankserv-sa-spc` | `koreconfigsa` | No mirrored Secret recorded |
| default | `korenet-payments-sa-secrets` | `koreconfigsa` | `korenet-payments-sa-env` |
| default | `payment-confirmation-reconciler-spc` | `koreconfigsa` | `payment-confirmation-reconciler-kv` |
| korenet | `bank-ledger-puller-credentials` | `koreconfigsa` | No mirrored Secret recorded |
| korenet | `korenet-akskoreneet-bankserv-sa-spc` | `koreconfigsa` | No mirrored Secret recorded |
| korenet | `korenet-akskoreneet-korenet-api-standardbank-credentials` | `koreconfigsa` | `korenet-api-standardbank-credentials` |
| korenet | `korenet-akskoreneet-payments-sa-secrets` | `koreconfigsa` | `korenet-akskoreneet-payments-sa-env` |
| korenetprod | `korenet-payments-sa-secrets` | `korenet-kv` | `korenet-payments-sa-env` |
| korenetprod | `koreone-card-issuance-secrets` | `koreconfigsa` | `koreone-card-issuance-secrets` |

These names prove configuration objects exist, not that secret values are present,
current, correctly issued by a bank, or authorized for production. Secret values were
not retrieved. Key Vault access must use Workload Identity and least privilege.

### 6.3 SFTP runtime fields

The Standard Bank SFTP implementation maps bank inputs to host, port, username,
authentication method, in-memory private key, in-memory passphrase, pinned SSH SHA-256
host key, timeout, remote path, PGP policy, file permissions and KoreID/correlation ID.
Missing authentication, host-key pin, signer, reconciliation sink or required PGP fails
closed. An upload receipt is transport evidence only.

## 7. Live bank-adjacent workloads

The following concise inventory was observed in namespace `korenet`:

| Workload | Desired/ready | Service account | Observed role/status |
| --- | --- | --- | --- |
| `korenet-akskoreneet-banking` | 10/8 | default | Banking portal degraded by two replicas |
| `korenet-akskoreneet-bankserv-sa` | 2/2 | `korenet-deploy` | SA banking service present |
| `pay-recon` | 2/2 | `payment-reconciliation-sa` | Payment reconciliation, digest-pinned image |
| `koreswiftnet` | 5/5 | default | SWIFT-facing workload present; connectivity not inferred |
| `korenet-akskoreneet-koreone-card-issuance` | 1/1 | `koreone-card-issuance` | Card workload present; scheme certification not inferred |
| `korenet-akskoreneet-cardprocessor` | 10/10 | default | Card processor workload present |
| `korenet-akskoreneet-cardtokenvault` | 10/10 | default | Token-vault workload present |
| `korenet-akskoreneet-korevault-ledger` | 1/1 | default | Vault-ledger workload present |
| `korenet-akskoreneet-ledger-core` | 2/2 | dedicated service account | Ledger workload present |
| `korenet-akskoreneet-koresettlement` | 1/1 | default | Settlement workload present |

Presence or Kubernetes readiness does not establish external bank connectivity,
transaction correctness, licensing, card-scheme approval, account ownership, balance,
settlement finality or permission to move funds.

Stock `nginx:1.27-alpine` edge deployments observed elsewhere are routing placeholders,
not bank connectors, and must not be accepted as evidence of a live bank integration.

## 8. ACK, NACK and statement information

### 8.1 Evidence hierarchy

| Evidence | What it proves | What it does not prove |
| --- | --- | --- |
| HTTP 2xx | Transport endpoint received an HTTP request | Bank acceptance, posting, funds availability or settlement |
| SFTP file presence/ACK file | Transport delivery under the agreed contract | Payment processing or beneficiary credit |
| `pain.002` / `pacs.002` | Status represented by the bank/scheme code | More finality than the stated code provides |
| `camt.054` / MT910 | Individual debit or credit advice | Complete account balance unless expressly included |
| `camt.052` | Intraday account report | End-of-day closing statement |
| `camt.053` / MT940 | Account statement and resulting balances | Legal ownership beyond the account contract |

### 8.2 Mandatory ACK fields

- Masked account identifier, legal owner, exact amount, currency and debit/credit sign.
- Booking date/time, value date/time and source time zone.
- Bank transaction reference, statement-entry ID, UETR and end-to-end ID where applicable.
- Bank status and reason code: received, validated, accepted, processing, posted,
  rejected, returned, reversed, cancelled or corrected.
- Holds, restrictions, compliance review, charges, return reason or release condition.
- Originating bank system/channel, creation time, sequence and integrity evidence.
- Link to original file, request, message, hash, batch and correlation ID.

### 8.3 Funds-held activation rule

The bank must issue authenticated MT940 or camt.053 evidence for all in-scope funds it
holds. camt.052 and camt.054 should supplement intraday and transaction-level evidence.
No bank allocation, Kore allocation, operational spending, card loading, reserve use,
bank drawdown, treasury placement or vault-subledger benefit activates until required
statements are authenticated and reconciled.

### 8.4 Duplicate and uncertain outcome playbook

1. Preserve the original request, file, hash, idempotency key and timestamps.
2. Mark timeout-after-dispatch as `UNKNOWN`, not failed or successful.
3. Do not resend automatically.
4. Query the bank status endpoint or inbound ACK directory.
5. Correlate using bank reference, UETR, end-to-end ID, file ID and hash.
6. Quarantine duplicate, unmatched, reversed or conflicting evidence.
7. Escalate to named bank operations and reconcile against MT940/camt statements.
8. Resume only after the ambiguity is resolved and independently recorded.

## 9. Runbook catalogue and execution boundary

| Runbook | Repository status | Purpose/boundary |
| --- | --- | --- |
| `RB-SA-BANK-EDGE-IMAGES-BUILD-001` | ACTIVE | Build immutable bank-edge images; does not establish bank approval |
| `RB-SA-BANK-EDGE-POSTGRES-INFRA-001` | ACTIVE | Provision declared database infrastructure through governed execution |
| `RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001` | ACTIVE | Bootstrap bank-edge database principals/schemas through governed execution |
| `RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001` | ACTIVE | Shadow-only seven-bank observers, bank MCPs and mTLS gateways |
| `RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001` | ACTIVE | Credential identity provisioning; secret values remain external |
| `RB-STANDARDBANK-EDGE-LETSENCRYPT-001` | ACTIVE | Standard Bank edge TLS rollout |
| `RB-VECTOR-ZULU-STANDARD-BANK-H2H-001` | ACTIVE_SHADOW_VALIDATION | Shadow H2H validation, not payment execution |
| `RB-BANK-API-VECTOR-ZULU-STABILIZE-001` | Status not declared in file | Stabilization definition; registry/execution must be independently checked |
| `RB-MTLS-ROTATE-001` | Status not declared in file | Certificate rotation; live execution is gated |
| `RB-CARD-SYNC-EVIDENCE-001` | DRAFT | Card evidence synchronization only after review |
| `RB-STRIPE-CARD-ISSUING-001` | Status not declared in file | Card issuing activation requires separate certification and gate |
| `RB-VAULT-OWNERSHIP-BACKFILL-001` | PROPOSED | Ownership metadata proposal; not authority to move or re-title funds |
| `RB-KRN-VAULT-FUND-001` | DRAFT | Funding definition is not authorized for execution |
| `RB-MULTI-VAULT-CURRENCY-ALLOCATION-001` | DRAFT_UNRATIFIED / DRAFT_BLOCKED | No live multi-currency allocation authority |
| `RB-GLOBAL-VAULT-PAIR-MIRROR-001` | BLOCKED_PENDING_CREDENTIALED_ADAPTERS | Pair/mirror blocked pending real adapters |

Every state-changing execution must use the registered runbook executor, exact human
confirmation phrase, passing PNR preflight, kill-switch clear state, signed approval
envelope, audit event and rollback evidence. This PDF does not satisfy any gate.

## 10. Bank onboarding handbook

### Phase 1: Business and legal onboarding

1. Confirm bank legal entity, regulator, contracting branch and relationship owner.
2. Complete KYC/FICA, beneficial ownership, tax and authorized-signatory requirements.
3. Execute confidentiality, account, channel, data-processing and operating agreements.
4. Define accounts, currencies, services, limits, fees and maker-checker mandates.
5. Obtain legal approval for any common-account subledger structure.

### Phase 2: Technical design

1. Select dedicated or expressly approved shared egress.
2. Exchange IP, port, DNS, mTLS, SSH and PGP public coordinates securely.
3. Approve API, OAuth, SFTP, callback, ACK and statement schemas.
4. Establish UAT credentials and non-value accounts separately from production.
5. Define observability, incident, retention, DR and certificate-rotation procedures.

### Phase 3: UAT certification

1. Validate trusted and untrusted network/mTLS cases.
2. Test valid, invalid, duplicate and expired credentials.
3. Test file atomicity, host-key mismatch, PGP enforcement and no overwrite.
4. Test ACK, NACK, rejection, reversal, return and correction parsing.
5. Test MT940/camt sequence continuity and exact reconciliation.
6. Test timeout-after-dispatch without automatic resend.
7. Record bank certification and named production approvers.

### Phase 4: Production promotion

1. Issue separate production credentials through secure exchange.
2. Confirm dedicated IP attachment, DNS, TLS and bank allowlist reference.
3. Deploy only immutable signed image digests with least-privilege identities.
4. Run non-value production smoke tests and negative tests.
5. Activate statements before any benefits or value use.
6. Obtain human production approval and preserve the evidence pack.

## 11. Operations playbook

### Daily opening controls

- Verify previous MT940/camt.053 sequence and closing-to-opening balance continuity.
- Verify callback, SFTP, statement and reconciliation freshness.
- Check certificate, key, token and entitlement expiry windows.
- Review unresolved unknown, duplicate, rejected, returned and reversed items.
- Confirm operational, card-reserve, allocation and drawdown balances separately.
- Do not infer available funds from a KoreNet ledger without bank statement evidence.

### Incident response

1. Contain the affected channel without deleting evidence.
2. Preserve correlation IDs, raw messages, signatures, hashes and bank references.
3. Reject replay until status is independently determined.
4. Reconcile against bank-issued statements and transaction advice.
5. Attribute the command identity and maker-checker approvals.
6. Notify named bank and KCPL incident owners under the severity schedule.
7. Restore only after recovery tests and reconciliation pass.
8. Produce RCA, corrective action and certificate/credential implications.

### Certificate or credential compromise

1. Suspend the affected identity/channel.
2. Notify bank security and KCPL security contacts.
3. Revoke at the authoritative issuer; do not merely delete a local Secret.
4. Rotate through the approved runbook with overlap only where contractually safe.
5. Verify old credentials fail and new credentials pass in UAT and production scope.
6. Reconcile all activity during the suspected exposure period.

## 12. Technical manual: message, file and reconciliation controls

### API

- TLS 1.2 minimum where required by the bank; TLS 1.3 preferred.
- mTLS where mandated; validate chain, SAN, EKU, expiry and revocation.
- OAuth client credentials with exact audience and least-privilege scopes.
- Unique correlation and idempotency keys; bounded retries with jitter.
- Never log tokens, secrets, full account identifiers or private material.

### SFTP

- Pin the authenticated SHA-256 SSH host-key fingerprint.
- Use bank-registered public-key authentication; resolve private key in memory.
- Sign/encrypt using the bank-approved PGP sequence and algorithms.
- Upload to temporary name then atomically rename where supported.
- Never overwrite an instruction file or resend an uncertain delivery automatically.
- Persist outbound hash, remote path, delivery ID and immutable raw evidence.

### Statements and subledger

- Persist raw MT940/camt evidence before parsing.
- Validate schema, signature, account, sequence, currency, dates and balances.
- Maintain a durable high-watermark and replay from the last committed cursor.
- Use exact decimal arithmetic; never round or silently correct money.
- Quarantine unmatched and conflicting entries.
- Label local records provisional until bank reconciliation completes.

## 13. Sample permission: vault as common-account subledger

### Status and limitation

This section is advisory drafting only. It is subject to the bank's legal, compliance,
risk, operations, tax, insolvency and regulatory counsel and KCPL's qualified external
counsel. It does not open an account, create a deposit, acknowledge funds, evidence a
bank balance, or authorize placement, withdrawal, payment, transfer or settlement.

### Parties and purpose

**[Bank legal name]** and **Kore Collective Pty Ltd / correct KCPL entity** authorize
vault **[vault identifier]** to be represented operationally as a segregated memorandum
subledger beneath common account **[bank-issued account identifier]**, solely for
attribution, reconciliation, reporting, custody administration and audit.

### Controlling ledger

The bank's core ledger and bank-issued account records remain the sole authoritative
system of record for funds actually received, held, transferred or returned. The vault
subledger is subordinate and cannot create, override or amend a bank ledger entry,
deposit liability, cleared balance, available balance or proof of funds.

### Nature, title and segregation

- The subledger is an accounting representation, not a separate bank account unless the
  bank expressly confirms otherwise in a signed account-opening instrument.
- No title, trust, security interest, pledge, custody or agency relationship arises merely
  from subledger attribution; each requires express written terms.
- Records must separate each beneficial owner, purpose, currency and restriction.
- Administrative subledger segregation must not be described as legal segregation unless
  supported by applicable law and bank counsel.
- The same amount must never be double counted as common-account cash, vault cash,
  collateral, settlement cover or another asset.

### Ownership, custody and insolvency

For each vault amount, records must identify the legal account holder, beneficial owner,
KCPL's capacity, custody provider, restrictions and risk bearer. The agreement must state
set-off, lien, combination-of-accounts, depositor-protection and insolvency treatment.
This sample makes no claim of bankruptcy remoteness, trust status or proprietary protection.

### No payment authority

The permission grants no authority to debit the common account, alter beneficiaries,
initiate settlement, create standing instructions or bind the bank. Payment authority
requires a separate bank mandate and authenticated human maker-checker process.

### Reconciliation and statements

- MT940 or camt.053 is the external end-of-day reconciliation source.
- camt.052 is supplemental intraday reporting.
- camt.054 is supplemental debit/credit advice.
- Unmatched, duplicated, reversed, stale or disputed items remain quarantined from
  available-balance reporting.
- Reports must distinguish bank-confirmed, reconciled, pending, restricted and disputed amounts.

### Controls, audit, suspension and termination

- Two appropriately authorized persons must make and check material mappings, adjustments
  and releases; one person may not perform both roles.
- Retain immutable instructions, approvals, messages, reconciliations, adjustments and access logs.
- The bank may suspend for fraud, sanctions, legal prohibition, security incident,
  unauthorized representation or material reconciliation failure.
- Termination requires final reconciliation, exception listing, access revocation and
  preserved records; it does not itself move funds.

### Required signatures

| Party | Required signatory information |
| --- | --- |
| Bank | Legal name, authorized officer, title, authority reference, signature and date |
| KCPL | Correct legal entity, authorized officer, title, authority reference, signature and date |
| Bank counsel/compliance | Review/countersignature where required by bank policy |
| KCPL external counsel | Review/countersignature for governing law, custody and insolvency treatment |

### Information required from the bank

- Common account holder, masked number/IBAN, currency, account type and governing terms.
- Core-ledger posting, value-date, finality, reversal and availability rules.
- Supported MT940/camt formats, channels, identifiers, signatures and delivery times.
- Legal versus administrative effect of subledger segregation.
- Set-off, lien, insolvency, depositor-protection and custody treatment.
- Payment mandate, approvers, limits, dispute SLA, audit, retention and termination rules.

### Information required from KCPL

- Contracting entity, registration, licenses, authorized signatories and board authority.
- Vault ID, purpose, currencies, projected flows and transaction profile.
- Legal account holder, beneficial owners, source-of-funds evidence and ownership hierarchy.
- KCPL's capacity and exact custody/technology responsibilities.
- Data model, allocation, anti-commingling and anti-double-counting controls.
- Reconciliation, exception, maker-checker, access, audit, incident and termination design.

## 14. Bank response worksheet

| Required response | Bank-supplied value/reference |
| --- | --- |
| Legal bank entity, regulator and contracting branch | |
| Relationship, technical, security and operations owners | |
| UAT and production source IPs/CIDRs | |
| Approved KoreNet egress IP and allowlist reference | |
| API/OAuth/SFTP/callback endpoints and ports | |
| Secure credential exchange channel | |
| OAuth/API credential issuance reference | |
| mTLS certificate profile and CSR route | |
| SSH and PGP public-key fingerprints | |
| ACK/NACK schemas and reason-code catalogue | |
| MT940/camt formats, signatures and schedule | |
| Common account designation and masked identifier | |
| Vault subledger legal/administrative status | |
| Card issuer/BIN sponsor and processor capability | |
| UAT certification owner and production approver | |
| Incident and revocation contacts | |

## 15. Source records and validation methodology

Material facts were drawn from live read-only Azure CLI, Kubernetes and DNS observations
on 26 August 2026 and from these repository sources:

- `docs/bank-onboarding/STANDARD_BANK_OPS_REQUIREMENTS_FOR_PHEMELO_2026-08-08.md`
- `docs/bank-onboarding/STANDARD_BANK_SFTP_MODULE_CONFIGURATION_2026-08-08.md`
- `docs/partners/access-bank-south-africa/ONBOARDING_PACK_ACCESS_BANK_SA.md`
- `docs/partners/access-bank-south-africa/ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md`
- `docs/partners/private-rtgs/KORENET_PRIVATE_RTGS_INITIAL_SETUP_KYC_20260818.md`
- `docs/runbooks/registration/KORE-PIPELINE-REVIEW-20260728-STANDARD-BANK-COMMON-ACCOUNT.json`
- `config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml`
- `certification/OPERATIONS_MANUAL.md`
- `Scripts/generate_sa_bank_handoff_packs.py`

The subledger sample incorporates an advisory review by The Jurist. It remains subject
to qualified external counsel and provides no execution authority.

## 16. Acceptance boundary

Receipt, signature or technical testing of this document does not authorize an account,
credential, card program, subledger, bank drawdown, payment, settlement, vault funding or
other movement of value. Definitive rights arise only from executed bank and KCPL
agreements, bank-issued system-of-record evidence, authenticated human approvals and the
applicable governed operational process.