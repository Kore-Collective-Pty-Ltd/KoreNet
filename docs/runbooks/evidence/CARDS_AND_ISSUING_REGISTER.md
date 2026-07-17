# Cards & Issuing Register — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> KoreOne card model. Shadow mode: NO authorisation approvals executed.

## KoreOne card model
| Attribute | Value |
|---|---|
| Product | KoreOne |
| Form factors | physical, virtual |
| BIN range | `{template}` |
| Network | `{template}` |
| Funding | settlement-linked (Section F token stack) |

## Lifecycle
| Stage | Description | Shadow behaviour |
|---|---|---|
| Issue | create physical/virtual card | trace only |
| Authorisation | auth request decisioning | **simulated, never approved live** |
| Settlement linkage | link auth → settlement token | trace only |
| Fraud overlay | anomaly_ai scoring | score only |
| Compliance overlay | pre-clearance / sanctions | screen only |

## Subsystem wiring
- `CardManagementPortal.Module` (portal)
- `KoreCardOrchestrator.Module` / `CardOrchestrationService`
- `ICardsOrchestrationService` (KoreNet.API)
- Control plane: `cardportal` (NEW — added to registry)

## Shadow assertions
- [ ] `cardAuthorisation` toggle remains OFF (no live approvals)
- [ ] No PAN logged in full (masked `****-****-****-1234`)
- [ ] Fail-closed on missing compliance result
