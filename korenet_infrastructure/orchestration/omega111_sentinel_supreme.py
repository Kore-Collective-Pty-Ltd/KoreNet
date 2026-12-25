"""OMEGA111 Sentinel Supreme verification orchestrator.

This profile is deliberately narrower and stronger than the synthetic
Omega Ultra fleet orchestration path: it performs no deployment, no financial
execution, and no mutation.  It verifies the OmegaSupreme/Totality and
Sentinel contracts that are actually present in the repository, executes five
independent verification lanes in parallel, and emits LICK-signed evidence.

A successful non-live run means STATIC_CONTRACT_VERIFIED only.  Runtime
readiness is claimed only when the operator explicitly enables live health
probes, and even then health is reported as a readiness signal — never as
end-to-end settlement or bank-evidence finality.
"""

from __future__ import annotations

import concurrent.futures
import os
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from korenet_infrastructure.sovereign._evidence import (
    canonical_sha256,
    lick_sign,
    resolve_lick_hmac_key,
    write_evidence_pack,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

PROFILE_NAME = "OMEGA111_SENTINEL_SUPREME"
PROFILE_VERSION = "1.0.0"
PROFILE_PARALLEL_WIDTH = 5

PASS = "PASS"
FAIL = "FAIL"
NOT_RUN = "NOT_RUN"


@dataclass
class Omega111SentinelSupremeConfig:
    """Configuration for the Omega111 Sentinel Supreme verification profile."""

    parallel: int = PROFILE_PARALLEL_WIDTH
    repeat: int = 1
    live_probes: bool = False
    probe_timeout_seconds: float = 5.0
    sentinel_base_url: Optional[str] = None
    ledger_finality_base_url: Optional[str] = None
    evidence_dir: Optional[Path] = None
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    repo_root: Path = REPO_ROOT

    def __post_init__(self) -> None:
        if not 1 <= self.parallel <= PROFILE_PARALLEL_WIDTH:
            raise ValueError(
                f"{PROFILE_NAME} supports parallel width 1..{PROFILE_PARALLEL_WIDTH}; "
                f"got {self.parallel}"
            )
        if self.repeat < 1:
            raise ValueError("repeat must be at least 1")
        if self.probe_timeout_seconds <= 0:
            raise ValueError("probe_timeout_seconds must be positive")
        self.repo_root = Path(self.repo_root)
        if self.evidence_dir is not None:
            self.evidence_dir = Path(self.evidence_dir)


@dataclass
class CheckResult:
    check_id: str
    description: str
    status: str
    evidence_refs: List[str]
    detail: Optional[str] = None


@dataclass
class LaneResult:
    lane: str
    status: str
    started_at: str
    finished_at: str
    duration_seconds: float
    checks: List[CheckResult]
    error: Optional[str] = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lick_key() -> bytes:
    raw = (
        os.getenv("LICK_HMAC_KEY")
        or os.getenv("LICK_HMAC_SECRET")
        or os.getenv("KORE_LICK_HMAC_KEY")
    )
    if not raw:
        raise RuntimeError(
            "LICK evidence key missing: set LICK_HMAC_KEY, LICK_HMAC_SECRET, "
            "or KORE_LICK_HMAC_KEY"
        )
    return resolve_lick_hmac_key(raw)


def sign_evidence(report: Dict[str, Any]) -> Dict[str, str]:
    """Return the canonical SHA-256 digest and sovereign LICK signature envelope."""

    digest = canonical_sha256(report)
    signature = lick_sign(_lick_key(), digest, report)
    return {
        "sha256": digest,
        "lick_signature": signature,
        "algorithm": "LICK-HMAC-SHA256",
    }


class Omega111SentinelSupremeOrchestrator:
    """Five-lane evidence verification profile for OmegaSupreme + Sentinel.

    The five lanes are independent and intentionally read-only:

    1. OmegaSupreme/Totality capability and independence contract
    2. Sentinel evidence-ingestion/state-transition contract
    3. Sentinel SLA and human-gated escalation contract
    4. Sentinel ledger-finality truth/spendability contract
    5. Deployment wiring plus optional live health evidence
    """

    LANE_NAMES = (
        "omega_supreme_totality",
        "sentinel_core_evidence",
        "sentinel_sla_escalation",
        "ledger_finality_truth",
        "deployment_runtime_evidence",
    )

    def __init__(self, config: Optional[Omega111SentinelSupremeConfig] = None) -> None:
        self.config = config or Omega111SentinelSupremeConfig()
        self.execution_id = (
            f"OMEGA111-SENTINEL-SUPREME-"
            f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-"
            f"{uuid.uuid4().hex[:12]}"
        )

    def lane_functions(self) -> Dict[str, Callable[[], LaneResult]]:
        return {
            "omega_supreme_totality": self._lane_omega_supreme_totality,
            "sentinel_core_evidence": self._lane_sentinel_core_evidence,
            "sentinel_sla_escalation": self._lane_sentinel_sla_escalation,
            "ledger_finality_truth": self._lane_ledger_finality_truth,
            "deployment_runtime_evidence": self._lane_deployment_runtime_evidence,
        }

    def run(self) -> Dict[str, Any]:
        # Fail before doing work if the signed-evidence contract cannot be met.
        _lick_key()

        started = _utc_now()
        t0 = time.time()
        cycles: List[Dict[str, Any]] = []

        for cycle in range(1, self.config.repeat + 1):
            lanes, workers = self._execute_lanes()
            cycles.append(
                {
                    "cycle": cycle,
                    "success": all(lane.status == PASS for lane in lanes),
                    "parallel_workers": workers,
                    "lanes": [asdict(lane) for lane in lanes],
                }
            )
            if not cycles[-1]["success"]:
                break

        success = bool(cycles) and all(cycle["success"] for cycle in cycles)
        finished = _utc_now()
        verification_level = "FAILED"
        if success:
            verification_level = (
                "LIVE_CONTRACT_VERIFIED"
                if self.config.live_probes
                else "STATIC_CONTRACT_VERIFIED"
            )

        report: Dict[str, Any] = {
            "profile": PROFILE_NAME,
            "profile_version": PROFILE_VERSION,
            "execution_id": self.execution_id,
            "correlation_id": self.config.correlation_id,
            "success": success,
            "verification_level": verification_level,
            "parallel": self.config.parallel,
            "profile_parallel_width": PROFILE_PARALLEL_WIDTH,
            "repeat": self.config.repeat,
            "cycles_completed": len(cycles),
            "cycles_requested": self.config.repeat,
            "started_at": started,
            "finished_at": finished,
            "duration_seconds": time.time() - t0,
            "repo_root": str(self.config.repo_root),
            "mutation_performed": False,
            "financial_execution_performed": False,
            "deployment_performed": False,
            "cycles": cycles,
            "limitations": self._limitations(),
        }

        evidence = sign_evidence(report)
        evidence_path: Optional[Path] = None
        if self.config.evidence_dir is not None:
            evidence_path = self._persist_evidence(report, evidence)

        report["evidence_sha256"] = evidence["sha256"]
        report["evidence_lick_signature"] = evidence["lick_signature"]
        report["evidence_signature_algorithm"] = evidence["algorithm"]
        if evidence_path is not None:
            report["evidence_pack_path"] = str(evidence_path)

        return report

    def _limitations(self) -> List[str]:
        limitations = [
            "This profile is read-only: it performs no settlement, ledger mutation, deployment, or financial execution.",
            "Static contract verification does not prove production runtime readiness, database state, bank acknowledgement, or settlement finality.",
            "Sentinel Tier-5 regulatory readiness remains human-gated; this profile verifies the gate contract but does not approve or trigger it.",
        ]
        if self.config.live_probes:
            limitations.append(
                "Live health probes are readiness signals only, not end-to-end transaction, ledger-finality, or bank-evidence proof."
            )
        else:
            limitations.append(
                "Live Sentinel health probes were not requested; runtime readiness is explicitly not claimed."
            )
        return limitations

    def _execute_lanes(self) -> tuple[List[LaneResult], int]:
        lane_functions = self.lane_functions()
        workers = min(self.config.parallel, len(lane_functions))
        results: Dict[str, LaneResult] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(self._invoke_lane, name, fn): name
                for name, fn in lane_functions.items()
            }
            for future in concurrent.futures.as_completed(futures):
                lane_result = future.result()
                results[lane_result.lane] = lane_result
        return [results[name] for name in self.LANE_NAMES], workers

    def _invoke_lane(self, name: str, fn: Callable[[], LaneResult]) -> LaneResult:
        started = _utc_now()
        t0 = time.time()
        try:
            return fn()
        except Exception as exc:
            # Evidence lane failure must be explicit, never swallowed.
            return LaneResult(
                lane=name,
                status=FAIL,
                started_at=started,
                finished_at=_utc_now(),
                duration_seconds=time.time() - t0,
                checks=[],
                error=f"{type(exc).__name__}: {exc}",
            )

    def _lane_result(
        self, lane: str, started: str, t0: float, checks: List[CheckResult]
    ) -> LaneResult:
        status = (
            FAIL
            if not checks or any(check.status == FAIL for check in checks)
            else PASS
        )
        return LaneResult(
            lane=lane,
            status=status,
            started_at=started,
            finished_at=_utc_now(),
            duration_seconds=time.time() - t0,
            checks=checks,
        )

    def _lane_start(self) -> tuple[str, float]:
        return _utc_now(), time.time()

    def _file_markers(
        self,
        check_id: str,
        description: str,
        relative_path: str,
        markers: Sequence[str],
    ) -> CheckResult:
        path = self.config.repo_root / Path(relative_path)
        if not path.is_file():
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=[relative_path],
                detail="required file missing",
            )
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=[relative_path],
                detail=f"required file unreadable: {exc}",
            )
        missing = [marker for marker in markers if marker not in text]
        if missing:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=[relative_path],
                detail="missing marker(s): " + ", ".join(missing[:8]),
            )
        return CheckResult(
            check_id=check_id,
            description=description,
            status=PASS,
            evidence_refs=[relative_path],
            detail=f"{len(markers)} required marker(s) present",
        )

    def _lane_omega_supreme_totality(self) -> LaneResult:
        started, t0 = self._lane_start()
        checks = [
            self._file_markers(
                "omega_supreme_service_contract",
                "OmegaSupreme requires independent evidence and never self-certifies",
                "KoreNet.OmegaEngine/Capabilities/OmegaWorldExpertCapabilities.cs",
                [
                    '"OMEGA-A31", "OmegaSupreme"',
                    "never self-certifies",
                    "IndependentAssessor",
                    "OmegaProbeDigest.IsSha256Hex",
                    "independent-assessor-diversity-insufficient",
                    "duplicate-domain-verdicts",
                ],
            ),
            self._file_markers(
                "omega_supreme_dependency_planner",
                "OmegaSupreme dependency planning detects cycles, unknowns, and unverified dependencies",
                "KoreNet.OmegaEngine/Capabilities/Omega94Services.cs",
                [
                    "class OmegaSupremeDependencyPlanner",
                    "AssessCanonical",
                    "cycle:",
                    "unverified:",
                    "unknown:",
                ],
            ),
            self._file_markers(
                "omega_totality_catalogue_registration",
                "Omega capability catalogue binds Supreme, Sentinel, and Finality into the Totality register",
                "KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs",
                [
                    'E("OMEGA-A31", "OmegaSupreme"',
                    "never self-certifying",
                    'E("OMEGA-26", "OmegaSentinel"',
                    'E("OMEGA-44", "OmegaFinality"',
                    "OMEGAASSURANCE",
                ],
            ),
            self._file_markers(
                "omega_endstate_evidence_ladder",
                "Omega end-state evaluation distinguishes asserted, verified, rejected, and certified evidence",
                "KoreNet.OmegaEngine/EndState/OmegaEndState.cs",
                [
                    "Certified",
                    "OmegaEvidenceVerification",
                    "MqsgaAuditId",
                    "never assumes a criterion",
                ],
            ),
        ]
        return self._lane_result("omega_supreme_totality", started, t0, checks)

    def _lane_sentinel_core_evidence(self) -> LaneResult:
        started, t0 = self._lane_start()
        checks = [
            self._file_markers(
                "sentinel_transition_evidence_contract",
                "Sentinel state transitions are evidence-driven and hash-chained",
                "Sentinel.Module/Services/StateTransitionEngine.cs",
                [
                    "NO state changes without evidence",
                    "TransitionRules",
                    "EvidenceType.MT910",
                    "PreviousRecordHash",
                    "ComputeTransitionHash",
                    "StateVersion",
                ],
            ),
            self._file_markers(
                "sentinel_evidence_deduplication",
                "Sentinel evidence ingestion hashes and deduplicates payloads",
                "Sentinel.Module/Services/EvidenceIngestionService.cs",
                [
                    "ComputePayloadHash",
                    "IsDuplicate = true",
                    "TransactionId + EvidenceType + PayloadHash",
                    "SHA256",
                ],
            ),
            self._file_markers(
                "sentinel_host_wiring",
                "Sentinel host registers authentication, workers, gRPC, and health",
                "Sentinel.Module/Program.cs",
                [
                    "AddJwtBearer",
                    "AddHostedService<SlaEvaluatorWorker>()",
                    "AddHostedService<EscalationProcessorWorker>()",
                    "MapGrpcService<SentinelGrpcService>()",
                    'MapHealthChecks("/health")',
                ],
            ),
        ]
        return self._lane_result("sentinel_core_evidence", started, t0, checks)

    def _lane_sentinel_sla_escalation(self) -> LaneResult:
        started, t0 = self._lane_start()
        checks = [
            self._file_markers(
                "sentinel_timeout_breach_generation",
                "SLA breaches generate system TIMEOUT_BREACH evidence and SLA_BREACH events",
                "Sentinel.Module/Services/SlaEngine.cs",
                [
                    "CheckForSlaBreachesAsync",
                    "TIMEOUT_BREACH",
                    "SLA_BREACH",
                    "ExpectedEvidenceStatus.MISSED",
                ],
            ),
            self._file_markers(
                "sentinel_tier5_human_gate_model",
                "Tier-5 regulatory readiness is human-gated to the owner actor",
                "Sentinel.Module/Models/EscalationModels.cs",
                [
                    "REGULATORY_READINESS",
                    "HumanGateRequired = true",
                    'RequiredActor = "bryan@korenet.cloud"',
                    "NOT auto - requires human_gate_required=true",
                ],
            ),
            self._file_markers(
                "sentinel_tier5_human_gate_enforcement",
                "Escalation engine blocks Tier-5 progression without human approval",
                "Sentinel.Module/Services/EscalationEngine.cs",
                [
                    "requires human approval",
                    "RequiresApproval = tierConfig.HumanGateRequired",
                    "EscalationTaskType.REGULATORY_PREP",
                    "HumanGateRequired = true",
                ],
            ),
        ]
        return self._lane_result("sentinel_sla_escalation", started, t0, checks)

    def _lane_ledger_finality_truth(self) -> LaneResult:
        started, t0 = self._lane_start()
        checks = [
            self._file_markers(
                "ledger_finality_truth_guard",
                "Ledger-finality posting attestations record DestinationPosting truth, never fabricated beneficiary completion",
                "Sentinel.LedgerFinality/Services/SentinelLedgerFinalityTruthGuards.cs",
                [
                    "SettlementEvidenceClass.DestinationPosting",
                    "never BeneficiaryCredit",
                    "PaymentTruthStores",
                    "PayloadHash",
                    "RecordDestinationPostingAsync",
                ],
            ),
            self._file_markers(
                "ledger_finality_durable_truth_resolution",
                "Ledger-finality truth reporting resolves durable evidence stores through PaymentTruthStores",
                "Sentinel.LedgerFinality/Services/PaymentTruthReporting.cs",
                [
                    "PaymentTruthStores.ResolveEvidenceRegister",
                    "PaymentTruthStores.ResolveEvidenceJournal",
                ],
            ),
            self._file_markers(
                "ledger_finality_spendability_contract",
                "Spendability assertions treat non-spendable posted funds equal to non-posting",
                "Sentinel.LedgerFinality/Services/SpendabilityAssertionService.cs",
                [
                    "Posting is meaningless without movement",
                    "SPENDABILITY_WITHHELD_EXCEPTION",
                    "treated equal to non-posting",
                    "HandleTestFailureAsync",
                ],
            ),
            self._file_markers(
                "ledger_finality_worker_wiring",
                "Ledger-finality registers SLA, violation, and pattern-analysis workers",
                "Sentinel.LedgerFinality/DependencyInjection.cs",
                [
                    "AddHostedService<SlaEvaluatorWorker>()",
                    "AddHostedService<ViolationProcessorWorker>()",
                    "AddHostedService<PatternAnalysisWorker>()",
                ],
            ),
            self._file_markers(
                "ledger_finality_recovery_fail_closed",
                "Ledger-finality recovery startup denies non-health requests and exposes readiness health",
                "Sentinel.LedgerFinality/Program.cs",
                [
                    'MapHealthChecks("/health/ready")',
                    "SENTINEL_RECOVERY_STARTUP",
                    "StatusCodes.Status503ServiceUnavailable",
                ],
            ),
        ]
        return self._lane_result("ledger_finality_truth", started, t0, checks)

    def _lane_deployment_runtime_evidence(self) -> LaneResult:
        started, t0 = self._lane_start()
        checks = [
            self._file_markers(
                "sentinel_umbrella_wiring",
                "Umbrella Helm values enable the Sentinel core and enforcement/worker ecosystem",
                "Infrastructure/helm/korenet-umbrella/values.yaml",
                [
                    "sentinel:\n  enabled: true",
                    "sentinel-enforce:\n  enabled: true",
                    "sentinel-worker:\n  enabled: true",
                    "sentinel-inbound-worker:\n  enabled: true",
                    "sentinel.korenet.cloud",
                ],
            ),
            self._file_markers(
                "sentinel_ledger_finality_chart_registered",
                "Umbrella chart registers sentinel-ledger-finality as a deployable subchart",
                "Infrastructure/helm/korenet-umbrella/Chart.yaml",
                [
                    "- name: sentinel-ledger-finality",
                    "condition: sentinel-ledger-finality.enabled",
                ],
            ),
            self._file_markers(
                "sentinel_ledger_finality_runtime_contract",
                "Ledger-finality Helm values carry production-mode, human-gate, and no-mock runtime contracts",
                "Infrastructure/helm/korenet-umbrella/charts/sentinel-ledger-finality/values.yaml",
                [
                    "host: ledger-finality.korenet.cloud",
                    "name: REGULATORY_READINESS",
                    "humanGateRequired: true",
                    "NO_MOCKS",
                    "NO_STUBS",
                    "NO_SIMULATION",
                    "ledger-finality-events",
                ],
            ),
        ]

        sentinel_url = self._sentinel_health_url()
        ledger_url = self._ledger_finality_health_url()
        if not self.config.live_probes:
            checks.extend(
                [
                    CheckResult(
                        check_id="sentinel_live_health_probe",
                        description="Sentinel live health probe",
                        status=NOT_RUN,
                        evidence_refs=[sentinel_url],
                        detail="live probes disabled; runtime readiness not claimed",
                    ),
                    CheckResult(
                        check_id="ledger_finality_live_health_probe",
                        description="Sentinel ledger-finality live readiness probe",
                        status=NOT_RUN,
                        evidence_refs=[ledger_url],
                        detail="live probes disabled; runtime readiness not claimed",
                    ),
                ]
            )
        else:
            checks.append(
                self._probe_check(
                    "sentinel_live_health_probe",
                    "Sentinel live health probe",
                    sentinel_url,
                )
            )
            checks.append(
                self._probe_check(
                    "ledger_finality_live_health_probe",
                    "Sentinel ledger-finality live readiness probe",
                    ledger_url,
                )
            )

        return self._lane_result("deployment_runtime_evidence", started, t0, checks)

    def _sentinel_health_url(self) -> str:
        base = (
            self.config.sentinel_base_url
            or os.getenv("OMEGA111_SENTINEL_BASE_URL")
            or "https://sentinel.korenet.cloud"
        ).rstrip("/")
        return base + "/health"

    def _ledger_finality_health_url(self) -> str:
        base = (
            self.config.ledger_finality_base_url
            or os.getenv("OMEGA111_LEDGER_FINALITY_BASE_URL")
            or "https://ledger-finality.korenet.cloud"
        ).rstrip("/")
        return base + "/health/ready"

    def _probe_check(self, check_id: str, description: str, url: str) -> CheckResult:
        result = self._probe_url(url)
        if result["ok"]:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=PASS,
                evidence_refs=[url],
                detail=f"HTTP {result['status']} readiness response",
            )
        detail = result.get("error") or f"HTTP {result.get('status')}"
        return CheckResult(
            check_id=check_id,
            description=description,
            status=FAIL,
            evidence_refs=[url],
            detail=detail,
        )

    def _probe_url(self, url: str) -> Dict[str, Any]:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": f"{PROFILE_NAME}/{PROFILE_VERSION}"},
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.config.probe_timeout_seconds
            ) as response:
                body = response.read(512).decode("utf-8", errors="replace")
                return {
                    "ok": 200 <= response.status < 300,
                    "status": response.status,
                    "body": body[:200],
                }
        except urllib.error.HTTPError as exc:
            return {"ok": False, "status": exc.code, "error": f"HTTP {exc.code}"}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return {"ok": False, "error": str(exc)}

    def _persist_evidence(
        self, report: Dict[str, Any], evidence: Dict[str, str]
    ) -> Path:
        assert self.config.evidence_dir is not None
        return write_evidence_pack(
            self.config.evidence_dir,
            self.execution_id,
            report,
            evidence["sha256"],
            evidence["lick_signature"],
        )
