# Read-only settlement reconciliation: R45M and additional owner cases

## Status and scope

Investigation date: 2026-12-24. Source baseline: `49945da42ed` (refreshed `origin/main`). Remediation branch: `fix/settlement-lifecycle-evidence-remediation`.

**NOT VERIFIED:** An end-to-end beneficiary account credit and spendability conclusion is not yet supported for these cases. This is an interim evidence report, not a completed root-cause report. No transaction was replayed, submitted, settled, synchronized or altered during this investigation. Production records, balances and history were not changed.

Owner-specified execution model is USETTL + Universal Settlement. Internal ledger posting and bank posting are separate mandatory obligations. Stored legacy transport labels are observations to investigate, not instructions to route payments differently.

## Evidence sources and limitations

- `sql-mcp.sql_query`: parameterized, bounded SELECT-only queries. The endpoint identified itself as database `KoreNetProd`, server `korenet-sql-san-prod` (correlation `5bf770f4-d553-4bb3-80d7-a564ebda0209`). The query correlation identifies the retrieval; it is not an institutional bank attestation.
- `node-desk.nodedesk.crossing_status`: exact-reference reads for the ZAR 7,777,777.77 and R45M crossings.
- `node-desk.nodedesk.usettl_member`: configured Standard Bank member mapping, not an independent account statement.
- `corebanking-mcp.corebanking_getTransactionStatus`: exact-crossing R45M/R7 transaction-status reads, with returned posting identifiers matched to SQL. Artifact reads for both crossings returned HTTP 200 with empty lists; no statement or POP is inferred.
- Repository inspection, without executing operational resync, posting, payroll, settlement or bank-dispatch scripts.

Negative lookup results apply only to the queried stores, keys and retrieval time. They do not establish that a transaction does not exist elsewhere. Deployed source/image identity has not yet been pinned, so source findings are not automatically a proven cause of an individual production record.

## 1. R45M

Owner identifiers:

| Field | Value |
|---|---|
| Reference | `KRN-MC-20261221-R45M-001` |
| UETR | `ce575631-3439-4c9f-8999-c5cc255423e1` |
| Expected amount | ZAR 45,000,000 |
| Owner-reported status | `SETTLED_INTERNAL` |
| Owner-reported HTTP status | 200 |
| Owner-reported outstanding evidence | `CREDIT_EVIDENCE=PENDING` |

Observed `finality.payment_finality` row:

- KoreID: `ESC-SETTLE-0x396992512f439f0f5d1c8`.
- Amount/currency: `45000000.0000` / `ZAR`.
- State: `INTERBANK_SETTLED`; `interbank_settled=true`.
- `interbank_settlement_ref=NULL`; TRN is NULL on this row.
- `nostro_confirmed=false`, `gl_posted=false`, `subledger_posted=false`, `reconciled=false`.
- `economically_final=false`, `funds_visible_in_portal=false`, `client_can_withdraw=false`.
- Stored rail: `SWIFT`. This field alone does not prove transmission or require another rail.
- Settlement reference: `ESC-SETTLE-0x396992512f439f0f5d1c8103152fdcaa8496e94b`.

Transition observations:

- `NONE -> INITIATED` at `2026-12-24T00:13:38.609Z`, triggered by `RtnFinalityProjectionService`.
- Two `INITIATED -> INSTRUCTION_ACCEPTED` rows at `00:13:40.147Z` and `00:13:40.411Z`.
- Two `INSTRUCTION_ACCEPTED -> INTERBANK_SETTLED` rows at `00:13:41.258Z` and `00:13:41.606Z`.
- Reasons name `RTN:unknown`; queried transition fields show `validated=false` and NULL settlement artifact references/types.

**Interpretation:** The finality projection is present and stops before Nostro confirmation and downstream posting/reconciliation. Duplicate transition rows warrant concurrency/idempotency investigation; they are not evidence that the payment itself executed twice. The follow-up below establishes crossing/posting linkage; the deployed callback/resync execution that created the projection is still not pinned.

### Follow-up: exact crossing, TRN, posting receipts and correction scope

The exact-reference Node Desk read returned crossing `XNG-MY0S7PAM-F1B6313A`, `standardbank` -> `standardbank`, `unified` mode, amount ZAR 45,000,000, with the supplied UETR. It records `SETTLED` at `2026-12-23T23:54:54.258Z`, TRN `23122602/01140001-3489-7a11-6385-aac81d99bca7`, and atomic ID `ASTL-202612232355006673-e03f727e`.

Provenance envelope, verbatim:

```json
{"source":"LOCAL_IMPLEMENTATION","fabricated":false,"at":"2026-12-24T06:38:37.887Z"}
```

The bounded posting-history query returned five rows, all ZAR 45,000,000:

| Posting ID | Recorded time (UTC, 2026-12-23) | Type | Vault role | Reference |
|---|---|---|---|---|
| `POST-20261223235432-1E882843` | 23:54:32.249 | CREDIT | Source | `HYDRATE-AUTO-XNG-MY0S7PAM-F1B6313A` |
| `POST-20261223235507-580797F3` | 23:55:07.676 | DEBIT | Source | Owner payment reference |
| `POST-20261223235509-858FA2ED` | 23:55:09.876 | CREDIT | Recipient | Owner payment reference |
| `POST-20261223235721-ADBA9FDE` | 23:57:21.079 | CREDIT | Source | Owner payment reference |
| `POST-20261223235749-B30BF9DB` | 23:57:49.574 | DEBIT | Source | `REV-KRN-MC-20261221-R45M-001-ERRCREDIT` |

Vault roles were checked by equality to the original debit/credit vaults in SQL, not by suffix alone. The later extra credit and reversal belong to the source vault, not the recipient vault. These rows therefore do not establish a duplicate beneficiary credit. The annotation `HYDRATE-AUTO` is not an independently traced source-of-funds record. No opening balance or net available balance is inferred here.

The connector status returned HTTP 200, `postingState=POSTED`, and recipient credit `POST-20261223235509-858FA2ED`, with amount/currency matching the instruction. Its status response presents one posting, not the complete five-row history. The artifact lookup returned HTTP 200 with `artifacts=[]`. Account/vault identifiers are omitted.

**Verified linkage:** owner reference -> Node Desk crossing -> TRN/UETR/atomic ID -> original debit and recipient credit -> connector status receipt. **Remaining gap:** receipt/acknowledgment ingestion and finality/reconciliation correlation. No matching acknowledgment row was returned by the follow-up scoped lookup described below. The precise deployed event or resync responsible for the historical finality transitions remains unverified; no history was modified.

## 2. ZAR 7,777,777.77 to the owner's account

Owner identifiers:

| Field | Value |
|---|---|
| Reference | `NCD-SBZA-VOSTRO-BWMAIDEN-ZAR7777777-20261224-001` |
| UETR | `658b83aa-5d2b-4b58-88cd-efd1c6282e71` |
| TRN | `24122602/01140001-348e-d587-c259-cb80262d2f1a` |
| Debit posting | `POST-20261224012309-E3B50AA6` |
| Credit posting | `POST-20261224012312-81FB9A36` |

The exact-reference Node Desk lookup returned:

- Crossing `XNG-MY0VNHO3-E0FE20E0`, amount `7777777.77`, currency `ZAR`.
- From/to member: `standardbank`; mode `unified`; stored rail `internal`.
- State `SETTLED`, timestamp `2026-12-24T01:23:05.071Z`.
- Supplied TRN matches; linked at `2026-12-24T01:31:03.557Z`.
- Supplied escrow UETR matches; atomic ID `ASTL-202612240132003992-d41e1cf6`.
- Existing record annotations include `coreLedgerRepair=coreledger-redrive` and `escrowBridgeRepair=trn-503-era-redrive`. These annotations predate this investigation; no redrive was performed here.

Provenance envelope, verbatim:

```json
{"source":"LOCAL_IMPLEMENTATION","fabricated":false,"at":"2026-12-24T05:00:16.473Z"}
```

SQL posting evidence:

| Posting | Type | Amount | Currency | PostedAtUtc | PostedBy | Admissibility |
|---|---|---:|---|---|---|---|
| `POST-20261224012309-E3B50AA6` | DEBIT | 7777777.77000000 | ZAR | `2026-12-24T01:23:09.783Z` | `bank-core-gateway` | `ADMISSIBLE` |
| `POST-20261224012312-81FB9A36` | CREDIT | 7777777.77000000 | ZAR | `2026-12-24T01:23:12.022Z` | `bank-core-gateway` | `ADMISSIBLE` |

Both `posting_core.vault_postings` rows have transaction ID `XNG-MY0VNHO3-E0FE20E0` and the exact owner-supplied reference. Amounts match exactly as database decimals.

The connector transaction-status read returned HTTP 200 and `postingState=POSTED`, with credit posting `POST-20261224012312-81FB9A36`, amount `7777777.77`, currency `ZAR`, and the configured beneficiary vault mapping. Retrieval correlation: `7268d08b-462c-4e73-9257-98d31594df50`. Full account and vault identifiers are intentionally omitted from this report.

**Verified record linkage:** Node Desk reference -> crossing -> supplied TRN/UETR -> both posting rows -> connector credit-status receipt.

**Still required:** Independently establish bank-account visibility/spendability and the escrow/atomic result associated with the crossing. A matching finality row was not returned for this UETR in the bounded query. Do not interpret that projection gap as proof that the posting did not occur.

The member registry identifies `postingContract=core-banking-posting`, connector `standardbank`, a KoreNet APIM endpoint, and account-vault mappings. This is configuration evidence. Its provenance envelope, verbatim:

```json
{"source":"LOCAL_IMPLEMENTATION","fabricated":false,"at":"2026-12-24T05:01:54.840Z"}
```

## 3. SMBC Japan: Marine Foundation leg

| Identifier | Value |
|---|---|
| Owner-confirmed amount | USD 100,000,000,000,000 |
| UETR | `8971aeac-d2ee-41e1-b797-7b2a019286ae` |
| Core-ledger TRN | `24122602/01140001-3486-4f3c-8290-aad0fcbacd53` |
| Bank instruction KoreID | `24122603/01140001-3485-b083-14aa-9cc3da4ddee1` |
| Atomic ID | `ASTL-202612240131175097-830ec503` |

Matched finality KoreID: `ESC-SETTLE-0x00093f795fc278e2f612d`. Settlement reference: `ESC-SETTLE-0x00093f795fc278e2f612dce103009bdedb0ede5d`.

Amount/currency match `100000000000000.0000` / `USD`. State is `INTERBANK_SETTLED`; no interbank settlement reference; Nostro, GL, subledger and reconciliation flags are false; economic finality, portal visibility and withdrawal flags are false. TRN is NULL on this finality row. Stored rail is `SWIFT`, not independently established transport evidence.

Observed transition times: initiation `2026-12-24T01:51:06.378Z`, acceptance `01:51:08.003Z`, interbank projection `01:51:09.110Z`. Initiation names `RtnFinalityProjectionService`; subsequent reasons name `RTN:unknown`; queried validation is false and settlement artifact refs/types are NULL.

## 4. SMBC Japan: Koichi Tsuda leg

| Identifier | Value |
|---|---|
| Owner-confirmed amount | USD 100,000,000,000,000 |
| UETR | `b9770aec-182f-4642-8837-bc8580ecca0a` |
| Core-ledger TRN | `24122602/01140001-3481-5edd-066a-6904e28a4a46` |
| Bank instruction KoreID | `24122603/01140001-3489-5bfa-95ac-8834eb8b9910` |
| Atomic ID | `ASTL-202612240132003707-4cc35cf3` |

Matched finality KoreID: `ESC-SETTLE-0x683354564b0fd2244e22d`. Settlement reference: `ESC-SETTLE-0x683354564b0fd2244e22d61a8216c8ed978ea6aa`.

Amount/currency match `100000000000000.0000` / `USD`. Finality flags and missing reference/TRN have the same values as the Marine Foundation leg above.

Observed transition times: initiation `2026-12-24T01:51:10.874Z`, acceptance `01:51:12.203Z`, interbank projection `01:51:13.301Z`. Initiation names `RtnFinalityProjectionService`; subsequent reasons name `RTN:unknown`; queried validation is false and settlement artifact refs/types are NULL.

The two legs have distinct UETRs and finality rows. Their abbreviated escrow/hold/portal references remain partial hints, not exact correlations. Atomic result reads and original instruction authorization linkage remain pending for both.

## Query evidence index

| Correlation | Evidence |
|---|---|
| `465e24c8-f218-4942-9588-47e769c11996` | Three matching finality rows and downstream flags |
| `563efc1d-60fb-4d2a-a32a-fe06b5d54462` | Eleven matching finality transition rows |
| `18bf5fd6-a6b5-4365-86eb-dbed8483647a` | Exact two posting IDs and crossing/reference/amount linkage |
| `c99fed07-3085-42e5-b4af-f49fa4c34457` | Posting issuer, timestamps and admissibility |
| `f07a9b0e-8d06-47f1-a958-eccc6ca17e2a` | No matching UETRs in queried `settlement.bank_acknowledgements` |
| `21afd382-a5ae-4526-a463-15d915ab4c72` | No exact matching UETRs or supplied instruction/TRN keys in queried core-ledger dispatch table |
| `03dfe94a-de3d-44f8-829a-a20d08a6f6fd` | No exact matching supplied keys in queried `payments.payment_instructions` |

Other bounded negative lookups covered `persistence.transactions`, `fabric.settlement_transactions`, `settlement.payment`, both `api`/`escrow` EscrowSettlements stores, and both `dbo`/`fabric` TreasuryTransfers stores. These did not yield matching supplied identifiers.

## Source findings to test, not transaction-specific causal conclusions

- Baseline `PaymentFinality.Module/Services/RtnFinalityProjectionService.cs` advanced posting acceptance toward `INTERBANK_SETTLED`, defaulted unknown/missing transport and could classify credit without authority assessment. Those paths are now corrected and synthetically tested in the remediation branch. Primary Universal Settlement tracking also now records explicit USETTL and preserves a legacy declared label only as metadata. The source deployed for the historical rows has not been pinned, so this is not a proven transaction-specific cause. The downstream accounting/finality walk still requires further receipt-by-receipt review.
- `Tools/finality-resync/Program.cs` and `KoreNet.API/Workers/FinalityAnchorResyncWorker.cs` can project stored internal statuses. These programs were inspected, never run.
- `services/bank-core-gateway/gateway/app.py` writes to the KoreNet posting backend. Baseline execute responses explicitly classify this store as `CONNECTOR_LEDGER_ONLY`. Its status response lacked that provenance in the inspected baseline; the remediation adds it, without changing historical records.
- The source-level ledger-sync fixed-success defect has not been causally linked to these four cases.

## Follow-up retrieval index and bounded negative results

| Correlation | Read-only result |
|---|---|
| `008b6d9e-f83a-428f-96c1-2e8f0e0f9e06` | R45M connector POSTED receipt and original recipient credit ID |
| `1293d42f-c023-4e57-ac62-87cba447a691` | Five R45M posting rows, issuer/admissibility and references |
| `194f13d3-c173-445c-919c-2bc84affd684` | Exact source/recipient vault-role equality checks, without exposing account identifiers |
| `cb2b32db-e4a8-4a09-bba8-f0a003d37d88` | R45M connector artifact list empty, HTTP 200 |
| `cb75ec53-ea4f-4575-97a0-82975b2bdc5d` | R7 connector artifact list empty, HTTP 200 |
| `56f6460e-b97d-43de-b234-77e1bdc302df` | No acknowledgment rows for the four UETRs or four exact core-ledger TRNs in the queried acknowledgment columns |
| `a32afc56-f09a-447c-a29d-7cad8b8516ea` | No exact ASTL IDs/UETR correlations in `dbo.AtomicSwapRecords` |

The atomic-store negative result applies to that swap table only: it does not establish the outcome of the separate ASTL execution service. Tool discovery exposed document/swap reads but no general ASTL transaction-status method; no execute, retry, remediation, settlement or document-generation tool was used to work around that missing read surface.

## Next evidence needed

1. Pin deployed image/source and identify the event or operational resync responsible for each observed projection.
2. Resolve original authorized instructions, treasury holds and escrow/atomic outcomes using exact IDs and approved read-only surfaces.
3. Obtain receiving-bank posting/availability evidence under the configured USETTL member contract, preserving issuer and account scope.
4. Reconcile evidence and projections additively. Do not replay, repair or overwrite transaction history as part of this read-only investigation.
