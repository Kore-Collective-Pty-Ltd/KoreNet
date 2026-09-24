# FNB bank-rail Agent.Node integration

FNB as a first-class member of the KoreNet bank-rail Agent.Node fleet: a
KoreNet-side node, a bank-facing node, an append-only shadow ledger, a
Service Bus backbone, and a readiness state that is **measured, never asserted**.

- **Environment:** production
- **Cluster:** `aks-korenet-banks-southafricanorth`, namespace `korenet`
- **Historical readiness snapshot:** `ENDPOINT_PENDING`; not a current bank-authentication measurement. See section 16 for the 2026-09-19 implementation verification.

---

## 1. Why the SA cluster

SA bank gateways admit on **source geography**. The same request that reaches the
real FNB backend from the SA cluster returns nothing at all from the eastus
clusters. Readiness measured from eastus therefore describes the wrong network
path, and has previously produced false "FNB is unreachable" conclusions.

Both nodes are deployed to `aks-korenet-banks-southafricanorth` for that reason.
The node's `deployment` readiness check refuses to pass when it is not running
in-cluster, so an ad-hoc probe from a laptop cannot be mistaken for the
deployed node's view.

## 2. What the "bank-facing node" is — and is not

`services/fnb-bank-node` is **KoreNet software on KoreNet infrastructure**. FNB
does not host KoreNet code, and nothing in this integration should be read as
evidence that it does. A bank integration in practice consists of:

| Part | Implemented by |
|---|---|
| Outbound peer descriptor — the bank's coordinates, protocol, credential references | `services/fnb-bank-node/peer.py` |
| Inbound terminator — the endpoint FNB calls back into, authenticating the caller | `services/fnb-bank-node/app.py` |
| Observation, canonicalisation, shadow ledger, event publication | `services/fnb-agent-node` |

"Bank-facing" describes which side of the channel it terminates, not who owns it.

## 3. Topology

```
FNB (api.fnb.co.za / api.p.fnb.co.za)
  │  TLS 1.3, OAuth2 client credentials
  │  (mTLS NOT requested by FNB on any probed endpoint — measured, see §6)
  ▼
services/fnb-bank-node        ← inbound terminator, HMAC-SHA256 verified
  │  HTTP (in-cluster, synchronous — validation must be immediate)
  ▼
services/fnb-agent-node       ← canonicalise → deterministic idempotency key
  │                              → APPEND-ONLY shadow ledger write
  │
  ├─► railsync.bank_shadow_ledger   (korenet_fabric)
  │
  └─► Azure Service Bus  (korenet-servicebus)
         ├─► ledger-events              → ledger sync worker → primary ledger
         ├─► korenet-settlement-events  → reconciliation → UAL/ULL
         ├─► sentinel-events            → Sentinel
         ├─► korenet-audit-events       → audit trail
         └─► korenet-*-errors           → error routing
```

Nothing downstream is called directly. The node publishes and the bus fans out.
Synchronous HTTP is retained only where the caller genuinely needs an immediate
answer: health, readiness, handshake, and inbound validation.

### Service Bus: no per-bank topic sprawl

Routing is by `eventType` + `bankId` on **existing** `korenet-servicebus` topics,
not a new `fnb.*` topic set. The estate carries 167 bank profiles; a seven-topic
set per bank would be over a thousand entities to provision, secure and monitor.
Subscription filters already express the same routing.

| Event | Topic |
|---|---|
| `AgentHeartbeat` | `sentinel-events` |
| `AgentReadiness` | `korenet-fleet-events` |
| `LedgerTransactionObserved` | `rail-events` |
| `LedgerTransactionCanonicalized`, `...Synced` | `ledger-events` |
| `LedgerTransactionReconciled` | `korenet-settlement-events` |
| `LedgerSyncFailed`, `LedgerReconciliationMismatch` | `korenet-settlement-errors` |
| `VaultBindingChanged` | `korenet-audit-events` |
| `CertificateStatusChanged` | `korenet-infrastructure-errors` |

### Subscription

`ledger-events` → `fnb-ledger-sync`, SQL filter `bankId = 'FNB'`, lock `PT1M`,
max delivery 5 (matching the worker's poison threshold), TTL `P7D`,
dead-lettering on expiry and on filter-evaluation exception.

**Broker duplicate detection is not available.** `ledger-events` has
`requiresDuplicateDetection=false`, and that flag can only be set at topic
creation — enabling it would mean recreating a topic that four other
subscriptions already consume. `message_id` is still set to the idempotency key
so a redelivery is traceable, but correctness does not depend on it.
Deduplication is enforced in the **database**: the UNIQUE `idempotency_key` on
`railsync.bank_shadow_ledger` and the partial unique index
`bank_ledger_sync_single_posting_uq`. That is the stronger guarantee, since it
survives broker reconfiguration and replay.

## 4. Readiness

Fifteen states, derived from measured checks by a pure function
(`services/fnb-agent-node/states.py`). There is no setter and no override.

The states form a ladder; the reported state is the highest rung whose entire
prefix is satisfied. A green Service Bus check cannot mask a missing credential,
because `SERVICEBUS_READY` sits above `CREDENTIAL_PENDING` on the same ladder.

Three properties are enforced by tests:

- **An unevaluated check is never a pass.** Absent ≡ UNKNOWN ≡ not satisfied. A
  probe that silently failed to run cannot become a green report.
- **`production_enabled` can only withhold, never grant.** A node whose checks
  all pass but which has not been activated reports `SYNC_READY` — the truthful
  "everything works, awaiting go-live" position.
- **Any failing check makes `PRODUCTION_READY` unreachable.**

`/health/ready` (Kubernetes) evaluates local wiring only. Network probing lives
on `/readiness`, so an FNB outage cannot roll every replica out of service and
the bank gateway is not hit once per probe period per pod.

## 5. READINESS_ONLY probing

Every outbound call passes `probe.assert_probe_safe`, which is an interlock, not
a convention:

- Only `GET` / `HEAD` / `OPTIONS` leave the module.
- Any path containing `payment`, `transfer`, `initiate`, `execute`, `release`,
  `post`, `settle`, `debit`, `credit`, `reverse`, … is refused **before a socket
  opens**.
- There is no request-body parameter anywhere in the module's public surface, so
  a payment instruction cannot be expressed even by mistake.

A refusal raises. It never degrades to "skip and continue" — a silently skipped
safety check is indistinguishable from a passed one.

The probe also **does not authenticate**. Token exchange against a production
bank gateway with unverified credentials risks lockout, and a token is not
required to establish readiness of anything else. Authentication belongs to
activation (§8), behind the approval gate.

## 6. Measured FNB reachability (2026-09-14, from the SA cluster)

| Target | DNS | TCP | TLS | Certificate | mTLS required? | HTTP |
|---|---|---|---|---|---|---|
| `api.fnb.co.za` (prod) | 196.11.125.178 | open, 50ms | TLS 1.3 | `O=FirstRand Bank Limited`, Entrust OV — **expires 2026-10-12 (28d)** | **No** | **connection closed, no response** |
| `api.fnbconnect.co.za` | 66.22.50.4 | open, 39ms | TLS 1.3 | Sectigo OV, 186d | **No** | **503** — origin not routing |
| `api.p.fnb.co.za/apigateway` (QA) | 196.11.129.137 | open, 14ms | TLS 1.3 | `CN=*.p.fnb.co.za`, 73d | **No** | **401** — gateway reachable, routing to `apigateway.p.onlineapps.fnbsp.co.za`, auth simply not presented |

Two findings that change the standing diagnosis:

1. **Source geography does not fix production.** Running from the SA egress
   makes QA answer `401` (a working rail), but `api.fnb.co.za` still closes the
   connection without an HTTP response. Production is a separate gateway that
   requires explicit onboarding, not merely a ZA source address.
2. **FNB does not request a client certificate on any probed endpoint.** All
   three completed an anonymous TLS handshake. `EnsureTransportSecurityConfigured`
   in `KoreNet.API` demands a client certificate *or* an allowlisted AP/ASN — but
   the server never sends a CertificateRequest, so obtaining a PKCS#12 alone will
   not open production. The blocker is bank-side admission.

## 7. Shadow ledger and idempotency

`railsync.bank_shadow_ledger` mirrors the **bank's** book. It is never a source
of balance truth for KoreNet, and observing an event never creates a ledger
entry — a bank message is evidence that something happened at the bank, not
authority to post.

The idempotency key is derived from identifiers **the bank owns**:

1. UETR (validated as a real UUIDv4 — a hand-typed sequential value is rejected
   as an identity basis, recorded as stated, and the key falls back)
2. bank transaction id + account + value date + amount + currency + direction
3. end-to-end id + the same

Nothing is invented. An event carrying no usable identifier is **quarantined**,
not assigned a random id that would let the same payment post twice.

Amounts are normalised to a fixed 6-decimal string, so `1000` and `1000.00` key
identically and no float rounding enters an identifier. More than 6 decimal
places raises rather than rounds.

### Guards proven to enforce (not merely declared)

`Scripts/verify_bank_rail_guards.py` exercises each guard against the live schema
inside a rolled-back transaction:

| Guard | Result |
|---|---|
| Duplicate idempotency key | rejected (unique constraint) |
| `DELETE` from the shadow ledger | rejected (append-only trigger) |
| Rewriting `amount` on an observation | rejected (immutable-observation trigger) |
| Advancing `ledger_state` (derived projection) | allowed |
| Two `POSTED` rows for one bank event | rejected (single-posting unique index) |
| Reconciliation verdict `FORCED_MATCH` | rejected (check constraint) |
| Vault permission `ADMIN_EVERYTHING` | rejected (check constraint) |

The duplicate-posting guarantee is a **database** unique index, independent of
application logic.

## 8. Pipeline terminus — the sync / reconciliation worker

`services/fnb-agent-node/sync_worker.py`, deployed as `fnb-ledger-sync-worker`
(single replica, `Recreate` strategy — a second consumer only adds peek-lock
contention on the same subscription).

It consumes `ledger-events`/`fnb-ledger-sync` in peek-lock mode, compares each
observation against the primary ledger, records a verdict in
`railsync.bank_reconciliation`, and emits `LedgerTransactionReconciled` or
`LedgerReconciliationMismatch`.

**It has no posting authority.** The vault binding grants `READ_LEDGER`,
`READ_BALANCE`, `RECONCILE` and `PUBLISH_LEDGER_EVENT` — deliberately not
`REQUEST_POSTING` or `REQUEST_SETTLEMENT`. A worker that could post autonomously
would make a bank message sufficient authority to move KoreNet's book. A test
asserts `POSTED` is unreachable on every code path.

### Peek-lock settlement

Every message is settled exactly once. There is no fall-through branch, because
an expired lock silently returns the message to the queue — indistinguishable
from successful processing.

| Condition | Settlement |
|---|---|
| Reconciled (any verdict) | `complete` |
| Schema violation / tampered payload | `dead-letter` — redelivery cannot fix it |
| Incomplete payload | `dead-letter` |
| Primary ledger unavailable | `abandon` — transient, must not destroy the event |
| Verdict could not be persisted | `abandon` |
| Delivery count > 5 | `dead-letter` as poison |

The worker's poison threshold (5) matches the subscription's `maxDeliveryCount`,
asserted by a test — if it exceeded it, the broker would dead-letter first and
the worker's own poison handling would never run.

### Idle rather than crash-looping

With dependencies unprovisioned the worker stays **Running**, consumes nothing,
and logs `FNB_SYNC_WORKER_IDLE` naming each gap. A CrashLoopBackOff would make
"the datastore has not been provisioned yet" look identical to "the worker is
broken", and would hide the log line that distinguishes them.

## 9. Vault binding

`FNB-ZAR-VAULT-TREASURY-627921` — ZAR, `TIER_A`, paired to FNB account
`63193789155` in `BankAccountPairings`. Registered in
`railsync.bank_vault_binding` with `READ_LEDGER`, `READ_BALANCE`, `RECONCILE`,
`PUBLISH_LEDGER_EVENT` — no posting or settlement authority.

The identifier is held in Key Vault `koreconfigsa/FNB-VAULT-REFERENCE` (the
activation path the SPC reads) and projected to the node via the
`fnb-agent-node-secrets` Secret.

### The balance is an attribution, not funds

That vault carries an asserted balance of **ZAR 25,000,000,000**. It is not
money. No FNB rail authenticates, there is no bank statement table in
`korenet_fabric`, and nothing in this vault has ever been reconciled against a
bank. `verify_vault` therefore resolves identity, currency, lock state and
compliance tier — and deliberately does **not** return the balance, so no
readiness surface can be read as a funds assertion.

### Resolution is verified, not assumed

`probe_vault` requires three facts: the reference is configured, the grant is
least-privilege, **and** the id resolves in `public."Vaults"`. Checking only that
a string is set would pass on a typo or a retired id — the orphan-reference class
that once left 83 account references pointing at vaults present in neither store.

A quarantined currency (`XXX`) is refused: 69 vaults were imported currency-
quarantined, and binding a rail to one would attribute ZAR movement to a vault
whose denomination nobody has established.

Resolution reads `public."Vaults"` only. The lowercase `public.vaults` twin is a
stale abandoned mirror whose balances diverge from canonical by hundreds of
millions.

## 10. Database access — least privilege, enforced

The node connects as `fnb_agent_node`, not as an admin. Provisioned by
`Scripts/provision_fnb_agent_pg_role.py`; the connection string lives in
`koreconfigsa/FNB-AGENT-PG-CONNECTION-STRING` and the password was generated,
written straight to Key Vault, and never printed.

| Object | Grant |
|---|---|
| `public."Vaults"`, `"VaultBalances"`, `"ShadowLedgerEntries"` | `SELECT` |
| `railsync.bank_shadow_ledger` | `SELECT`, `INSERT` |
| `railsync.bank_shadow_ledger` (4 projection columns only) | `UPDATE` |
| `railsync.bank_ledger_sync`, `bank_reconciliation`, `bank_node_readiness` | `SELECT`, `INSERT` |
| `railsync.bank_agent_node` | `SELECT`, `INSERT`, `UPDATE` |
| `railsync.bank_vault_binding` | `SELECT` |

No `DELETE`, no `TRUNCATE`, no DDL, and no access of any kind to the payment,
settlement or treasury tables.

The **column-level** `UPDATE` grant is the important part: the role can advance
`ledger_state`, `reconciliation_state`, `processing_attempts` and
`servicebus_message_id`, and cannot touch an amount, currency, identifier or
hash — even if the append-only trigger were dropped. Defence in depth, not
duplication of the trigger.

The script proves the boundary rather than asserting it, and refuses to write
the credential to Key Vault if any check disagrees:

| Attempted | Result |
|---|---|
| `DELETE FROM bank_shadow_ledger` | denied |
| `UPDATE bank_shadow_ledger SET amount` | denied |
| `UPDATE bank_shadow_ledger SET uetr` | denied |
| `INSERT INTO "Vaults"` | denied |
| `UPDATE "VaultBalances"` | denied |
| `INSERT INTO "ShadowLedgerEntries"` | denied |
| `DELETE FROM bank_vault_binding` | denied |
| `CREATE TABLE` | denied |
| `DROP TRIGGER bank_shadow_ledger_no_delete` | denied |
| read vaults / read shadow ledger / advance projection column | allowed |

It also asserts the role has no `SUPERUSER`, `CREATEDB`, `CREATEROLE` or
`BYPASSRLS` attribute, so a future edit that escalates it fails the run instead
of shipping an over-privileged credential.

## 11. Probe depth — why the kubelet probe is shallow

`/health/ready` (kubelet) is **shallow**: configuration only, no dependency I/O.
`/readiness` is **deep**: it opens the Service Bus AMQP link and queries the
database.

This is not a style preference. When the datastore was first wired, the deep
evaluation on every kubelet cycle pushed `/health/ready` past its 10s timeout —
the deployment could not roll, because pod readiness had become a function of
Service Bus and PostgreSQL latency. A slow dependency would have taken every
replica out of service.

Shallow results are labelled `READINESS_ONLY_SHALLOW` and say "not verified",
and only a deep evaluation may populate the cached report `/metrics` reads —
otherwise the frequent shallow probe would overwrite a deep result and report
unverified dependencies as healthy. Shallow never papers over an *absent*
dependency; it only skips verifying a *present* one.

## 12. Activation — no source change required

When FNB issues production credentials:

1. Write them into Key Vault `koreconfigsa` under the names in
   `services/fnb-agent-node/k8s-secretproviderclass.yaml`.
2. `kubectl apply -f k8s-secretproviderclass.yaml`, add the CSI volume to the
   Deployment, and restart.
   **CSI gotcha:** the synced Secret does **not** refresh on `rollout restart`
   (rotation is disabled on these clusters). After changing a Key Vault value you
   must `kubectl delete secret fnb-agent-node-secrets` first, or the pod keeps
   serving the stale value.
3. Run `/readiness` and confirm the state advances on measured evidence.
4. Flip `FNB_PRODUCTION_ENABLED=true` in the `fnb-agent-node-config` ConfigMap.

Step 4 cannot establish bank posting, settlement, availability, or spendability.
It only permits the readiness evaluator to report production readiness when all
required checks actually pass. Candidate code, deployment prerequisites and
bank-side evidence must be verified separately; see section 16.

The CI pipeline **fails** if a fresh deployment reports `PRODUCTION_READY`,
because that would mean the activation gate was bypassed.

## 13. Secrets

Credential values exist only in Azure Key Vault, projected at runtime. The code
carries references (object names) and non-reversible 12-char SHA-256 fingerprints
for evidence. Fingerprints exist so two secrets can be compared for *equality*
without disclosure — which is how the node detects the placeholder state where
`FNB-CLIENT-ID` and `FNB-CLIENT-SECRET` held byte-identical values while every
surface reported the rail as "configured".

`schemas.build_event` refuses to publish any payload containing a secret-shaped
key, recursively. An event is broadcast, archived and often replayed; a secret
that reaches the bus is a secret that has leaked.

## 14. Failure behaviour

| Condition | Behaviour |
|---|---|
| Credentials absent/expired | `CREDENTIAL_PENDING` / `AUTH_PENDING`. The node is **not** deleted. |
| Shadow-ledger datastore down | Ingestion **refused with 503 and "the event was NOT stored"**. Never a 202 for an event that was dropped. |
| Service Bus down | Event is durably stored as `CANONICALIZED` and recovered by replay. Publication failure raises; it is never swallowed. |
| Agent.Node unreachable from bank-node | 503 with an explicit "not stored — please retry", so FNB redelivers. |
| Bank restates one identifier with different content | **409**, recorded as `REFERENCE_MISMATCH`, alerted CRITICAL. Never silently absorbed. |
| Reconciliation mismatch | Reported as its own class. There is no branch that resolves a difference to `MATCHED`, and no tolerance band on amount or currency. |

## 15. Historical production dependencies

These are the earlier bank-side and infrastructure findings, not refreshed
credential or endpoint measurements. Section 16 records current verification
limits and the remaining implementation work.

| # | Dependency | Owner | Blocks |
|---|---|---|---|
| 1 | FNB production endpoint coordinates for this channel | FNB | `ENDPOINT_PENDING` → everything |
| 2 | FNB production OAuth credentials (current Key Vault values are placeholders — id ≡ secret) | FNB | `CREDENTIAL_PENDING` |
| 3 | Origin admission for `api.fnb.co.za` (connection closed even from ZA egress) | FNB | production reachability |
| 4 | FNB inbound callback secret + registered callback URL | FNB | inbound channel stays closed |
| 5 | `api.fnb.co.za` server certificate expires **2026-10-12** | FNB | scheduled outage if unrenewed |
| 6 | Refreshed FNB QA plan (existing plan expired 2026-09-11) | FNB | `fnb-qa-harness` readiness |

These historical checks do not establish that every KoreNet-side requirement
passes today. In particular, they do not prove canonical account resolution,
current worker deployment, four-column reconciliation, or bank settlement.

### Closed

- **Workload identity** — `id-fnb-agent-node`
  (`91c76eab-f657-4478-9848-6113d56e56c4`) federated to
  `system:serviceaccount:korenet:fnb-agent-node`. Holds **Data Sender** at
  namespace scope and **Data Receiver** on the `fnb-ledger-sync` subscription
  only — the worker can read its own queue and nothing else.
  `serviceBus` and `monitoring` PASS; the sync worker is consuming.

  The ServiceAccount binding lives in `k8s.yaml`, **not** a separate overlay. A
  second file defining the same ServiceAccount without the annotation strips it
  depending on apply order, which is how this binding was lost once already:
  `kubectl apply -f overlay.yaml -f k8s.yaml` silently reverted it and produced
  `ValueError: Workload identity was selected but no client ID was provided`.

- **PostgreSQL access** — `fnb_agent_node` role provisioned with the
  least-privilege grant in §10; connection string in
  `koreconfigsa/FNB-AGENT-PG-CONNECTION-STRING` and projected to the cluster.
  `vault`, `primaryLedger`, `shadowLedger`, `ledgerSync`, `reconciliation` and
  `audit` all PASS, and readiness snapshots persist to
  `railsync.bank_node_readiness`.
- **Vault binding** — `FNB-ZAR-VAULT-TREASURY-627921` resolves in the canonical
  store (§9).

**The public egress IP to give FNB for allowlisting is the SA cluster's outbound
SNAT address.** Do not send the self-minted AP-number document — it claims an
ASN and prefix that RDAP shows belong to a Ugandan university, and a bank
verifies that in about thirty seconds.

## 16. OMEGAFINAL implementation checkpoint (2026-09-19)

### Scope and data examined

This is a bounded brownfield reconciliation improvement, not completion of the
full OMEGAFINAL lifecycle. Sources inspected include the existing
[reader and worker](../../services/fnb-agent-node/sync_worker.py),
[shadow reconciliation](../../services/fnb-agent-node/shadow_ledger.py),
[canonical ledger model](../../KoreNet.Ledger.Core/Domain/LedgerEntry.cs),
[linked-account model](../../Fabric.Data/Entities/LinkedBankAccountEntity.cs),
[Fabric account store](../../Fabric.Data/Repositories/Impl/LinkedBankAccountStore.cs)
and [rail-sync migration](../../Fabric.Data/Migrations/20260914000001_AddBankRailAgentNode.sql).

The follow-up also traced the existing internal
[ledger account entity](../../src/KoreNet.Data/Entities/LedgerAccountEntity.cs)
and [account configuration](../../src/KoreNet.Data/Configuration/LedgerAccountConfiguration.cs).
Its `Id` and `AccountId` are distinct keys. No inspected contract establishes
which key a canonical `TargetAccountId` references or links that internal
account to an external bank link and tenant. The external-link check below
must not be described as resolved KoreAccount or tenant ownership.

Read-only production metadata verification (correlation
`6d8602a9-bd5b-4b1d-adad-f6b610c3a4d9`) confirmed the queried database was
`korenet_fabric`. Both `information_schema.columns` and a separate
`to_regclass`/`pg_constraint` check were used; the column result was not truncated.
The exact relations `ledger."LedgerAccounts"`, `public."LedgerAccounts"` and
`public."KoreAccounts"` did not resolve in that database. The existing
`LedgerEntries`, `linked_bank_accounts` and `BankAccountPairings` resolved,
but their declared foreign keys did not establish the internal-account/tenant
mapping. This is not an estate-wide claim: another database or service may own
the internal registry. No financial rows, balances or credentials were returned,
and no database state changed.

A separate direct TLS-validated connection then confirmed
`current_database() = korenet_ledger` and `transaction_read_only = on`.
`ledger."LedgerAccounts"`, `public."LedgerAccounts"` and
`ledger."LedgerEntries"` did not resolve there either; its visible
`public."LedgerEntries"` is the distinct ledger-core relation. This check used
only metadata, rolled back, and closed the connection. It does not establish
absence in any database other than these two inspected databases.

### Data limitations and quality issues

No production balances, bank statements, credentials, opening positions or
Genesis attestations were retrieved. The existing canonical model documents
`TargetAccountId` as an account/vault ID and does not expose dedicated
`KoreAccountId` or `TenantId` fields. A linked-bank-account ID is not evidence of
a separate KoreAccount relationship. No historical financial rows were rewritten.

### Verified findings

The existing reconciliation function could return `MATCHED` with missing or
conflicting identity; three regression cases reproduced that behavior before
the repair. The candidate now:

- Resolves UETR, then CorrelationId, then ExternalReference. Zero matches permit
  fallback; multiple matches stop resolution. A stronger identifier absent from
  the selected row is distinct from a contradictory populated identifier.
- Requires shared canonical identity and rejects identifier conflicts. Amount,
  currency, bank transaction ID and date cannot substitute for that identity.
- Requires the selected target account to equal `linked_bank_accounts.id`, with
  owner and destination vault checked independently. The previous vault-ID
  shortcut is removed. Measured blast radius of that tightening is **zero**:
  see the population counts below.
- Rejects envelope/payload bank and environment mismatches before ledger lookup.
- Records matched observations in `bank_reconciliation` without generating a
  `POSTED` or `ALREADY_POSTED` sync outcome. Reconciliation events retain
  `posted=false`; no canonical ledger mutation or bank instruction is added.
  Suppressing that sync attempt had made the existing posting-authority guard
  vacuous, because `all(...)` over an empty attempt list passes while asserting
  nothing. The guard now pins the expected attempt count and outcome per verdict.
  Injecting a `POSTED` outcome on the matched path fails all four of its cases,
  so it is evidence rather than a test that merely cannot fail.
- Checks every destination query dependency, including `binding.vault_id`, in
  the read-only readiness probe. Failures identify the relation and exception
  type without exposing raw database errors. The
  [executor prerequisite verifier](../../Tools/runbook-executor/src/fnbSyncPrerequisites.ts)
  also checks schema/column read access for the vault and binding relations.
  The approved mutation batch, grants and its SHA-256 remain unchanged.

Confidence is high for these source/test results, limited to this worker.
This does not validate every ledger, tenant boundary, adapter or runtime path.

### Event routing and declared-filter drift

Read-only enumeration of the live `korenet-servicebus` namespace
(resource group `korenetprod`) recorded these subscriptions:

| Topic | Subscriptions relevant here |
|---|---|
| `sentinel-events` | includes `reconciliation-router`, `sentinel-worker` |
| `korenet-settlement-events` | no `reconciliation-router`, no `sentinel-worker` |
| `korenet-settlement-errors` | includes `sentinel-consumer`, `sentinel-monitor` |
| `ledger-events` | includes this worker's own `fnb-ledger-sync` |

Two separate findings follow, and the second corrects a plausible but wrong
reading of the repository configuration.

**1. Declared filters are not the live filters, and are inert.** The
[eventing ConfigMap](../../Infrastructure/helm/korenet-umbrella/templates/korenet-eventing-config.yaml)
declares `eventType IN (...)` filters for `sentinel-worker` and
`reconciliation-router`. The live rules are permissive instead:
`sentinel-worker` carries `$Default` `1=1`, and `reconciliation-router` carries
a single rule `sys.Label IS NULL OR sys.Label <> 'agent.heartbeat'`. Reading the
ConfigMap alone would wrongly suggest non-canonical event types are filtered out
of those subscriptions; in the live namespace they are not.

Severity is **misleading documentation, not broken routing**. The ConfigMap does
exist in-cluster, but no Deployment, StatefulSet, DaemonSet or CronJob in
namespace `korenet` mounts or otherwise references it, and a ConfigMap can only
be mounted from its own namespace. Nothing reads it at runtime, so it filters
nothing and cannot be the cause of a delivery gap. Bare Pods and one-off Jobs
were not enumerated. Treat it as declared taxonomy, never as enforced routing.

**2. Reconciliation verdicts are separated by topic, not by filter.** This
worker publishes `LedgerTransactionReconciled` to `korenet-settlement-events`
and `LedgerReconciliationMismatch` to `korenet-settlement-errors`. Because
`reconciliation-router` and `sentinel-worker` subscribe to `sentinel-events`,
a successful FNB match is **not** delivered to either, while mismatches do reach
Sentinel-named subscriptions on the errors topic. The canonical envelope's
closed `eventType` enum also excludes every type this worker emits.

Whether that asymmetry is intended separation — this worker is an inbound
evidence pipeline, whereas the Sentinel state machine models an outbound
transaction lifecycle that requires an internal posting this worker never
performs — is an architecture decision, not something to settle by renaming
event types. Renaming or re-topicking would change a published contract for the
other consumers already bound to these topics, so no event type, topic mapping
or subscription was altered here.

### Measured population state (read-only, `korenet_fabric`)

Counts only; no amounts, names or account numbers were selected.

| Relation | Rows |
|---|---:|
| `public."LedgerEntries"` (canonical primary) | **0** |
| `public."ShadowLedgerEntries"` (bridge-written) | 196 |
| `railsync.bank_shadow_ledger` | 0 |
| `railsync.bank_reconciliation` | 0 |
| `railsync.bank_ledger_sync` | 0 |
| `public.linked_bank_accounts` | 21 (11 ZAR) |
| `public."Vaults"` | 822 |
| `railsync.bank_agent_node` / `bank_node_readiness` | 2 / 13 |
| active `RECONCILE` bindings | 1 |

The same query returned 21, 822 and 1 for sibling relations, so the zeros are
measured emptiness and not a filter that could never match.

Two consequences follow, and the first corrects a caveat written earlier in this
section's history.

**Tightening the target-account check carries no migration cost.** Because
`LedgerEntries` holds no rows at all, there are no legacy vault-valued
`TargetAccountId` values to be reclassified as exceptions. Whatever account
contract is eventually chosen, there is nothing in this relation to backfill or
review. That lowers the stakes of the outstanding account decision; it does not
resolve it.

**No bank observation can reconcile as `MATCHED` today.** The canonical
counterpart relation is empty, so every observation resolves to `MISSING`. That
is correct fail-closed behaviour, and registration plainly worked — two agent
nodes and thirteen readiness snapshots are recorded — but the ingestion path has
never carried a bank event end to end. The identity, fallback and pairing fixes
above prevent false matches; they cannot manufacture true ones while the primary
ledger is unpopulated. Treat any future green reconciliation metric as suspect
until this relation actually holds entries.

### Live ledger-reference mismatch (pre-existing, now fail-fast)

The live ConfigMap `fnb-agent-node-config` in
`aks-korenet-banks-southafricanorth/korenet` sets:

```text
FNB_LEDGER_REFERENCE=korenet_fabric:CoreLedger
```

The reader accepts only the canonical `LedgerEntries` spellings, so that value
raises. The allowlist is **pre-existing in `HEAD`**, not introduced here; the
diff for this session does not touch it.

The ConfigMap is the incorrect side, and that was verified rather than assumed.
No relation named `CoreLedger` exists in `korenet_fabric`: a catalogue search
returns nothing for `%coreledger%`, and `to_regclass('public."CoreLedger"')`
does not resolve. The same search returns 2 rows for `%ledgerentries%` and 26
for `%ledger%`, so the empty result is measured absence rather than a pattern
that could never match. Widening the allowlist to admit `CoreLedger` would
therefore be wrong twice over: it would weaken the guard, and the subsequent
`to_regclass` check would reject the relation anyway.

The consequence was a misclassification. The raise was caught by the broad
handler commented *"the ledger may come back"*, reported as
`FNB_SYNC_LEDGER_UNAVAILABLE`, recorded as `RETRYABLE_FAILURE` and **abandoned**
for redelivery. A permanent configuration error therefore consumed the entire
five-delivery budget before being dead-lettered under a reason that directs an
operator to the database rather than to the ConfigMap.

The reference check now raises a distinct `LedgerReferenceError`, which is
caught ahead of the transient handler and dead-lettered immediately as
`FNB_SYNC_LEDGER_REFERENCE_INVALID` / `LEDGER_REFERENCE_INVALID`, with the
configured reference included in the error context. Genuine outages still
abandon and redeliver, and a test asserts that split in both directions.

This is a code-side classification fix only. The live ConfigMap value is
**unchanged** — correcting it is a production configuration change and belongs
to the approved deployment path, not to this candidate.

No repository change is required for that correction. The source manifest
[`services/fnb-agent-node/k8s.yaml`](../../services/fnb-agent-node/k8s.yaml)
already defines the same ConfigMap — `fnb-agent-node-config` in namespace
`korenet` — with the correct `korenet_fabric:public.LedgerEntries`. The cluster
has drifted from it, and the drift was *applied* rather than hand-patched: the
live `kubectl.kubernetes.io/last-applied-configuration` annotation also records
`korenet_fabric:CoreLedger`, so an older or divergent manifest reached the
cluster. Remediation is re-applying the existing manifest through the approved
path; there is nothing to author or review in the repository first.

The defect is **latent, not yet triggered**. The `fnb-ledger-sync` subscription
on `ledger-events` reports 0 active, 0 dead-lettered, 0 scheduled and 0
transferred messages, which matches the empty `bank_shadow_ledger` and
`bank_ledger_sync` relations: no bank event has ever reached the worker. The
first genuine observation would have hit this path. Before the fix that event
would have been retried five times and then dead-lettered as a database outage;
it now fails immediately, naming the configured reference.

The same read confirms live what a unit test already asserted: the subscription's
`maxDeliveryCount` is 5, matching the worker's poison threshold, and its lock
duration is `PT1M`. Had the broker's limit been lower, it would have
dead-lettered before the worker's own poison handling could run.

### Calculated results

The follow-up local pytest run reported **237 passed, zero skipped**, including
the real PostgreSQL counterpart lookup, fallback/account-vault rejection and
dependency readiness checks. The executor prerequisite suite reported **41 passed**,
including real PostgreSQL missing-table, missing-column and denied-access cases;
the executor TypeScript check passed. PostgreSQL was disposable and loopback-only;
test data was not bank evidence.

The complete migrator project passed against disposable PostgreSQL 18: **39 of
39 tests, zero failed and zero skipped**, so the added shared-fixture test does
not disturb its neighbours. The added regression executes the existing
baseline's generated idempotent SQL twice, then invokes EF migration as a no-op. It verifies an existing exact
`public."LedgerEntries"` relation retains both its schema and recorded row,
while the newly provisioned `ledger."LedgerAccounts"` and
`ledger."LedgerEntries"` remain empty. Neighboring checks cover refusal to adopt
an incompatible existing registry, transaction rollback and stale-writer
rejection. No tests populate or infer production account mappings.

The exact final image scan reported **0 CRITICAL and 44 HIGH package/advisory
occurrences**, representing eight distinct severe advisory IDs. Python and
PowerShell independently checked severity counts and report hashes. The scan
lists no fixed versions for these findings; that is not proof that no upstream
fix exists. The pinned vulnerability database was updated on 2026-09-18 and was
not refreshed for the final scan. `securityPass` remains false.

### Patterns and anomalies

Read-only Kubernetes inspection of
`aks-korenet-banks-southafricanorth/korenet/fnb-ledger-sync-worker` returned
generation/observedGeneration 10, desired/updated/ready/available replicas 1,
UID `98398ca2-7fb4-445f-bdb2-8aa48d83c40b`, resourceVersion `65360814`, and image
`korenetsacr.azurecr.io/fnb-agent-node@sha256:7f32d7c1a5a62d4a89afb48684060040170ca0296b8b783d20ec239c3b5e6acd`.
The deployment has no readiness probe. Kubernetes availability is therefore not
evidence that the new reconciliation candidate is deployed or functional.

### Inferences

No bank-side settlement, availability or spendability inference is supported.
No inference about actual production credential presence is made from historical
notes or configuration references.

### Unknowns and additional data required

| Required status | Evidence-backed result |
|---|---|
| OMEGAFINAL_STATUS | PARTIAL_IMPLEMENTATION; NOT_LIVE_VERIFIED |
| GENESIS_07_STATUS | NOT_VERIFIED; no finalisation or checkpoint executed |
| LEDGER_STATUS | Canonical reader tested locally; production integrity and four-column positions not verified |
| KOREACCOUNT_STATUS | Existing registry model/baseline located; exact registry relation absent in both inspected databases; baseline prepared locally; target key, external-link and tenant contract unresolved |
| KOREVAULT_STATUS | Existing linked-owner/vault checks tested; production financial state not examined |
| BANK_PAIRING_STATUS | Strict linked-account match tested; legacy target mapping requires review |
| UNIVERSAL_SETTLEMENT_STATUS | Not modified or end-to-end verified |
| AGENT_NODE_STATUS | Local candidate built and tested; older worker image remains deployed |
| SERVICE_BUS_STATUS | Existing publisher/consumer reused; live AMQP flow not measured in this checkpoint |
| EDGE_NODE_STATUS | Existing bank-edge boundary unchanged; runtime not verified |
| BANK_INTEGRATION_STATUS | PENDING_EXTERNAL_BANK_INTEGRATION_VERIFICATION; no bank call made |
| BANK_SHADOW_LEDGER_STATUS | Existing railsync store reused; no production migration or observation ingested |
| RECONCILIATION_STATUS | Local inbound identity/pairing tests pass; not proof of production reconciliation |
| SENTINEL_STATUS | Existing event routes retained; continuous control/stop behavior not verified |
| AUTONOMOUS_ARMING_STATUS | NOT_PERFORMED; no authority or arming state changed |
| DEPLOYMENT_STATUS | LOCAL_IMAGE_ONLY; unpublished, undeployed; final scan has 0 CRITICAL and 44 HIGH findings, securityPass=false |
| TEST_STATUS | 237 Agent.Node, 41 prerequisite and 39 of 39 migrator tests passed using disposable PostgreSQL; TypeScript and packaged offline checks passed |
| EXCEPTIONS | Identity conflicts, ambiguity and destination/scope mismatches fail closed; production exception queue not queried |
| BLOCKERS | Account/tenant contract, remaining lifecycle implementation, release prerequisites, bank evidence and execution approvals |
| REQUIRED_EXTERNAL_CREDENTIALS | Current provisioned set cannot be determined; approved endpoint/auth/certificate/callback configuration must be verified without disclosure |
| REQUIRED_BANK_ACTIONS | Verify approved account/channel authority and obtain genuine controlled-transaction evidence; exact outstanding bank onboarding actions cannot be determined here |

Remaining implementation and validation, not silently waived:

- Complete the explicit KoreId/KoreAccount/linked-bank-account/vault contract and
  tenant isolation through the existing Fabric/Data ownership boundary. The
  inherited Python reader still directly reads canonical tables; no new
  cross-module database writer was introduced.
- Validate transaction/legal/settlement status, value dates, bank-account pairing
  lifecycle and all required transaction identifiers. Current matching alone
  does not establish those properties.
- Integrate four-column positions, restrictions, reservations and compensating
  reversals through their existing authoritative services.
- Complete outbound Universal Settlement/Agent.Node/Edge.Node correlation and
  authenticated bank adapters, with durable retry/outbox and replay verification.
- Validate Genesis, checkpoint, UAL/ULL, Sentinel, global orchestration, KRPT,
  Logic Apps and dashboard integration. No full-estate completion is claimed.
- Review release-security results, the legacy-target compatibility impact and
  the existing [worker rollout proposal](../../Receipts/fnb-ledger-sync-worker-rollout.proposal.json).
  That proposal records pending governed runner/bootstrap and release prerequisites;
  it was not changed or executed by this checkpoint.
- Deployment, production financial migrations, Genesis finalisation, bank
  submissions and arming require their applicable existing approval paths.
  No confirmation phrase or signed execution approval was supplied for this candidate.

### Methodology and calculations

Reproduce the service tests with
`python -m pytest services/fnb-agent-node/tests -o addopts= -q`.
The database test requires a fresh disposable loopback PostgreSQL database named
`korenet_fabric`, configured by `FNB_LOCAL_TEST_POSTGRES_PORT`; otherwise pytest
skips that test. Never point this destructive test setup at production.

The existing Dockerfile built local tag
`korenet-review/fnb-agent-node:final-0e2f1a7c-9b4d-4e61-8a35-3f7c2d9e5b04`.
The image index digest is
`sha256:ee50c6bca3e5bc38a140cb0edb4bff76160633de5ea5b12057e3bb2365dcdc4d`;
its runtime config digest is
`sha256:135e324f52ada7c006d4618ca06de5dcf2030caaac09c6edbfc643c4f9511063`.
This candidate uses the patched Trixie base and removes unused Python packaging
tools after dependency installation. A network-disabled,
read-only container running as UID 1000 imported the application and compared
SHA-256 hashes of all ten packaged Python modules with the workspace source.
It also proved an unconfigured store and absent receive-readiness marker cannot
report readiness, and that the exact live `FNB_LEDGER_REFERENCE` value fails
fast inside the image rather than being retried as an outage. Editor
diagnostics were clean. No image publication or production security clearance
follows from those checks.

An earlier image, `final-6b37b02e-4f35-468e-b92c-c4f2f3b9d4c0`, predates the
ledger-reference fix and **must not be deployed**: its `sync_worker.py` is
`825d29b3…`, whereas the tested source is `b5227a48…`. It is superseded by the
tag above.

Binding the scan to the image needs care. The scanner reports the **config**
digest, while `docker image inspect .Id` returns the OCI index digest under
containerd storage; comparing those two does not prove anything. The report is
bound here by the config blob extracted from the saved tar, corroborated by all
ten layer DiffIDs matching the image `RootFS`.

Local evidence is retained outside version control, under
`.tmp/fnb-final-0e2f1a7c-9b4d-4e61-8a35-3f7c2d9e5b04/` (`build-inputs.json`,
`trivy.json`, `verify_packaged.py`, `compare_scan.py`). `.tmp/` is gitignored,
so these paths exist only on the machine that produced them and are deliberately
not linked. The scan report SHA-256 is
`0acc5dc5ee9e5957362b2fa5f5bb4264446c678e606fa82dfabfc04f6336915c`,
which is the durable anchor: it identifies the exact report regardless of where
the file lives.
Findings are identical to the previous scan — 0 critical, 44 high, 151
occurrences across 8 severe advisory IDs, with no package/advisory pair
introduced or resolved — so the application change added no vulnerability.
These are local artifacts, not a published release or immutable remote archive.
Supported vendor package remediation or individually reviewed applicability
evidence is still required; no finding was suppressed or waived.

### Existing registry migration preparation

Reuse the existing
[PostgreSQL baseline](../../src/KoreNet.Data/Migrations/PostgreSql/20260910015252_PostgreSqlLedgerBaseline.cs)
and existing orchestration entry `efcore-korenetledgerdbcontext`; no second
account registry or new production migration was introduced. The full migration
runner iterates multiple projects, so it must not be invoked as a shortcut for
this one baseline. Append-only enforcement remains a separate existing step.

EF 10.0.3 generated an offline idempotent SQL preview with a non-connectable
loopback design-time configuration, written to
`.tmp/fnb-account-registry-preparation-20260919/ledger-registry-baseline.sql`.
SHA-256:
`2744dc333a8a8b37eb7f61901fee85683cf6fef962564d793d9356603024d917`.
The sibling `full-migrator-suite.trx` in that directory independently records 39
passed, zero failed and zero skipped tests from
[the existing integration suite](../../KoreNet.Data.Migrator.Tests/PostgresMigrationIntegrationTests.cs).
Both artifacts sit under the gitignored `.tmp/` tree and are reproducible with
the commands above rather than retrievable from the repository.

This is preparation only. The baseline creates `ledger`-schema structures, not
an authoritative mapping from existing public-ledger targets to internal
accounts. Runtime service ownership, explicit tenant-owned bank-link/vault
relationships and reviewed legacy mappings must be established separately.
No production baseline, append-only script, backfill or grant was executed.

### Concise conclusion

The inbound reconciliation candidate is tested locally and preserves the bank
evidence boundary. The full OMEGAFINAL specification remains incomplete and is
not approved for production financial execution. No funds moved, no bank success
was manufactured, and no live arming or deployment occurred.
