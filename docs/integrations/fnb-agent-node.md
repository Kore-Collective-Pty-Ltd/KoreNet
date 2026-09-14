# FNB bank-rail Agent.Node integration

FNB as a first-class member of the KoreNet bank-rail Agent.Node fleet: a
KoreNet-side node, a bank-facing node, an append-only shadow ledger, a
Service Bus backbone, and a readiness state that is **measured, never asserted**.

- **Environment:** production
- **Cluster:** `aks-korenet-banks-southafricanorth`, namespace `korenet`
- **Current state:** `ENDPOINT_PENDING` (see [Readiness](#readiness))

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

## 10. Activation — no source change required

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

Step 4 is the only change needed to move from readiness to production operation.
No rebuild, no code edit.

The CI pipeline **fails** if a fresh deployment reports `PRODUCTION_READY`,
because that would mean the activation gate was bypassed.

## 11. Secrets

Credential values exist only in Azure Key Vault, projected at runtime. The code
carries references (object names) and non-reversible 12-char SHA-256 fingerprints
for evidence. Fingerprints exist so two secrets can be compared for *equality*
without disclosure — which is how the node detects the placeholder state where
`FNB-CLIENT-ID` and `FNB-CLIENT-SECRET` held byte-identical values while every
surface reported the rail as "configured".

`schemas.build_event` refuses to publish any payload containing a secret-shaped
key, recursively. An event is broadcast, archived and often replayed; a secret
that reaches the bus is a secret that has leaked.

## 12. Failure behaviour

| Condition | Behaviour |
|---|---|
| Credentials absent/expired | `CREDENTIAL_PENDING` / `AUTH_PENDING`. The node is **not** deleted. |
| Shadow-ledger datastore down | Ingestion **refused with 503 and "the event was NOT stored"**. Never a 202 for an event that was dropped. |
| Service Bus down | Event is durably stored as `CANONICALIZED` and recovered by replay. Publication failure raises; it is never swallowed. |
| Agent.Node unreachable from bank-node | 503 with an explicit "not stored — please retry", so FNB redelivers. |
| Bank restates one identifier with different content | **409**, recorded as `REFERENCE_MISMATCH`, alerted CRITICAL. Never silently absorbed. |
| Reconciliation mismatch | Reported as its own class. There is no branch that resolves a difference to `MATCHED`, and no tolerance band on amount or currency. |

## 13. Outstanding production dependencies

These are bank-side or infrastructure items. None is a code change.

| # | Dependency | Owner | Blocks |
|---|---|---|---|
| 1 | FNB production endpoint coordinates for this channel | FNB | `ENDPOINT_PENDING` → everything |
| 2 | FNB production OAuth credentials (current Key Vault values are placeholders — id ≡ secret) | FNB | `CREDENTIAL_PENDING` |
| 3 | Origin admission for `api.fnb.co.za` (connection closed even from ZA egress) | FNB | production reachability |
| 4 | FNB inbound callback secret + registered callback URL | FNB | inbound channel stays closed |
| 5 | Managed identity + federated credential for `serviceaccount:korenet:fnb-agent-node`, with **Azure Service Bus Data Sender** on `korenet-servicebus` | KoreNet infra | `serviceBus` check FAILs |
| 6 | `FNB-AGENT-PG-CONNECTION-STRING` in `koreconfigsa` | KoreNet infra | ledger / shadow / sync / audit checks |
| 7 | `api.fnb.co.za` server certificate expires **2026-10-12** | FNB | scheduled outage if unrenewed |
| 8 | Refreshed FNB QA plan (existing plan expired 2026-09-11) | FNB | `fnb-qa-harness` readiness |

**The public egress IP to give FNB for allowlisting is the SA cluster's outbound
SNAT address.** Do not send the self-minted AP-number document — it claims an
ASN and prefix that RDAP shows belong to a Ugandan university, and a bank
verifies that in about thirty seconds.
