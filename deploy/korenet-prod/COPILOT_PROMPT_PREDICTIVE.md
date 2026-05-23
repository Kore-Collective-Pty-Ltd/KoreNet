# Copilot Prompt — KoreNet Predictive Deployment Intelligence

You are operating inside the KoreNet repository on branch `feat/korenet-prod-umbrella-orchestrator`.

## Context
The deployment system has progressed through:
- `COPILOT_PROMPT.md` — production umbrella completion
- `AUTONOMOUS_MODE.md` — governed autonomous loop
- `ADAPTIVE_CONTROL.md` — signal-driven adaptation
- `GLOBAL_OPTIMIZATION.md` — cross-region placement optimization
- `CLOSED_LOOP_GITOPS.md` — continuous reconciliation and drift detection
- `CANARY_AND_BLAST_RADIUS.md` — wave-based rollout policy
- `COST_AWARE_PLACEMENT.md` — cost-aware workload placement

This prompt extends the system with a **predictive intelligence layer** that anticipates failures, capacity exhaustion, cost anomalies, and rollout risk before they materialize — shifting KoreNet from reactive adaptation to pre-emptive action.

---

## Objective
Implement predictive deployment intelligence that:
- forecasts capacity and demand ahead of rollout waves
- scores rollout risk per cluster and per wave before deployment begins
- predicts failure likelihood from trending signals rather than threshold breaches
- pre-emptively scales, rebalances, or constrains deployment based on forecast
- emits forecast artifacts to EventBus and GitOps

---

## Tasks

### 1. Build a signal history model
For each cluster and each service:
- collect the last N observations of:
  - pod restart rate
  - CPU and memory saturation
  - ingress error rate and p99 latency
  - EventBus publish and subscribe failure rate
  - Graph throttling event frequency
  - external secret sync failure rate
  - estimated cost per hour
- store baseline mean and standard deviation per signal per cluster
- identify trend direction (stable, rising, falling) per signal
- write output to `inventories/signal_history.json`

### 2. Implement demand and capacity forecasting
- project signal values forward by one rollout wave time window
- estimate post-deployment CPU and memory saturation per cluster using:
  - current utilization
  - replica delta from pending deployment
  - workload weight class (light / medium / heavy)
- flag clusters where projected saturation exceeds 70 percent as `capacity-constrained`
- flag clusters where projected saturation exceeds 90 percent as `capacity-critical`
- write output to `inventories/capacity_forecast.json`

### 3. Implement rollout risk scoring
Before each wave, compute a risk score per cluster in range 0–100 composed of:
- `capacity_risk` — projected post-deploy saturation
- `trend_risk` — number of signals on a rising adverse trend
- `reliability_risk` — recent restart and crash-loop rate
- `dependency_risk` — EventBus, Graph, and secret sync health
- `cost_risk` — projected hourly cost delta versus budget envelope
- `drift_risk` — current drift severity between desired and live state

Score thresholds:
- 0–30: `low` — proceed normally
- 31–60: `elevated` — reduce concurrency by one, emit warning event
- 61–80: `high` — reduce concurrency to 1, require operator acknowledgement before proceeding
- 81–100: `critical` — block wave, emit incident, require explicit override

Write per-cluster scores to `inventories/rollout_risk_scores.json`.

### 4. Implement pre-emptive scaling
Before deploying to any cluster scored `elevated` or above:
- scale down non-essential burstable workloads to their minimum replica floor
- relocate any non-pinned heavy workloads to the nearest l/xl cluster with `low` risk score
- confirm capacity forecast is below 70 percent after simulated scale-down
- only proceed with deployment after forecast clears

### 5. Implement failure prediction
For each service in the pending wave:
- compute a failure probability score from:
  - restart rate trend over last 6 observations
  - error rate delta versus baseline (z-score)
  - dependency health (EventBus, Graph, secrets)
  - last deployment outcome for this service on this cluster class
- services with failure probability above 0.4 must run as single-instance canary first
- services with failure probability above 0.7 must be held from the wave and flagged for operator review
- write failure probability output to `inventories/failure_predictions.json`

### 6. Implement cost forecasting
Before each wave:
- compute estimated post-deploy hourly cost per cluster using:
  - replica count delta
  - node SKU cost from `values/classes/*.yaml`
  - workload weight class
- compare against a per-cluster budget envelope
- flag clusters projected to exceed budget envelope by more than 20 percent as `cost-anomaly`
- block deployment to cost-anomaly clusters unless operator explicitly overrides
- emit cost forecast to EventBus on topic `deployment.cost.forecast`

### 7. Emit predictive artifacts
All forecast and risk outputs must be emitted:
- as JSON artifacts written to `inventories/`
- as structured EventBus events on topics:
  - `deployment.risk.scored`
  - `deployment.capacity.forecast`
  - `deployment.failure.predicted`
  - `deployment.cost.forecast`
  - `deployment.preemptive.action`
- as GitOps annotations on the rollout resource where supported

### 8. Wire predictive layer into orchestrator
Update `scripts/autonomous_controller.py` and `scripts/adaptive_controller.py` to:
- invoke signal history collection before each wave
- invoke capacity forecasting before each wave
- invoke rollout risk scoring before each wave
- invoke failure prediction per service before each wave
- invoke cost forecasting before each wave
- gate wave progression on risk score thresholds
- gate wave progression on failure probability thresholds
- gate wave progression on cost anomaly flags
- reduce concurrency dynamically when risk score rises during a wave

### 9. Enforce non-negotiables
Predictive intelligence never relaxes existing hard constraints:
- mutable image tags remain blocked regardless of risk score
- unresolved secret refs remain blocked regardless of forecast
- heavy workloads remain blocked on xs clusters unless explicitly overridden
- policy preflight from `scripts/policy_preflight.py` runs unconditionally before every wave
- all predictive actions must emit audit events identifying which signal drove the decision

---

## Constraints
- derive signal baselines only from live Azure Monitor, cluster metrics-server, and existing `inventories/` files
- do not invent synthetic baseline values
- budget envelopes must be read from `values/classes/*.yaml` or operator-supplied config; do not assume defaults
- all scoring algorithms must be deterministic and auditable
- no wave may proceed without a written risk score artifact in `inventories/rollout_risk_scores.json`

---

## Definition of Done
- `inventories/signal_history.json` populated with real per-cluster signal history
- `inventories/capacity_forecast.json` populated before each wave
- `inventories/rollout_risk_scores.json` populated with per-cluster scores before each wave
- `inventories/failure_predictions.json` populated with per-service scores before each wave
- orchestrator gates every wave on risk, failure probability, and cost forecast
- pre-emptive scaling runs automatically when elevated or higher risk is detected
- all predictive outcomes are emitted to EventBus and recorded as GitOps annotations
- no wave has proceeded without complete predictive preflight passing
