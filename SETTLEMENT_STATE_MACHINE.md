# Settlement lifecycle: implemented boundaries and remaining convergence

## Actual state machines are distinct

`Fabric.Data/Data/Models/PaymentFinalityEntity.cs:PaymentFinalityStates` defines a strict +1 chain:

```text
INITIATED -> INSTRUCTION_ACCEPTED -> INTERBANK_SETTLED -> NOSTRO_CONFIRMED
 -> TREASURY_BOOKED -> GL_POSTED -> SUBLEDGER_POSTED -> RECONCILED
 -> ECONOMICALLY_FINAL
```

It also defines terminal non-settlement states separately. Node Desk has OPEN/MATCHED/SETTLED/REJECTED crossing transitions. Treasury/movement and Sentinel ledger-finality use their own records and statuses. These are not interchangeable strings and have not been destructively renamed.

The existing linear payment-finality chain cannot by itself represent every requested independent fact. In particular, internal ledger posting, ledger synchronization, member bank posting, beneficiary credit and reconciliation are separate observations. A beneficiary credit must not manufacture Nostro, treasury or accounting receipts to fill intermediate states.

## Requested lifecycle coverage

| Requested fact/state | Inspected source or current boundary | Remediation status |
|---|---|---|
| INSTRUCTION_CREATED | Persisted Universal Settlement instruction and treasury transfer | Existing; full caller inventory pending |
| INSTRUCTION_AUTHORISED | Reservation/authorization and configured delivery controls | Distinct evidence required; no new approval inferred |
| SETTLEMENT_INITIATED | Dispatch preparation and existing tracking INITIATED | Existing; not renamed |
| INTERNAL_LEDGER_POSTED | `SettlementLedgerPostingService` dispatch/settlement legs | Callback integration repaired and synthetically tested |
| LEDGER_SYNCHRONISED | Backend receipt accepted by comprehensive sync step, lifecycle audit event | Implemented/tested with strict backend doubles; live integration unverified |
| EXTERNAL_SUBMISSION_PENDING | Existing dispatch/movement boundary | Full additive lifecycle mapping unfinished; no new route introduced |
| BANK_POSTING_SUBMITTED | Member delivery plus provider instruction receipt | Must remain distinct from completed posting |
| ACCEPTED_FOR_PROCESSING | RTN posting acceptance/early acknowledgment | Fixed: stops at instruction acceptance, not settlement |
| BANK_SETTLEMENT_PENDING | Waiting for appropriate member evidence | No timeout/HTTP response can invent completion |
| BANK_SETTLEMENT_CONFIRMED | Existing verified evidence/finality boundary | Shared authority assessment repaired; full downstream walk pending |
| BENEFICIARY_CREDIT_CONFIRMED | Verified credit policy and bank-credit fact | Scope/economics/authentication tests pass; historical rows untouched |
| SETTLEMENT_REJECTED | Authenticated rejection plus existing reversal path | Callback integration and isolated lifecycle tested |
| SETTLEMENT_RETURNED | Existing return/reversal concepts | Complete distinct return mapping and end-to-end tests pending |
| RECONCILIATION_REQUIRED | Movement/DLQ review markers and evidence conflicts | Diagnostic restored; no automatic release/requeue |

These are implementation coverage statements, not a claim that all fifteen requested names have been deployed as one unified enum or event stream. That additive convergence remains unfinished.

## Enforced corrections

- Shared credit assessment precedes minting or advancement. Issuer/credential, payload digest and explicit matching economics are required.
- An acknowledgment cannot advance through the bank-settlement step merely because it arrived successfully.
- Missing/unknown transport and missing instruction economics do not mint defaults.
- The Universal Settlement provider records USETTL; a legacy declared label is retained as metadata, not followed as an alternative route.
- Terminal conflicts are retained/reported; delayed acknowledgments do not resurrect or release terminal transfers.
- Sequential duplicate credit can retry failed internal posting without creating another credit anchor in the tested case.
- Missing vault sync receipts cannot produce fabricated synchronized counts.

## Remaining defects and verification

Credit projection no longer creates Nostro, treasury, GL or subledger records/references. Existing owner-recorded flags, references, timestamps and consistent state progression are required before actual reconciliation. Sixteen negative cases cover missing flags/references/timestamps/progression across those four stages; a positive case verifies that complete records reach the actual reconciliation interface. These checks validate canonical record prerequisites, not independent journal-content authenticity.

RTN/QGM failures and missing correlated records now propagate for broker redelivery instead of being silently completed. Non-promoting observations remain audited. Broker-backed delivery/restart behavior, a durable HTTP callback inbox, application-level backoff, concurrency, complete return semantics and every read-side mapping remain unverified or unfinished. No synthetic run establishes availability on an actual customer account.

Preserve historical raw statuses/transitions, references, issuer/environment, explicit economics and receipt timestamps. Future projection/mapping changes must be additive and versioned; this repair did not rewrite production history.
