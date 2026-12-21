/**
 * Benjii Prime control-plane SDK — public API barrel.
 *
 * Import governed building blocks from here; wire concrete infrastructure at
 * your composition root. Nothing in this package performs a state change without
 * a LICK seal + a correlation context, and every failure is explicit.
 */

// Core contracts
export * from "./core/contracts/correlation";
export * from "./core/contracts/events";
export * from "./core/contracts/agent";
export * from "./core/contracts/errors";
export * from "./core/contracts/factory";
export * from "./core/ports";

// Application services (governance-enforcing)
export { QueryFleetService } from "./application/services/queryFleetService";
export {
  RouteToAgentService,
  type RouteRequest,
} from "./application/services/routeToAgentService";
export {
  AgentStatusService,
  type Heartbeat,
  type HeartbeatSource,
} from "./application/services/agentStatusService";
export {
  TaskPlanner,
  type Plan,
  type PlannedStep,
  type PlanInputStep,
  type StepKind,
} from "./application/planning/taskPlanner";
export {
  PromptOrchestrator,
  type OrchestratedPrompt,
} from "./application/reasoning/promptOrchestrator";
export { RetrievalPolicy } from "./application/memory/retrievalPolicy";
export {
  ContextStitcher,
  type StitchOptions,
} from "./application/memory/contextStitcher";
export {
  LayeredMemoryStore,
  MEMORY_LAYERS,
  type LayerSpec,
} from "./application/memory/memoryLayers";
export {
  DeadLetterReplayService,
  type DeadLetteredEvent,
  type ReplayReceipt,
} from "./application/services/deadLetterReplayService";
export {
  MultiAgentCollaborationCoordinator,
  type CollaborationTask,
  type TaskOutcome,
  type CollaborationOutcome,
} from "./application/services/collaborationCoordinator";
export {
  ContextHandoff,
  type Handoff,
  type MemoryRef,
} from "./application/context/contextHandoff";
export {
  LongRunningWorkflowOrchestrator,
  InMemoryWorkflowStore,
  type WorkflowInstance,
  type WorkflowStore,
  type Compensator,
} from "./application/workflows/longRunningWorkflow";
export {
  SignedWriteGateway,
  type SignedWrite,
} from "./application/services/signedWriteGateway";
export {
  WorkflowStateMachine,
  type Transition,
} from "./application/workflows/workflowStateMachine";
export {
  ApprovalWorkflowEngine,
  InMemoryApprovalStore,
  confirmationPhrase,
  type ApprovalRecord,
  type ApprovalStore,
  type ApprovalRequest,
  type ResolveResult,
} from "./application/services/approvalWorkflowEngine";

// Security
export { LickSigner, type LickSignerConfig } from "./security/lickSigner";
export {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
  SeparationOfDutiesPolicy,
  DEFAULT_COMMAND_MODEL,
  type AuthorityPolicy,
  type CommandModelConfig,
  type Action,
} from "./security/authorityGuard";
export {
  JwtVerifier,
  JwtVerificationError,
  type JwtVerifierConfig,
} from "./security/jwtVerifier";
export {
  PolicyEngine,
  CommonPolicyRules,
  rule,
  type PolicyRule,
  type PolicyInput,
  type PolicyDecision,
  type PolicyEffect,
  type PolicyEngineOptions,
} from "./security/policy";
export {
  GovernanceGate,
  failClosed,
  type GovernanceStep,
  type GovernanceGateDeps,
} from "./security/failClosed";

// Interfaces (ingress)
export {
  ControlPlaneRouter,
  type InboundRequest,
  type IntentResolver,
  type ControlPlaneRouterConfig,
} from "./interfaces/controlPlaneRouter";

// Composition root
export {
  createControlPlane,
  type ControlPlane,
  type ControlPlaneDeps,
} from "./composition/controlPlane";

// HTTP host + agent adapters
export {
  handleRequest,
  createServer,
  type HttpRequestLike,
  type HttpResult,
  type HttpHostOptions,
} from "./host/httpServer";
export {
  HttpAgentInvoker,
  AgentInvocationError,
  type HttpAgentInvokerConfig,
  type InvokerTransport,
} from "./infrastructure/agents/httpAgentInvoker";
export {
  HttpHeartbeatSource,
  type HttpHeartbeatSourceConfig,
  type HeartbeatTransport,
} from "./infrastructure/agents/httpHeartbeatSource";

// Events
export {
  validateEnvelope,
  EnvelopeSchema,
  PayloadSchemas,
  type ValidationResult,
} from "./events/schemaRegistry";

// Infrastructure (reference implementations)
export { ErrorPublisher } from "./infrastructure/errorPublisher";
export {
  PostgresMcpReadClient,
  FabricProxyWriteClient,
} from "./infrastructure/mcpClients";
export {
  RetryPolicy,
  CircuitBreakerPolicy,
  type RetryConfig,
  type CircuitBreakerConfig,
  type BreakerState,
} from "./infrastructure/resilience/policies";
export {
  CopilotStabilitySupervisor,
  type CopilotStabilityConfig,
  type CopilotStabilityDeps,
  type StabilityState,
  type StabilitySnapshot,
  type ExecuteOptions,
} from "./infrastructure/resilience/copilotStability";
export { JsonLogger } from "./infrastructure/logging/jsonLogger";
export { AuditPublisher, type AnchorFn } from "./infrastructure/audit/auditPublisher";
export { InMemoryEventBus } from "./infrastructure/eventbus/inMemoryEventBus";
export {
  ServiceBusEventPublisher,
  ServiceBusEventSubscriber,
  type ServiceBusConfig,
} from "./infrastructure/eventbus/serviceBusEventBus";
export {
  EventGridPublisher,
  EventGridError,
  type EventGridConfig,
  type EventGridTransport,
  type EventGridHttpResponse,
} from "./infrastructure/eventgrid/eventGridPublisher";
export {
  VectorMeshMemoryClient,
  type VectorMeshMemoryConfig,
  type MemoryTransport,
  type MemoryHttpResponse,
} from "./infrastructure/memory/vectorMeshMemoryClient";
export {
  GraphMessageClient,
  GraphMessageError,
  type GraphMessageConfig,
  type GraphTransport,
  type GraphHttpResponse,
} from "./infrastructure/graph/graphMessageClient";
export {
  TelemetryPublisher,
  InMemoryTelemetrySink,
  type TelemetrySink,
  type MetricRecord,
  type SpanRecord,
} from "./infrastructure/telemetry/telemetryPublisher";
export {
  SloCalculator,
  percentile,
  type SloTarget,
  type SloWindow,
  type SloReport,
} from "./telemetry/slo";
export {
  KeyVaultSecretProvider,
  InMemorySecretProvider,
  CachingSecretProvider,
  SecretNotFoundError,
  type SecretProvider,
} from "./infrastructure/secrets/keyVaultSecretProvider";
export {
  JsonFleetRegistry,
  agentDescriptorsFromRegistry,
  type RegistryDoc,
  type RegistryAgentEntry,
} from "./infrastructure/fleet/jsonFleetRegistry";

// Testing / simulation
export {
  FleetSimulationHarness,
  type FleetSimulationOptions,
  type SimAgentSpec,
} from "./testing/fleetSimulationHarness";

// Sovereignty
export {
  DataResidencyPolicyEngine,
  type Region,
  type DataClassification,
  type ResidencyRule,
  type ResidencyDecision,
  type DataResidencyPolicyEngineOptions,
} from "./sovereignty/policies/dataResidencyPolicyEngine";
export {
  SovereignAccessGuard,
  type SovereignAccessRequest,
} from "./sovereignty/sovereignAccessGuard";

// Compliance evidence
export {
  ImmutableEvidenceStoreAdapter,
  InMemoryWormBackend,
  GENESIS_HASH,
  type EvidenceRecord,
  type WormBackendPort,
} from "./compliance/evidence/immutableEvidenceStore";
export {
  ComplianceEvidencePackService,
  type EvidencePack,
  type Regime,
  type ComplianceEvidencePackServiceConfig,
} from "./compliance/evidence/complianceEvidencePackService";

// Governance
export {
  ThirdPartyDependencyRegistry,
  type Dependency,
  type DependencyCategory,
  type Criticality,
  type ConcentrationFinding,
} from "./governance/thirdPartyDependencyRegistry";
export {
  IncidentCommandService,
  type Incident,
  type DeclareInput,
  type Severity as IncidentSeverity,
} from "./governance/incidentCommandService";
export {
  CriticalOperationMapService,
  type CriticalOperation,
  type ToleranceAssessment,
} from "./governance/criticalOperationMapService";
export {
  ExplainabilityEnvelopeBuilder,
  type ActionRisk,
  type ExplainabilityInput,
  type ExplainabilityEnvelope,
} from "./governance/explainabilityEnvelopeBuilder";
export {
  HumanOverrideService,
  type OverrideRequest,
  type HumanOverrideServiceConfig,
} from "./governance/humanOverrideService";
export { PolicyDecisionEngine } from "./governance/policyDecisionEngine";
