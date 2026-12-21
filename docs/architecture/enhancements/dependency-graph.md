# Enhancement Dependency Graph & Build Order

Shows which enhancements depend on which, validating the wave ordering in
[`00-ranking.md`](00-ranking.md). An arrow `A --> B` means **B depends on A** (build A first).

## Foundational dependency graph (Tier 0 → downstream)

```mermaid
graph TD
  PaC[#21 Policy-as-Code]:::t0
  GPE[#1 Global Policy Engine]:::t0
  AIR[#7 Agent Identity Registry]:::t0
  COR[#51 Correlation Tracking]:::t0
  ESV[#84 Event Schema Validation]:::t0
  AM[#25 Approval Matrix]:::t0
  ABAC[#61 ABAC]:::t0
  SOD[#28 Separation of Duties]:::t0
  EVF[#41 Evidence Fabric]:::t0
  ANC[#70 Crypto Audit Anchoring]:::t0

  PaC --> GPE
  PaC --> ABAC
  PaC --> AM
  AIR --> ABAC
  ABAC --> SOD
  AM --> SOD
  COR --> EVF
  COR --> CAUS[#52 Causation Graphs]
  ANC --> EVF
  ANC --> ANY[(all audit-bearing enhancements)]
  ESV --> CAT[#82 Event Catalog]
  ESV --> EGF[#81 Event Governance]

  %% Tier-1 dependents
  AM --> HITL[#27 Human-in-the-Loop]
  SOD --> HITL
  AM --> PAA[#63 Privileged Action Approval]
  PAA --> JIT[#62 Just-in-Time Privileges]
  ABAC --> ZT[#4 Zero Trust CP]
  AIR --> ZT
  PaC --> DAL[#3 Distributed Authz]
  ABAC --> DAL
  AM --> DEL[#26 Delegation]
  AIR --> BND[#69 Permission Boundaries]

  classDef t0 fill:#1f6feb,color:#fff,stroke:#0b3d91;
```

## Deal-pipeline dependency chain

```mermaid
graph LR
  DLC[#40 Deal Lifecycle SM] --> DQ[#31 Deal Qualification]
  CPR[#32 Counterparty Risk] --> DQ
  DQ --> DD[#36 Automated Due Diligence]
  KYC[#37 KYC] --> DLC
  AML[#33 AML] --> DLC
  SAN[#34 Sanctions] --> DLC
  AM2[#25 Approval Matrix] --> DLC
  DD --> EL[#38 Deal Evidence Locker]
  EVF2[#41 Evidence Fabric] --> EL
  DLC --> EL
  ESC[#39 Escalation] --> DD
```

## Compliance & reporting chain

```mermaid
graph LR
  RME[#24 Regulatory Mapping] --> CDE[#23 Compliance Decision]
  AML3[#33 AML] --> CDE
  SAN3[#34 Sanctions] --> CDE
  CDE --> HUB[#42 Compliance Data Hub]
  EVF3[#41 Evidence Fabric] --> HUB
  HUB --> RRA[#46 Regulatory Reporting]
  HUB --> CDASH[#59 Compliance Dashboards]
  DQE[#77 Data Quality] --> HUB
  RET[#47 Data Retention] --> HOLD[#48 Legal Hold]
  ECM[#88 Event Compliance Monitoring] --> CDASH
```

## AI / agent-orchestration chain

```mermaid
graph LR
  SK[#13 Skill Registry] --> CR[#12 Capability Routing]
  AIR4[#7 Identity Registry] --> CR
  BND2[#69 Boundaries] --> CR
  CR --> HR[#11 Hierarchical Routing]
  INT[#14 Intent Graph] --> WC[#15 Workflow Composer]
  WC --> GD[#16 Goal Decomposition]
  GD --> TP[#17 Task Planner]
  TP --> EP[#18 Execution Planner]
  GENAI[#53 GenAI Instrumentation] --> MAR[#45 Model Accountability]
  MAR --> RISK[#5 Dynamic Risk]
  GENAI --> AER[#54 Agent Execution Replay]
```

## Knowledge / memory chain

```mermaid
graph LR
  PROV[#74 Provenance] --> MEM[#71 Enterprise Memory]
  ZONE[#76 Trusted Memory Zones] --> MEM
  VG[#72 Vector Governance] --> MEM
  MEM --> RAG[#75 Enterprise RAG]
  PROV --> RAG
  KVW[#79 Knowledge Validation] --> RAG
  RET2[#47 Data Retention] --> CRP[#73 Context Retention]
  CC[#78 Context Consistency] --> MEM
  LIN[#56 Event Lineage] --> DL[#80 Data Lineage]
```

## Platform-engineering chain

```mermaid
graph LR
  GAC[#22 Governance-as-Code] --> GITOPS[#91 GitOps]
  GITOPS --> IPE[#93 Infra Policy Enforcement]
  GITOPS --> EPC[#92 Env Promotion]
  EPC --> RGP[#94 Release Governance]
  FH[#60 Fleet Health] --> SH[#95 Self-Healing]
  SH --> AUTO[#100 Autonomous Ops - supervised]
  FH --> MRR[#96 Multi-Region Resilience]
  KV[#64 Secret Rotation] --> VF[#65 Vault Federation]
  VF --> MRR
```

## Build waves (from dependencies)

| Wave | Ranks | Rationale |
|---|---|---|
| **0** | 1–10 | Zero inbound dependencies; everything else consumes them. Build strictly first. |
| **1** | 11–28 | Depend only on Wave 0 primitives. |
| **2** | 29–80 | Depend on Wave 0/1; domain + operational capabilities. |
| **3** | 81–100 | Highest-order (AI planning, memory, cost, autonomy); depend broadly downstream. |

## Critical-path note

`#70 Crypto Audit Anchoring` and `#51 Correlation Tracking` are transitive dependencies of
nearly every audit-bearing enhancement — a defect there degrades the audit guarantees of the
whole platform. Treat them as **P0 with the highest test-coverage bar**.
