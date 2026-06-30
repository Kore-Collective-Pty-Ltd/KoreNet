# Operator Guide — RB-MASTER-SOVEREIGN-FULL-STACK-V1

## 1. How to run a shadow execution
1. Confirm `executeMode=false`, `armed=false`, `mode=shadowMode`.
2. Confirm the PNR preflight is reachable (read-only check). Shadow does **not** require `Armed`; it must never arm.
3. Run the declarative phases 1–11 from `RB-MASTER-SOVEREIGN-FULL-STACK-V1.yaml`. There is **no Phase 23**.
4. Each phase emits evidence artefacts only. Populate the `SHADOW_EXECUTION_REPORT_TEMPLATE.md`.

## 2. How to validate readiness
- All 27 control planes report healthy on the Master Control Plane Health template.
- All 18 Guy components present.
- All 10 messaging-rail adapters present (live-when-configured).
- Registration envelope + EventBus messages + KoreChain decision envelope generated.

## 3. How to interpret EventBus
- Registration emits to `quest-decision-log` (decision) and `quest-campaign-events` (lifecycle).
- Errors route to `korenet-{payment|settlement|compliance|infrastructure|vault}-errors`.
- Every message carries `correlationId` + `causationId`. Reconcile cards ↔ bus by `correlationId`.

## 4. How to verify tokens / settlement
- Cross-check UV/M1 token reconciliation against the ledger (read-only) per `CRYPTO_TOKEN_STACK_REGISTER.md`.
- Verify Proof-of-Settlement hash chain + KoreChain anchor + LICK signature reference.

## 5. How to respond to incidents
- On a fail-closed plane or CRITICAL error: capture `correlationId`, post the Incident Alert card, do **not** flip any live-fire toggle.
- Publish an infrastructure error event; alert via Teams.

## 6. When to escalate to quorum
- Any request to **arm**, enable a live-fire toggle, or execute a state-changing runbook → escalate to the GO-LIVE quorum.
- Quorum requires: sovereign signer + GBCC chair + Sentinel witness + Scribe, an exact `CONFIRM RUNBOOK EXECUTION: <runbookId>` phrase, and a healthy PNR gate (`state=Armed`, `killSwitchArmed=false`).
- **This runbook never arms. Arming is always a separate, explicit decision.**
