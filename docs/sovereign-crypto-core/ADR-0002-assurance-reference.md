# ADR-0002 — Assurance, Observability & Reference Golden-Path (Phase-4)

- Status: Accepted
- Date: 2026-07-14
- Scope: Phase-4 assurance/observability/resiliency primitives and the reference
  golden-path that composes them (Top-50 items #36, #37, #43, #44, #47, #48, #50,
  and the #49 documentation/threat-model/runbook overhaul itself)

## Context

Phases 1–3 delivered the foundational primitives, custody/signing/finality
hardening, bridge/monetary hardening, and the chain-abstraction / UX /
compliance clusters. Phase-4 (P2 — optimization + proofs + observability)
adds the *assurance* layer: the tools that let us prove settlement invariants
hold, exercise the primitives under generated inputs, observe them in
production, keep them available across regions, compensate deterministically
when they diverge, respond to model/behaviour drift, and demonstrate the whole
thing end-to-end through a single reference flow.

Item #49 ("Docs & ADR overhaul") requires that this cluster is documented with
its architecture, threat model, and operational runbook notes — this ADR is
that deliverable.

## Decision

Extend `korenet_infrastructure/sovereign_crypto_core/` with the assurance and
reference cluster — same conventions as ADR-0001 (pure-stdlib, offline-testable,
integer units, no floats for money, no mocks in production paths, fail-closed).

| Module | Enhancement | Responsibility |
|---|---|---|
| `model_checker.py` | #36 | Bounded, deterministic state-machine model checker; exhaustive BFS over a `TransitionSystem` verifying named `Invariant`s, returning a concrete counterexample trace. Certifies `holds` **only** when exploration is exhaustive within the `max_states`/`max_depth` bound |
| `property_harness.py` | #37 | Seeded, reproducible property/fuzz harness with `integers`/`booleans`/`lists`/`sampled_from` generators and greedy counterexample shrinking to a minimal failing value |
| `validator_resiliency.py` | #43 | `ValidatorSet` multi-region quorum: healthy-weight + distinct-region thresholds, sticky down-set, fail-closed on quorum loss |
| `compensating_settlement.py` | #44 | Forward-only `CompensationEngine`: never mutates originals, emits a new compensating entry to reach a target net; exported as `ForwardCompensatingEntry` |
| `observability.py` | #47 | Thread-safe `MetricsRegistry` (counter/gauge/histogram) with Prometheus-style cumulative `le` buckets and a fully-ordered, audit-friendly deterministic snapshot |
| `drift_response.py` | #48 | Integer drift-basis-point bands `[0, 10000]` tiled by a validated `DriftPolicy`, mapped to an ordered `ResponseAction` ladder; `DriftResponseEngine` applies asymmetric hysteresis |
| `golden_path.py` | #50 | `GuardedInferenceGateway` — the reference flow composing the drift engine with the observability registry to admit / refuse / degrade requests |

## Reference golden-path architecture (#50)

The golden path is the canonical, end-to-end example of how the Phase-4
primitives compose. It is intentionally small, deterministic, and fail-closed so
it can serve as the template other flows copy.

```
drift score (int, 0..10000)
      │
      ▼
DriftPolicy.classify(score)            # contiguous bands → raw ResponseAction
      │
      ▼
DriftResponseEngine.observe(score)     # asymmetric hysteresis:
      │                                #   escalate immediately,
      │                                #   de-escalate only after `dwell`
      │                                #   consecutive calmer observations
      ▼
GuardedInferenceGateway.guard(id, score)
      │   admitted  = posture.rank < QUARANTINE.rank      (refusal floor)
      │   degraded  = admitted and posture is DEGRADE
      ▼
GatewayVerdict  +  MetricsRegistry
    requests_total / admitted_total / refused_total / degraded_total (counters)
    posture_rank (gauge)  ·  drift_score (histogram)
```

Key properties:

- **Asymmetric hysteresis** — escalation is immediate; de-escalation is gated
  behind a configurable run of consecutive calmer observations, and any spike
  resets the dwell counter. The engine therefore fail-closed *holds* the
  more-severe posture rather than flapping back on a single calm reading.
- **Deterministic** — identical score streams yield byte-identical decisions
  and byte-identical snapshots, so the flow is replayable and auditable.
- **Refusal floor** — the gateway refuses everything at `QUARANTINE` and above;
  `DEGRADE` still admits but is flagged `degraded` for downstream throttling.

## Threat model

| Threat | Mitigation in this cluster |
|---|---|
| Model / behaviour drift, gradual poisoning | `drift_response.py` graded ladder; escalation is immediate and sticky (hysteresis holds the severe posture) |
| Flapping / oscillation attack (alternating calm/spike to force admission) | Dwell-gated de-escalation + spike-resets-dwell means an attacker cannot cheaply ratchet the posture back down |
| Silent invariant violation in a state machine | `model_checker.py` certifies `holds` only on exhaustive exploration; a raising invariant is treated as a violation |
| Untested edge cases in primitives | `property_harness.py` generates + shrinks counterexamples; a raising property is a counterexample, not a pass |
| Region / validator outage | `validator_resiliency.py` fails closed on quorum or region-diversity loss |
| Divergent ledger layers | `compensating_settlement.py` is forward-only and never mutates history |
| Blind operation in production | `observability.py` deterministic snapshot; unknown/duplicate metric ops fail closed |

## Non-negotiables enforced

- **Fail-closed everywhere**: out-of-range drift scores, empty namespaces/ids,
  non-contiguous policy bands, unknown metrics, quorum loss, and non-exhaustive
  model-checker runs all raise or refuse — never silently pass.
- **Integer-only**: drift is expressed in integer basis points `[0, 10000]`;
  no floats anywhere in the decision path, so decisions are exact and
  reproducible.
- **Library-only / additive**: none of these modules are wired into a live
  router. They are exported from `sovereign_crypto_core.__init__` for callers to
  compose. `drift_response.DriftBand` is exported as `DriftResponseBand` to avoid
  a name collision with the existing `drift.DriftBand` (drift-proof cluster).

## Operational note — FastAPI image deploy runbook

The `sovereign_crypto_core` package is a passive library baked into the
`korenet-infrastructure-fastapi` image; importing it has no runtime side effect.
When rolling a new FastAPI image, two **pre-existing, unrelated** boot hazards
have been observed and must be handled by the deploy path (not by this package):

1. **Concurrent-replica schema-init deadlock** — when two replicas boot at once
   they each take an `AccessExclusiveLock` during scaffold schema init and
   deadlock (`deadlock detected` on the same relation). The health endpoint
   does not serve until scaffold init succeeds, so the startup probe reports
   `connection refused` and the rollout stalls. Mitigation lives in the app
   boot path (serialize DDL via a Postgres advisory lock, or roll one replica
   at a time); it is out of scope for this library.
2. **Runtime `pip install` at container start** slows boot; the startup-probe
   budget must accommodate it, or the dependencies should be baked into the
   image.

If a rollout stalls on either hazard, revert the deployment to the last
known-good image tag (forward-only, i.e. a descendant of the currently-live
commit) and resolve the boot hazard before retrying.

## Consequences

- Phase-4 primitives are complete and independently testable
  (`tests/test_sovereign_assurance_core.py`, `tests/test_sovereign_reference_core.py`).
- The golden path gives every future flow a fail-closed, deterministic,
  observable template to copy.
- Documentation, threat model, and the deploy runbook note (#49) are captured
  here rather than scattered across commit messages.
