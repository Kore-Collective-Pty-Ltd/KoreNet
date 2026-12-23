# RB-DEPLOY-001

Status: SOURCE-REGISTERED - EXECUTABLE AFTER RUNBOOK-EXECUTOR IMAGE ROLLOUT

This runbook provides the gated APIM phase-1 dispatcher and records the approved
deployment design. It is dry-run by default and cannot deploy until the live
runbook-executor image contains this registration and all runtime gates pass.
Power Automate flow creation, public DNS cutover, Kubernetes mutation, payments,
settlements, and ledger writes remain outside its execution scope.

## Recorded Decisions

| Decision | Recorded value | Status |
|---|---|---|
| Backend origin | `https://api-origin.korenet.cloud` | Approved; DNS/TLS not provisioned |
| APIM | `apim-korenet-prod`, `StandardV2`, `eastus` | Approved |
| Diagnostics | Existing `korenetai` Application Insights | Approved and Azure-verified |
| Error relay | APIM managed identity to `korenet-infrastructure-errors` | Implemented (`POST /error-relay` on mcp-eventbus); deploy pending |
| Pull request | #6217 | Merged |
| Runbook ID | `RB-DEPLOY-001` | Approved identifier |

The `korenetai` resource was verified at:

`/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/KoreNet/providers/microsoft.insights/components/korenetai`

It is located in `southafricanorth` and linked to the succeeded JNB Log
Analytics workspace with 30-day retention. APIM diagnostics capture W3C
correlation, metrics, selected safe headers, and all errors. Request/response
bodies and client IP addresses are not captured.

## Deployment Gates

Deployment remains fail-closed until all of these are complete:

1. The implementation PR is reviewed and merged.
2. `api-origin.korenet.cloud` has DNS and a valid trusted TLS certificate.
3. The APIM managed-identity error relay is implemented and tested.
4. The runbook-executor image containing this source registration is deployed.
5. At runtime, a fresh RS256 approval envelope, durable nonce, PNR Armed state,
   clear kill-switch, exact confirmation phrase, and execution intent all pass.

Durable asynchronous approval callbacks remain mandatory before the separate
Power Automate flow-deployment phase. They do not block APIM phase 1 because
this dispatcher cannot create or enable flows.

## Safe Rollout

The current ingress remains authoritative while APIM is deployed and tested on
its `azure-api.net` hostname. Canaries must prove one .NET controller route, one
FastAPI fallback route, JWT rejection, health access, correlation propagation,
throttling, `korenetai` telemetry, and EventBus error delivery.

Only after soak and rollback validation may `api.korenet.cloud` move to APIM.
The backend must continue using `api-origin.korenet.cloud`; pointing it at the
public APIM hostname would create a routing loop.

## Authority Boundary

The phrase `CONFIRM RUNBOOK EXECUTION: RB-DEPLOY-001` becomes valid only after
the live runbook-executor reports this runbook registered and executable, a
fresh parameters-bound RS256 approval envelope is available, and all runtime
preflights pass. The operator's design approvals are not an RS256 execution
approval and are not a confirmation phrase. *(mandatory: AGENTS.md confirmation
gate — deployment is a state-changing runbook; role: authorized operator;
resume automation: never.)*

No agent may self-approve, self-sign, arm PNR, or bypass the executor gate.
