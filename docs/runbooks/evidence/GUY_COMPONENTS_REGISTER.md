# Guy Components Register — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Exact components registered for the master sovereign stack. correlationId on every probe.

| # | Component path | Domain | Role |
|---|---|---|---|
| 1 | `banking/swift/adapter.py` | banking | SWIFT MT/MX adapter |
| 2 | `banking/wise/adapter.py` | banking | Wise transfer adapter |
| 3 | `banking/webhooks/listener.py` | banking | Inbound bank webhook listener |
| 4 | `banking/router.py` | banking | Rail/bank routing |
| 5 | `banking/failover.py` | banking | Auto-failover |
| 6 | `core/eventbus/bus.py` | core | EventBus publish/consume |
| 7 | `core/ledger/engine.py` | core | Ledger engine (Fabric-first) |
| 8 | `core/settlement/engine.py` | core | Settlement engine |
| 9 | `agents/orchestrator.py` | agents | Fleet orchestrator |
| 10 | `agents/self_heal.py` | agents | Self-healing |
| 11 | `iso20022/validator.py` | iso20022 | ISO 20022 validation |
| 12 | `iso20022/parser.py` | iso20022 | ISO 20022 parsing |
| 13 | `proof/hash.py` | proof | Hash linkage |
| 14 | `proof/legal/finality.py` | proof | Legal finality proof |
| 15 | `compliance/preclearance/engine.py` | compliance | Pre-clearance / sanctions |
| 16 | `compliance/anomaly_ai/model.py` | compliance | Anomaly AI model |
| 17 | `dashboards/ui.jsx` | ux | Dashboard UI |
| 18 | `teams/notify.py` | comms | Teams notification |

**Registered:** 18/18. Probe status populated per shadow run; fail-closed if any component is missing.
