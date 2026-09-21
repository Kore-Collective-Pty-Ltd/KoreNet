# KoreNation JPMorgan Account, Integration & Topology Atlas

> An evidence-qualified view of JPMorgan-related accounts, internal balances,
> connectivity, settlement topology, operating controls, and proposed next accounts.

**Document reference:** KRN-JPM-ATLAS-20260826-001  
**Prepared:** 26 August 2026  
**Publisher:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank reference:** JPMorgan Chase Bank, N.A. / `CHASUS33`  
**Classification:** Confidential internal review  
**Evidence basis:** Supplied repository records; no JPM system-of-record access

This atlas does not represent that JPMorgan issued, approved, certified, or verified any
account, balance, vault, integration, route, or certificate described here. Numeric
balances are KoreNet internal recorded balances unless expressly identified as
Bank-originated. No Bank-originated MT940, camt.053, API response, or signed balance
confirmation was supplied for this review.

---

## 1. Executive evidence position

| Question | Evidence-based answer |
| --- | --- |
| Is there a JPM integration code/document surface? | Yes: JPM module handbook, sandbox architecture, playbook, Key Vault map, API/module code, and routing records exist |
| Is live JPM API synchronization proven? | No: the examined personal/company sync result says `api_unavailable` and `not_synced` |
| Are JPM-related balances recorded internally? | Yes: seven rows in the 26 August 2026 KoreNet nostro/vostro export |
| Are those balances JPM-confirmed? | No Bank-originated statement or API response was supplied |
| Are personal and company sync targets recorded? | Yes, but the examined sync attempt did not synchronize either account |
| Are proposed new accounts live? | No; proposed accounts in this atlas are requirements only |
| Is the integration certificate JPM-issued? | No; it is a KoreNet evidence-assessment certificate with explicit limitations |

### Scope and source hash

Primary account source:
`deliverables/nostro-vostro/2026-08-26/korenet-nostro-vostro-accounts-20260826.csv`

SHA-256:
`546E64E2EBB3E0D8141E67EF11B753D7EDE532EE8802548F5BD27CEA11BBCC33`

Sample sync source:
`jpm_account_sync_result_1764613204.json`

The source export contains seven JPM/JPMorgan rows. The sync source records no JPM API
response and no synchronized account result.

## 2. Internal balance overview

The following values are reproducible sums of `current_balance` from the supplied CSV.
They are not estimated balances and are not Bank-confirmed balances.

| Currency | Rows | Internal recorded balance | Bank-confirmed balance | Confidence and limitation |
| --- | --- | --- | --- | --- |
| EUR | 1 | EUR 10,000,000,000 | Cannot be determined | High confidence in CSV sum; no JPM statement supplied |
| GBP | 1 | GBP 5,000,000,000 | Cannot be determined | High confidence in CSV sum; no JPM statement supplied |
| USD | 5 | USD 70,045,000,000 | Cannot be determined | High confidence in CSV sum; duplicate counts exist |

No cross-currency grand total is calculated because no approved valuation currency,
FX source, or valuation timestamp was supplied.

## 3. JPM-related internal account register

Symbolic KoreNet identifiers are shown because they are operational labels rather than
Bank account numbers. The only numeric identifier is masked.

| Category | Currency | Safe identifier | Internal recorded balance | Duplicate count | Internal flags | Last internal update |
| --- | --- | --- | --- | --- | --- | --- |
| EUR nostro | EUR | `JPM-EUR-NOSTRO-001` | 10,000,000,000 | 7 | active; reconciled | 2026-05-06 09:52:20 |
| GBP nostro | GBP | `JPM-GBP-NOSTRO-001` | 5,000,000,000 | 7 | active; reconciled | 2026-05-06 09:52:25 |
| Numeric nostro record | USD | `xxxxx2345` | 45,000,000 | 1 | active; reconciled | 2026-04-15 22:30:14 |
| Correspondent hub | USD | `JPM-CORR-HUB-USD-001` | 5,000,000,000 | 3 | active; reconciled | 2026-05-06 09:52:29 |
| SPV / treasury record | USD | `JPM-SPV-50B-USD-001` | 50,000,000,000 | 1 | active; reconciled | 2026-05-05 21:37:10 |
| Treasury liquidity | USD | `JPM-TREAS-USD-LIQUIDITY` | 5,000,000,000 | 3 | active; reconciled | 2026-05-06 09:52:33 |
| Vostro mirror | USD | `JPM-VOSTRO-USD-001` | 10,000,000,000 | 3 | active; reconciled | 2026-05-06 09:52:09 |

`duplicate_count` reports how many source rows were consolidated into each exported
record. “Reconciled” is an internal source flag; it is not a claim of reconciliation to
a JPM Bank statement.

## 4. Individual and company sync targets

The most recent examined sync artifact identifies two targets, but records both as
`api_unavailable`, with `api_response: null` and overall `sync_status: not_synced`.

| Target | Holder | Type | Masked identifier | Sync result | Confirmed balance |
| --- | --- | --- | --- | --- | --- |
| Company | Kore Collective Pty Ltd | Corporate Treasury | `xxxxxxxxx7890` | API unavailable; not synced | Cannot be determined |
| Individual | Bryan Wayne Maiden | Personal Treasury | `xxxxxxxxx7891` | API unavailable; not synced | Cannot be determined |

The file records local JWT and LICK preparation as completed. That does not prove JPM
authentication, account ownership, account validity, entitlement, or balance.

## 5. Account taxonomy

### Correspondent and nostro/vostro

- `JPM-CORR-HUB-USD-001`: internal USD correspondent-hub record.
- `JPM-EUR-NOSTRO-001`: internal EUR nostro record.
- `JPM-GBP-NOSTRO-001`: internal GBP nostro record.
- `JPM-VOSTRO-USD-001`: internal USD vostro mirror label.
- `xxxxx2345`: masked numeric USD nostro record.

### Treasury and settlement

- `JPM-TREAS-USD-LIQUIDITY`: internal treasury-liquidity record.
- `JPM-SPV-50B-USD-001`: internal special-purpose/treasury record.
- No separate JPM-confirmed settlement account was established by the examined sources.
- No JPM-confirmed escrow or suspense account was established by the examined sources.

### Individual and company

- One company and one individual sync target are declared in the examined sync file.
- Both remain unconfirmed because the API sync was unavailable.
- No Bank-confirmed balance, product name, opening date, mandate, or statement was supplied.

### Vaults

Repository-generated JPM vault certificates and transaction packs exist, but generated
artifacts are not JPM system-of-record evidence. They are excluded from the verified
balance register unless independently tied to a Bank statement or API response.

## 6. Estimated balances

No estimated balance is published. The available records supply internal recorded
balances but no approved estimation methodology. Estimating a JPM balance from labels,
vault names, transaction scripts, credit limits, or generated certificates would not be
defensible.

For every unconfirmed account, the reportable value is:

**This cannot be determined from the available data.**

## 7. Proposed new accounts

The following are proposed product requirements, not existing accounts. JPM must confirm
eligibility, product names, legal ownership, segregation, and account identifiers.

| Proposed account | Currency | Purpose | Activation evidence |
| --- | --- | --- | --- |
| Primary corporate operating | USD | Receipts, approved payments, fees, statements | JPM account-opening confirmation and camt.053/MT940 |
| Operational prefunding | USD | Ring-fenced operational liquidity | Executed agreement and Bank statement |
| Bank allocation | USD | Separately identify the agreed Bank allocation | Executed commercial schedule and statement |
| Kore allocation | USD | Separately identify the Kore allocation | Executed commercial schedule and statement |
| Card settlement and reserve | USD | Scheme settlement, fees, refunds, disputes, chargebacks | Issuer/sponsor approval and statement |
| Fedwire settlement | USD | Approved USD settlement flows | JPM rail mandate and account confirmation |
| Multi-currency nostro | EUR / GBP / approved currencies | Cross-border liquidity and settlement | Per-currency product and statement |
| Collections and reconciliation | USD | Top-ups, refunds, reversals, referenced collections | Account confirmation and reporting contract |
| Bank drawdown facility | USD | Separately governed Bank self-use | Executed credit/facility agreement |
| Common account vault subledger | Approved currencies | Administrative vault attribution | Executed subledger permission and legal schedules |
| Escrow/safeguarding | As approved | Defined protected-purpose funds | Separate legal and regulatory approval |

## 8. Integration architecture

The repository documents this intended flow:

`Client intent → KoreID/authentication → validation → compliance → ISO 20022 → routing → ledger → vault/escrow → callback → statement reconciliation`

### System map

| Plane | KoreNet component | External evidence required |
| --- | --- | --- |
| Identity | KoreID, JWT, LICK, mTLS | JPM-issued credential and entitlement |
| Message | PACS.008 / status / callback adapters | JPM schemas and certification |
| Routing | Fedwire, SWIFT, ACH, correspondent route definitions | JPM-approved rail and account matrix |
| Ledger | KoreLedger, CoreLedger, nostro/vostro mirror | JPM statement and immutable reference |
| Vault | KoreVault and subledger views | Ownership/custody agreement and statement |
| Compliance | Screening, holds, audit | Approved authoritative data and Bank decision |
| Reconciliation | ACK/statement lineage | MT940/camt.052/053/054 or JPM equivalents |

The historical JPM handbook labels several surfaces “Production.” Those labels are
design-document assertions and are not treated as current proof of live JPM connectivity.

## 9. Connectivity and security prerequisites

- JPM-authoritative UAT and production API/OAuth/SFTP/callback endpoints.
- JPM-issued client ID, secret/API key, scopes, audience, and channel identifier.
- mTLS certificate profile, CSR route, trust chain, SAN/EKU, rotation, and revocation.
- Bilateral IP allowlisting references and dedicated egress attachment evidence.
- JPM SSH host-key and PGP public-key fingerprints for file channels.
- Callback signature verification and replay window.
- Separate UAT and production accounts, credentials, and approvals.
- Workload Identity and Key Vault references without secrets in code or documents.

## 10. ACK and statement requirements

| Evidence | Required interpretation |
| --- | --- |
| HTTP 2xx | Transport receipt only |
| SFTP ACK | File delivery receipt only |
| pacs.002 / pain.002 | Status represented by the applicable code |
| camt.054 / MT910 | Individual debit or credit advice |
| camt.052 | Intraday report |
| camt.053 / MT940 | Account statement and resulting balances |

Every record must include the masked account, amount, currency, debit/credit indicator,
booking and value date/time, Bank reference, statement-entry ID, UETR/end-to-end ID where
applicable, status, reason, restrictions, sequence, and integrity evidence.

No account or vault balance is externally confirmed until JPM-originated evidence is
authenticated and reconciled.

## 11. Topology atlas

### Logical topology

`JPM channel → dedicated mTLS/allowlisted edge → JPM adapter → policy/compliance → rail router → settlement/ledger → vault/subledger → ACK ingestor → reconciliation → audit`

### Evidence topology

`Instruction ID ↔ file/message hash ↔ JPM reference ↔ UETR ↔ statement entry ↔ account balance ↔ KoreID/correlation ID`

### Failure topology

- Credential absent or invalid: fail closed before transmission.
- Unknown timeout: preserve evidence, do not resend, query status.
- Missing statement: keep balance and benefits unconfirmed.
- Duplicate/conflicting record: quarantine and escalate.
- Reversal/return: preserve original entry and post linked correction.
- Control-plane uncertainty: halt execution and require human review.

## 12. Integration readiness register

| Control | Current evidence | Readiness |
| --- | --- | --- |
| JPM module documentation | Handbook, playbook, sandbox architecture, Key Vault map | Documented |
| Internal JPM account register | Seven consolidated CSV rows | Present, not Bank-confirmed |
| Individual/company sync | API unavailable; not synced | Blocked |
| JPM-issued production credentials | Not supplied in reviewed evidence | Not verified |
| Bilateral allowlisting | No JPM-issued reference supplied | Not verified |
| JPM statement ingestion | Contract requirement exists | Bank evidence not supplied |
| Live payment/settlement | No current JPM receipt supplied | Not verified |
| Card issuing | No JPM issuer/sponsor certification supplied | Not verified |
| Common-account subledger | Sample permission exists | Not authorized |

## 13. Custom proposal to JPMorgan Chase

### Proposed relationship

KCPL proposes a controlled institutional relationship with JPMorgan Chase Bank, N.A.
combining corporate transaction banking, prefunded payment execution, multi-currency
liquidity, correspondent and settlement services, statement-driven reconciliation, and
an optional card issuing or BIN-sponsorship programme.

The proposed operating model is:

1. KCPL places an agreed operational amount F with JPMorgan.
2. The initial commercial structure adds 15% × F for the Bank and 15% × F for Kore,
    producing total initial funding of 130% × F.
3. F remains separately identifiable and available only for approved payments, card
    costs, agreed fees, and authenticated KCPL obligations.
4. The operational amount is replenished as approved expenditure occurs under a
    separately agreed top-up threshold and mandate.
5. No allocation or operational benefit activates until JPMorgan issues authenticated
    MT940 or camt.053 evidence and the resulting position reconciles exactly.
6. JPMorgan may separately evaluate a Bank drawdown facility priced at an agreed 15%
    basis, with amount, tenor, repayment, security, prudential and accounting treatment
    stated in a definitive facility agreement.

This proposal does not itself place funds or authorize any drawdown, debit, payment,
card load, settlement, or account opening.

### Requested JPMorgan account structure

KCPL requests JPMorgan to advise whether it can provide:

| Requested product/account | Currency | Requested purpose |
| --- | --- | --- |
| KCPL corporate operating account | USD | Receipts, approved payments, charges and statements |
| Operational prefunding account | USD | Maintain F separately for approved uses |
| JPMorgan commercial-allocation account/subledger | USD | Identify the agreed Bank allocation |
| Kore allocation account/subledger | USD | Identify the agreed Kore allocation |
| Collections and reconciliation account | USD | Top-ups, refunds, reversals and referenced collections |
| Fedwire settlement account | USD | Approved US settlement flows |
| Correspondent/MT202 cover account | USD | Approved correspondent cover flows |
| Multi-currency nostro accounts | EUR, GBP and approved currencies | Cross-border liquidity and settlement |
| Card funding, settlement and reserve account | USD | Card costs, scheme settlement, refunds and chargebacks |
| Bank drawdown facility account | USD | Separately governed JPMorgan self-use facility |
| Common-account vault subledger | Approved currencies | Administrative vault attribution and reconciliation |
| Escrow/safeguarding account | As approved | Legally defined protected-purpose funds |

JPMorgan must determine the actual product names, eligibility, account ownership,
segregation, regulatory treatment and whether separate accounts or subaccounts are
required.

### Our formal requests to JPMorgan

#### Business, legal and ownership

- Nominate an authorized relationship executive, product owner, legal contact,
  technical onboarding owner, security owner, operations owner and incident contact.
- Confirm the JPMorgan legal entity, booking branch and regulators applicable to the relationship.
- Supply the KYC/AML onboarding pack, beneficial-ownership requirements, board-resolution
  form, signatory mandate and secure submission channel.
- Provide the product schedule, pricing, minimum balances, limits, cut-offs, value-date
  rules, approval model, set-off, lien, custody, insolvency and termination terms.
- Review and settle the proposed 130% funding waterfall and optional Bank drawdown terms.
- Review the sample common-account vault subledger permission with JPMorgan counsel.

#### Network and technical integration

- Supply authoritative UAT and production API, OAuth, SFTP, callback and DR endpoints.
- Provide JPMorgan source IP/CIDR ranges and the requirements for allowlisting KoreNet egress.
- Issue a Bank allowlist ticket/reference identifying environment, IPs, ports and scope.
- Supply OAuth grant, scopes, audience, token lifetime, rate limits and idempotency rules.
- Define mTLS certificate profile, CSR process, issuing CA, trust chain, SAN/EKU,
  rotation and revocation.
- Supply authenticated SSH host-key and PGP public-key fingerprints for file channels.
- Provide OpenAPI specifications, ISO 20022 implementation guides and test cases.

#### Credentials

- Issue separate UAT and production client IDs, client secrets/API keys and channel IDs.
- Return signed mTLS client certificates through the approved secure exchange.
- Register KCPL public SSH and PGP signing keys where required.
- Supply callback verification certificates/keys, key IDs, algorithms and replay windows.
- Provide credential expiry, suspension, emergency revocation and support procedures.

No secret or private-key value should be sent by ordinary email, chat or attached to
this proposal.

#### Statements, ACKs and reconciliation

- Provide MT940 or camt.053 for every account holding in-scope funds.
- Provide camt.052 intraday reporting and camt.054/MT910 debit-credit advice where available.
- Provide pain.002/pacs.002 status messages and JPMorgan reason-code definitions.
- Confirm immutable Bank references, UETR/end-to-end linkage, sequence, signing and retention.
- Supply duplicate, correction, return, reversal, cancellation and ambiguous-outcome rules.
- Certify non-value UAT covering statement continuity and exact reconciliation.

#### Card issuing and programme services

- Confirm whether JPMorgan can act as issuer, BIN/IIN sponsor or programme manager.
- Identify supported schemes, products, processors, authorization interfaces and regions.
- Define EMV, personalization, HSM key ceremonies, network tokenization and 3-D Secure ownership.
- Provide PCI responsibility, fraud, dispute, chargeback, settlement and reserve schedules.
- Supply Bank and scheme UAT/certification requirements and named production approvers.

### Requested response pack

| JPMorgan response item | Bank response/reference |
| --- | --- |
| Relationship and product owners | |
| Legal entity and booking branch | |
| Secure onboarding channel | |
| Proposed account/product structure | |
| Commercial term-sheet comments | |
| UAT and production network coordinates | |
| Credential and certificate issuance process | |
| Statement and ACK specifications | |
| Card issuer/sponsor capability | |
| Common-account subledger review | |
| UAT approver and certification plan | |
| Production approver | |

### Proposed next meeting

KCPL proposes a 60-minute discovery meeting covering relationship scope, account design,
funding mechanics, payments and settlement, cards, technical onboarding, statements and
reconciliation, legal structure, UAT, and the evidence required for production approval.

## 14. KoreNet-issued integration assessment certificate

### Certificate identity

| Field | Value |
| --- | --- |
| Certificate number | `KRN-JPM-INTEGRATION-ASSESSMENT-20260826-001` |
| Issuer | Kore Collective (Pty) Ltd / KoreNet |
| Subject | JPMorgan-related KoreNet integration surface |
| Assessment date | 26 August 2026 |
| Classification | Evidence assessment; not JPM-issued |
| Primary source hash | `546E64E2EBB3E0D8141E67EF11B753D7EDE532EE8802548F5BD27CEA11BBCC33` |

### Certified findings

KoreNet certifies only that, in the examined repository evidence:

1. A JPM module handbook, operational playbook, sandbox architecture, and credential map exist.
2. Seven JPM-related rows exist in the current internal nostro/vostro export.
3. Their exact per-currency internal sums are EUR 10.0B, GBP 5.0B, and USD 70.045B.
4. One company and one individual sync target are recorded in the examined sync artifact.
5. That sync artifact reports `api_unavailable`, null API responses, and `not_synced`.
6. No JPM-originated statement, API response, account confirmation, balance confirmation,
   production credential, allowlist approval, or live settlement receipt was supplied.

### Certificate limitations

This certificate is not issued by JPMorgan Chase Bank, N.A. It does not certify account
ownership, legal title, funds availability, settlement finality, API connectivity,
regulatory approval, custody, or authority to transact. It grants no execution authority.

### Review signatures

| Role | Name/title | Signature | Date |
| --- | --- | --- | --- |
| KCPL authorized reviewer | | | |
| Independent data reviewer | | | |
| JPM representative, if independently confirming | | | |

## 15. Data limitations and additional evidence required

- JPM-issued account-opening confirmations and product schedules.
- Bank-originated MT940/camt.053 statements for every in-scope account.
- Authenticated API or SFTP connectivity receipt.
- JPM-issued allowlist and mTLS onboarding references.
- Ownership, mandate, signatory, set-off, custody, and insolvency terms.
- Card issuer/BIN sponsor, processor, scheme, HSM, PCI, and 3DS certification.
- Approved methodology if estimated balances are ever required.

## 16. Methodology and independent validation

The JPM rows were filtered from the supplied CSV by Bank name, then summed by currency
using PowerShell decimal aggregation. The row count, currency grouping, and source SHA-256
were independently checked. Cross-currency totals and unsupported estimates were excluded.

## 17. Concise conclusion

KoreNet has a substantial JPM-oriented software, documentation, routing, and internal
ledger surface. The current evidence supports a seven-row internal account view and
exact internal currency totals, but it does not establish JPM-confirmed accounts,
balances, connectivity, settlement, or authorization. Production readiness requires the
Bank-originated records listed above.