"""K-ALEF — KoreNet Agent Learning and Evolution Fabric: shared models.

Single source of truth for the K-ALEF lifecycle state machines and request
schemas, used identically by the MSSQL backend and the in-memory dev/test
backend. Mirrors the omegaprime convention of keeping the in-code model next
to the SQL schema (db/azure-sql/130_kalef.sql).

Doctrine (AGENTS.md / shadow-mode-governance):
  * NO_EVENT_NO_ACTION — every authoritative mutation emits an event.
  * FAIL_CLOSED — illegal lifecycle transitions, evidence-less verified
    outcomes, permission-expanding candidates and replayed approval
    callbacks are rejected, never warned-and-allowed.
  * An agent's assertion of success is NEVER sufficient evidence for
    positive learning reinforcement (Omega-50 §5).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# ------------------------------------------------------------------- agents

AGENT_STATUSES = ("REGISTERED", "ACTIVE", "SUSPENDED", "RETIRED")

AGENT_KINDS = (
    "fleet",      # .github/agents/*.agent.md — KoreNet-native fleet
    "service",    # services/* runtime agent (e.g. omegaprime workers)
    "external",   # third-party hosted (ChatGPT, Copilot, Foundry-hosted)
)

# Learning modes (Omega-50 §11) — configured per agent/provider.
LEARNING_MODES = (
    "CENTRALIZED_EVALUATION",      # Mode A
    "FEDERATED_KNOWLEDGE",         # Mode B — artifact exchange only
    "FEDERATED_TRAINING",          # Mode C — parameter aggregation
)

TRAINING_ELIGIBILITY = (
    "FULL",          # weights may be updated where provider permits
    "EVALUATION",    # evaluate + knowledge exchange, no weight updates
    "FEEDBACK_ONLY", # feedback collection only (closed proprietary)
    "NONE",          # observer — excluded from learning loop
)

# ------------------------------------------------------- outcomes & feedback

# Verified outcome taxonomy (Omega-50 §5).
OUTCOME_CLASSES = (
    "VERIFIED_SUCCESS",
    "VERIFIED_FAILURE",
    "PARTIAL_SUCCESS",
    "HUMAN_CORRECTION",
    "POLICY_VIOLATION",
    "TOOL_FAILURE",
    "EXECUTION_FAILURE",
    "INCORRECT_RESPONSE",
    "INCOMPLETE_RESPONSE",
    "UNSUPPORTED_CLAIM",
    "VERIFIED_IMPROVEMENT",
)

# Outcomes that may drive positive reinforcement ONLY with external evidence.
VERIFIED_OUTCOMES = ("VERIFIED_SUCCESS", "VERIFIED_IMPROVEMENT")

# Agent domains whose positive outcomes require external authoritative
# evidence — self-attestation is never sufficient (§5 reward protection).
EVIDENCE_REQUIRED_DOMAINS = (
    "settlement", "liquidity", "crypto", "banking", "treasury",
    "financial", "payments", "custody",
)

FEEDBACK_CHANNELS = (
    "user_rating", "human_review", "teams_card", "agent_report",
    "telemetry", "outcome_verifier", "mqsga_audit", "ci_pipeline",
)

FEEDBACK_SENTIMENTS = (
    "HELPFUL", "NOT_HELPFUL", "INCORRECT", "INCOMPLETE",
    "UNSAFE", "REQUIRES_REVIEW", "SUGGEST_CORRECTION",
)

FEEDBACK_STATUSES = (
    "RECEIVED", "NORMALIZED", "CLASSIFIED", "VERIFIED",
    "REJECTED_INSUFFICIENT_EVIDENCE", "REJECTED_POISONING",
    "QUARANTINED",
)

VERIFICATION_METHODS = (
    "build_test_deploy_evidence",   # engineering agents
    "external_settlement_evidence", # settlement agents
    "funding_source_authority",     # liquidity agents
    "chain_custody_reconciliation", # crypto agents
    "institutional_confirmation",   # banking agents
    "incident_resolution_evidence", # operational agents
    "event_provenance_correlation", # observer agents
    "human_attestation",            # human review — never for financial
    "mqsga_certification",
)

# ------------------------------------------------------- knowledge & memory

KNOWLEDGE_STATUSES = (
    "DISCOVERED", "VALIDATED", "CLASSIFIED", "INDEXED",
    "STALE", "RETIRED", "REJECTED",
)

KNOWLEDGE_SOURCES = (
    "architecture_change", "service_registration", "api_contract",
    "runbook", "resolved_incident", "deployment_outcome",
    "engineering_campaign", "omega_capability", "bank_integration",
    "financial_messaging", "operational_procedure",
)

MEMORY_TIERS = (
    "WORKING_MEMORY",
    "TASK_MEMORY",
    "SESSION_MEMORY",
    "AGENT_OPERATIONAL_MEMORY",
    "LONG_TERM_KNOWLEDGE",
    "SHARED_KNOWLEDGE",
    "INSTITUTIONAL_KNOWLEDGE",
)

# ------------------------------------------------------ improvement pipeline

# Omega-50 §8 lifecycle for skill/tool/prompt/runbook candidates.
IMPROVEMENT_STAGES = (
    "DISCOVER_GAP",
    "GENERATE_CANDIDATE",
    "RISK_ASSESSMENT",
    "ISOLATED_TESTING",
    "REGRESSION_TESTING",
    "APPROVAL_GATE",
    "CONTROLLED_DEPLOYMENT",
    "PERFORMANCE_MEASUREMENT",
    "MQSGA_VERIFICATION",
)

IMPROVEMENT_TERMINAL = ("CERTIFIED", "REJECTED", "ROLLED_BACK", "ABANDONED")

IMPROVEMENT_KINDS = (
    "skill", "tool_definition", "workflow", "runbook",
    "engineering_procedure", "tool_routing", "system_instruction",
    "task_prompt", "coordination_instruction",
)

# Fields a candidate may never self-modify (§8: no self-expansion of
# permissions). Guarded in evolution.py AND in the SQL schema check list.
FORBIDDEN_CANDIDATE_FIELDS = (
    "permissions", "executionPermissions", "tools", "rbac",
    "securityRestrictions", "governance", "authority", "maxRisk",
    "allowedTools", "scopes",
)

# ------------------------------------------------------- models & routing

MODEL_STATUSES = ("REGISTERED", "ELIGIBLE", "SHADOW", "ACTIVE",
                  "SUSPENDED", "RETIRED")

DATA_CLASSIFICATIONS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL",
                        "RESTRICTED_FINANCIAL", "SOVEREIGN")

ROUTING_DIMENSIONS = (
    "TASK_COMPLEXITY", "REQUIRED_CAPABILITIES", "LATENCY", "COST",
    "DATA_CLASSIFICATION", "JURISDICTION", "SECURITY_REQUIREMENTS",
    "MODEL_PERFORMANCE", "PROVIDER_AVAILABILITY",
)

# Champion–challenger (§13).
EXPERIMENT_STATUSES = (
    "PROPOSED", "BASELINE_EVALUATION", "CANDIDATE_EVALUATION",
    "SHADOW", "CANARY", "AB_TEST", "PROMOTED", "REJECTED", "ROLLED_BACK",
)

# ------------------------------------------------------------- approvals

# Omega-50 §15 approval categories.
APPROVAL_CATEGORIES = (
    "PRODUCTION_DEPLOYMENT", "CONFIGURATION_CHANGE",
    "CAPABILITY_ACTIVATION", "NODE_ACTIVATION", "PIPELINE_ACTIVATION",
    "BANK_INTEGRATION_ACTIVATION", "AGENT_PERMISSION_CHANGE",
    "HIGH_RISK_REMEDIATION", "KPAEF_CAMPAIGN_APPROVAL",
    "MODEL_PROMOTION_APPROVAL", "LIQUIDITY_DRAWDOWN",
    "PAYMENT_AUTHORISATION", "CRYPTO_WITHDRAWAL", "SETTLEMENT_RELEASE",
)

# Categories that always require four-eyes (two distinct approvers).
FOUR_EYES_CATEGORIES = (
    "AGENT_PERMISSION_CHANGE", "LIQUIDITY_DRAWDOWN",
    "PAYMENT_AUTHORISATION", "CRYPTO_WITHDRAWAL", "SETTLEMENT_RELEASE",
    "BANK_INTEGRATION_ACTIVATION",
)

# Categories K-ALEF may propose but can never self-approve — they stay on
# the runbook/PNR path (§15: financial actions are never executed by the
# learning fabric).
FINANCIAL_APPROVAL_CATEGORIES = (
    "LIQUIDITY_DRAWDOWN", "PAYMENT_AUTHORISATION",
    "CRYPTO_WITHDRAWAL", "SETTLEMENT_RELEASE",
)

APPROVAL_STATES = ("PENDING", "APPROVED", "REJECTED", "EXPIRED", "CANCELLED")

# ---------------------------------------------------------------- requests


class AgentRegisterRequest(BaseModel):
    agentId: str = Field(min_length=1, max_length=128)
    agentName: str = Field(min_length=1, max_length=256)
    agentRole: str = Field(min_length=1, max_length=256)
    agentOwner: str = Field(min_length=1, max_length=256)
    agentVersion: str = Field(default="0.0.0", max_length=64)
    kind: str = "fleet"
    modelProvider: Optional[str] = None
    modelId: Optional[str] = None
    modelVersion: Optional[str] = None
    knowledgeSources: List[str] = Field(default_factory=list)
    memorySources: List[str] = Field(default_factory=list)
    registeredTools: List[str] = Field(default_factory=list)
    registeredSkills: List[str] = Field(default_factory=list)
    capabilityTags: List[str] = Field(default_factory=list)
    domains: List[str] = Field(default_factory=list)
    executionPermissions: List[str] = Field(default_factory=list)
    trainingEligibility: str = "EVALUATION"
    learningMode: str = "CENTRALIZED_EVALUATION"
    supportedLearningMethods: List[str] = Field(default_factory=list)
    evaluationProfile: Dict[str, Any] = Field(default_factory=dict)
    feedbackProfile: Dict[str, Any] = Field(default_factory=dict)
    deploymentReference: Optional[str] = None
    tenantId: Optional[str] = None
    jurisdiction: Optional[str] = None
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class FeedbackSubmitRequest(BaseModel):
    agentId: str = Field(min_length=1)
    channel: str = Field(min_length=1)
    sentiment: Optional[str] = None
    outcomeClass: Optional[str] = None
    subjectRef: Optional[str] = None       # task/mission/interaction id
    detail: Optional[str] = None
    evidenceRefs: List[str] = Field(default_factory=list)
    submittedBy: str = Field(min_length=1)
    correlationId: Optional[str] = None
    idempotencyKey: Optional[str] = None


class OutcomeReportRequest(BaseModel):
    agentId: str = Field(min_length=1)
    outcomeClass: str = Field(min_length=1)
    subjectRef: str = Field(min_length=1)
    verificationMethod: Optional[str] = None
    evidenceRefs: List[str] = Field(default_factory=list)
    verifier: Optional[str] = None          # identity of verifying party
    detail: Optional[str] = None
    reportedBy: str = Field(min_length=1)
    correlationId: Optional[str] = None
    idempotencyKey: Optional[str] = None


class KnowledgeSubmitRequest(BaseModel):
    sourceType: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
    artifactRef: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)
    ownerAgent: Optional[str] = None
    classifications: List[str] = Field(default_factory=list)
    tenantId: Optional[str] = None
    jurisdiction: Optional[str] = None
    validFrom: Optional[str] = None
    validUntil: Optional[str] = None
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class MemoryWriteRequest(BaseModel):
    agentId: str = Field(min_length=1)
    tier: str = Field(min_length=1)
    key: str = Field(min_length=1, max_length=256)
    content: str = Field(min_length=1)
    relevance: float = Field(default=0.5, ge=0.0, le=1.0)
    ttlSeconds: Optional[int] = Field(default=None, gt=0)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    tenantId: Optional[str] = None
    sharedScope: Optional[str] = None      # None = agent-private
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class ImprovementCandidateRequest(BaseModel):
    kind: str = Field(min_length=1)
    targetAgentId: Optional[str] = None
    title: str = Field(min_length=1, max_length=512)
    gapDescription: str = Field(min_length=1)
    candidateDiff: Dict[str, Any] = Field(default_factory=dict)
    riskClassification: str = "LOW"
    simulationOnly: bool = True             # §12: sims stay out of prod evidence
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class ImprovementTransitionRequest(BaseModel):
    toStage: str = Field(min_length=1)
    actor: str = Field(min_length=1)
    evidenceRefs: List[str] = Field(default_factory=list)
    approvalRef: Optional[str] = None
    notes: Optional[str] = None
    correlationId: Optional[str] = None


class ModelRegisterRequest(BaseModel):
    modelId: str = Field(min_length=1, max_length=256)
    provider: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    capabilities: List[str] = Field(default_factory=list)
    costPerKToken: Optional[float] = Field(default=None, ge=0)
    latencyClass: str = "MEDIUM"
    maxDataClassification: str = "INTERNAL"
    jurisdictions: List[str] = Field(default_factory=list)
    trainingSupported: bool = False
    providerAllowsTraining: bool = False
    endpointRef: Optional[str] = None
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class RouteRequest(BaseModel):
    taskComplexity: str = "STANDARD"
    requiredCapabilities: List[str] = Field(default_factory=list)
    maxLatencyClass: Optional[str] = None
    maxCostPerKToken: Optional[float] = None
    dataClassification: str = "INTERNAL"
    jurisdiction: Optional[str] = None
    securityRequirements: List[str] = Field(default_factory=list)
    agentId: Optional[str] = None


class ExperimentCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    championRef: str = Field(min_length=1)   # modelId or agentId@version
    challengerRef: str = Field(min_length=1)
    evaluationProfile: Dict[str, Any] = Field(default_factory=dict)
    trafficPercent: int = Field(default=5, ge=1, le=49)
    financialActionsAllowed: bool = False   # hard guard — must stay False
    actor: str = Field(min_length=1)
    correlationId: Optional[str] = None


class AggregationPlanRequest(BaseModel):
    participantIds: List[str] = Field(min_length=1)


class ApprovalIssueRequest(BaseModel):
    approvalType: str = Field(min_length=1)
    transactionOrChangeId: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    requestor: str = Field(min_length=1)
    assignedApprover: Optional[str] = None
    approverPool: List[str] = Field(default_factory=list)
    description: str = Field(min_length=1)
    riskClassification: str = "MEDIUM"
    affectedSystems: List[str] = Field(default_factory=list)
    requiredAuthority: Optional[str] = None
    approvalDeadlineSeconds: int = Field(default=3600, gt=60)
    evidenceReference: Optional[str] = None
    correlationId: Optional[str] = None


class ApprovalCallbackRequest(BaseModel):
    approvalId: str = Field(min_length=1)
    actionNonce: str = Field(min_length=1)
    decision: str = Field(min_length=1)     # APPROVE | REJECT
    responder: str = Field(min_length=1)
    comments: Optional[str] = None
    signature: str = Field(min_length=1)    # HMAC over approval fields
    correlationId: Optional[str] = None
