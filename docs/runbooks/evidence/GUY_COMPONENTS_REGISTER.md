# GUY COMPONENTS REGISTER

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

## Mandatory Components

| Component Path | Presence | Registration Status |
|---|---|---|
| banking/swift/adapter.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| banking/wise/adapter.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| banking/webhooks/listener.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| banking/router.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| banking/failover.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| core/eventbus/bus.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| core/ledger/engine.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| core/settlement/engine.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| agents/orchestrator.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| agents/self_heal.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| iso20022/validator.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| iso20022/parser.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| proof/hash.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| proof/legal/finality.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| compliance/preclearance/engine.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| compliance/anomaly_ai/model.py | PRESENT | IMPLEMENTED_SHADOW_READY |
| dashboards/ui.jsx | PRESENT | IMPLEMENTED_SHADOW_READY |
| teams/notify.py | PRESENT | IMPLEMENTED_SHADOW_READY |

## SOURCE_GAP Policy

- Missing source components do not block SHADOW registration.
- Missing source components block any armed execution eligibility.
- All missing components require evidence closure before any promotion.

Current register state: no SOURCE_GAP entries remain for the mandatory component list above.
