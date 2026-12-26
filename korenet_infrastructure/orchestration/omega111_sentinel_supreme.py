"""OMEGA111 Sentinel Supreme verification orchestrator.

This profile is deliberately narrower and stronger than the synthetic
Omega Ultra fleet orchestration path: it performs no deployment, no financial
execution, and no production mutation. It verifies the OmegaSupreme/Totality and
Sentinel contracts that are actually present in the repository, executes five
independent verification lanes in parallel, and emits LICK-signed evidence.

A successful non-live behavioral run means BEHAVIORAL_CONTRACT_VERIFIED:
the implementation compiled, its non-zero xUnit suites passed with zero skips,
and the Sentinel deployment chart rendered. Runtime readiness is claimed only
when the operator explicitly enables live health probes, and even then health
is reported as a readiness signal — never as end-to-end settlement or
bank-evidence finality.
"""

from __future__ import annotations

import concurrent.futures
import os
import re
import subprocess
import threading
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
PROFILE_VERSION = "1.1.0"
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
    behavioral_verification: bool = True
    probe_timeout_seconds: float = 5.0
    dotnet_test_timeout_seconds: float = 300.0
    helm_timeout_seconds: float = 120.0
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
        if self.dotnet_test_timeout_seconds <= 0:
            raise ValueError("dotnet_test_timeout_seconds must be positive")
        if self.helm_timeout_seconds <= 0:
            raise ValueError("helm_timeout_seconds must be positive")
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

    The five lanes are independent and operationally read-only:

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
        self._dotnet_build_lock = threading.Lock()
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
            if self.config.live_probes and self.config.behavioral_verification:
                verification_level = "LIVE_CONTRACT_VERIFIED"
            elif self.config.behavioral_verification:
                verification_level = "BEHAVIORAL_CONTRACT_VERIFIED"
            else:
                verification_level = "STATIC_CONTRACT_VERIFIED"

        report: Dict[str, Any] = {
            "profile": PROFILE_NAME,
            "profile_version": PROFILE_VERSION,
            "execution_id": self.execution_id,
            "correlation_id": self.config.correlation_id,
            "success": success,
            "verification_level": verification_level,
            "parallel": self.config.parallel,
            "profile_parallel_width": PROFILE_PARALLEL_WIDTH,
            "behavioral_verification": self.config.behavioral_verification,
            "repeat": self.config.repeat,
            "cycles_completed": len(cycles),
            "cycles_requested": self.config.repeat,
            "started_at": started,
            "finished_at": finished,
            "duration_seconds": time.time() - t0,
            "repo_root": str(self.config.repo_root),
            "mutation_performed": False,
            "local_build_outputs_written": self.config.behavioral_verification,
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
            "This profile is operationally read-only: it performs no settlement, ledger mutation, deployment, or financial execution; behavioral verification may write local compiler/test build outputs.",
            "Static contract verification does not prove production runtime readiness, database state, bank acknowledgement, or settlement finality.",
            "Sentinel Tier-5 regulatory readiness remains human-gated; this profile verifies the gate contract but does not approve or trigger it.",
        ]
        if self.config.behavioral_verification:
            limitations.append(
                "Compile and test evidence proves repository implementation behavior only; it does not by itself prove deployed production versions match this commit."
            )
        else:
            limitations.append(
                "Behavioral compile/test verification was disabled; hollow or non-compiling implementations cannot be excluded by this run."
            )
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

    def _no_forbidden_markers(
        self,
        check_id: str,
        description: str,
        relative_paths: Sequence[str],
        forbidden_markers: Sequence[str],
    ) -> CheckResult:
        files: List[Path] = []
        missing: List[str] = []
        evidence_refs: List[str] = []
        for relative_path in relative_paths:
            path = self.config.repo_root / Path(relative_path)
            evidence_refs.append(relative_path)
            if path.is_dir():
                files.extend(
                    sorted(
                        candidate
                        for candidate in path.rglob("*.cs")
                        if not {"bin", "obj"}.intersection(candidate.parts)
                    )
                )
            elif path.is_file():
                files.append(path)
            else:
                missing.append(relative_path)

        if missing:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=evidence_refs,
                detail="required source path(s) missing: " + ", ".join(missing),
            )

        violations: List[str] = []
        for path in files:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                violations.append(f"{path}: unreadable: {exc}")
                continue
            for marker in forbidden_markers:
                index = text.find(marker)
                if index >= 0:
                    line = text[:index].count("\n") + 1
                    relative = path.relative_to(self.config.repo_root).as_posix()
                    violations.append(f"{relative}:{line}: {marker}")

        if violations:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=evidence_refs,
                detail="forbidden hollow/stub marker(s): " + "; ".join(violations[:8]),
            )

        return CheckResult(
            check_id=check_id,
            description=description,
            status=PASS,
            evidence_refs=evidence_refs,
            detail=f"{len(files)} source file(s) contain no forbidden hollow/stub markers",
        )

    def _run_command(
        self, command: Sequence[str], timeout_seconds: float
    ) -> Dict[str, Any]:
        try:
            completed = subprocess.run(
                list(command),
                cwd=self.config.repo_root,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            return {
                "exit_code": completed.returncode,
                "output": (completed.stdout or "") + "\n" + (completed.stderr or ""),
            }
        except FileNotFoundError as exc:
            return {"error": f"required executable missing: {exc.filename}"}
        except subprocess.TimeoutExpired as exc:
            output = ""
            for part in (exc.stdout, exc.stderr):
                if isinstance(part, bytes):
                    output += part.decode("utf-8", errors="replace") + "\n"
                elif isinstance(part, str):
                    output += part + "\n"
            return {
                "error": f"command timed out after {timeout_seconds} seconds",
                "output": output,
            }
        except OSError as exc:
            return {"error": f"command could not start: {exc}"}

    @staticmethod
    def _output_tail(output: str, max_chars: int = 700) -> str:
        compact = " ".join(output.split())
        if len(compact) <= max_chars:
            return compact
        return "..." + compact[-max_chars:]

    @staticmethod
    def _dotnet_test_summary_error(output: str) -> Optional[str]:
        match = re.search(
            r"Passed!\s+-\s+Failed:\s*(\d+),\s*Passed:\s*(\d+),\s*"
            r"Skipped:\s*(\d+),\s*Total:\s*(\d+)",
            output,
        )
        if match is None:
            return "dotnet test did not emit a passing xUnit summary; compile/test proof is absent"
        failed, passed, skipped, total = (int(group) for group in match.groups())
        if failed != 0:
            return f"dotnet test reported {failed} failed test(s)"
        if total == 0 or passed == 0:
            return "dotnet test executed zero tests; hollow test proof rejected"
        if skipped != 0:
            return f"dotnet test reported {skipped} skipped test(s); incomplete proof rejected"
        if passed + skipped != total:
            return "dotnet test summary counts are inconsistent"
        return None

    def _command_check(
        self,
        check_id: str,
        description: str,
        command: Sequence[str],
        timeout_seconds: float,
        evidence_refs: Sequence[str],
        output_markers: Sequence[str] = (),
        output_validator: Optional[Callable[[str], Optional[str]]] = None,
        success_detail: Optional[Callable[[str], str]] = None,
    ) -> CheckResult:
        result = self._run_command(command, timeout_seconds)
        output = result.get("output") or ""
        refs = list(evidence_refs) + [" ".join(command)]
        if "error" in result:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=result["error"] + self._command_output_suffix(output),
            )
        if result.get("exit_code") != 0:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=(
                    f"command exited {result.get('exit_code')}"
                    + self._command_output_suffix(output)
                ),
            )

        missing = [marker for marker in output_markers if marker not in output]
        if missing:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=(
                    "required command output marker(s) missing: "
                    + ", ".join(missing)
                    + self._command_output_suffix(output)
                ),
            )

        validation_error = output_validator(output) if output_validator else None
        if validation_error:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=validation_error + self._command_output_suffix(output),
            )

        return CheckResult(
            check_id=check_id,
            description=description,
            status=PASS,
            evidence_refs=refs,
            detail=(
                success_detail(output)
                if success_detail
                else "command exited 0 and satisfied its output evidence contract"
            ),
        )

    def _command_sequence_check(
        self,
        check_id: str,
        description: str,
        commands: Sequence[Sequence[str]],
        timeout_seconds: float,
        evidence_refs: Sequence[str],
        output_markers: Sequence[str] = (),
        output_validator: Optional[Callable[[str], Optional[str]]] = None,
        success_detail: Optional[Callable[[str], str]] = None,
    ) -> CheckResult:
        refs = list(evidence_refs) + [" && ".join(" ".join(cmd) for cmd in commands)]
        final_output = ""
        for index, command in enumerate(commands, start=1):
            if list(command[:2]) in (["dotnet", "restore"], ["dotnet", "build"]):
                with self._dotnet_build_lock:
                    result = self._run_command(command, timeout_seconds)
            else:
                result = self._run_command(command, timeout_seconds)
            output = result.get("output") or ""
            final_output = output
            if "error" in result:
                return CheckResult(
                    check_id=check_id,
                    description=description,
                    status=FAIL,
                    evidence_refs=refs,
                    detail=(
                        f"command {index}/{len(commands)} failed to start or complete: "
                        + result["error"]
                        + self._command_output_suffix(output)
                    ),
                )
            if result.get("exit_code") != 0:
                return CheckResult(
                    check_id=check_id,
                    description=description,
                    status=FAIL,
                    evidence_refs=refs,
                    detail=(
                        f"command {index}/{len(commands)} exited {result.get('exit_code')}"
                        + self._command_output_suffix(output)
                    ),
                )

        missing = [marker for marker in output_markers if marker not in final_output]
        if missing:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=(
                    "required final command output marker(s) missing: "
                    + ", ".join(missing)
                    + self._command_output_suffix(final_output)
                ),
            )

        validation_error = output_validator(final_output) if output_validator else None
        if validation_error:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=FAIL,
                evidence_refs=refs,
                detail=validation_error + self._command_output_suffix(final_output),
            )

        return CheckResult(
            check_id=check_id,
            description=description,
            status=PASS,
            evidence_refs=refs,
            detail=(
                success_detail(final_output)
                if success_detail
                else "command sequence exited 0 and satisfied its output evidence contract"
            ),
        )

    def _command_output_suffix(self, output: str) -> str:
        tail = self._output_tail(output)
        return f"; output: {tail}" if tail else ""

    @staticmethod
    def _dotnet_test_success_detail(output: str) -> str:
        match = re.search(
            r"Passed!\s+-\s+Failed:\s*(\d+),\s*Passed:\s*(\d+),\s*"
            r"Skipped:\s*(\d+),\s*Total:\s*(\d+)",
            output,
        )
        if match is None:
            return "command exited 0 and satisfied its output evidence contract"
        failed, passed, skipped, total = match.groups()
        return (
            f"dotnet test passed {passed}/{total} tests; "
            f"failed={failed}; skipped={skipped}; compile completed"
        )

    def _dotnet_test_check(
        self, check_id: str, description: str, project_path: str
    ) -> CheckResult:
        if not self.config.behavioral_verification:
            return CheckResult(
                check_id=check_id,
                description=description,
                status=NOT_RUN,
                evidence_refs=[project_path],
                detail="behavioral compile/test verification disabled",
            )
        result = self._command_sequence_check(
            check_id=check_id,
            description=description,
            commands=[
                [
                    "dotnet",
                    "restore",
                    project_path,
                    "--locked-mode",
                    "--nologo",
                    "--verbosity",
                    "minimal",
                ],
                [
                    "dotnet",
                    "build",
                    project_path,
                    "--no-restore",
                    "--nologo",
                    "--verbosity",
                    "minimal",
                ],
                [
                    "dotnet",
                    "test",
                    project_path,
                    "--no-build",
                    "--no-restore",
                    "--nologo",
                    "--verbosity",
                    "minimal",
                ],
            ],
            timeout_seconds=self.config.dotnet_test_timeout_seconds,
            evidence_refs=[project_path],
            output_markers=("Passed!",),
            output_validator=self._dotnet_test_summary_error,
            success_detail=self._dotnet_test_success_detail,
        )
        return result

    def _helm_lint_check(self) -> CheckResult:
        chart = "Infrastructure/helm/korenet-umbrella"
        if not self.config.behavioral_verification:
            return CheckResult(
                check_id="sentinel_umbrella_helm_lint",
                description="KoreNet umbrella Helm chart passes helm lint",
                status=NOT_RUN,
                evidence_refs=[chart],
                detail="behavioral compile/test verification disabled",
            )
        return self._command_check(
            check_id="sentinel_umbrella_helm_lint",
            description="KoreNet umbrella Helm chart passes helm lint",
            command=["helm", "lint", chart],
            timeout_seconds=self.config.helm_timeout_seconds,
            evidence_refs=[chart],
            output_markers=("0 chart(s) failed",),
        )

    def _helm_template_check(self) -> CheckResult:
        chart = "Infrastructure/helm/korenet-umbrella/charts/sentinel-ledger-finality"
        if not self.config.behavioral_verification:
            return CheckResult(
                check_id="sentinel_ledger_finality_helm_template",
                description="Sentinel ledger-finality Helm chart renders deployable Kubernetes resources",
                status=NOT_RUN,
                evidence_refs=[chart],
                detail="behavioral compile/test verification disabled",
            )
        return self._command_check(
            check_id="sentinel_ledger_finality_helm_template",
            description="Sentinel ledger-finality Helm chart renders deployable Kubernetes resources",
            command=["helm", "template", "omega111-lf", chart],
            timeout_seconds=self.config.helm_timeout_seconds,
            evidence_refs=[chart],
            output_markers=(
                "kind: Deployment",
                'humanGateRequired":true',
                "NO_STUBS",
                "ledger-finality-events",
            ),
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
            self._no_forbidden_markers(
                "omega_no_hollow_stub_markers",
                "OmegaSupreme/Totality implementation source contains no forbidden hollow or stub markers",
                [
                    "KoreNet.OmegaEngine/Capabilities",
                    "KoreNet.OmegaEngine/EndState",
                ],
                [
                    "NotImplementedException",
                    "TODO:",
                    "FIXME:",
                    "return null!",
                ],
            ),
            self._dotnet_test_check(
                "omega_engine_compile_and_behavioral_tests",
                "KoreNet.OmegaEngine compiles and its complete xUnit behavioral suite passes with zero skips",
                "KoreNet.OmegaEngine.Tests/KoreNet.OmegaEngine.Tests.csproj",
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
            self._no_forbidden_markers(
                "sentinel_core_no_hollow_stub_markers",
                "Sentinel core service implementation contains no forbidden hollow or stub markers",
                ["Sentinel.Module/Services"],
                [
                    "NotImplementedException",
                    "TODO:",
                    "FIXME:",
                    "return null!",
                ],
            ),
            self._dotnet_test_check(
                "sentinel_core_compile_and_behavioral_tests",
                "Sentinel.Module compiles and its complete xUnit behavioral suite passes with zero skips",
                "Sentinel.Module.Tests/Sentinel.Module.Tests.csproj",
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
            self._no_forbidden_markers(
                "sentinel_escalation_no_hollow_stub_markers",
                "Sentinel escalation implementation contains no forbidden hollow or stub markers",
                ["Sentinel.Escalation.Module"],
                [
                    "NotImplementedException",
                    "TODO:",
                    "FIXME:",
                    "return null!",
                ],
            ),
            self._dotnet_test_check(
                "sentinel_escalation_compile_and_behavioral_tests",
                "Sentinel escalation compiles and its complete xUnit behavioral suite passes with zero skips",
                "Sentinel.Escalation.Tests/Sentinel.Escalation.Tests.csproj",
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
            self._no_forbidden_markers(
                "ledger_finality_no_hollow_stub_markers",
                "Ledger-finality implementation contains no forbidden hollow or stub markers",
                ["Sentinel.LedgerFinality/Services"],
                [
                    "NotImplementedException",
                    "TODO:",
                    "FIXME:",
                    "return null!",
                ],
            ),
            self._dotnet_test_check(
                "ledger_finality_compile_and_behavioral_tests",
                "Sentinel ledger-finality compiles and its complete xUnit behavioral suite passes with zero skips",
                "Sentinel.LedgerFinality.Tests/Sentinel.LedgerFinality.Tests.csproj",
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
            self._helm_lint_check(),
            self._helm_template_check(),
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
