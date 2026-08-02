# RB-DEPLOY-001

Status: GOVERNANCE REVIEW - INERT, UNREGISTERED, NON-EXECUTABLE

This runbook records the approved deployment design for Azure API Management,
runtime-version governance, and the later asynchronous approval-tools rollout.
It binds no dispatcher and performs no Azure, DNS, Kubernetes, Power Platform,
or tenant mutation.

## Recorded Decisions

| Decision | Recorded value | Status |
|---|---|---|
| Backend origin | `https://api-origin.korenet.cloud` | Approved; DNS/TLS not provisioned |
| APIM | `apim-korenet-prod`, `StandardV2`, `eastus` | Approved |
| Diagnostics | Existing `korenetai` Application Insights | Approved and Azure-verified |
| Error relay | APIM managed identity to `korenet-infrastructure-errors` | Approved; implementation pending |
| Pull request | Operator working on review/merge | In progress |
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
4. The approval API is converted to durable asynchronous callbacks.
5. `RB-DEPLOY-001` receives a reviewed dispatcher, tests, and executor
   registration.
6. At runtime, a fresh RS256 approval envelope, durable nonce, PNR Armed state,
   clear kill-switch, exact confirmation phrase, and execution intent all pass.

## Safe Rollout

The current ingress remains authoritative while APIM is deployed and tested on
its `azure-api.net` hostname. Canaries must prove one .NET controller route, one
FastAPI fallback route, JWT rejection, health access, correlation propagation,
throttling, `korenetai` telemetry, and EventBus error delivery.

Only after soak and rollback validation may `api.korenet.cloud` move to APIM.
The backend must continue using `api-origin.korenet.cloud`; pointing it at the
public APIM hostname would create a routing loop.

## Authority Boundary

The phrase `CONFIRM RUNBOOK EXECUTION: RB-DEPLOY-001` is not valid yet because
this runbook is unregistered and non-executable. The operator's design approvals
are not an RS256 execution approval and are not a confirmation phrase.

No agent may register, approve, sign, arm, or execute this runbook.
