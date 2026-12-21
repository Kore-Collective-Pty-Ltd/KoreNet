# SuperNode Estate — Remediation Wave (24 November 2026)

**Execution status:** implementation candidate on pull request; **not deployed**. This document does not certify any supernode, grant bank access, alter runtime privileges, create authentic bank-resident infrastructure, or activate transfers.

## Evidence baseline

The canonical `config/supernodes/certification-matrix.v1.json` currently enumerates **33** supernodes and reports **33 NOT_CERTIFIED**:

| Category | Count |
| --- | ---: |
| Institutional (bank-facing, **not** bank-resident) | 16 |
| Global sovereign | 3 |
| Security/compliance | 3 |
| Observers | 2 |
| AI federation | 6 |
| Settlement | 1 |
| Treasury | 1 |
| Blockchain | 1 |

The following certification dimensions are outstanding on **all 33** nodes: Enrollment, Trust, Services, Data, Events, Audit, Observability, Resilience, Governance, Production, Omega. This is a **repository evidence gap**, not evidence that each service is down. All `LIVE_HTTP` values and historical HTTP evidence require independent current validation.

## Changes introduced in this wave

- The existing `services/supernode-autoops` reconciliation controller now produces an **idempotent, scoped evidence-backlog work order for each non-external node** with missing engineering-observable dimensions. Each work order includes the exact source-matrix dimensions and explicit externally controlled dimensions; it cannot certify itself or change runtime.
- Matrix reconciliation compares every node ID, display name, category, hosting, declared status, federation group, BIC and summary counts. A matrix with unchanged IDs but changed statuses is **STALE**; no gap-derived work orders are issued from stale data.
- Corrupt matrix JSON fails closed with an explicit cycle error instead of breaking the process unpredictably.
- Two different Engineering blockers on one node receive distinct, stable work-order IDs. Repeated cycles are bounded by the existing `AUTOOPS_MAX_WORKORDERS` cap; already-open items do not consume the next cycle's budget.
- Existing human approval, PNR kill switch, read-only probes and OmegaPrime proposal-only behavior are unchanged. No authority, settlement, or governance permission is broadened.

## Remediation sequence

1. **P0 — Provenance and safety.** Validate the canonical registry and matrix in CI. Reconcile AKS namespace/ingress owner, pods, images, probes, workload identity and PNR status using approved **read-only** commands. Diagnose unclaimed and missing ingress independently of DNS or a Swagger page.
2. **P1 — Shared internal platform.** For all applicable nodes, capture validated enrollment, TLS/mTLS, trust grants, request/response contracts, Service Bus/Event Grid correlation, durable logs, alert delivery, rollout rollback, failover and availability. Add evidence to the registry only after independent review. Apply code fixes through gated CI/Helm rollout.
3. **P1 — Benjii Mirror and external General Benjii.** The unclaimed `benjiimirror.korenet.cloud` route must be reconciled against actual ingress ownership; `benji-prime.korenet.cloud` vs `benjii-prime.korenet.cloud` must not be silently conflated. Genuine upstream Kore.ai identity, scopes, memory permission and authenticated attributable test response require operator evidence. Neither a mirror nor A2A card proves federation.
4. **P1 — Institutional nodes (16).** Do not invent live bank nodes or bank permission. Maintain bank-facing vs bank-resident distinction. Request bank-authored connection, enrollment, account map, statements, acknowledgement and settlement-finality evidence. Escalate current per-bank blockers to bank owners. No payment/ledger/balance/spendable claim based on internal synchronisation.
5. **P2 — Treasury, settlement and blockchain.** Validate service availability and provenance, atomic terminal-state semantics, immutable event receipts and reconciliation. No state-changing transaction, bank instruction or production settlement in this wave.
6. **P2 — Remaining integrations.** Revalidate KoreID, KoreMesh, OmegaPrime, Sentinel, Oracle, OmniView, Inspector Gadget, VectorMesh, ChatGPT/Copilot adapter and Omega end-state through appropriate authenticated paths.
7. **P3 — Approval and production acceptance.** Run the existing review, canary, security-negative tests, and authoritatively verified acceptance flows. Only then refresh evidence and recompute certification.

## Commands

```bash
python Scripts/validate_supernode_registry.py
python Scripts/build_supernode_certification_matrix.py --check
python -m pytest -q -p no:cacheprovider services/supernode-autoops/tests
cd services/supernode-autoops
python -m supernode_autoops --dry-run --no-probes --output supernode-remediation-cycle.json
```

The dry run emits an actionable backlog without creating missions or publishing events. Production execution of the existing hourly controller remains governed by `pipelines/deploy-supernode-autoops.yml`, image integrity and a reviewed release. The controller's job is **observation and proposal**, not arbitrary cluster mutation.

## Completion gates

Completion is not a zero-issue spreadsheet. Require independently attested CURRENT evidence per applicable dimension; bank-authored proof for bank-resident status and settlement; explicit upstream operator grants for external AI; a recorded negative authorization test; approved production rollout; and a regenerated Part XXI matrix whose rows actually pass the certification rules. Unknowns remain **NOT_CERTIFIED**.

**Current conclusion:** common engineering backlog and matrix correctness have an implementation candidate; production deployment and 33-node certification have **not** been demonstrated.


## MQSGA — independent audit plus remediation control

This wave integrates the canonical **16-gate MQSGA** from
`KoreNet.OmegaEngine/Mqsga/MqsgaAuditEngine.cs`: BUILD, UNIT,
INTEGRATION, SECURITY, CRYPTO, POLICY, AUTHORIZATION, RECONCILIATION,
FAILURE, CHAOS, RECOVERY, SBOM, CONTAINER_SCAN, DEPLOYMENT,
POST_DEPLOYMENT and AUDIT. All 33 registered nodes have an evidence-only
audit request; all gate verdicts start **NOT_RUN**. Neither an implementation
commit nor an HTTP health response is an MQSGA audit.

**Sequence per node:** collect attributable engineering and independent bank
or upstream operator receipts; run code tests and static security checks;
independently inspect role/scopes/PNR, failures, rollback, artifact signing,
SBOM and deployed digest; submit a `PreDeployment` MQSGA audit to the
existing authenticated service; have an **independent auditor**, not the
implementer, owner or subject signer, review. Preserve failed gates and
remediation work orders. Obtain governed deployment approval, perform the
authorized canary and negative tests, and run `PostDeployment` MQSGA against
the *actual deployed digest*. A result of `AuditIncomplete` or
`ControlsFailed` is not an acceptance. A completed audit alone is not enough.

**Strict acceptance:** all 16 gates PASS with source evidence; independently
verified auditor permissions and independence; immutable audit stored in
`mssql:omega_mqsga` (runtime persistence must be inspected, never presumed);
content-bound harmonic seal verified against the durable report; validated
identity, deployment digest and bank/external authority as applicable;
independent production acceptance. The registry and offline matrix **cannot**
assert this result or invent an `mqsgaAuditId`. The live MQSGA audit service
is the source of truth, not this report.

**Caveat:** the current generator and AutoOps controller prepare audit
requirements only. They do not reach into the authenticated audit store or
issue a production certificate. Until a properly authorized verification
integration supplies genuine receipts, all 33 remain MQSGA NOT_EVIDENCED.
