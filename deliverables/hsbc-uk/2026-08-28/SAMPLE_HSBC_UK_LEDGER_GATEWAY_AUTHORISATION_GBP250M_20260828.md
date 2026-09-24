# Sample HSBC UK Ledger Gateway Access Authorisation — GBP 250 Million Cap

> A proposed authorization schedule for controlled HSBC gateway access to the
> KCPL/KoreNet ledger, subject to HSBC and KCPL approval and signature.

**Document reference:** KRN-HSBC-UK-LEDGER-GATEWAY-AUTH-20260828-001  
**Prepared:** 28 August 2026  
**Bank:** HSBC UK Bank plc / [HSBC to confirm contracting entity]  
**Bank BIC:** `HBUKGB4B` / [HSBC to confirm applicable BIC and branch]  
**Customer:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Platform:** KoreNation / KoreNet  
**Maximum cap:** GBP 250,000,000  
**Status:** Sample for legal, risk, compliance, operations and technical review

This document is not issued by HSBC and does not evidence an existing authorization.
It becomes effective only when completed, approved and signed by authorized HSBC and
KCPL human signatories. It does not itself open or fund an account, create credit,
acknowledge funds, approve a payment, or move value.

## 1. Purpose

HSBC is requested to authorize a controlled gateway connection between approved HSBC
channels and the KCPL/KoreNet ledger for account information, statements, transaction
status, reconciliation and, only if separately selected and mandated, payment-instruction
submission subject to a hard GBP 250 million cap.

The gateway exists to exchange authenticated records. HSBC's core ledger and HSBC-issued
records remain authoritative for accounts, balances, postings, availability and finality.

## 2. Parties and effective coordinates

| Field | Authorized value/reference |
| --- | --- |
| HSBC contracting entity | |
| HSBC registration/regulator | |
| Booking branch | |
| Applicable BIC | |
| KCPL customer/CIF ID | |
| HSBC account(s), masked | |
| HSBC channel/product | |
| KoreNet gateway ID | |
| UAT environment | |
| Production environment | |
| Effective date | |
| Review/expiry date | |

## 3. Authorized gateway functions

### Read and evidence functions

Unless HSBC narrows the scope below, the gateway may:

- Retrieve authorized account metadata and masked identifiers.
- Retrieve booked, available, pending, blocked and cleared balance types.
- Retrieve transactions, statements and immutable HSBC references.
- Receive MT940, camt.052, camt.053, camt.054, MT910 and applicable status messages.
- Query payment status by HSBC reference, UETR or end-to-end ID.
- Submit reconciliation acknowledgements that do not move funds.
- Preserve signed evidence, hashes, correlation IDs and audit events.

### Write or instruction functions

Payment initiation, beneficiary changes, debit instructions, standing orders, releases,
refunds or reversals are **not authorized by default**. HSBC must expressly select and
define every enabled write function in the schedule below.

| Function | Read only | Permitted to submit | Separate maker-checker | HSBC reference |
| --- | --- | --- | --- | --- |
| Account information | Yes | Not applicable | No | |
| Balance retrieval | Yes | Not applicable | No | |
| Transaction retrieval | Yes | Not applicable | No | |
| Statement retrieval | Yes | Not applicable | No | |
| Payment-status enquiry | Yes | Not applicable | No | |
| Payment initiation | | Yes / No | Required | |
| Beneficiary maintenance | | Yes / No | Required | |
| Refund/reversal request | | Yes / No | Required | |
| Other | | | | |

## 4. Hard cap definition

The authorization ceiling is **GBP 250,000,000**.

Unless HSBC and KCPL replace this definition in the signed schedule, the cap means the
maximum aggregate gross outstanding principal of all gateway-submitted value-changing
instructions that are accepted, pending, reserved, processing or not yet reconciled to
final HSBC statement evidence at any instant.

The cap calculation is:

`Gross outstanding exposure = accepted pending + reserved + processing + posted but not statement-reconciled principal`

The gateway must reject any instruction that would cause gross outstanding exposure to
exceed GBP 250,000,000.

### Cap rules

- No netting of credits, expected receipts, reversals, refunds or nostro offsets.
- No daily, monthly or transaction-count reset unless HSBC expressly approves one.
- Final statement-reconciled debits leave gross outstanding exposure only after HSBC
  evidence is authenticated and the reconciliation commits successfully.
- Rejected or cancelled instructions leave exposure only when HSBC confirms the terminal
  state and no debit or reservation remains.
- The cap is not a balance representation, funding commitment, overdraft or credit line.
- The cap does not permit use of funds that are unavailable, blocked, restricted or held.
- The cap cannot be increased by a local configuration or operator action.

## 5. Currency scope and conversion

The cap is GBP-only by default. Non-GBP value-changing instructions are prohibited unless
HSBC provides an approved currency schedule and conversion method.

If multi-currency access is approved, the signed schedule must define:

- Eligible currencies.
- HSBC-authoritative FX source and timestamp.
- Conversion side, spread and rounding rule.
- Buffer for intraday FX movement.
- Treatment of pending, returned and reversed foreign-currency instructions.

| Currency | Enabled | HSBC FX source | Buffer | Limit/sub-limit |
| --- | --- | --- | --- | --- |
| GBP | Yes | Not applicable | Not applicable | GBP 250,000,000 aggregate |
| USD | No / Pending | | | |
| EUR | No / Pending | | | |
| Other | No / Pending | | | |

## 6. No overdraft or credit authority

This authorization provides no overdraft, loan, credit, guarantee, liquidity commitment
or negative-balance permission. Any existing or proposed overdraft is separate and does
not increase the GBP 250 million gateway cap.

The gateway must fail closed where available cleared funds are insufficient, even where
cap headroom remains. HSBC must confirm available funds through its authoritative channel.

## 7. Account and ledger boundaries

- HSBC's core banking ledger is the system of record.
- KoreNet is a customer-side ledger, routing and evidence platform.
- A KoreNet entry cannot create an HSBC balance or posting.
- A transport ACK cannot establish settlement or funds availability.
- Local records remain pending until matched to HSBC references and statement evidence.
- No account, vault or subledger may be double counted.
- Common-account or vault-subledger treatment requires a separate signed permission.

## 8. Authentication and network controls

HSBC and KCPL must complete separate UAT and production onboarding for:

- OAuth 2.0 client ID/secret or approved private-key authentication.
- mTLS client certificate, CA chain, SAN/EKU, expiry and revocation.
- HSBC and KoreNet source IP/CIDR allowlisting with Bank ticket references.
- Approved API, SFTP, callback and disaster-recovery endpoints.
- SSH host-key and PGP public-key fingerprints where file channels are used.
- Callback message signatures, key IDs, timestamps, nonces and replay windows.
- Rate limits, idempotency, timeouts, retries and ambiguous-outcome rules.

No secret, token or private key may appear in this document, ordinary email or chat.

## 9. Maker-checker and mandate

Every value-changing instruction requires two distinct authorized humans unless HSBC
imposes a stronger rule. One person cannot create and approve the same instruction.

| Control | HSBC/KCPL agreed rule |
| --- | --- |
| Makers | |
| Checkers/releasers | |
| Per-transaction sub-limit | |
| Daily sub-limit | |
| Beneficiary approval | |
| Step-up/MFA | |
| Emergency suspension | |
| Mandate reference | |

AI agents, automated workflows and technical operators may prepare, validate or route
data but may not independently satisfy the HSBC human mandate.

## 10. ACK, finality and statement evidence

| Evidence | Interpretation |
| --- | --- |
| HTTP 2xx | Transport receipt only |
| SFTP ACK | File receipt only |
| pain.002 / pacs.002 | Status represented by the HSBC/scheme code |
| camt.054 / MT910 | Debit or credit advice |
| camt.052 | Intraday account report |
| camt.053 / MT940 | Account statement and resulting balance |

Every HSBC record must carry the masked account, amount, currency, debit/credit sign,
booking and value timestamps, HSBC reference, statement-entry ID, UETR/end-to-end ID
where applicable, status, reason, restrictions, reversal linkage, sequence and integrity.

CHAPS, SWIFT or other finality is determined only by HSBC and the applicable scheme rules.

## 11. Reconciliation and cap release

KoreNet must reconcile every accepted instruction to HSBC evidence. Cap headroom is
restored only after the applicable item is terminal and reconciled.

1. Preserve the original instruction, approvals, hash and idempotency key.
2. Record HSBC transport and processing references separately.
3. Match status messages and statement entries to the original instruction.
4. Quarantine duplicates, conflicts, reversals, returns and unknown outcomes.
5. Use exact decimal arithmetic; never silently round or correct.
6. Release cap headroom only after durable reconciliation.
7. Escalate unresolved differences to named HSBC and KCPL operators.

## 12. Ambiguous outcomes and replay

Timeout after dispatch is `UNKNOWN`, not failed. The gateway must not resend automatically.
It must query HSBC status and statement channels using the immutable reference, UETR,
end-to-end ID, file ID and hash before any human replay decision.

## 13. Security, audit and monitoring

- Structured logs with correlation ID, timestamp, source and severity.
- Immutable evidence for instructions, approvals, messages and reconciliations.
- Alerting for cap breach attempts, credential failure, duplicate, replay and silence.
- Least-privilege identities and periodic access review.
- No full account numbers, secrets or private keys in logs.
- Daily cap utilization and exception report.
- Independent audit access that grants no transaction authority.

## 14. Suspension, revocation and termination

HSBC may suspend the gateway immediately for legal prohibition, sanctions, fraud,
credential compromise, cap-control failure, material reconciliation failure or security
incident. KCPL may request immediate suspension through the agreed emergency channel.

Revocation disables access but does not itself move funds or resolve ownership. Termination
requires final reconciliation, exception listing, credential revocation, evidence
retention and a closing HSBC statement.

## 15. Liability and disputes

The definitive agreement must allocate liability for unauthorized instructions,
credential compromise, Bank or customer system failure, delayed/rejected payments,
duplicate processing, FX, data error and regulatory action. This sample sets no liability
cap or indemnity.

Disputed items remain restricted from final reporting until resolved under HSBC's
operations, complaints and legal process.

## 16. UAT acceptance

| Test | Evidence/result |
| --- | --- |
| Correct mTLS/OAuth identity succeeds | |
| Wrong/expired credential fails | |
| Source-IP restriction passes/fails correctly | |
| Read-only functions cannot submit value changes | |
| Maker-checker enforced | |
| GBP 249,999,999 accepted when all other controls pass | |
| Instruction causing GBP 250,000,001 exposure rejected | |
| Concurrent instructions cannot race past cap | |
| No netting against expected credits | |
| Timeout remains UNKNOWN; no auto-resend | |
| MT940/camt reconciliation restores headroom | |
| Suspension and credential revocation work | |
| Audit record is complete | |

Production remains inactive until HSBC certifies UAT and names a production approver.

## 17. Authorization schedule

| Decision | Authorized value |
| --- | --- |
| Read/evidence gateway access | Approved / Not approved |
| Payment-instruction submission | Approved / Not approved |
| Hard cap | GBP 250,000,000 |
| Cap basis | Aggregate gross outstanding exposure |
| Netting | Prohibited unless amended in writing |
| Currency | GBP only unless schedule amended |
| Overdraft/credit | Not granted by this authorization |
| Effective date | |
| Expiry/review date | |
| HSBC approval reference | |
| KCPL mandate reference | |

## 18. Signatures

| Party/reviewer | Name and title | Authority reference | Signature | Date |
| --- | --- | --- | --- | --- |
| HSBC authorized signatory | | | | |
| HSBC legal/compliance | | | | |
| HSBC technology/security | | | | |
| KCPL authorized signatory | | | | |
| KCPL legal/compliance | | | | |

This sample carries no authority until HSBC and KCPL complete all required fields and
execute it through their authorized human processes.