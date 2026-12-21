# Class-C Follow-On Tracker — RB-FLEET-AUTONOMOUS-ARMING-001

Registered 2026-12-04T21:00:01Z under correlationId `11f42ce6-0eb7-4cec-9e95-dc03e1203a0f`. Phase 3 of the runbook records
engineering follow-ups ONLY — no code changes or deploys were performed.

## Items

| # | Surface | Path / scope | Work required |
|---|---------|--------------|---------------|
| 1 | globalpipelines-orchestrator-shadow | `korenet_infrastructure/orchestration/globalpipelines_orchestrator.py` | Requires code change to leave shadowMode for non-financial domains; money domains stay propose-only permanently. |
| 2 | globalpipelines-service-shadow | `korenet_infrastructure/orchestration/globalpipelines_service.py` | shadowMode: true (lines ~160,216) |
| 3 | payments-convergence-shadow | `korenet_infrastructure/reconciliation/payments_convergence.py` | shadowMode: true (line ~588) |
| 4 | smart-contract-orchestrator | `korenet_infrastructure/services/smart_contract_orchestrator.py` | Deliberately read + propose only |
| 5 | mcp-servers-no-lick | ~113 `Tools/mcp-*` dirs | Add inbound LICK verification (X-Kore-LICK-Signature/-Timestamp/-Nonce, HMAC-SHA256, KV key) before ANY write/execute tool may be armed. Until then observe/propose-only by construction. |
| 6 | shadow-balancing-deployment | `deploy/staging/prod-deploy.yaml` | Dedicated shadow-balancing workload disposition — deploy action, separate runbook. |
| 7 | mcp-brain-layer-lick-rollout | mcp-brain-layer deploy | LICK rollout to brain-layer MCP surfaces. |
| 8 | service-inventory-shadow-adapters | `config/fleet/service-inventory.option3.yaml` | adapterHints shadow/propose text rides with the code change, not independently. |

## Explicitly NOT armed by this runbook
- All class-D financial-execution surfaces (see CLASS_D_EXCLUSION record).
- Mesh autonomy flags: autonomousPaymentExecution, autonomousSettlementExecution, autonomousGoLiveArming, autonomousCredentialProvisioning.
