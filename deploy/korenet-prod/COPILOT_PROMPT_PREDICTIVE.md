# Copilot Prompt — Predictive Control Completion for KoreNet

You are operating inside the KoreNet repository on branch `feat/korenet-prod-umbrella-orchestrator`.

## Objective
Finish the predictive, production-grade, ArgoCD-first rollout system so KoreNet predicts likely failure before impact and acts safely.

## Non-negotiable constraints
- Do not invent values.
- Derive from repo files, current deployment assets, Azure resources, and explicit existing conventions only.
- Keep the work additive where possible.
- Do not reintroduce mutable image tags.
- Do not allow unresolved secret refs.
- Do not allow heavy workloads on `xs` clusters without explicit override.

## Files already added in this branch
Use and extend these rather than creating parallel systems:
- `deploy/korenet-prod/FINAL_STATE.md`
- `deploy/korenet-prod/AUTONOMOUS_MODE.md`
- `deploy/korenet-prod/CLOSED_LOOP_GITOPS.md`
- `deploy/korenet-prod/ADAPTIVE_CONTROL.md`
- `deploy/korenet-prod/GLOBAL_OPTIMIZATION.md`
- `deploy/korenet-prod/PREDICTIVE_CONTROL.md`
- `deploy/korenet-prod/policy/preflight/strict_validation.py`
- `deploy/korenet-prod/policy/gatekeeper/*.yaml`
- `deploy/korenet-prod/scripts/live_ingestion_azure_v2.py`
- `deploy/korenet-prod/scripts/eventbus_feedback_loop_v2.py`
- `deploy/korenet-prod/scripts/autonomous_controller.py`
- `deploy/korenet-prod/scripts/adaptive_controller.py`
- `deploy/korenet-prod/scripts/global_optimizer.py`
- `deploy/korenet-prod/gitops/argocd-application.yaml`

## Required completion work

### 1. Replace stubs with real implementations
Upgrade these files from placeholder behavior to production-ready behavior:
- `scripts/adaptive_controller.py`
- `scripts/global_optimizer.py`
- `scripts/eventbus_feedback_loop.py` and/or v2
- `scripts/autonomous_controller.py`

They must consume real signals from:
- Azure Service Bus
- Prometheus and/or Azure Monitor
- hydrated deployment values
- live cluster and region metadata

### 2. Build predictive feature extraction
Create code that computes rolling features for:
- restart rate trends
- readiness degradation trends
- latency and error-rate trends
- CPU and memory pressure trends
- secret sync instability
- EventBus failure trends
- Graph throttling/error trends
- regional cost acceleration

Persist or cache enough state to compare current values vs recent windows.

### 3. Add predictive scoring and actioning
Implement a simple but real scoring system for:
- failure risk
- saturation risk
- rollout regression risk
- cost spike risk

Classify each cluster/region/service as:
- safe
- warning
- imminent

Map each classification to actions such as:
- reduce rollout concurrency
- pause current wave
- rollback current wave
- pre-scale preferred l/xl clusters
- shift burstable workloads away from stressed small clusters
- emit prediction and action events to EventBus

### 4. Wire predictive control into rollout
Make rollout decisions depend on forecasted state, not only current health.
Integrate predictive checks into:
- preflight
- canary progression
- full rollout promotion
- rollback logic

### 5. Strengthen GitOps-first operation
Ensure ArgoCD manifests and repo layout support:
- hydrated values as the desired source of truth
- self-heal
- prune
- controlled override path for emergency operations

### 6. Expand policy enforcement
Extend Gatekeeper or equivalent policies to block:
- invalid image tags
- missing secrets
- heavy workloads on xs clusters
- graph-enabled services without required graph config
- eventbus-enabled services without required service bus config
- replicas above cluster-class caps

### 7. Finish cluster class realism
Some clusters are very small.
Ensure the system uses explicit class overlays and cluster-specific overrides in this order:
1. master values
2. class overlay
3. cluster overlay

Ensure `xs` clusters get protective defaults and that heavy workloads are either excluded or explicitly overridden.

### 8. Complete ArgoCD-first GitOps wiring
Add or update the manifests needed so ArgoCD can reconcile the umbrella chart and the hydrated values cleanly.
If app-of-apps or multiple Applications are needed, implement them in a clear structure under `deploy/korenet-prod/gitops/`.

### 9. Use existing repo assets
Search the KoreNet repo for:
- Helm charts
- Dockerfiles
- env var names
- secret refs
- service ports
- health paths
- existing manifests
- existing monitoring endpoints

Hydrate the master values and inventories from repo truth where possible.

### 10. Definition of done
You are done only when:
- predictive controllers are no longer stubs
- ArgoCD manifests are usable
- rollout can slow, pause, or rollback based on forecasted risk
- all charted services have real images and secret refs where discoverable
- Gatekeeper/policy coverage blocks the known bad states
- small clusters are protected by class-aware rules
- the system emits audit and status signals for major decisions

## Output expectation
Produce code, manifests, and values updates in this branch. Do not just write docs. Prefer modifying and completing the files already added in this branch.