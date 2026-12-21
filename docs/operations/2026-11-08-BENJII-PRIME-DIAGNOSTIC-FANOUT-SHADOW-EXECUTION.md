# Benjii Prime — authorized non-financial diagnostic swarm and governed shadow-run packet

**Date:** 2026-11-08 (UTC); **PR:** #8271; **authorization:** user's instruction to release *diagnostic* swarm and prepare a *shadow* run.
**Execution state:** PREPARED IN SOURCE ONLY. **No authenticated runtime dispatch, agent ACK, AKS observation, bank confirmation or MQSGA sign-off is evidenced by this file.**
**Working branch:** `feat/krpt-reservation-production-convergence-20261108`. Always read the latest PR head SHA before starting and attach exact SHA to receipts.

## Authority and explicit exclusions

Authorized scope: read-only discovery, runtime health, topology observation, non-invasive defensive security review, trace provenance checks, tenant-safe customer-visibility metadata, signed evidence collection, incident correlation, and proposed non-financial remediation in this PR.

**NOT authorized:** financial transfers, bank reservation or account hold, GL/ledger balance amendment, vault minting/seeding of value, liquidity movement, force-visibility/spendable, bank API enrolment, privilege escalation, break-glass, ingress exposure, full production apply, canary/promotion, customer-data export, key rotation, self-signed audit certification. Normal Q.U.E.S.T., PNR, maker/checker, Entra RBAC, external banking mandates and protected release approvals remain active. Keep MASS observation-only and independent.

## Release check: read what is actually running first

Operator must use an authenticated KoreNet/AKS execution context; a GitHub PR or a chat message is **not** a Benjii control-plane connection. Do not expose internal routes to make this convenient.

```bash
# READ ONLY; use the correct approved Azure subscription, no credentials in output.
az account show --query '{subscription:id,tenant:tenantId,user:user.name}' -o json
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing
kubectl config current-context
kubectl -n default get deploy,svc,pods -l app=benjii-prime -o wide
kubectl -n default get events --sort-by=.lastTimestamp | tail -40
# Use an authenticated operator shell in a separate terminal:
kubectl -n default port-forward deployment/benjii-prime 18080:8080
```

```bash
# All GETs; these prove only the *responding* control-plane instance, not agent execution.
BASE=http://127.0.0.1:18080
curl -fsS "$BASE/api/v1/prime/operational"
curl -fsS "$BASE/api/v1/runtime/health"
curl -fsS "$BASE/api/v1/controlplane/bindings"
curl -fsS "$BASE/api/v1/agentos/overview"
curl -fsS "$BASE/api/v1/runtime/policy/actions"
curl -fsS "$BASE/api/v1/runtime/audit?limit=25"
```

Capture UTC timestamp, cluster/context, namespace, observed deployed image digest (not a mutable tag alone), service identity, release Git SHA, response hashes, registry heartbeats and audit integrity; redact tokens, user data and secrets. Fail CLOSED if target is inaccessible or responses are not attributable to the approved instance. A `bound` in-process `routeToAgent` self-report is **not** a remote agent task ACK. Verify the real routing transport, identities, subscriptions, retries and durable receipt before declaring a swarm live.

## Phase A — diagnostic fan-out (actual dispatch, only once proven safe)

Before sending any task, enforce: authenticated Entra/OIDC identity + Q.U.E.S.T. JWT/LICK/KoreID, authorized read-only tool grants, approved agent identity/KoreID, real transport with idempotency, accepted task ID, tracked ACK, audit-chain hash, timeouts, tenant isolation, secrets redaction and owner kill-switch. A failed prerequisite is a BLOCKED diagnostic, not permission to relax policy.

| Agent / plane | Read-only diagnostic task | Evidence required |
|---|---|---|
| Benjii Prime | Verify authority, release SHA, routing, queue/registry, task acknowledgment and correlation | Signed command decision, task ID and authenticated agent ACK |
| MASS | Correlate independent heartbeats, silence, event/DLQ anomalies; no commands to other agents | Observation with input IDs, freshness, `INTERNAL` evidence class |
| Inspector Gadget | Defensive SAST, SBOM/dependency, IAM, network/IaC, secret finding metadata and access controls | Findings and exact hashes, severity, no unapproved active probing |
| Frontliners | Incident ownership, SLA, bank/customer evidence gaps, redacted consent metadata | Ticket/owner/evidence pointer; no invented bank communication |
| Sniff Sniff | Inspect durable UETR/TRN/correlation traces, replay, drop and missing bank hops | Per-hop source, time, hash, classifications, missing-hop tickets |
| Hummingbird L1-L6 | Forensic lineage and authenticity of MT/ISO/bank ACK boundaries | L1-L6 hop matrix; `UNKNOWN` where bank-origin proof absent |
| Sentinel/Watchdog | Non-mutating health, alarms, auth failures, critical gaps and policy posture | Alert IDs, timestamps, status, separate provenance |
| Sovereign Cloud | Actual AKS topology, MSSQL/AAD, Bus/Grid/Hubs, ingress/identities/vaults, DR and drift | Resource IDs and digests from the *live* Azure tenant |
| Agent Fleet | Enumerate only attested and authorized participating agents | Agent identity, version, heartbeat, grant, actual task/ACK |

No blanket wildcard dispatch. Per-agent scopes must be independently checked; report zero dispatched when routing/grants are unknown. Do not interpret the static `omega777_security_preflight.py` workflow as authenticated fan-out.

## Phase B — prepared shadow plan

**Schedule by readiness, not an invented wall-clock time.** Enter SHADOW once Phase A has authenticated execution receipts, relevant source CI passes on the exact HEAD, operational and audit gates are healthy, the signed agent roster is confirmed and scope is approved. Otherwise remain `SHADOW_WAITING_FOR_GATES`.

The existing FastAPI `POST /api/v1/prime/orchestrate` presently constructs a **plan** and labels read/shadow steps `AUTO_EXECUTABLE_SHADOW`; it does **not** itself route to remote agents. Capture the plan ID, but never count it as a task dispatch or run completion. Use the currently approved, Q.U.E.S.T.-signed internal client to submit this payload (do not weaken authentication or include tokens in repo/logs):

```json
{
  "objective": "Omega777 read-only authenticated diagnostic shadow for PR #8271; no finance, deployment or state mutation",
  "correlation_id": "OMEGA777-PR8271-DIAGNOSTIC-SHADOW",
  "steps": [
    {"action": "inspect_prime_authority_and_task_receipts", "domain": "control-plane", "agent": "benjii-prime", "kind": "read"},
    {"action": "observe_fleet_heartbeats_and_dlq", "domain": "fleet", "agent": "mass", "kind": "read"},
    {"action": "audit_defensive_security_controls", "domain": "security", "agent": "inspector-gadget", "kind": "shadow"},
    {"action": "inspect_incident_and_customer_visibility_evidence", "domain": "operations", "agent": "frontliners", "kind": "read"},
    {"action": "trace_uetr_and_message_provenance", "domain": "payments-observation", "agent": "sniff-sniff", "kind": "read"},
    {"action": "trace_hummingbird_l1_l6_bank_evidence", "domain": "forensics", "agent": "hummingbird", "kind": "read"},
    {"action": "observe_alerts_and_policy_posture", "domain": "monitoring", "agent": "sentinel", "kind": "read"},
    {"action": "observe_real_aks_sql_servicebus_topology", "domain": "sovereign-cloud", "agent": "sovereign-cloud", "kind": "read"}
  ]
}
```

**Important:** the action strings are mission specifications, **not verified executable command registrations**. Confirm each against live `GET /api/v1/runtime/policy/actions`, authorized agent tools and task routing. Never dispatch unknown commands. The shadow run must not manipulate live customer records, change ledger states or simulate a successful bank ACK.

## Phase C — evidence-based production convergence

Reconciling OmegaUnification/Convergence means aligning contracts, identities, topology references and event provenance, **not merging bank balances**. Audit SQL/AAD, ingress, Service Bus durable delivery, all nodes/observers, customer tenant/consent visibility, UETR sender/receiver provenance, PCF/ULL/ledger truth/finality, Universal Settlement rails, vault registry pairing and Vale integration by **real external evidence**. Keep `UNKNOWN`, `PENDING_BANK_EVIDENCE` and `NOT_VERIFIED` distinct from `CREDITED/SPENDABLE`. Vault registry hydration is allowed only for validated metadata; no invented assets or financial movement.

## Operator action / dispatch blockers

1. Provide approved read-only AKS access in the **KoreNet environment** and identify the reachable, authenticated Prime service. No token should be pasted into GitHub or Teams.
2. Confirm Entra/Q.U.E.S.T.-signed diagnostic principal, workload identity, authorized agent route/Service Bus subscription, nonfinancial read-only grants, signed roster, audit sink and task receipt retrieval.
3. Review failing or cancelled exact-HEAD CI, Inspector Gadget source findings, Sniff Sniff durability and Sovereign Cloud PostgreSQL/IaC drift; fix in **this PR**, rerun gates; do not bypass failing checks.
4. Upon passing gates, execute a narrowly scoped diagnostic task for one approved agent, verify accepted + completed receipts and audit integrity; then bounded fan-out, then the shadow rehearsal above.
5. Attach evidence `(HEAD SHA, deployed digest, UTC, task ID, agent identity, signature verification, correlation, result, independent reviewer, rollback test)` to this PR. Request separate independent MQSGA review. Leave production canary/promotion under protected environments and explicit human approval.

**Status fields until proved otherwise:** `GitHub source prepared`; `Live Prime status: UNKNOWN`; `Swarm dispatched: NO RECEIPT`; `Shadow executed: NO RECEIPT`; `Production deployed: UNVERIFIED`; `Independent MQSGA: NOT CERTIFIED`.
