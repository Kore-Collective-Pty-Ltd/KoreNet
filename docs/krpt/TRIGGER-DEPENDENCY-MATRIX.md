# Trigger Dependency Matrix

Source ownership below identifies code boundaries, not accepted operational
assignments. Human assignees and release ownership remain unconfirmed.

| Component | Dependency | Verified scope | Remaining requirement |
| --- | --- | --- | --- |
| Canonical registry | JSON catalog and schema | Current catalog validates; malformed policy values refuse | Complete metadata for other declarations; domain applicability review |
| Dispatcher | Canonical handlers, approval gate | Catalog resolution, no-gate refusal, nonce timing, bounded metrics | Authenticated grant provenance, persistent nonce store, production metric export |
| UETR field controls | UetrValidator | Supplied missing/invalid value classification | Trusted bank-source adapters; persistent audit deduplication |
| UETR HTTP | ZeroTrust and tenant claims | Controller binding and attribute tests | Full middleware and deployed route acceptance |
| UETR audit | IEventPublisher, Teams, channel config | Existing sink exercised by local runtime tests | Real delivery, ambiguous-result recovery, outage/replay rehearsal |
| API host | Fabric.Data project | Build attempted | Missing referenced bank-confirmation lookup source files |
| Sentinel | Existing tier rules and escalation services | Existing KRPT suite includes rule tests | All high-risk canonical handlers wired to real policy decisions |
| Bank/agent nodes | Existing service event contracts | No live linkage asserted | Producer-to-canonical mapping and trusted status evidence |
| Ledger/reconciliation | Existing financial domain services | Supplied comparison tests only | Transactional integrity and durable producer integration across ledgers |

Sources: [registry](../../KoreNet.Common/Krpt/KrptTriggerRegistry.cs),
[dispatcher](../../KoreNet.Common/Krpt/KrptDispatcher.cs),
[approval gate](../../KoreNet.Common/Krpt/KrptApprovalGate.cs),
[API registration](../../KoreNet.API/Program.cs),
[Fabric.Data project](../../Fabric.Data/Fabric.Data.csproj),
[existing implementation prerequisites](../../KoreNet.Common/Krpt/README.md).