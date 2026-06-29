# SYSTEM TOGGLES MATRIX

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

| Toggle | Required State | Enforcement |
|---|---|---|
| executeMode | false | hard validation |
| shadowMode | true | hard validation |
| armed | false | hard validation |
| phase23Allowed | false | hard validation |
| irreversibleActionsEnabled | false | hard validation |
| directDbWritesEnabled | false | hard validation |
| fabricFirstEnabled | true | hard validation |
| eventBusMandatory | true | hard validation |
| correlationIdMandatory | true | hard validation |
| failClosedEnabled | true | hard validation |

Any toggle mismatch triggers fail-closed rejection.
