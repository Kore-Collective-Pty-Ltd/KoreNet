# Event Compliance Monitor (enhancement #88)

Continuously verifies that required compliance events actually occurred for each
regulated workflow instance (keyed by `correlationId`) and **fans out** PASS /
control-gap signals — detecting silent control failures the moment a mandated event
is missing. Realizes the Q.U.E.S.T. diagnostics discipline.

**Read-only / shadow-mode. No financial or state execution.**

## How it works (wired up + fanned out)
- **Wired into live streams:** the `consumer.py` `StreamConsumer` subscribes (peek-lock,
  read-only) to one or more Service Bus topics carrying workflow lifecycle events,
  parses each envelope, groups events by `correlationId` per workflow type, and
  continuously reconciles each open instance against its *expectation rule*
  (`rules.py`) using a pure, deterministic engine (`engine.py`) — no LLM in the path,
  fully auditable. Two triggers reconcile: **event arrival** and a **periodic silence
  sweep** (a `PENDING` instance whose deadline passes becomes a `GAP` even when no
  further event ever arrives). The consumer starts automatically at app startup when
  `SERVICE_BUS_NAMESPACE_FQDN` *and* `EVENTCOMPLIANCE_INPUT_TOPICS` are both set;
  otherwise the service runs API-only (shadow).
- **Meshed in:** registered in the fleet inventory
  (`config/fleet/service-inventory.option3.yaml`, `compliance-observability` domain)
  and the quantum-sovereign mesh topology so it is discoverable by the fleet.
- **Fanned out:** every *verdict transition* emits an event to `korenet-compliance-errors`
  (duplicates are suppressed — a stable verdict is emitted once):
  - `korenet.compliance.control.pass.v1` (severity INFO) — all mandated events present, in order, timely.
  - `korenet.compliance.control.gap.v1` (severity HIGH) — a mandated event is missing after the deadline (silent control failure), or arrived out-of-order/stale.
  Bus publish is best-effort; if the bus is unset (shadow/dev) the envelope is emitted
  as a structured audit log instead — never raising into the reconciliation path. A
  transport/receive failure is logged fail-open and the loop continues.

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
POST /api/v1/eventcompliance/reconcile       # reconcile one instance's events -> verdict (+ forecast + fan-out)
POST /api/v1/eventcompliance/rules           # GATED (runbook-executor confirmation phrase)
# Phase 4
POST /api/v1/eventcompliance/forecast        # predictive gap risk for an in-flight instance
GET  /api/v1/eventcompliance/forecasts       # AT_RISK / LIKELY_GAP forecasts observed
GET  /api/v1/eventcompliance/silence         # per-stream liveness snapshot + silence alerts
GET  /api/v1/eventcompliance/holds           # money-workflow hold RECOMMENDATIONS (shadow-only)
GET  /api/v1/eventcompliance/dashboard       # aggregated verdict/risk/silence/hold summary (JSON)
GET  /dashboard                              # same summary rendered as HTML
```

## Phase 4 (implemented)
Built on the deterministic engine, all read-only / shadow-mode, all fanning out to
`korenet-compliance-errors`:

- **EventBus silence detection** (`silence.py`) — stream-level liveness watchdog. If a
  monitored workflow stream stops producing *any* activity past its heartbeat threshold,
  a `korenet.compliance.stream.silence.v1` transition fans out (and `...recovered.v1` on
  resume). Complements the per-instance deadline sweep. Fail-closed: silence is a signal.
- **Predictive gap detection** (`predictive.py`) — deterministic early warning. Integer
  basis-point elapsed/deadline ratios classify in-flight instances `OK` / `AT_RISK` /
  `LIKELY_GAP` *before* the hard deadline turns a miss into a GAP. Emits
  `korenet.compliance.gap.forecast.v1`.
- **Auto-hold on money workflows** (`autohold.py`) — a control GAP (or `LIKELY_GAP`) on a
  money-movement workflow (payment / settlement / cross_border / vault_withdrawal) emits a
  `korenet.compliance.hold.recommended.v1` carrying the gated runbook id + confirmation
  phrase. RECOMMENDATION ONLY — this service never holds, blocks, or executes anything;
  the hold is actioned only by runbook-executor behind the confirmation + PNR gate.
- **Verdict dashboards** (`dashboard.py`) — pure aggregation of verdicts, risk, stream
  liveness and holds, served as JSON (`/api/v1/eventcompliance/dashboard`) and a
  dependency-free HTML page (`/dashboard`).

## Configuration (env)
| Var | Default | Purpose |
|---|---|---|
| `SERVICE_BUS_NAMESPACE_FQDN` | `""` | Service Bus namespace FQDN (fan-out + consumer). Empty = shadow (log-only). |
| `EVENTCOMPLIANCE_TOPIC` | `korenet-compliance-errors` | Fan-out topic for control events. |
| `EVENTCOMPLIANCE_INPUT_TOPICS` | `""` | Comma-separated topics the consumer subscribes to. Empty = API-only. |
| `EVENTCOMPLIANCE_SUBSCRIPTION` | `event-compliance-monitor` | Subscription name for peek-lock receive. |
| `EVENTCOMPLIANCE_SWEEP_SECONDS` | `60` | Silence-sweep interval (min 5s). |
| `EVENTCOMPLIANCE_AUTH_ENFORCE` | `false` | Enforce JWT on the HTTP surface. |
| `EVENTCOMPLIANCE_SILENCE_SECONDS` | `900` | Default per-stream silence threshold. |
| `EVENTCOMPLIANCE_SILENCE_SWEEP_SECONDS` | `60` | Stream-liveness evaluation interval (min 5s). |
| `EVENTCOMPLIANCE_FORECAST_WARN_BPS` | `6000` | Deadline elapsed (bps) to flag `AT_RISK`. |
| `EVENTCOMPLIANCE_FORECAST_CRITICAL_BPS` | `8500` | Deadline elapsed (bps) to flag `LIKELY_GAP`. |
| `EVENTCOMPLIANCE_AUTOHOLD_ENABLED` | `true` | Emit money-workflow hold recommendations. |

## Test / validate
```
pip install -r requirements.txt pytest black isort
pytest -q                      # 23 tests: engine + consumer (parse / group / dedup / sweep)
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
fan-out, **fanned out across all regulated workflows** (settlement, payment,
onboarding, vault withdrawal, NCD issuance, cross-border), **wired up** for
deployment, and extended with **Phase 4** — EventBus silence detection, predictive
gap detection, auto-hold recommendations on money workflows, and verdict dashboards
(all read-only / shadow-mode; see the Phase 4 section above).
