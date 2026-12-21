"""Domain models for the Autonomous Software Factory.

Inputs mirror the delivery pipeline: CI workflow runs, pull requests, test
results, and deployments. Outputs are pipeline health, flaky-test findings, PR
risk scores, DORA metrics, deployment readiness, and PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class RunConclusion(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    SKIPPED = "skipped"
    NEUTRAL = "neutral"


class TestOutcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIP = "skip"


class DeployStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class WorkflowRun(_Base):
    id: str
    name: str
    conclusion: RunConclusion = RunConclusion.NEUTRAL
    branch: str = ""
    head_sha: str = Field(default="", alias="headSha")
    duration_seconds: float = Field(default=0.0, alias="durationSeconds")
    created_at: datetime = Field(default_factory=datetime.utcnow, alias="createdAt")


class PullRequest(_Base):
    number: int
    title: str = ""
    author: str = ""
    additions: int = 0
    deletions: int = 0
    changed_files: int = Field(default=0, alias="changedFiles")
    review_count: int = Field(default=0, alias="reviewCount")
    approved: bool = False
    tests_passed: Optional[bool] = Field(default=None, alias="testsPassed")
    labels: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow, alias="createdAt")
    merged_at: Optional[datetime] = Field(default=None, alias="mergedAt")


class TestResult(_Base):
    id: str
    name: str
    workflow_run_id: str = Field(default="", alias="workflowRunId")
    outcome: TestOutcome = TestOutcome.PASS
    duration_ms: float = Field(default=0.0, alias="durationMs")
    ts: datetime = Field(default_factory=datetime.utcnow)


class Deployment(_Base):
    id: str
    environment: str = "production"
    sha: str = ""
    status: DeployStatus = DeployStatus.SUCCESS
    created_at: datetime = Field(default_factory=datetime.utcnow, alias="createdAt")
    # Seconds from the source commit to this deployment (change lead time).
    lead_time_seconds: Optional[float] = Field(default=None, alias="leadTimeSeconds")
    # Seconds to restore service after a failed deployment (MTTR input).
    restore_seconds: Optional[float] = Field(default=None, alias="restoreSeconds")


class DeliverySnapshot(_Base):
    workflow_runs: List[WorkflowRun] = Field(default_factory=list, alias="workflowRuns")
    pull_requests: List[PullRequest] = Field(default_factory=list, alias="pullRequests")
    test_results: List[TestResult] = Field(default_factory=list, alias="testResults")
    deployments: List[Deployment] = Field(default_factory=list)
    window_days: float = Field(default=7.0, alias="windowDays")
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class PipelineStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class PipelineHealth(_Base):
    name: str
    total_runs: int = Field(alias="totalRuns")
    success_rate: float = Field(alias="successRate")
    failure_rate: float = Field(alias="failureRate")
    mean_duration_seconds: float = Field(alias="meanDurationSeconds")
    status: PipelineStatus


class FlakyClassification(str, Enum):
    STABLE = "STABLE"
    FLAKY = "FLAKY"
    FAILING = "FAILING"


class FlakyTest(_Base):
    name: str
    runs: int
    passes: int
    failures: int
    flakiness: float  # 0..1
    classification: FlakyClassification


class RiskBand(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class PrRisk(_Base):
    number: int
    risk_score: float = Field(alias="riskScore")  # 0..1
    band: RiskBand
    factors: Dict[str, float] = Field(default_factory=dict)
    recommendation: str


class PerformanceBand(str, Enum):
    ELITE = "ELITE"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DoraMetrics(_Base):
    deployment_frequency_per_day: float = Field(alias="deploymentFrequencyPerDay")
    mean_lead_time_seconds: Optional[float] = Field(alias="meanLeadTimeSeconds")
    change_failure_rate: float = Field(alias="changeFailureRate")
    mean_time_to_restore_seconds: Optional[float] = Field(
        alias="meanTimeToRestoreSeconds"
    )
    deployment_frequency_band: PerformanceBand = Field(alias="deploymentFrequencyBand")
    lead_time_band: PerformanceBand = Field(alias="leadTimeBand")
    change_failure_band: PerformanceBand = Field(alias="changeFailureBand")
    restore_time_band: PerformanceBand = Field(alias="restoreTimeBand")
    overall_band: PerformanceBand = Field(alias="overallBand")


class DeploymentReadiness(_Base):
    environment: str
    ready: bool
    score: float
    blockers: List[str] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class FactoryReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    overall_delivery_health: float = Field(alias="overallDeliveryHealth")
    pipelines: List[PipelineHealth] = Field(default_factory=list)
    flaky_tests: List[FlakyTest] = Field(default_factory=list, alias="flakyTests")
    pr_risks: List[PrRisk] = Field(default_factory=list, alias="prRisks")
    dora: Optional[DoraMetrics] = None
    readiness: List[DeploymentReadiness] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
