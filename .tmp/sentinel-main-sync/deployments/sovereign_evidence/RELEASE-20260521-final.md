
# RELEASE-20260521-final

**Git:** `09cb7c28448633c213fae734bfa4427ddcbf1f55`  
**Image (operator tag):** `sovereign-global-20260521-final`  
**Registry:** `korenetsacr.azurecr.io/korenet-api:sovereign-global-20260521-final`  
**Digest:** `sha256:a9eb7ba8b0a2db5063200fa1621fafe2cfbdcc2a256bdf1cb7eb019d07dc08a8`

## Publish
- `main` pushed: `ae3e13d138..09cb7c2844`
- Release build: KoreNet.API Release **PASS**
- Quick tests: `test_bank_channel_ack`, `test_emergency_payroll_orchestrator` **PASS** (8)

## Deploy
- Script: `Scripts/deploy_sovereign_global_stack.ps1 -Tag sovereign-global-20260521-final`
- Helm values: `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` tag updated
- Rollout: `deployment/korenet-api` **success** (default)

## In-cluster smoke (pod localhost:8080)
| Check | Result |
|-------|--------|
| GET /health | 200 |
| GET /api/v1/sovereign/stack/health | 200 |
| GET /api/v1/sovereign/stack/readiness | 200 |
| POST proof-of-truth/global | 400 (fail-gate; route live) |
| POST live-handshake/global | 400 (fail-gate; route live) |
| GET /api/ual/health | 503 (live gate disabled) |
| GET /api/ual/readiness | 503 |
| POST /api/Unify/audit-passport/issue | 401 (auth required) |
| GET credit pool snapshot | 401 (auth required) |

## Notes
- Sovereign stack override env applied on deployment.
- Follow-up: authenticated passport issue + pool snapshot with operator LICK; UL bridge may need live readiness enablement.
