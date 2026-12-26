# Bank-posting evidence propagation: confirmed defects and remaining causality

## Owner model and scope

USETTL + Universal Settlement remains the execution model. Internal ledger posting AND member bank posting are required. This report describes code and records; it does not reroute payments or replace a posting receipt with a status label.

## Confirmed source defects, now repaired

1. The RTN controller injected `ISettlementLedgerPostingService` but did not invoke its settlement, reversal or acceptance functions. Four retained regression assertions exposed these omissions.
2. Institutional verification, exact-body evidence and instruction/economics scope needed to be connected before enabling callback-triggered postings. The repaired path reuses the existing corridor verifier and `RtnEvidenceAuthority` policy.
3. `RtnFinalityProjectionService` could accept credit-class input without assessing that policy. It now checks verified method, institution/fingerprint, digest, positive explicit evidence amount/currency and consistency with the instruction before minting or advancing credit.
4. Posting acceptance advanced toward `INTERBANK_SETTLED`. It now stops at `INSTRUCTION_ACCEPTED`; an acknowledgment is not converted into a credit receipt.
5. Missing/unknown transport and missing instruction economics could be replaced with defaults. Tracking now requires explicit supported transport and instruction economics. The actual Universal Settlement provider records USETTL, retaining a caller's legacy declared label only as metadata.
6. Callback projection no longer fills missing evidence amount/currency from instruction values. The bank-truth feed uses the verified signature header, not a plain digest substituted for it.
7. Credit projection generated Nostro/accounting references and used the credit amount as a Nostro balance. That generation has been removed: the existing Nostro/treasury/GL/subledger stages must already have their owner-recorded flags, references, timestamps and consistent progression. The genuine reconciliation engine remains responsible for its comparisons; existing field presence is not independently verified journal content.
8. RTN/QGM consumer exceptions were audited and swallowed, allowing the bus to complete failed observations. Failures and missing correlated records now escape to the existing broker abandonment/redelivery path. Non-promoting observations are audited, error notifications distinguish failed/skipped delivery and QGM correlation no longer uses the source label.

## Positive and negative coverage

The latest selected C# run passed **207 tests in one command**: the earlier 157 cases, 17 accounting-prerequisite cases, 17 consumer retry/outcome/correlation cases and 16 identifier-correlation cases. Contradictory/ambiguous identifiers and malformed supplied UETRs are rejected before projection; valid normalized UETR forms remain supported. The original callback, authority, signature, scope and ledger-sync assertions remain. The latest full selected PCF unit suite plus gateway regressions passed **438**, with **28 SQL cases deliberately deselected**. The SQL-backed outbox and write-ahead inbox are implemented locally, with unapplied application-schema migrations. Fault-injected service recreation recovers journaled evidence/notifications without provider redelivery or another evidence insert. Whole-run reconciliation notifications now have a frozen recovery manifest. Production balance comparison now uses a versioned SQL observation cursor and immutable per-event comparison history, recovering original deltas after later observations without rewinding the cursor. This is durable observation order, not inferred bank chronology. The observation-domain migration remains unapplied. Physical SQL/broker/process-restart/locking verification remains outstanding; recreation and concurrency tests used persistence doubles. These tests do not prove bank execution or availability. See `TEST_RESULTS.md` for exact commands, failure reproductions and limits.

A successful policy test or mocked posting call is not a production posting receipt. A null `ledgerPostingError` is not proof of posting either: the existing service intentionally no-ops when no dispatch legs exist.

## Four owner cases

`R45M_RECONCILIATION.md` preserves the exact identifiers, store queries and provenance. R45M now links its reference, Node Desk crossing, TRN/UETR, original debit and recipient-credit postings, and connector POSTED receipt. R7 has the same corresponding linkage. The connector artifact lookups returned HTTP 200 with empty lists.

The R45M extra credit and later reversal were both checked against the source vault in SQL; they are not another demonstrated recipient credit. Neither record was changed here.

A bounded acknowledgment query returned no rows for the four supplied UETRs or four exact core-ledger TRNs. This identifies an unavailable linkage in that store at retrieval time. It does not establish the contents of every member/provider archive. The executing image/event/resync for the historical finality rows is still not pinned.

## What is not established

- A repository-wide census of every assignment of `bankConfirmed`, every equivalent flag and every consumer is not complete.
- The accounting-reference generation was removed. The actual producers of canonical Nostro/treasury/GL/subledger records, their journal/content evidence and full reconciliation/finality integration still require review. Prerequisite-field checks must not be represented as verification of every underlying posting.
- No production account availability/spendability query was independently verified.
- No historical flags, ledger entries, balances, routing configuration or trust controls were altered.
- Durable callback processing and concurrent/restart recovery are not demonstrated by same-process retries.

The verified source corrections are FIXED / TESTED. Historical transaction-specific root causality, broader finality ownership and deployed recovery remain NOT VERIFIED, rather than being inferred from a successful unit suite.
