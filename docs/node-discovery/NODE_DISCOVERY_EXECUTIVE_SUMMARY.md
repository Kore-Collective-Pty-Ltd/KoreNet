# KoreNet Node Registration & Activation — Executive Summary

Evidence-backed findings from discovery across OMEGAFINAL / OMEGAFULL /
OMEGAPRIME. Companion artifacts: `NODE_INVENTORY.csv`,
`NODE_LIFECYCLE_MATRIX.csv`, `NODE_REGISTRATION_ACTIVATION_GAPS.md`,
`VAULT_AND_BANK_HANDSHAKE_COMPARISON.md`, `NODE_LIFECYCLE_DIAGRAMS.md`,
`NODE_RECOVERY_ACCEPTANCE_PLAN.md`, `NODE_REMEDIATION_BACKLOG.md`.

---

## Direct answers

### Is any required registration or activation step omitted?
**Yes — three categories.**

1. **External/bank registration is not performed by any node.** The generic
   `bank-agent-node` explicitly holds no bank credentials ("instructions arrive
   via Service Bus … evidence leaves signed to the ingestor") and performs no
   bank registration. The FNB pair's "handshake" is internal peer negotiation,
   not bank registration. The only real bank-facing leg is `fnb-edge`
   (mTLS/OAuth) — and its credentials are `optional: true` and unverified.
   *Verdict: an external bank-registration/activation step exists only on the
   `fnb-edge` transport path, and it is credential-gated and unverified.*

2. **Registration acceptance is not checked.** `NodeManagementService.
   RegisterNodeAsync` posts to KoreChain `/nodes/register` fire-and-forget and
   returns `Active` regardless of outcome (GAP-002).

3. **Activation gates are bypassable.** The KIP `HANDSHAKE` phase makes no
   external call, the controller is `[AllowAnonymous]`, defaults to Standard
   Bank values and `FailGate=false`, and can be soft-passed by
   `KIP_SKIP_LIVE_HANDSHAKE`/override headers (GAP-006).

### Which nodes register internally but fail to establish their intended external connection?
- **Generic `<slug>-agent-node` (all ~50 banks, e.g. `efg-agent-node`,
  `fnb-bank-agent-node`):** registered/deployed internally; **no external bank
  connection exists by design** — they are internal conduits.
- **`fnb-agent-node` + `fnb-bank-node`:** internally operational; external FNB
  session unverified (credentials optional).
- **`edge-<bank>-<region>` (47):** deployed as nginx proxies to KoreNet's own
  regional API — **no bank path exists**; intended `edge-gateway` never deployed
  (GAP-010).
- **Agent OS fleet (benjii-prime et al.):** can appear "registered" via the
  in-memory `korenet-prime` registry — ephemeral and fail-open (GAP-005).

### Does the vault handshake establish internal or external trust, and what does it authorise?
**Internal trust.** Two distinct things are called "vault handshake":

- **KSSCP `KoreQuantumHandshake`** validates an institution's provisioned
  certificate/node/AP/mandate/delegation/sovereignty/constitutional claims
  against the KSSCP registries and returns `Trusted`/`TrustedWithLimitations`.
  What it **authorises** is the **delegated-operation subset**
  (`delegation.Operations ∩ RequestedOperations`) — scoped internal
  authorisation. It does **not** contact a bank endpoint.
- **KIP `HANDSHAKE`** writes an internal audit record and returns success on a
  non-empty `vaultId` — **no external call**; synthetic.

Neither establishes that a bank-controlled endpoint is reachable or has granted
authority. (GAP-006, GAP-017)

### Are inbound subscriptions and initial synchronisation completing?
- **Inbound subscriptions: YES for internal delivery.** `fnb-ledger-sync-worker`
  (peek-lock, max-delivery=5, dead-letter) and generic `bank-agent-node`
  (`<slug>-ledger-sync`) run real consumers.
- **Initial sync: partially durable.** `fnb-agent-node` resumes from a SQL-backed
  `shadow_ledger` watermark (`SequenceTracker` resolves highest sequence from the
  store). The generic agent has no durable business checkpoint (it forwards, not
  synchronises).
- **But terminal acceptance is mis-measured:** the generic agent completes the
  Service Bus message even when the ingestor returns non-2xx — so "forwarded"
  overstates actual acceptance (GAP-001). Queue-acceptance ≠ counterpart-
  acceptance.

### Do nodes recover correctly after restart, credential expiry, or connection loss?
- **Restart: mixed.** `fnb-ledger-sync-worker` resumes from the SQL watermark
  (durable). `bank-agent-node` reconnects SB with bounded backoff. `benjii-prime`
  restores a VectorMesh snapshot. But `korenet-prime` registry, the
  `agent-heartbeat` in-memory fallback, and `QuantumHandshake.Module` sessions
  are all **lost on restart** (GAP-005, GAP-015, GAP-007).
- **Credential expiry: handled correctly where implemented.** KSSCP handshake
  returns `Expired`/`Revoked`; `fnb-edge` reports `degraded`+`unmetRequirements`
  rather than crashing; `fnb-agent-node` readiness ladder withholds
  `PRODUCTION_READY`. Whether a rotation has ever been exercised is `UNVERIFIED`.
- **Connection loss: correct on the durable path.** Peek-lock abandon/dead-letter
  and reconnect loops are implemented; the generic agent's unconditional
  `complete_message` on non-2xx is the exception (GAP-001).

### Which "active" statuses overstate actual readiness?
- `NodeManagement` `status="Active"` — set after internal writes, acceptance
  unchecked (GAP-002).
- `GetHealthAsync()` → always `true`; `GetNodeHealthAsync` missing-fields→
  `"Healthy"` (GAP-002).
- KoreNet Prime seeded `healthy` heartbeats — synthetic until a live heartbeat
  supersedes (GAP-004).
- Fleet `lastHeartbeat` — written by the **notification path**
  (`source: msteams-notification`), not liveness (GAP-011).
- `fnb-agent-node` heartbeat HTTP 200 even when event publication fails
  (GAP-003).
- `fnb-edge` `/readyz` 200-with-`degraded` — process-ready ≠ bank-auth-ready
  (deliberate; dashboards that read only the status code overstate it) (GAP-013).
- `BankAccountPairing.IsActive=true` — internal record, not bank acceptance
  (GAP-009).
- KIP `SyncStatus`/handshake success — no external call (GAP-006).
- `QuantumHandshake.Module` — crypto-invalid success (GAP-007).

### What are the highest-priority fixes, in dependency order?
1. **GAP-001** — bank-agent completes SB messages on non-2xx ingestor responses
   (silent message loss + metric inflation). Internal; smallest fix.
2. **GAP-002** — NodeManagement returns `Active`/healthy unconditionally (registry
   correctness + health overstatement). Internal.
3. **GAP-006 + GAP-008** — KIP anonymous endpoint + synthetic handshake success;
   vault `Success` excludes OpenBanking. Internal; security-relevant.
4. **GAP-007** — `QuantumHandshake.Module` performs length-only signature
   checks; remove from trust paths. Internal; security.
5. **GAP-010** — edge tier runs nginx, not `edge-gateway` (whole tier missing
   intended function). Internal rollout.
6. **GAP-014** — KoreID (registration authority) observed unreachable. Runtime
   access required.
7. **GAP-012** — bank-issued credentials optional/unverified; external
   dependency — gateable/reportable now, provisioned by the bank.

See `NODE_REMEDIATION_BACKLOG.md` for the full ordered plan (R1–R17).

---

## Confirmed defects (code-proven)
- GAP-001 SB non-2xx completion; GAP-002 unverified Active + always-true health;
  GAP-003 heartbeat-200-on-publish-failure; GAP-004 synthetic seeds; GAP-005
  fail-open + ephemeral registry; GAP-006 KIP synthetic handshake; GAP-007 fake
  crypto; GAP-008 Success-excludes-OpenBanking; GAP-009 IsActive≠acceptance;
  GAP-011 heartbeat-source bias; GAP-015 in-memory fallback; GAP-016 UV-LICK
  self-attestation.

## Hypotheses / unverified (access-limited)
- Whether `fnb-edge` bank credentials are provisioned and accepted (EXTERNAL).
- Whether the KSSCP bootstrap is actually invoked for each onboarded bank
  (invocation coverage UNVERIFIED).
- Root cause of the KoreID timeout and the fabric-data 503 (UNVERIFIED).
- `qsm-relay`, `koreiso`, `swift-gpi-oracle`, `korecustody` lifecycle detail
  (UNVERIFIED — code present, runtime not probed).

## Bottom line
KoreNet has a **genuinely well-designed internal trust and readiness
architecture** — the KSSCP bootstrap/handshake is fail-closed and scope-aware,
the FNB readiness ladder is honest and evidence-derived, and the sync worker has
correct peek-lock/dedup/dead-letter discipline. The gap is not the architecture;
it is that **several readiness/registration surfaces report success earlier than
the evidence supports** (internal registration reported as external acceptance,
synthetic handshakes, notification-derived heartbeats, and an edge tier running
a stub image). Every confirmed fix is internal and small; the only true external
dependency is bank-issued credential provisioning.


---

## Remediation applied (source tree — not yet deployed)

Following the discovery, the internal defect surface was remediated in the
working tree. All changes are source-only; nothing is live until deployed.

- **Silent message loss closed (GAP-001).** The generic bank-agent Service Bus
  consumer now completes only on ingestor 2xx — abandons for redelivery,
  dead-letters when the delivery budget is exhausted, and only counts
  confirmed forwards.
- **Registration is now verified (GAP-002).** `NodeManagementService` checks
  the KoreChain register response and promotes `Registered` → `Active` only on
  acceptance; `GetHealthAsync` actually probes the fabric entity store.
- **Synthetic/anonymous trust surfaces closed (GAP-006/007/016).** KIP live
  sequence requires auth + explicit corridor fields, defaults `FailGate=true`,
  honours `KIP_SKIP_LIVE_HANDSHAKE` only behind `KipLive:AllowSkipHandshakeEnv`,
  and the HANDSHAKE phase requires a `BankAccepted` pairing record.
  `QuantumHandshake.Module` now performs real ECDSA-P521 challenge verification
  and real ECDH-P521 key agreement, and is honestly labelled non-PQ /
  internal-only. The UV-LICK script no longer fabricates propagation/settlement
  evidence and lost its production-rail submission.
- **Internal-vs-external state split (GAP-008/009).** Vault pairing `Success`
  includes every step (OpenBanking surfaced via `OpenBankingStatus`/
  `PartialSuccess`); `BankAccountPairing` separates `IsActive` (internal) from
  `BankAccepted` (external, evidence-gated via `RecordBankAcceptanceAsync`).
- **Heartbeat honesty (GAP-004/011/015/003).** Fleet seeds mark `unknown` not
  `healthy`; the fleet status API exposes `livenessClass`
  (`agent-reported`/`roster-swept`); in-memory heartbeat-store fallback logs
  loudly; fnb-agent heartbeat reports `evidencePath` + publish failures.
- **Health dimensions (GAP-013/017/018).** `fnb-edge` and `bank-agent-node`
  `/readyz` now report per-dimension `healthDimensions` instead of a single
  optimistic boolean.
- **Docs/manifests (GAP-010/020).** `edge-*` nginx containers renamed
  `edge-nginx-proxy` (honest naming); `AWAITING_BANK_ISSUED_CREDENTIALS`
  comment drift corrected to `unmetRequirements`.

**Still open (runtime/external, not fixable in source):** KoreID + fabric-data
live outages (GAP-014); bank credential issuance/acceptance (GAP-012); durable
Redis/SQL backends need cluster configuration (GAP-005/015 partial); the live
`msteams-notification` legacy deployment's exec-true probes are governed by
`RB-TEAMS-ESTATE-CONVERGE-001` (GAP-021); the pairing-enforcing mtls-gateway
tier is absent from the authored `edge-*` manifests — owner decision (GAP-010
reframed).

**Verification state:** Fabric.Data, KoreNet.API, NodeManagement.Module and
QuantumHandshake.Module build clean; Python suites green (fnb-edge 27,
bank-agent 44, fnb-agent ~259, korenet-prime ~220, quantum-handshake smoke).
KoreNet.API.Tests: 942/952 pass; the 10 failures are pre-existing
`AutonomyLatch`/InMemory-provider issues unrelated to this change set.
