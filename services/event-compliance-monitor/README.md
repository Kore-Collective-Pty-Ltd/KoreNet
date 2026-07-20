# Event Compliance Monitor (enhancement #88)

Continuously verifies that required compliance events actually occurred for each
regulated workflow instance (keyed by `correlationId`) and **fans out** PASS /
control-gap signals — detecting silent control failures the moment a mandated event
is missing. Realizes the Q.U.E.S.T. diagnostics discipline.

**Read-only / shadow-mode. No financial or state execution.**

## How it works (wired up + fanned out)
- **Wired up:** consumes observed workflow events (by `correlationId`) and reconciles
  them against per-workflow *expectation rules* (`rules.py`) using a pure, deterministic
  engine (`engine.py`) — no LLM in the path, fully auditable.
- **Fanned out:** every reconciliation emits an event to `korenet-compliance-errors`:
  - `korenet.compliance.control.pass.v1` (severity INFO) — all mandated events present, in order, timely.
  - `korenet.compliance.control.gap.v1` (severity HIGH) — a mandated event is missing after the deadline (silent control failure), or arrived out-of-order/stale.
  Bus publish is best-effort; if the bus is unset (shadow/dev) the envelope is emitted
  as a structured audit log instead — never raising into the reconciliation path.

## Verdicts
| Verdict | Meaning |
|---|---|
| `PASS` | all required events present, ordering satisfied, no successor stale |
| `GAP` | a required event missing after `deadline_seconds` (silent control failure) |
| `STALE` | all present but a mandated successor was out-of-order or lagged `max_latency_seconds` |
| `PENDING` | not yet complete, still inside the deadline window |

## Regulated workflow rules (fanned out)
Expectation rules are data (`rules.py`); the engine is generic. Each workflow's
mandated control events must all be present, in order, before the deadline:

| Workflow | Mandated events (in order) |
|---|---|
| `settlement` | screening → approval → evidence |
| `payment` | screening → approval → initiated → settled → evidence |
| `onboarding` | KYC → screening → approval → evidence |
| `vault_withdrawal` | screening → approval → dual-approval → evidence |
| `ncd_issuance` | custody-registration → approval → evidence |
| `cross_border` | screening → FX-rate-anchor → approval → settled → evidence |

Canonical event types are versioned/dotted (e.g.
`korenet.compliance.screening.completed.v1`, `korenet.approval.granted.v1`,
`korenet.audit.evidence.anchored.v1`). New workflows are added in `rules.py`;
rule mutation via the API is gated behind the runbook-executor.

## APIs
```
GET  /healthz  /readyz
GET  /api/v1/eventcompliance/status          # counts by verdict + rules
GET  /api/v1/eventcompliance/gaps            # open GAP/STALE checks
POST /api/v1/eventcompliance/reconcile       # reconcile one instance's events -> verdict (+ fan-out)
POST /api/v1/eventcompliance/rules           # GATED (runbook-executor confirmation phrase)
```

## Test / validate
```
pip install -r requirements.txt pytest black isort
pytest -q                      # 20 tests: PASS / GAP / STALE / PENDING / envelopes / all workflows
black --check eventcompliance tests
isort --check-only --profile black eventcompliance tests
```

## Doctrine
Rules are versioned + gated (mutation via runbook-executor). Monitor is read-only over
streams. Errors route to the mapped Service Bus topic with `correlationId`. Secrets (JWT
public key, bus auth) come from env / Key Vault — never hardcoded.

## Deployment (wired up)
- `deploy/event-compliance-monitor/k8s.yaml` — Deployment (2 replicas, non-root,
  read-only rootfs, dropped caps, resource limits, topology spread), Service, PDB, HPA.
- `deploy/event-compliance-monitor/ingress.yaml` — mTLS-enforced ingress
  (`eventcompliance.korenet.cloud`).
- `.github/workflows/event-compliance-cicd.yml` — OIDC-only CI/CD (lint + test →
  ACR build → health-gated rollout with auto-rollback) on self-hosted fabric runners.

Bus fan-out uses the pod's workload identity; until the *Service Bus Data Sender*
role is granted on the topic, publish degrades to a structured audit log (fail-soft)
and pods still become ready.

## Scope
Per `docs/architecture/enhancements/71-event-compliance-monitoring.md`: the
deterministic reconciliation engine plus missing/stale/gap detection and PASS/FAIL
fan-out, now **fanned out across all regulated workflows** (settlement, payment,
onboarding, vault withdrawal, NCD issuance, cross-border) and **wired up** for
deployment. Remaining phases (EventBus silence detection, dashboards, predictive
gap detection, auto-hold on money workflows) build on this engine.
