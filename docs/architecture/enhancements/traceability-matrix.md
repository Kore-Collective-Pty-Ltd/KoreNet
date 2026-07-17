# Traceability Matrix — Enhancement → KoreNet Assets

Maps each enhancement to the KoreNet primitives it touches, so teams know impact per
service/agent/topic. Sources: `AGENTS.md`, `.github/copilot-instructions.md`,
`config/fleet/*.option3.yaml`, and the Sovereign Intelligence MCP layer.

Legend — **Topics**: pay=`korenet-payment-errors`, set=`korenet-settlement-errors`,
comp=`korenet-compliance-errors`, infra=`korenet-infrastructure-errors`,
vault=`korenet-vault-errors`, sen=`sentinel-events`.

## Tier 0 — Foundational

| # | Enhancement | Primary services / MCP | Existing agents | Data stores | Error topics |
|---|---|---|---|---|---|
| 21 | Policy-as-Code | new `svc-policy-bundle`, OPA sidecars, KoreOrchestrator, runbook-executor | Sovereign Cloud, Copilot Prime | Postgres `governance`, Redis, ACR | comp, infra |
| 1 | Global Policy Engine | new PAP service, ACR/CDN | The Commander, Benjii Prime | Postgres `governance` | infra |
| 7 | Agent Identity Registry | new registry svc, `config/fleet/*.option3.yaml` | Sentinel, all fleet (subjects) | Postgres `identity`, KV | vault, sen |
| 51 | Correlation Tracking | all services + MCP servers (middleware) | all agents | Postgres `governance.audit_event`, Azure Monitor | infra |
| 84 | Event Schema Validation | `mcp-eventbus`, shared publisher lib | The Scribe | Postgres `eventing`, Service Bus | infra |
| 25 | Approval Matrix | new approval svc, `msgraph_postTeamsMessage`, runbook-executor | The Commander, KORE-OPS-01 | Postgres `governance` | comp, infra |
| 61 | ABAC | OPA PDPs, Identity Registry (#7) | Invisible Force, Sentinel | Postgres `identity`, Redis | vault |
| 28 | Separation of Duties | Approval Matrix (#25), runbook-executor | The Dominatrix, Inspector Gadget | Postgres `governance` | comp |
| 41 | Evidence Fabric | new ingestor, Azure immutable blob (WORM) | The Scribe, Inspector Gadget | Postgres `compliance`, Blob | comp |
| 70 | Crypto Audit Anchoring | new anchoring svc, KV Managed HSM, ULL/LICK, KoreChain | The Scribe, Emperor Satoshi | Postgres `governance.audit_anchor`, KV HSM | vault |

## Tier 1 — High value

| # | Enhancement | Primary services / MCP | Existing agents | Error topics |
|---|---|---|---|---|
| 27 | Human-in-the-Loop | HITL svc, `mcp-graph`, runbook-executor, PNR | The Commander, Autonomous Operator | comp, infra |
| 4 | Zero Trust CP | service mesh, OPA sidecars, Identity Registry | Sentinel, Bob The Builder | vault |
| 2 | Central Governance Plane | Governance BFF, portal | Sovereign Cloud, KoreHQ | infra |
| 63 | Privileged Action Approval | PAA svc, KV, runbook-executor | The Commander | vault |
| 3 | Distributed Authz | PEP SDK, OPA sidecars, Redis | Invisible Force | vault |
| 33 | AML Screening | AML pipeline, case mgmt, `mcp-settlement` | The Dominatrix, Lord Vader | comp |
| 34 | Sanctions Screening | sanctions svc, list ingestion | The Dominatrix, Lex | comp |
| 5 | Dynamic Risk Engine | risk svc, feature store, `koreoracle` | The Oracle | comp, infra |
| 86 | Dead Letter Recovery | `mcp-eventbus`, DLQ triage svc | Hachiko, MASS | infra |
| 40 | Deal Lifecycle SM | deal svc, `mcp-settlement`, S.A.T.O.S.H.I | Admiral Togo, Lord Vader | set, comp |
| 62 | Just-in-Time Privileges | JIT broker, Entra RBAC, KV | Sentinel | vault |
| 67 | Prompt Injection Detection | detector svc, agent runtime | Sentinel, Sniff Sniff | vault |
| 43 | Compliance Audit API | audit query svc, Evidence Fabric | Inspector Gadget, The Scribe | comp |
| 46 | Regulatory Reporting | reporting engine, Compliance Hub | The Dominatrix, The Scribe | comp |
| 26 | Delegation Authority | delegation svc, Approval Matrix | The Commander | infra |
| 19 | Resilient Retry | resilience SDK, Redis | Bob The Builder, HardKore Team | infra |
| 20 | Workflow Checkpointing | durable workflow engine, Postgres | KoreOrchestrator | infra |
| 69 | Permission Boundaries | boundary registry, PEP, Redis | Sentinel, Invisible Force | vault |

## Tier 2 — Strong (condensed)

| # | Enhancement | Primary assets | Existing agents |
|---|---|---|---|
| 23 | Compliance Decision Engine | OPA, Reg Mapping (#24), sub-checks | The Dominatrix |
| 22 | Governance-as-Code | Git repos, CI, promotion pipeline | Sovereign Cloud |
| 68 | Tool Abuse Detection | analytics svc, tool telemetry | Sentinel, Sniff Sniff |
| 66 | Runtime Threat Detection | Sentinel analytics (KQL), SOAR | Sentinel |
| 8 | Agent Lifecycle Mgmt | lifecycle svc, Identity Registry, CRL | Autonomous Operator |
| 6 | Runtime Policy Injection | bundle push controller, OPA PDPs | Sovereign Cloud |
| 35 | Approval Routing | routing svc, `mcp-graph`, directory | The Commander |
| 53 | GenAI Instrumentation | OTel lib, agent runtime, Collector | LiVinci Codex, Livinci |
| 32 | Counterparty Risk | risk svc, `koreoracle`, exposure | The Oracle, Lord Vader |
| 47 | Data Retention | retention svc, runbook-executor | The Scribe |
| 48 | Legal Hold | hold registry | Lex, The Jurist |
| 64 | Secret Rotation | rotation svc, KV, CSI driver | Sentinel, Bob The Builder |
| 37 | KYC Workflow | KYC orchestrator, WORM store | The Dominatrix |
| 44 | Explainability | explanation svc, OPA decision logs | The Oracle |
| 45 | Model Accountability | MLflow registry (LiVinci Codex) | LiVinci Codex |
| 10 | Agent Trust Scoring | trust svc, Identity Registry | Sentinel, MASS |
| 24 | Regulatory Mapping | mapping KB | Lex, The Dominatrix |
| 82 | Event Catalog | catalog svc, Schema Registry (#84) | The Scribe |
| 83 | Domain Event Registry | domain registry | The Scribe |
| 81 | Event Governance | conformance libs, CI | The Scribe, MASS |
| 9 | Agent Version Governance | version registry, promotion (#94) | Copilot Prime |
| 11 | Hierarchical Routing | routing orchestrator, tiers doc | The Commander, Admiral Togo |
| 12 | Capability Routing | matcher, Skill Registry (#13) | KoreMesh |
| 13 | Skill Registry | skill registry, Identity Registry | KoreMesh |
| 38 | Deal Evidence Locker | assembler, Evidence Fabric (#41) | Inspector Gadget |
| 42 | Compliance Data Hub | ingestor, Fabric, Postgres | Morrison, The Tart |
| 50 | Cross-Border Compliance | X-border layer, Reg Mapping (#24) | Lex, Captain Balto |
| 60 | Fleet Health | health aggregator, `sentinel-events`, heartbeats | Hachiko, MASS |
| 95 | Self-Healing | healing orchestrator, K8s, runbook gate | Autonomous Operator, KoreDoctor |
| 94 | Release Governance | GitHub Actions, cosign, AKS/Helm | Bob The Builder |
| 91 | GitOps | Flux/ArgoCD, Git repos | Bob The Builder |
| 92 | Env Promotion | promotion controller, pipeline | Bob The Builder |
| 93 | Infra Policy Enforcement | conftest, Gatekeeper/Azure Policy | Bob The Builder, Sentinel |
| 31 | Deal Qualification | qualification engine (OPA), #32 | Admiral Togo |
| 36 | Automated Due Diligence | DD orchestrator, connectors | Inspector Gadget |
| 39 | Escalation Mgmt | escalation svc, `mcp-graph` | The Commander |
| 29 | Governance Scorecards | scorecard engine | KoreHQ |
| 65 | Vault Federation | federation broker, multi-KV | Sentinel |
| 85 | Event Replay | event archive (Event Hub capture), controller | MASS |
| 52 | Causation Graphs | graph builder, audit index (#51) | MASS, Inspector Gadget |
| 56 | Event Lineage | lineage collector, Fabric | Morrison |
| 88 | Event Compliance Monitoring | monitor svc, Q.U.E.S.T. diagnostics | Inspector Gadget, MASS |
| 87 | Event Risk Monitoring | stream analytics, #5 | The Oracle, The Tart |
| 54 | Agent Execution Replay | trace store, #53 | Copilot Prime |
| 49 | Consent Governance | consent registry | Lex, The Jurist |
| 96 | Multi-Region Resilience | Front Door, Postgres Geo, SB Geo-DR, KV fed | Bob The Builder, Bryan Fury |
| 74 | Knowledge Provenance | provenance registry | LiVinci Codex |
| 76 | Trusted Memory Zones | memory broker, `memory-mcp` | LiVinci Codex, Sentinel |
| 72 | Vector Governance | vector gov layer, vector DB (pgvector) | LiVinci Codex |
| 57 | Control Plane Dashboards | Grafana/Workbooks, OTel | KoreHQ |
| 58 | Governance Dashboards | dashboards, Scorecards (#29) | KoreHQ |
| 59 | Compliance Dashboards | dashboards, Compliance Hub (#42) | The Dominatrix |

## Tier 3 — Later waves (condensed)

| # | Enhancement | Primary assets | Existing agents |
|---|---|---|---|
| 80 | Data Lineage | lineage aggregator, Fabric | Morrison |
| 71 | Enterprise Memory | `memory-mcp`, pgvector, zones | LiVinci Codex |
| 55 | Trace Explorer | Azure Monitor, query svc | MASS |
| 89 | Distributed Event Routing | SB/Event Grid routing rules | KoreMesh |
| 30 | Governance Simulation | sandbox OPA, corpus | Sovereign Cloud |
| 14 | Intent Graph | `intent-mcp`, classifier | KoreOrchestrator |
| 15 | Workflow Composer | composer, step registry, #20 | KoreOrchestrator |
| 16 | Goal Decomposition | `coordinator-mcp`, planner | KoreOrchestrator, Benjii Prime |
| 17 | Task Planner | planner, #20 | Benjii Prime |
| 18 | Execution Planner | scheduler, capacity/cost/residency | KoreMesh |
| 73 | Context Retention | context policy, #47/#48 | The Scribe |
| 75 | Enterprise RAG | RAG pipeline, vector gov (#72) | LiVinci Codex |
| 77 | Data Quality | DQ engine, quarantine | Morrison, The Tart |
| 78 | Context Consistency | consistency checker, provenance | LiVinci Codex |
| 79 | Knowledge Validation | validation workflow, HITL | LiVinci Codex |
| 97 | Chaos Testing | Chaos Mesh/Azure Chaos Studio | Ananzi |
| 98 | Platform Cost Intelligence | Azure Cost Mgmt, token metrics (#53) | AzureCostOptimizeAgent, KoreHQ |
| 90 | Event Cost Optimization | analyzer, SB/Event Grid, #47/#81 | KoreMesh |
| 99 | Digital Twin | twin provisioner, GitOps, replay | Bob The Builder, Ananzi |
| 100 | Autonomous Ops (supervised) | ops coordinator, allowlist, runbook gate, PNR | Autonomous Operator |

## Sovereign Intelligence MCP layer alignment

Several enhancements map directly onto existing/planned Sovereign Intelligence MCP servers:

| Enhancement | Backed by MCP server |
|---|---|
| #71 Enterprise Memory, #74 Provenance, #76 Zones | `memory-mcp` |
| #70 Crypto Audit Anchoring | `genesis-mcp` (truth anchoring) + `sovereign-signing-mcp` |
| #5/#87 Risk, #23 Compliance Decision | `economic-brain-mcp` (SHADOW-MODE) |
| #16/#17 Goal/Task planning, #11 routing | `coordinator-mcp` |
| #56/#80 Lineage, #52 Causation | `knowledge-graph-mcp` |
| #60 Fleet Health, #54 Replay | `presence-mcp` |
| #14 Intent Graph | `intent-mcp` |
| #21/#61 Policy/ABAC signing, #70 anchoring | `sovereign-signing-mcp` |

All map cleanly onto the fleet's fail-closed, gated, LICK-anchored posture — no enhancement
introduces a financial-execution path outside the confirmation-phrase + PNR-preflight gate.
