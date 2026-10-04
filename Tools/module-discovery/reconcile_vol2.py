#!/usr/bin/env python3
"""
Reconcile the KoreNation Volume II register (150 records, KN-001..KN-150)
against this repository and emit the machine-readable companion registry per
the section-05 schema.

Reconciliation rule (conservative, per Volume II truth model):
  - Evidence paths verified on disk upgrade the record to at most
    DEPLOYMENT EVIDENCED (deployable packaging) or IMPLEMENTATION EVIDENCED.
  - No repo evidence -> keep the declared Volume II status.
  - PRODUCTION VERIFIED is never assigned here; external truth is not inferred.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from discover_estate import REPO, classify_dir, yq  # noqa: E402

OUT = REPO / "config" / "registry" / "module-register.vol2.yaml"

# id, name, domain, description, provenance, declared status, academy, omega,
# evidence paths, note, optional status cap (evidence is adjacent, not the
# literally-named component — reconciled status never exceeds the cap)
KN = [
("KN-001","KoreNation","Governance / Trust","Constitutional trust anchor and neutral delegation layer for the wider Kore ecosystem.","Publication","SOURCE VERIFIED","KAC-FND-110","OmegaFull: register; OmegaFinal: policy/context",
 ["KoreNation.Module","KoreNation.Genesis","config/korenation","src/KoreNet.Ksscp/Policy/KoreNationConstitutionalGuardrail.cs","src/KoreNet.Sovereign/Engines/ConstitutionalEngine.cs"],""),
("KN-002","Kore Society Sovereign DAO Co-Operative","Governance","Co-operative governance layer defining participation, delegation, accountability and institutional oversight.","Publication","SOURCE VERIFIED","KAC-GOV-1301","OmegaFull: register; OmegaFinal: governance context",
 ["KoreVaultDAO.Module","src/KoreNet.Sovereign/Engines/ConstitutionalEngine.cs"],""),
("KN-003","KSSCP","Control Plane","Sovereign Control Plane for registry, policy, orchestration, attestation, certification, cutover and rollback.","Publication","SOURCE VERIFIED","KAC-FND-120","OmegaFull + OmegaFinal core",
 ["src/KoreNet.Ksscp","src/KoreNet.Ksscp.Functions","src/KoreNet.Ksscp.Sidecar","config/ksscp"],""),
("KN-004","Kore Collective","Treasury / Institutional","Operational treasury and institutional execution layer under governed authority and evidence boundaries.","Publication","SOURCE VERIFIED","KAC-GOV-1310","OmegaFull: register; OmegaFinal: governed workflows",
 ["services/korecollect"],""),
("KN-005","KoreID","Identity","Canonical identity and correlation layer for entities, workloads, transactions and evidence.","Publication","SOURCE VERIFIED","KAC-FND-130","OmegaFull + OmegaFinal identity context",
 ["KoreID.Module","KoreID.Module.Tests","services/koreid-platform","config/koreid"],""),
("KN-006","KorePassport","Identity / Privacy","Purpose-bound disclosure and access-policy layer for controlled sharing and minimization.","Publication","SOURCE VERIFIED","KAC-PAS-1201","OmegaFull: register; OmegaFinal: policy-aware access",
 ["KorePassport.Module"],""),
("KN-007","Information Genesis","Evidence / Provenance","Provenance and history fabric recording origin, lineage, versions and contextual evidence.","Publication","SOURCE VERIFIED","KAC-INF-1140","OmegaFull evidence graph",
 ["src/KoreNet.Genesis","KoreNation.Genesis.Module","Genesis.Reconcile.Service"],""),
("KN-008","Entanglement Fabric","Graph / Intelligence","Relationship intelligence fabric connecting identities, transactions, infrastructure and evidence.","Publication","SOURCE VERIFIED","KAC-ENT-1130","OmegaFull dependency/relationship graph",
 ["src/KoreNet.Qgm"],"QGM graph infra evidenced; dedicated entanglement component not separately named in repo","IMPLEMENTATION EVIDENCED"),
("KN-009","Awareness, Presence & Observability","Observability","Contextual state layer combining health, presence, environment and operational awareness.","Publication","SOURCE VERIFIED","KAC-AWR-1150","OmegaFinal situational context",
 ["src/KoreNet.Observability"],""),
("KN-010","Unification & Convergence","Convergence","Coherent-state resolution across multiple evidence sources without erasing source-of-truth boundaries.","Publication","SOURCE VERIFIED","KAC-UNI-1160","OmegaFinal convergence logic",
 ["services/payment-confirmation-fabric/pcf/convergence.py"],"PCF convergence component evidenced; platform-level unification fabric not separately named"),
("KN-011","QGM Infinity","Graph / Quantum","Recursive graph-of-graphs architecture for system relationships, context and global capability awareness.","Publication","SOURCE VERIFIED","KAC-QGM-1120","OmegaFull knowledge topology",
 ["src/KoreNet.Qgm","src/KoreNet.Qgm.Tests"],""),
("KN-012","Kore Cognitive Feedback Fabric","AI / ML","Governed AI/ML feedback loops for continuous improvement bounded by policy and evidence.","Publication","SOURCE VERIFIED","KAC-AI-1110","OmegaFinal cognitive feedback",
 ["KoreAI.Integration.Module","AzureAIFoundry.Module","NvidiaAIFoundry.Integration.Module"],"AI integration modules evidenced; feedback-fabric loop component not separately named","IMPLEMENTATION EVIDENCED"),
("KN-013","KoreAgent Ecosystem","Agents","Purpose-driven agent workforce with scoped capabilities, tools, policy, supervision and audit.","Publication","SOURCE VERIFIED","KAC-AGT-601","OmegaFull + OmegaFinal agent fabric",
 [".github/agents","agents","config/fleet/orchestration-agents.option3.yaml"],""),
("KN-014","Trust Anchor","Trust / Security","Cryptographic and institutional trust layer for verifiable identities, attestations and approvals.","Publication","SOURCE VERIFIED","KAC-TRU-730","OmegaFinal trust gates",
 ["src/KoreNet.Ksscp/Trust/KoreTrustAnchor.cs","certificates","config/certificates","trusted-authorities.template.json"],""),
("KN-015","Monetary Layer","Finance","Programmable financial abstraction connecting policy, routing, ledgers, settlement and treasury.","Publication","SOURCE VERIFIED","KAC-MON-430","OmegaFinal financial orchestration",
 ["src/KoreNet.Ksscp/Monetary/MonetaryLayerRouter.cs","src/KoreNet.Ksscp/Monetary/MonetaryLayerEnvelope.cs","MoneySupply.Module","KoreNet.Ledger.Core","Treasury.Module"],""),
("KN-016","Bank Agent Node","Bank / Node","Institutional bank proxy workload carrying bank identity, capabilities, health, connectivity and evidence.","Publication","SOURCE VERIFIED","KAC-BNK-210","OmegaFinal bank execution plane",
 ["services/bank-agent-node","services/bank-node","services/fnb-bank-node","services/fnb-agent-node"],""),
("KN-017","Kore Edge Node","Edge / Node","Kore-side proxy workload providing controlled edge execution and integration to partner environments.","Publication","SOURCE VERIFIED","KAC-NOD-620","OmegaFinal edge execution plane",
 ["EdgeNode.Service","EdgeNode.Service.Tests","services/fnb-edge","services/edge-gateway"],""),
("KN-018","SuperNodes & Trusted Topology","Topology","Federated infrastructure pattern for trusted regional, institutional and specialized nodes.","Publication","SOURCE VERIFIED","KAC-NOD-620","OmegaFull topology; OmegaFinal routing context",
 ["KoreNet.Topology","config/fleet/quantum-sovereign-mesh-topology.option3.yaml","SatelliteMesh.Module"],"topology configs evidenced; no component literally named supernodes","IMPLEMENTATION EVIDENCED"),
("KN-019","Bank Truth Root","Bank Evidence","Bank-evidence abstraction preserving actual external bank posting as distinct from internal state.","Publication","SOURCE VERIFIED","KAC-BNK-201","OmegaFinal evidence gate",
 ["src/KoreNet.LedgerTruth","src/KoreNet.Ksscp/Feeds/TruthFeedService.cs","src/KoreNet.Ksscp/Feeds/TruthAdapters.cs"],"Truth feed/adapters implement the internal-vs-external separation; no component literally named BankTruthRoot","IMPLEMENTATION EVIDENCED"),
("KN-020","Ledger Truth Fabric","Ledger","Reconciliation fabric comparing operational, shadow and external ledger evidence and resolving divergence.","Publication","SOURCE VERIFIED","KAC-LED-410","OmegaFinal reconciliation",
 ["src/KoreNet.LedgerTruth","src/Reconciliation.Engine","KoreReconcile.Core","KoreReconcile.Module","Genesis.Reconcile.Service"],""),
("KN-021","Universal Settlement","Settlement","Settlement-orchestration layer coordinating internal state with external rails and evidence.","Publication","SOURCE VERIFIED","KAC-SET-420","OmegaFinal settlement orchestration",
 ["services/koresettle","KoreSettlement.Module","AtomicSettlement.Module","SettlementClearing.Module","src/Settlement.StateMachine"],""),
("KN-022","Nostro & Vostro Truth","Treasury / Reconciliation","Correspondent-liquidity evidence and reconciliation across nostro/vostro relationships.","Publication","SOURCE VERIFIED","KAC-TRE-250","OmegaFinal treasury evidence",
 ["NostroManagement.Module","config/nostro","services/payment-confirmation-fabric/pcf/nostro.py"],""),
("KN-023","Payment Confirmation Service","Payments / Evidence","Canonical service for delivery, posting, confirmation, UETR and transaction-evidence state.","Publication + repository","IMPLEMENTATION EVIDENCED","KAC-PAY-230","OmegaFinal payment confirmation fabric",
 ["services/payment-confirmation-fabric","services/payment-confirmation-reconciler"],""),
("KN-024","Omega Sovereign Finality","Omega / Evidence","Evidence-driven finality layer that certifies only state proved by required evidence and gates.","Publication","SOURCE VERIFIED","KAC-FIN-440","OmegaFinal finality",
 ["src/KoreNet.Ksscp/Finality/FinalityCertificateService.cs","src/KoreNet.Ksscp/Finality/FinalityConsensusEngine.cs","src/KoreNet.Ksscp/Finality/FinalityEvidenceGraph.cs","Sentinel.LedgerFinality","PaymentFinality.Module","KoreNet.OmegaEngine"],""),
("KN-025","KRPT Fabric","Events / Automation","Event and trigger architecture for governed automation, domain triggers and execution modes.","Publication + repository","IMPLEMENTATION EVIDENCED","KAC-KRP-650","OmegaFinal trigger fabric",
 ["config/krpt","OMEGAFINAL-LIBRARY/04_KRPT_TRIGGERS","KoreNet.Krpt.Tests"],""),
("KN-026","Communications Fabric","Integration","Multi-transport integration fabric spanning messages, events, APIs and institutional communications.","Publication","SOURCE VERIFIED","KAC-COM-330","OmegaFinal integration fabric",
 ["config/fleet/communication-fabric.v777.yaml","Teams.Integration.Module","MSTeamsNotification.Module","KoreNet.Teams"],""),
("KN-027","Security Abstraction Layer","Security","Reusable zero-trust security contract for services, agents, gateways, tenants and workloads.","Publication","SOURCE VERIFIED","KAC-SEC-710","OmegaFinal security policy fabric",
 ["src/KoreNet.Ksscp/Security/KoreSecurityAbstractionLayer.cs","Common.Fabric/Security","KoreQuantum.Security","SovereignEnvelope"],""),
("KN-028","Cross-Tenant Trust Federation","Federation","Federated institutional trust layer for controlled cross-tenant delegation and shared evidence.","Publication","SOURCE VERIFIED","KAC-FED-740","OmegaFinal federation context",
 ["src/KoreNet.Ksscp/Trust/CrossTenantTrustFabric.cs","services/tenant-platform","Treaty.Module"],""),
("KN-029","Ops & Treasury Ops","Operations","Bounded operational collaboration layer for platform and treasury execution, escalation and approvals.","Publication","SOURCE VERIFIED","KAC-OPS-920","OmegaFinal operational workflows",
 ["KoreOps.Module","Operations","src/KoreNet.Ops.Workers","src/KoreNet.Ops.Domain"],""),
("KN-030","Command Centers","Operations / UX","Operational truth surfaces for executives, operations, treasury, security and technical teams.","Publication","SOURCE VERIFIED","KAC-CMD-930","OmegaFull read model / OmegaFinal control surface",
 ["src/KoreNet.Ksscp/Status/KsscpCommandCenterService.cs","GeneralBenjii.CommandCenter.Module","services/command-dashboard","charts/controlcenter"],""),
("KN-031","KoreValues","Core Platform","Governed value representation and value-domain service referenced by the core architecture index.","Architecture index","SOURCE VERIFIED","KAC-FND-101","OmegaFull capability",
 ["KoreValues.Module","charts/korevalues-module"],""),
("KN-032","KoreVault","Vault","Asset container and control fabric supporting governed holdings, permissions and release flows.","Architecture + regulator pack","IMPLEMENTATION EVIDENCED","KAC-VLT-501","OmegaFinal vault capability",
 ["KoreVault.Module","KoreVault.Master","KoreVault.Master.Tests","KoreVaultDAO.Module","charts/korevault-ledger"],""),
("KN-033","KorePayX","Payments","Payment capability family supporting initiation, processing and routing/settlement integration.","Architecture index","SOURCE VERIFIED","KAC-PAY-220","OmegaFinal payments capability",
 ["KorePayX.Module","KorePay.Module","services/korepay"],""),
("KN-034","KoreRouter","Routing","Policy-aware routing service for selecting authorized payment/provider paths and execution routes.","Architecture index","SOURCE VERIFIED","KAC-PAY-220","OmegaFinal routing",
 ["KoreRouter.Module","charts/korerouter-module"],""),
("KN-035","Kore Oracle","Oracle","Trusted oracle interface supplying governed external or derived information to workflows.","Architecture index","SOURCE VERIFIED","KAC-API-1220","OmegaFinal data/oracle integration",
 ["KoreOracle.Module","charts/koreoracle-module","services/swift-gpi-oracle","src/Liquidity.Oracle"],""),
("KN-036","KoreOrchestrator","Orchestration","Service orchestration component coordinating multi-step workflows under policy and evidence controls.","Architecture index","SOURCE VERIFIED","KAC-OMG-640","OmegaFinal orchestration",
 ["KoreOrchestrator.Module","KoreOrch.Module","KoreChain.Orchestration.Module","Enterprise.Orchestration.Module"],""),
("KN-037","KoreChain / EVM","Blockchain","Blockchain integration and validator family for EVM and other supported networks.","Architecture + regulator pack","IMPLEMENTATION EVIDENCED","KAC-CHN-510","OmegaFull + OmegaFinal chain capability",
 ["KoreChain.Module","KoreChain.Validators","charts/korechain-api","charts/korechain-listener","services/korechain-settlement"],""),
("KN-038","Hyperledger Integration","DLT / Proof","Permissioned proof and endorsement integration for controlled transaction evidence.","Architecture","SOURCE VERIFIED","KAC-HLF-530","OmegaFull proof fabric",
 ["chaincode"],"","IMPLEMENTATION EVIDENCED"),
("KN-039","Sentinel","Observability","Platform-wide monitoring, alerting and security-observability family.","Architecture + regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-901","OmegaFinal observability",
 ["Sentinel.Module","Sentinel.Core","KoreSentinel.Module","src/KoreNet.Sentinel","services/sentinel-dashboard"],""),
("KN-040","OmniVision","Observability / UX","Centralized operational visualization and truth-surface capability for platform state.","Architecture + regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-901","OmegaFull read surface",
 ["OmniView.Module","OmniView","services/omniview","services/sentinel-omniview"],""),
("KN-041","Logic Apps Fabric","Automation","Workflow automation family for onboarding, payments, reconciliation, evidence, certification and incidents.","Architecture","SOURCE VERIFIED","KAC-AZR-840","OmegaFinal workflow automation",
 ["config/fleet/logic-app-inventory.v1.json","OMEGAFINAL-LIBRARY/02_LOGIC_APPS"],""),
("KN-042","Agent Fleet","Agents","Collection of governed operational, technical and institutional agents registered into the agent fabric.","Architecture","SOURCE VERIFIED","KAC-AGT-601","OmegaFull + OmegaFinal agent registry",
 [".github/agents","config/fleet/orchestration-agents.option3.yaml","config/fleet/service-inventory.option3.yaml"],""),
("KN-043","API Gateway","Gateway","Primary controlled API boundary with authentication, authorization, rate limits, telemetry and versioning.","Architecture","SOURCE VERIFIED","KAC-API-1220","OmegaFinal gateway",
 ["src/Explorer.ApiGateway","charts/api-gateway","ESSL/services/api-gateway","config/api"],""),
("KN-044","KoreID Gateway","Gateway / Identity","Gateway enforcing identity-aware access and KoreID correlation.","Architecture","SOURCE VERIFIED","KAC-API-1220","OmegaFinal gateway",
 ["KoreID.Module","services/koreid-platform"],"Identity plane evidenced; a separately-named KoreID Gateway workload is not in repo","IMPLEMENTATION EVIDENCED"),
("KN-045","Bank Gateway","Gateway / Bank","Boundary for approved bank interfaces, connectivity and bank-specific controls.","Architecture","SOURCE VERIFIED","KAC-BNK-201","OmegaFinal gateway",
 ["services/bank-agent-node","GBCC.Module","EmiratesIslamicBank.Module"],"bank boundary services evidenced; no component literally named BankGateway","IMPLEMENTATION EVIDENCED"),
("KN-046","Payment Gateway","Gateway / Payments","Controlled boundary for payment initiation, mapping, routing and result handling.","Architecture","SOURCE VERIFIED","KAC-PAY-220","OmegaFinal gateway",
 ["services/payment","KoreCardGateway.Module","SwiftGateway.Module"],""),
("KN-047","Settlement Gateway","Gateway / Settlement","Controlled boundary for settlement instructions, confirmations and evidence exchange.","Architecture","SOURCE VERIFIED","KAC-SET-420","OmegaFinal gateway",
 ["services/korechain-settlement","SettlementClearing.Module"],"settlement boundary services evidenced; no component literally named SettlementGateway","IMPLEMENTATION EVIDENCED"),
("KN-048","Vault Gateway","Gateway / Vault","Controlled boundary for vault operations and authorization enforcement.","Architecture","SOURCE VERIFIED","KAC-VLT-501","OmegaFinal gateway",
 ["KoreVault.Module","Fabric.Data/Services/VaultGrpcService.cs"],"vault boundary services evidenced; no component literally named VaultGateway","IMPLEMENTATION EVIDENCED"),
("KN-049","Blockchain Gateway","Gateway / Blockchain","Normalized governed boundary into supported blockchain networks and validators.","Architecture","SOURCE VERIFIED","KAC-CHN-510","OmegaFinal gateway",
 ["KoreChain.Validators","charts/korechain-api"],""),
("KN-050","Hyperledger Gateway","Gateway / DLT","Controlled interface into permissioned proof and endorsement services.","Architecture","SOURCE VERIFIED","KAC-HLF-530","OmegaFinal gateway",
 ["chaincode"],"chaincode dir evidenced; no gateway workload literally named HyperledgerGateway","IMPLEMENTATION EVIDENCED"),
("KN-051","Oracle Gateway","Gateway / Data","Boundary for trusted oracle/data-source access and validation.","Architecture","SOURCE VERIFIED","KAC-API-1220","OmegaFinal gateway",
 ["KoreOracle.Module","services/swift-gpi-oracle"],"oracle services evidenced; no component literally named OracleGateway","IMPLEMENTATION EVIDENCED"),
("KN-052","Router Gateway","Gateway / Routing","Interface exposing approved routing decisions and route execution controls.","Architecture","SOURCE VERIFIED","KAC-PAY-220","OmegaFinal gateway",
 ["KoreRouter.Module","charts/korerouter-module"],""),
("KN-053","Agent Gateway","Gateway / Agents","Capability-scoped gateway for agent actions, tools and supervision.","Architecture","SOURCE VERIFIED","KAC-AGT-610","OmegaFinal gateway",
 ["services/chat-gateway","config/fleet/agent-runtime-contract.v1.yaml"],"agent-facing gateway + runtime contract evidenced","IMPLEMENTATION EVIDENCED"),
("KN-054","Edge Gateway","Gateway / Edge","Boundary between KoreNet control/services and distributed edge workloads.","Architecture","SOURCE VERIFIED","KAC-NOD-620","OmegaFinal gateway",
 ["services/edge-gateway","EdgeNode.Service"],""),
("KN-055","Data Gateway","Gateway / Data","Controlled data-access boundary with identity, telemetry and governance.","Architecture","SOURCE VERIFIED","KAC-DAT-801","OmegaFinal gateway",
 ["Fabric.Data","charts/fabric-data"],"gRPC data service evidenced; no component literally named DataGateway","IMPLEMENTATION EVIDENCED"),
("KN-056","Event Gateway","Gateway / Events","Boundary for events, topics, subscriptions, replay, correlation and delivery controls.","Architecture","SOURCE VERIFIED","KAC-COM-330","OmegaFinal gateway",
 ["src/Common.Eventing","config/fleet/eventbus-message-schema.v1.json"],"eventing infrastructure + schema evidenced; no component literally named EventGateway","IMPLEMENTATION EVIDENCED"),
("KN-057","Quantum Security Gateway","Gateway / Security","Security boundary for cryptographic agility and quantum-readiness controls.","Architecture","SOURCE VERIFIED","KAC-SEC-720","OmegaFinal security gateway",
 ["KoreQuantum.Security","QuantumHandshake.Module","src/KoreNet.Ksscp/Trust/KoreQuantumHandshake.cs"],""),
("KN-058","Operations Gateway","Gateway / Operations","Controlled entry point for approved operational actions and command-center integrations.","Architecture","SOURCE VERIFIED","KAC-OPS-920","OmegaFinal gateway",
 ["KoreOps.Module","Fabric.Data/Services/OpsControlPlaneGrpcService.cs"],"ops control-plane service evidenced; no component literally named OperationsGateway","IMPLEMENTATION EVIDENCED"),
("KN-059","Support Gateway","Gateway / Support","Boundary for diagnostics, knowledge, incident data and escalation actions.","Architecture","SOURCE VERIFIED","KAC-SUP-940","OmegaFinal support gateway",
 ["KoreDoctor.Module"],"Diagnostics plane evidenced; dedicated support-gateway workload not separately named","IMPLEMENTATION EVIDENCED"),
("KN-060","GBCC Gateway","Gateway","Specialized governed gateway class referenced by the architecture fabric.","Architecture","SOURCE VERIFIED","KAC-API-1220","OmegaFull registered; orchestration TBD",
 ["GBCC.Module","GBCC.PerBankAutomation.Module","GBCC.TransactionFlow","services/gbcc-dashboard"],""),
("KN-061","GBA Gateway","Gateway","Specialized governed gateway class referenced by the architecture fabric.","Architecture","SOURCE VERIFIED","KAC-API-1220","OmegaFull registered; orchestration TBD",
 ["GBA.Module"],""),
("KN-062","Azure SQL Operational Data","Data","Primary relational operational-data capability for transactional platform state.","Architecture","SOURCE VERIFIED","KAC-DAT-801","OmegaFull data capability",
 ["src/KoreNet.AzureSql","src/KoreNet.AzureSql.Host","charts/database"],""),
("KN-063","Cosmos Projections","Data","Distributed projection capability for selected non-authoritative views and graph/distributed access patterns.","Architecture","SOURCE VERIFIED","KAC-DAT-810","OmegaFull data capability",
 ["src/KoreNet.Ksscp/Persistence/CosmosKsscpRegistry.cs"],"Cosmos persistence registry evidenced; dedicated projections component not separately named","IMPLEMENTATION EVIDENCED"),
("KN-064","Microsoft Fabric / OneLake","Analytics","Analytics and historical data fabric for reporting, reconciliation and insights.","Architecture","SOURCE VERIFIED","KAC-FAB-820","OmegaFull analytics capability",
 ["MicrosoftFabric.Integration.Module","MicrosoftFabric.Integration.Module.Tests","fabric-config"],""),
("KN-065","Eventhouse / KQL","Analytics / Telemetry","High-volume event and telemetry analytics used for operational and historical analysis.","Architecture","SOURCE VERIFIED","KAC-FAB-820","OmegaFull analytics capability",
 ["MicrosoftFabric.Integration.Module"],"Fabric integration module evidenced; Eventhouse/KQL workload not separately named","IMPLEMENTATION EVIDENCED"),
("KN-066","Service Bus Fabric","Messaging","Command and domain-event transport with queues, topics, subscriptions, retries and dead-letter handling.","Architecture + runtime evidence","IMPLEMENTATION EVIDENCED","KAC-AZR-840","OmegaFinal messaging backbone",
 ["Common.Fabric/Configuration/AzureServiceBusManagedPolicy.cs","config/SERVICEBUS_KEYVAULT_REFERENCE.md","config/messaging"],""),
("KN-067","Event Grid Fabric","Events","Azure/resource event-driven integration capability for reactive workflows.","Architecture","SOURCE VERIFIED","KAC-AZR-840","OmegaFinal event integration",
 ["AzureEventGrid.Integration.Module","ControlPlaneEvents"],""),
("KN-068","Event Hubs Fabric","Streaming","High-volume streaming backbone for telemetry and event ingestion.","Architecture","SOURCE VERIFIED","KAC-AZR-840","OmegaFull/OmegaFinal streaming",
 ["Common.Fabric/Messaging/EventHubMirroringMessageBus.cs","Common.Fabric/Messaging/IKoreEventHubPublisher.cs"],"EventHub publisher/mirroring bus evidenced"),
("KN-069","AKS Platform","Compute","Kubernetes execution platform for containerized KoreNet workloads with governed identity/networking/observability.","Architecture + runtime evidence","IMPLEMENTATION EVIDENCED","KAC-AKS-830","Runtime foundation",
 ["korenet-aks-infra","k8s","k8s-deploy","charts/korenet-umbrella"],""),
("KN-070","ACR / Artifact Registry","DevSecOps","Artifact registry supporting provenance, signing, SBOM, vulnerability controls and retention.","Architecture","SOURCE VERIFIED","KAC-DEV-850","Release foundation",
 [".acr","deploy_packages"],""),
("KN-071","Entra / Workload Identity","Identity","Identity and access plane for users, managed identities, workloads and RBAC.","Architecture","SOURCE VERIFIED","KAC-IAM-1210","Identity foundation",
 ["KoreNet.Auth","config/fleet/agent-runtime-contract.v1.yaml"],""),
("KN-072","Key Vault / HSM Fabric","Security","Secrets, certificates, key lifecycle and hardware-backed security services where required.","Architecture","SOURCE VERIFIED","KAC-SEC-720","Security foundation",
 ["Common.Fabric/Gating/KeyVaultLickKeyProvider.cs","Tools/azure_kv_helpers.py","config/SERVICEBUS_KEYVAULT_REFERENCE.md","certs"],""),
("KN-073","Azure Monitor / App Insights / OTel","Observability","Metrics, traces, logs and APM capability for correlated end-to-end observability.","Architecture","SOURCE VERIFIED","KAC-OBS-901","OmegaFinal observability inputs",
 ["src/KoreNet.Observability","Monitoring.Module","charts/monitoring"],""),
("KN-074","Sovereign Registry","Control Plane","Registry of resources, nodes, agents, banks, regions, workloads, releases, evidence and certifications.","Architecture","SPECIFIED","KAC-FND-120","OmegaFull registry core",
 ["src/KoreNet.Ksscp/Persistence/CosmosKsscpRegistry.cs","src/KoreNet.Ksscp/Persistence/JsonFileKsscpRegistry.cs","src/KoreNet.Ksscp/Persistence/KsscpRegistries.cs","config/fleet/service-inventory.option3.yaml","config/fleet/sovereign-ecosystem-registry.yaml"],"KSSCP registry implementations + fleet registry manifests evidenced"),
("KN-075","Policy Engine","Control Plane","Policy decision capability covering jurisdiction, deployment, agents, financial limits, security and release gates.","Architecture","SPECIFIED","KAC-GOV-1330","OmegaFinal policy core",
 ["src/KoreNet.Ksscp/Policy/SovereignNonOverridePolicy.cs","src/KoreNet.Sovereign/Engines/MonetaryGuardrailEngine.cs","KoreNet.Governance","config/governance"],"Policy/guardrail engines evidenced"),
("KN-076","Sovereign Orchestrator","Control Plane","Topology, deployment, bank/edge fan-out, validation, cutover and rollback orchestration.","Architecture","SPECIFIED","KAC-FND-120","OmegaFinal orchestration core",
 ["src/KoreNet.Sovereign/Engines/SovereignOrchestrationEngine.cs","src/KoreNet.Sovereign","KoreNet.Sovereign.Core","CelestialQuantumOrchestrator.Module","config/fleet/e2e-production-orchestration.yaml"],"SovereignOrchestrationEngine implementation evidenced"),
("KN-077","Attestation Service","Evidence","Identity, source, build, artifact, deployment, configuration, security and readiness attestation capability.","Architecture","SPECIFIED","KAC-TRU-730","OmegaFinal evidence gates",
 ["Tools/counterparty-attestation","config/provenance"],"attestation tooling/config evidenced; dedicated attestation service not separately named","IMPLEMENTATION EVIDENCED"),
("KN-078","Certification Engine","Evidence / Governance","Calculates certification state from evidence and mandatory gates rather than assertion.","Architecture","SPECIFIED","KAC-AUD-1020","OmegaFinal certification gates",
 ["config/certification","services/korecert","certification"],"certification service/config evidenced","IMPLEMENTATION EVIDENCED"),
("KN-079","KoreEntanglementRegistry","Correlation","Cross-domain correlation spine linking identities, account references, transactions, DLT proofs, deployments and evidence.","Architecture","SPECIFIED / NET-NEW","KAC-ENT-1130","OmegaFull graph spine",
 ["src/KoreNet.Qgm"],"Graph substrate evidenced; entanglement-registry service not separately named","IMPLEMENTATION EVIDENCED"),
("KN-080","Desired State Manifest","Governance / Deployment","Machine-readable desired-state definition used to reconcile intended architecture against deployed state.","Programme architecture","SPECIFIED","KAC-GOV-1330","OmegaFull desired state / OmegaFinal reconciliation",
 ["src/KoreNet.Ksscp/Onboarding/PairingManifest.cs","src/KoreNet.Ksscp/Onboarding/ManifestPairingEvaluator.cs","config/fleet/hybrid-shared-contract.option3.yaml","config/fleet/service-inventory.option3.yaml"],"Pairing manifests + fleet desired-state manifests evidenced"),
("KN-081","KoreNet.API","API / Core Platform","Main HTTP/REST API surface exposing approved KoreNet platform functionality.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-API-1220","OmegaFinal API surface",
 ["KoreNet.API","KoreNet.API.Tests","api","v13api"],""),
("KN-082","Fabric.Data","Data / gRPC","gRPC data-service family described as serving vault, transaction and compliance data.","Regulator pack + repository path","IMPLEMENTATION EVIDENCED","KAC-DAT-801","OmegaFull data service",
 ["Fabric.Data","charts/fabric-data"],""),
("KN-083","VaultGrpcService","Vault / gRPC","gRPC service handling KoreVault operations and broadcasting governed state to liquidity visibility layers.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-VLT-501","OmegaFinal vault service",
 ["Fabric.Data/Services/VaultGrpcService.cs","Fabric.Data/Services/PayLockXVaultGrpcService.cs"],""),
("KN-084","Universal Liquidity Layer (ULL)","Liquidity","System-wide liquidity visibility layer receiving vault-related operational state.","Regulator pack","SOURCE VERIFIED","KAC-TRE-240","OmegaFull liquidity capability",
 ["ULL.Module","LICK.Module/Services/ULLLiquidityEngine.cs"],""),
("KN-085","KoreChain.Validators","Blockchain","Validator package providing chain-specific integration across supported blockchain families.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-CHN-510","OmegaFinal blockchain execution",
 ["KoreChain.Validators","KoreChain.Validators.Tests"],""),
("KN-086","ValidatorCoordinatorService","Blockchain / Routing","Routes blockchain requests to the appropriate chain-specific validator according to blockchain type.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-CHN-520","OmegaFinal validator routing",
 ["KoreChain.Validators/Services"],"Validator service family incl. coordinator-style routing evidenced in Services/","IMPLEMENTATION EVIDENCED"),
("KN-087","LICK","Security / Authentication","Ledger-Independent Cryptographic Key authentication capability using signed request validation and threshold authorization.","Regulator pack + repository chart","IMPLEMENTATION EVIDENCED","KAC-SEC-720","Security control; OmegaFinal authentication",
 ["LICK.Module","LICKSovereign.Module","universal_lick","charts/lick-module","KoreNet.Tools.LickSigner"],""),
("KN-088","LickKeyService","Security / Keys","Service responsible for LICK key retrieval, signature generation and validation.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-SEC-720","Security supporting service",
 ["Common.Fabric/Security/LickKeyService.cs","Common.Fabric/Security/LickKeyVaultService.cs","Common.Fabric.Tests/Security/LickKeyServiceTests.cs"],""),
("KN-089","KorePulse","Observability","Real-time health-monitoring service exposing health metrics for KoreNet workloads.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-910","OmegaFinal health signal",
 ["KorePulse.Module","charts/korepulse-module"],""),
("KN-090","KoreGuard","Security / ML","ML-based security component for anomaly detection and threat analysis.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-910","OmegaFinal security signal",
 ["KoreGuard.Module"],""),
("KN-091","KoreDoctor","Diagnostics","Health-diagnostics service for troubleshooting system conditions and operational failures.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-910","Support/operations diagnostic",
 ["KoreDoctor.Module","charts/koredoctor-module"],""),
("KN-092","Omniview Dashboard","Observability / UI","Centralized dashboard surface for system-wide operational visibility.","Regulator pack","IMPLEMENTATION EVIDENCED","KAC-OBS-901","OmegaFull read surface",
 ["services/omniview","services/sentinel-omniview","OmniView"],""),
("KN-093","Payment Confirmation Fabric (PCF)","Payments / Evidence","Repository service implementing payment-confirmation assurance, evidence and lifecycle logic.","Repository evidence","IMPLEMENTATION EVIDENCED","KAC-PAY-230","OmegaFinal confirmation service",
 ["services/payment-confirmation-fabric"],""),
("KN-094","PCF Assurance","Payments / Evidence","PCF component for assurance logic and confirmation-quality evaluation.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/assurance.py"],""),
("KN-095","PCF Authority","Payments / Governance","PCF component concerned with authority/state-source rules for payment confirmation.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/authority.py"],""),
("KN-096","PCF Convergence","Payments / Convergence","PCF component for converging confirmation evidence into governed state.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/convergence.py"],""),
("KN-097","PCF Data Estate","Payments / Data","PCF component representing payment-confirmation data-estate integration.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/dataestate.py"],""),
("KN-098","PCF Event Engine","Payments / Events","PCF event-handling component for confirmation lifecycle events.","Repository component","DISCOVERED SOURCE","KAC-COM-330","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/engine.py","services/payment-confirmation-fabric/pcf/events.py"],""),
("KN-099","PCF Evidence Access","Payments / Evidence","PCF component controlling retrieval/access to confirmation evidence.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal capability",
 ["services/payment-confirmation-fabric/pcf/evidence_access.py"],""),
("KN-100","PCF Flight Recorder","Audit / Payments","PCF component capturing lifecycle trace/evidence for audit and troubleshooting.","Repository component","DISCOVERED SOURCE","KAC-AUD-1010","PCF internal evidence capability",
 ["services/payment-confirmation-fabric/pcf/flightrecorder.py"],""),
("KN-101","PCF Gateway","Payments / Gateway","PCF-facing gateway component for controlled integration to payment-confirmation functions.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal gateway",
 ["services/payment-confirmation-fabric/pcf/gateway.py"],""),
("KN-102","PCF Lifecycle Ops","Payments / Operations","PCF component for operational lifecycle actions and state transitions.","Repository component","DISCOVERED SOURCE","KAC-OPS-920","PCF internal operations",
 ["services/payment-confirmation-fabric/pcf/lifecycle_ops.py"],""),
("KN-103","PCF Messaging","Payments / Messaging","PCF component for payment-confirmation messaging and event exchange.","Repository component","DISCOVERED SOURCE","KAC-COM-330","PCF internal messaging",
 ["services/payment-confirmation-fabric/pcf/messaging.py"],""),
("KN-104","PCF Money Model","Payments / Financial Model","PCF component representing monetary/payment-domain state used by confirmation workflows.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal model",
 ["services/payment-confirmation-fabric/pcf/money.py","services/payment-confirmation-fabric/pcf/models.py"],""),
("KN-105","PCF Nostro Logic","Treasury / Payments","PCF component linking confirmation logic to nostro evidence and reconciliation concerns.","Repository component","DISCOVERED SOURCE","KAC-TRE-250","PCF internal treasury logic",
 ["services/payment-confirmation-fabric/pcf/nostro.py"],""),
("KN-106","PCF Ops Messaging","Operations / Messaging","PCF component for operational messaging and notification flows.","Repository component","DISCOVERED SOURCE","KAC-OPS-920","PCF internal operations",
 ["services/payment-confirmation-fabric/pcf/opsmessaging.py"],""),
("KN-107","PCF PostgreSQL Source Adapter","Data Adapter","Repository component named pg_source; legacy/source adapter requiring reconciliation with the MSSQL-only target architecture.","Repository component","DISCOVERED / REMEDIATION","KAC-DAT-801","Must reconcile to approved MSSQL architecture",
 ["services/payment-confirmation-fabric/pcf/pg_source.py","KoreNet.Persistence.Postgres","src/KoreNet.Persistence.Postgres"],"REMEDIATION CONFIRMED + INVERTED: repo evidence shows enforced Azure PostgreSQL policy, not MSSQL-only — full dual-stack inventory and owner decision gate in config/registry/persistence-divergence.v1.yaml"),
("KN-108","PCF Profiles","Payments / Configuration","PCF component providing profile/configuration constructs for payment-confirmation behavior.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal configuration",
 ["services/payment-confirmation-fabric/pcf/profiles.py"],""),
("KN-109","PCF Protected Operations","Security / Payments","PCF component for protected or restricted confirmation operations.","Repository component","DISCOVERED SOURCE","KAC-SEC-701","PCF internal security",
 ["services/payment-confirmation-fabric/pcf/protected.py"],""),
("KN-110","PCF Supervisor","Payments / Supervision","PCF supervisory component coordinating or monitoring confirmation-processing behavior.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal supervision",
 ["services/payment-confirmation-fabric/pcf/supervisor.py"],""),
("KN-111","PCF Digital Twin","Payments / Simulation","PCF twin component for modeled/parallel state representation within confirmation workflows.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal modeled state",
 ["services/payment-confirmation-fabric/pcf/twin.py"],""),
("KN-112","PCF Watch","Payments / Monitoring","PCF watcher component for ongoing observation of confirmation state or evidence changes.","Repository component","DISCOVERED SOURCE","KAC-PAY-230","PCF internal monitoring",
 ["services/payment-confirmation-fabric/pcf/watch.py"],""),
("KN-113","Inward Confirmation Ingestor","Payments / Ingestion","Deployed service name discovered for ingesting inward confirmation data into KoreNet confirmation flows.","Runtime/repository evidence","DEPLOYMENT EVIDENCED","KAC-PAY-230","OmegaFinal confirmation ingestion",
 ["services/inward-confirmation-ingestor","services/inward-collector"],""),
("KN-114","Runbook Executor","Operations / Automation","Execution service/tooling for governed operational runbooks and automation.","Repository evidence","IMPLEMENTATION EVIDENCED","KAC-OPS-920","OmegaFinal operations automation",
 ["Tools/runbook-executor","runbooks",".github/workflows/runbook-executor-ci.yml","Scripts/Deploy-Phase0RunbookExecutor.ps1"],""),
("KN-115","OmegaFinal Production Live Runbook","Omega / Operations","Named runbook path coordinating full production-live orchestration logic.","Repository evidence","IMPLEMENTATION EVIDENCED","KAC-OMG-640","OmegaFinal operational runbook",
 ["OMEGAFINAL-LIBRARY/01_RUNBOOKS/omegafinal-full-production-live-runbook.md"],""),
("KN-116","Canonical KRPT Trigger Catalog","KRPT / Registry","Machine-readable KRPT trigger catalogue with domains, semantics, execution modes and risk classifications.","Repository evidence","IMPLEMENTATION EVIDENCED","KAC-KRP-650","OmegaFinal trigger registry",
 ["config/krpt/canonical-trigger-catalog.json","config/krpt/canonical-trigger-catalog.schema.json","config/krpt/triggers.yaml"],""),
("KN-117","DeploymentOrchestrator.Module","Deployment / Orchestration","Repository module for deployment orchestration and controlled rollout activities.","Repository path evidence","DISCOVERED SOURCE","KAC-DEV-850","OmegaFinal deployment orchestration candidate",
 ["DeploymentOrchestrator.Module"],""),
("KN-118","GenesisBlock07.Module","Ledger / Genesis","Repository module associated with Genesis Block 07 functionality and package dependencies.","Repository path evidence","DISCOVERED SOURCE","KAC-LED-401","OmegaFull register; OmegaFinal treatment requires validation",
 ["GenesisBlock07.Module","Block07.Module"],""),
("KN-119","KoreSwiftNet Module","Payments / SWIFT","Helm chart/module path for KoreSwiftNet integration in the umbrella deployment.","Repository path evidence","DISCOVERED SOURCE","KAC-ISO-301","OmegaFinal payment-network integration candidate",
 ["KoreSwiftNet.Module","KoreSwiftNet.Module.Tests","SwiftGateway.Module"],""),
("KN-120","Omniversal Bridge Configuration","Bridge / Blockchain","Repository configuration for an omniversal bridge integration topology.","Repository path evidence","DISCOVERED SOURCE","KAC-BRG-540","OmegaFull bridge capability; orchestration requires validation",
 ["UniversalBridges.Module","UniversalBridges.Service","deploy-korenet-omniversal.sh"],""),
("KN-121","VALE Omniversal Configuration","Bridge / Integration","Repository configuration for VALE-related omniversal integration.","Repository path evidence","DISCOVERED SOURCE","KAC-BRG-540","OmegaFull register; orchestration requires validation",
 ["charts/vale","vale_bridge_ledgers"],""),
("KN-122","KoreNet Ecosystem Blockchain Integration","Blockchain / Integration","Infrastructure configuration describing blockchain integration across the KoreNet ecosystem.","Repository path evidence","DISCOVERED SOURCE","KAC-CHN-520","OmegaFull integration config",
 ["KoreEcoSystem","config/blockchain"],""),
("KN-123","ESSL Scoring Service","AI / Scoring","Repository service within ESSL for scoring workloads, with worker infrastructure.","Repository path evidence","DISCOVERED SOURCE","KAC-AI-1101","OmegaFull AI capability candidate",
 ["ESSL/services/scoring-service"],""),
("KN-124","ESSL Simulation Service","AI / Simulation","Repository service within ESSL for simulation workloads, with worker infrastructure.","Repository path evidence","DISCOVERED SOURCE","KAC-AI-1101","OmegaFull simulation capability candidate",
 ["ESSL/services/simulation-service"],""),
("KN-125","ESSL Common Configuration","AI / Shared Library","Shared Python configuration package supporting ESSL services.","Repository path evidence","DISCOVERED SOURCE","KAC-AI-1101","Shared library; index rather than orchestrate",
 ["ESSL/shared","ESSL/pyproject.toml"],""),
("KN-126","EnterpriseOperationsService","Operations / Data","Service discovered under Fabric.Data for enterprise operations functionality.","Repository path evidence","DISCOVERED SOURCE","KAC-OPS-920","OmegaFull operational service candidate",
 ["Fabric.Data/Services/EnterpriseOperationsService.cs"],""),
("KN-127","Common.Fabric Managed Service Endpoints","Shared Platform / Configuration","Shared configuration component for managed-service endpoint definitions.","Repository path evidence","DISCOVERED SOURCE","KAC-AZR-840","Shared config; index in OmegaFull",
 ["Common.Fabric/Configuration/ManagedServiceEndpoints.cs"],""),
("KN-128","Redis Managed Service Policy","Shared Platform / Policy","Shared configuration/policy component governing Redis managed-service behavior.","Repository path evidence","DISCOVERED SOURCE","KAC-AZR-840","Shared policy; OmegaFull index",
 ["Common.Fabric/Configuration/RedisManagedServicePolicy.cs"],""),
("KN-129","Monitoring Stack","Observability / Platform","Helm configuration for the KoreNet monitoring stack and observability deployment.","Repository path evidence","DISCOVERED SOURCE","KAC-OBS-901","OmegaFinal observability foundation",
 ["charts/monitoring","charts/prometheus","charts/grafana-dashboard","Monitoring.Module"],""),
("KN-130","KoreNet Umbrella Helm Chart","Deployment / Platform","Umbrella Helm packaging for coordinated deployment of KoreNet charts and services.","Repository path evidence","DISCOVERED SOURCE","KAC-AKS-830","OmegaFinal release integration",
 ["charts/korenet-umbrella","umbrella-services"],""),
("KN-131","Cross-Integration Values","Deployment / Integration","Helm configuration carrying cross-service integration values for the estate.","Repository path evidence","DISCOVERED SOURCE","KAC-AKS-830","OmegaFinal control-plane context",
 ["KoreNet.CrossIntegration"],""),
("KN-132","Sovereign Helm Values","Deployment / Sovereign","Helm values defining sovereign-oriented deployment configuration.","Repository path evidence","DISCOVERED SOURCE","KAC-FND-120","OmegaFinal release management",
 ["helm","values.yaml"],""),
("KN-133","Fabric Data Release","Deployment / Data","Release manifest for Fabric.Data workloads.","Repository path evidence","DISCOVERED SOURCE","KAC-DAT-801","Deployment packaging; OmegaFull index",
 ["charts/fabric-data","trigger_fabric_data_redeploy.sh"],""),
("KN-134","Global AKS Release","Deployment / Compute","Release manifest for global AKS deployment scope.","Repository path evidence","DISCOVERED SOURCE","KAC-AKS-830","OmegaFull agent/assistant candidate",
 ["korenet-aks-infra"],""),
("KN-135","Production AKS Values","Deployment / Compute","Production values configuration for the KoreNet AKS environment.","Repository path evidence","DISCOVERED SOURCE","KAC-AKS-830","OmegaFinal bank-ops candidate; external connectivity not implied",
 ["values","treasury-service.yaml","upgrade-override-values.yaml"],"root helm values files evidenced","IMPLEMENTATION EVIDENCED"),
("KN-136","KoreNet Copilot Namespace Workload","AI / Operations","Named workload/namespace evidence for KoreNet copilot-related operational tooling.","Runtime evidence","DISCOVERED RUNTIME NAME","KAC-AI-1101","OmegaFull integration capability",
 ["k8s/korenet-api-vectormesh-durable.yaml"],"k8s manifest references *.korenet-copilot.svc.cluster.local services"),
("KN-137","FNB Runbook Executor R1","Bank / Operations","Bank-specific runbook executor secret/workload reference associated with FNB operational automation.","Runtime evidence","DISCOVERED RUNTIME NAME","KAC-BNK-210","OmegaFull integration capability",
 ["docs/ops/fnb-korenet-cloud-dns-runbook.md","docs/ops/fnb-oauth-keyvault-runbook.md","services/fnb-agent-node","config/fnb"],"FNB-specific runbook docs + node evidenced; the R1 secret/workload name remains runtime-only","IMPLEMENTATION EVIDENCED"),
("KN-138","RabbitMQ Integration Pattern","Messaging","Event-driven messaging pattern cited as part of KoreNet platform communication.","Regulator pack","SOURCE VERIFIED","KAC-COM-330","OmegaFinal messaging integration",
 ["src/Common.Eventing","src/KoreNet.Messaging"],"KoreNet.Messaging contains RabbitMQ integration references"),
("KN-139","Prometheus Integration","Observability","Metrics collection integration used by Sentinel monitoring.","Regulator pack","SOURCE VERIFIED","KAC-OBS-901","OmegaFinal metrics input",
 ["charts/prometheus","charts/monitoring"],""),
("KN-140","SignalR Real-Time Updates","Observability / Realtime","Real-time update integration supporting Sentinel/operational visibility.","Regulator pack","SOURCE VERIFIED","KAC-OBS-901","OmegaFull realtime presentation",
 ["SignalR.Integration.Module"],""),
("KN-141","PayLockX Vault Type","Vault / Crypto","KoreVault subtype paired with cryptocurrency-wallet behavior.","Regulator pack","SOURCE VERIFIED","KAC-VLT-501","KoreVault subtype",
 ["PayLockX","PayLocksX.Module","Fabric.Data/Services/PayLockXVaultGrpcService.cs"],""),
("KN-142","Institutional Vault Type","Vault","KoreVault subtype for institutional asset-control use cases.","Regulator pack","SOURCE VERIFIED","KAC-VLT-501","KoreVault subtype",
 [],"subtype name not found in code; KoreVault.Master is the expected host"),
("KN-143","Sovereign Vault Type","Vault","KoreVault subtype for sovereign-policy-controlled asset containers.","Regulator pack","SOURCE VERIFIED","KAC-VLT-501","KoreVault subtype",
 [],"subtype name not found in code; KoreVault.Master is the expected host"),
("KN-144","Perpetual Vault Type","Vault","KoreVault subtype described for perpetual/long-duration controlled holdings.","Regulator pack","SOURCE VERIFIED","KAC-VLT-501","KoreVault subtype",
 [],"subtype name not found in code; KoreVault.Master is the expected host"),
("KN-145","Infinity Vault Type","Vault","KoreVault subtype described as an Infinity-class controlled asset container.","Regulator pack","SOURCE VERIFIED","KAC-VLT-501","KoreVault subtype",
 [],"subtype name not found in code; KoreVault.Master is the expected host"),
("KN-146","EVM Validator Base","Blockchain / EVM","Shared validator base for supported EVM networks including Ethereum-family chains.","Regulator pack","SOURCE VERIFIED","KAC-CHN-520","KoreChain validator family",
 ["KoreChain.Validators/Services/BaseEVMValidatorService.cs"],""),
("KN-147","Bitcoin Validator Adapter","Blockchain / Bitcoin","Non-EVM validator/adaptor pattern for Bitcoin integration.","Regulator pack","SOURCE VERIFIED","KAC-CHN-520","KoreChain validator family",
 ["KoreChain.Validators/Services/BaseBitcoinValidatorService.cs","KoreChain.Validators/Controllers/BitcoinValidatorController.cs","BitcoinService.Module"],""),
("KN-148","Tron Validator Adapter","Blockchain / Tron","Non-EVM validator/adaptor pattern for Tron integration.","Regulator pack","SOURCE VERIFIED","KAC-CHN-520","KoreChain validator family",
 ["KoreChain.Validators/Services/TronValidatorService.cs"],""),
("KN-149","Solana Validator Adapter","Blockchain / Solana","Non-EVM validator/adaptor pattern for Solana integration.","Regulator pack","SOURCE VERIFIED","KAC-CHN-520","KoreChain validator family",
 ["KoreChain.Validators/Services/SolanaValidatorService.cs"],""),
("KN-150","Immutable Audit Trail Pattern","Audit / Evidence","Cross-cutting audit capability ensuring operations are recorded for subsequent review and attestation.","Regulator pack","SOURCE VERIFIED","KAC-AUD-1001","OmegaFull evidence capability",
 ["KoreAudit.Module","services/payment-confirmation-fabric/pcf/flightrecorder.py"],""),
]

def truth_rank(t: str) -> int:
    order = ["DISCOVERED", "DISCOVERED SOURCE", "DISCOVERED RUNTIME NAME", "SPECIFIED",
             "SPECIFIED / NET-NEW", "SOURCE VERIFIED", "DISCOVERED / REMEDIATION",
             "IMPLEMENTATION EVIDENCED", "DEPLOYMENT EVIDENCED", "PRODUCTION VERIFIED"]
    try:
        return order.index(t)
    except ValueError:
        return 0


def main() -> None:
    records = []
    stats = {"confirmed": 0, "upgraded": 0, "unverified": 0, "remediation": 0}
    for row in KN:
        (kid, name, dom, desc, prov, declared, academy, omega, evidence, note) = row[:10]
        cap = row[10] if len(row) > 10 else None
        found, deployable = [], False
        for ev in evidence:
            p = REPO / ev
            if p.exists():
                found.append(ev)
                if p.is_dir():
                    kind, truth, _ = classify_dir(p)
                    if truth == "DEPLOYMENT EVIDENCED":
                        deployable = True
                elif p.name in ("Chart.yaml", "k8s.yaml") or p.name.startswith("Dockerfile"):
                    deployable = True
        if found:
            repo_status = "CONFIRMED IN REPOSITORY"
            reconciled = "DEPLOYMENT EVIDENCED" if deployable else "IMPLEMENTATION EVIDENCED"
            if cap and truth_rank(reconciled) > truth_rank(cap):
                reconciled = cap
            if truth_rank(reconciled) > truth_rank(declared):
                stats["upgraded"] += 1
            else:
                reconciled = declared if truth_rank(declared) > truth_rank(reconciled) else reconciled
                stats["confirmed"] += 1
        else:
            repo_status = "NO REPOSITORY EVIDENCE"
            reconciled = declared
            stats["unverified"] += 1
        remediation = "REMEDIATION" in declared
        if remediation:
            stats["remediation"] += 1
        records.append({
            "id": kid, "name": name, "dom": dom, "desc": desc, "prov": prov,
            "declared": declared, "academy": academy, "omega": omega,
            "found": found, "repo": repo_status, "reconciled": reconciled,
            "remediation": remediation, "note": note,
        })

    with OUT.open("w", encoding="utf-8") as f:
        f.write("# KoreNation Volume II — Machine-Readable Companion Registry\n")
        f.write("# Companion to KoreNation_Volume_II_Module_Register.pdf (150 records)\n")
        f.write("# Generated by tools/module-discovery/reconcile_vol2.py — repo-reconciled\n")
        f.write("generatedUtc: " + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        f.write(f"totalRecords: {len(records)}\n")
        f.write("reconciliation:\n")
        f.write(f"  confirmedInRepository: {stats['confirmed']}\n")
        f.write(f"  upgradedByRepoEvidence: {stats['upgraded']}\n")
        f.write(f"  noRepositoryEvidence: {stats['unverified']}\n")
        f.write(f"  remediationFlags: {stats['remediation']}\n")
        f.write("  rule: repo evidence raises a record to at most DEPLOYMENT EVIDENCED;\n")
        f.write("        PRODUCTION VERIFIED is never assigned from repository truth.\n")
        f.write("records:\n")
        for r in records:
            f.write(f"  - moduleId: {r['id']}\n")
            f.write(f"    canonicalName: {yq(r['name'])}\n")
            f.write(f"    domain: {yq(r['dom'])}\n")
            f.write(f"    description: {yq(r['desc'])}\n")
            f.write(f"    provenance: {yq(r['prov'])}\n")
            f.write(f"    declaredTruthStatus: {yq(r['declared'])}\n")
            f.write(f"    reconciledTruthStatus: {yq(r['reconciled'])}\n")
            f.write(f"    repositoryStatus: {yq(r['repo'])}\n")
            if r["remediation"]:
                f.write("    remediationFlag: true\n")
            if r["found"]:
                f.write("    sourceLocation:\n")
                for ev in r["found"]:
                    f.write(f"      - {yq(ev)}\n")
            f.write(f"    academy: {yq(r['academy'])}\n")
            f.write(f"    omega: {yq(r['omega'])}\n")
            if r["note"]:
                f.write(f"    auditNote: {yq(r['note'])}\n")
    print(f"wrote {OUT} — {len(records)} records "
          f"({stats['confirmed']} confirmed, {stats['upgraded']} upgraded, "
          f"{stats['unverified']} unverified)")


if __name__ == "__main__":
    main()
