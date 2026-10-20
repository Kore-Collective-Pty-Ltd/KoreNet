# Arena — Architecture

> Operational command environment for Continental Bridge + Ledger Live Bridge.
> A workstation, not a dashboard. `services/arena`.

## Composition

| Module | Role |
|---|---|
| `config.py` | Env-resolved upstreams, display thresholds, governed approvals |
| `security.py` | Flat-copy fleet security (RS256 JWT + LICK) |
| `rbac.py` | §14 personas, §15 workspace entitlements, fail-closed |
| `upstreams.py` | Read-only aggregation over PCF + bridge; circuit breakers; honest UNAVAILABLE |
| `twins.py` | §16 payment digital twin + §18 authority-graded display |
| `actions.py` | §17 action registry — OBSERVE / SAFE_REMEDIATE / CASE / GOVERNED |
| `cases.py` | Exceptions, investigations, incidents, governed proposals |
| `audit.py` | Hash-chained audit trail; optional MSSQL sink; fail-closed option |
| `sla.py` | §25 SLA monitors and breach → exception + event |
| `events.py` | `arena.*` Service Bus emission, deterministic IDs |
| `static/index.html` | Operator UI |

## RBAC (§14)

Personas resolve **only** from verified JWT `roles`/`scp`/`groups`. No verified
claim → `UNPROVISIONED` (health-tier views, zero action rights). SUPER_ADMIN
sees all workspaces. `UNPROVISIONED` sees none.

## Action risk classes (§17)

- **OBSERVE** — read-only upstream re-queries; execute immediately.
- **SAFE_REMEDIATE** — observational event replay against an explicit allowlist
  only; nothing financial-effecting.
- **CASE** — internal case-management writes.
- **GOVERNED** — anything with irreversible real-world effect. Arena **never
  executes** these: it records a `GOVERNED_PROPOSAL`, requires a distinct-
  approver quorum (requester never counts), then a `HANDED_OFF` record to the
  governed runbook-executor (confirmation phrase + PNR live there).

Every action: verified principal + entitled persona + reason + correlationId
+ hash-chained audit record. `ARENA_AUDIT_REQUIRE_PERSISTENCE=true` fails
actions closed if the MSSQL sink is absent.

## Duplicate-payment guard

`retry-payment` prechecks PCF ledger-truth: if the payment already shows
`ACCEPTED` or beyond, the proposal is **refused** (`PAYMENT_ALREADY_PROGRESSING`,
409) — resubmission risks duplicate value.

## No fake finality (§18)

`twins.display_state` is the only place a payment gets a display label.
`SETTLED` requires authority ≥ 7, `CREDITED`/`AVAILABLE` ≥ 8, `FINAL` ≥ 9.
Below threshold → `PENDING_EXTERNAL_CONFIRMATION`; the last evidenced state is
shown alongside, never promoted. `evidenceGrade` exposes the source class.

## Live map (§31)

`/api/v1/arena/map` returns bridge topology only when the bridge reports it —
UNAVAILABLE is a first-class response; nothing is drawn that doesn't exist.

## Deploy

`services/arena/k8s.yaml` — 2 replicas, non-root, Key Vault secrets,
`/health` + `/readyz` (auth enforced, JWT key, audit persistence, upstream
configuration).
