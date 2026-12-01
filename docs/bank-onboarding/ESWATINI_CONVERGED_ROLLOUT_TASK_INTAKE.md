# Eswatini | Converged institutional rollout and task intake

**Reference:** KORENET-SZ-UNIFIED-TASK-INPUT-20261122  
**Jurisdiction:** Kingdom of Eswatini (SZ)  
**State:** REPOSITORY ARTIFACT / OFFLINE TASK INPUT — **not a deployment, bank acceptance, certification or task submission**  
**Companion PR:** #8459 — USETTL three-route preflight

## 1. What this work actually completes

The reusable input contract lives at
`config/onboarding/eswatini-task-input.v1.json`. Its generator is
`Scripts/eswatini_rollout_task_input.py`; its offline checks are in
`tests/test_eswatini_rollout_task_input.py`. It expands a single
canonical-institution input into **54 evidence-gated tasks** covering six
institution candidates and nine operational workstreams. The same manifest
emits **20 blocked USETTL route preflight inputs** (five candidates times
four routes). It excludes the central bank from settlement routing because a
regulatory observer pilot does not convey transactional authority.

This work does **not** instantiate cloud workloads, provision Azure, register
bank-owned nodes, promote an RTN, execute payments, post beneficiaries, issue
currency, create fiat claims or submit tasks to an external dispatcher. No
authentication tokens or bank secrets appear in the input.

## 2. Institution inventory (candidate, not regulator-certified)

| Input institution ID | Candidate institution | Existing repo evidence | Execution position |
|---|---|---|---|
| `SZ-CBE-SWAZSZMB` | Central Bank of Eswatini | `config/banks/cbe-eswatini.yaml`; `RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001` | Observer/interoperability pilot proposal only |
| `SZ-STANDARD-SBICSZMX` | Standard Bank Eswatini Limited | `config/banks/standard-bank-eswatini.yaml`; `RB-ONBOARD-SBICSZMX-001` | Pending implementation / shadow |
| `SZ-SBS-SBSWSZMB` | SBS Bank Eswatini | `config/banks/sbs-eswatini.yaml`; `RB-ACTIVATE-SBSWSZMB-001` | Shadow rollout request; independently verify current licence |
| `SZ-SWAZIBANK-SDSBSZMB` | Eswatini Development and Savings Bank (Swazi Bank) | `config/banks/sdsbszmb-swazi-bank.yaml`; `RB-ONBOARD-SDSBSZMB-001` | Pending implementation / shadow |
| `SZ-FNB-PENDING` | First National Bank Eswatini | Prior USETTL candidate onboarding documentation | Identity/BIC/profile resolution required |
| `SZ-NEDBANK-PENDING` | Nedbank Eswatini | Prior USETTL candidate onboarding documentation | Identity/BIC/profile resolution required |

A candidate's configured BIC, hosted YAML, synthetic internal vault balance or
bank-like edge endpoint is *not* an independent licence, mandate, available
balance or connected-bank capability. Verify all names and roles with the
competent Eswatini authorities and the institutions themselves. If a legal
entity or identity is not confirmed, do not provision it. Other institutions
can be added only after independent inventory/ownership verification.

## 3. The nine task workstreams

The manifest expands the following phases in dependency order for **each**
institution, without allowing one bank's verification to satisfy another's.

1. **IDENTITY:** licensed entity, role, bank owner, permitted purpose and canonical registry/Node Desk ID.
2. **PAIRING:** institution-signed pairing manifest, allowed functions, mTLS key/certificate custody and tested revocation.
3. **NODES:** bank workload/RTN, node/member-node, edge gateway, observer or SuperNode operator and hosting model, workload identity, health and image digests.
4. **DG_OBSERVERS:** data-governance workload, SQL Entra permissions, compliant observer scope, consent, records retention and segregation.
5. **MESH_FABRIC:** QGM/RTN relay, Service Bus delivery and replay, signed Fabric ingestion, nostros, ledger merge/sync, ULL and Ledger Truth/Finality evidence.
6. **USETTL:** approved route selection, independent preflight, duplicate protection, bank booking/reconciliation and ambiguous-outcome handling.
7. **KUSDV2:** *optional* bank-authorized DLT settlement asset, contract verification, accounting/reserves/liabilities, redemption funding, legal issuer and permitted payout; not automatic fiat.
8. **MQSGA:** compliance, AML/KYC/sanctions, Sentinel audit, negative permissions/replay tests, rollback and disaster recovery.
9. **ACCEPTANCE:** signed bank pilot result, regulator-required approval, authorized production change, independently sourced finality/beneficiary booking and customer-visibility evidence.

Every task starts `BLOCKED_EVIDENCE_REQUIRED` and `NOT_SUBMITTED`.
The designated role is an **owner role to appoint**, not a person who has
accepted assignment.

## 4. Task intake — concrete commands

Run from the repository root on the PR branch:

```sh
python Scripts/eswatini_rollout_task_input.py --emit summary
python Scripts/eswatini_rollout_task_input.py --emit tasks > eswatini-tasks-input.json
python Scripts/eswatini_rollout_task_input.py --emit route-inputs > eswatini-route-inputs.json
python Scripts/eswatini_rollout_task_input.py --emit tasks --institution SZ-SBS-SBSWSZMB
python -m unittest tests/test_eswatini_rollout_task_input.py
```

The emitted JSON is **an intake payload** only. An authenticated task
orchestrator must separately confirm its schema, sign/register the proposed
tasks, allocate owners, enforce idempotent IDs, and return a durable receipt
for each accepted task. The operator must never infer that exporting
`eswatini-tasks-input.json` dispatched anything. Do not add the external
task-dispatch adapter until the target task endpoint, authentication and
approval contract are actually verified.

A preflight input in `route-inputs` intentionally has
`{"institutionId": "...", "evidence": {}}`. To evaluate an individual
candidate, copy **only that nested input** to a local JSON file and call
`Scripts/usettl_route_preflight.py --runbook-id <one of the four route IDs>
--input <that JSON file>`. It must return `BLOCKED` until real references
are supplied. Even `REFERENCES_PRESENT` means **only reference structure
validated**, not approval or external authenticity.

## 5. USETTL settlement choice / failover policy

| Candidate | USETTL mode | Conditions |
|---|---|---|
| DLT broadcast | Correlated signed event + network inclusion | Authorized network, replay protection, finality and separate bank outcome evidence |
| DLT-native | Settlement of an approved ledger asset among approved members | Member authority, legal asset scope, explicit off-ledger treatment |
| Bank API/H2H | Bank-originated production bank instruction and evidence | Bank-approved authenticated channel, agreed scopes, real booking and reconciliation |
| KUSDv2 DLT variant | Optional fiat-backed or otherwise approved token settlement | Issuer, contract, network, liabilities, reserve backing, redemption and separate bank payout approval |

Switching routes is prohibited while the primary payment outcome remains
ambiguous. Transport ACK, DLT inclusion, ledger mirror and a bank's beneficiary
credit/available-funds confirmation are distinct facts. Never fabricate any.

**M1 is a monetary-aggregate classification, not an issuance licence.** An
M1-like token label or backing assertion does not authorize KoreNet or a
commercial bank to print, issue or redeem sovereign fiat. Central-bank
monetary operations require the competent central bank's statutory mandate
and separate authorizations. Central Bank of Eswatini is scoped to a
**proposed observer and sandbox interoperability role**, not assumed external
connectivity or approval.

## 6. Required production evidence before any operational activation

- Verify institution licence and legal authority, signed mandates and
  nominated bank-side security, operations and compliance owners.
- Verify per-institution manifest, exact registry identities, pinned code/image,
  namespace identity and mTLS/certificate/key-revocation behavior.
- Prove DG/observer isolation, statement provenance, ledger-pull and
  reconciliation, subscriptions, RTN gateway readiness and independent
  source→nostro→rail→destination evidence.
- Pass simulation plus governed pilot: denied scope, stale key, replay,
  duplicate request, out-of-order ACK, network partition, uncertain payment,
  rollback, DR, audit and separate bank booking/available-funds assertions.
- Capture signed pilot acceptance, MQSGA assurance, owner approval and
  rollback authority before considering `production_enabled=true`.

Use `rails-provisioning` under its existing PNR/RS256 owner gate for
eventual registry mutations; **never direct SQL**. No production-enabled
change is contained in this PR.

## 7. Current outstanding operational blockers

1. **Task intake is not submitted:** external orchestrator endpoint/schema,
   authority, credentials and dispatch receipt absent.
2. **External bank participation is not authenticated:** current licence,
   owners, bank-issued endpoints/certs and signed pairing/consent are required.
3. **Bank/edge execution not verified:** shadow namespace or runbook existing
   in the repo is not evidence of a live, bank-approved node.
4. **SuperNode/operator designation unresolved:** KoreNet-hosted nodes cannot
   be represented as bank-resident SuperNodes without independent proof.
5. **Ledger/bank finality not verified:** USETTL and token evidence must be
   connected to independently authenticated bank evidence before any claim of
   customer-visible available funds or redemption.

**Expected operator output:** a per-institution evidence/status matrix,
task-ingestion receipts, bank acceptance decisions, test results and rollback
references. Keep `BLOCKED` or `NOT_VERIFIED` where anything is missing.
