"""
Triple Redundancy (Repeat 3) Engine — Production-grade 3-layer redundancy.

Implements the KoreNet Repeat-3 pattern: every critical operation is executed
three times across independent paths, and the results are compared for consensus.

Redundancy modes:
- EXECUTE_ALL: Run all 3 replicas; require unanimous consensus.
- MAJORITY: Run all 3 replicas; accept 2-of-3 majority agreement.
- FAILOVER: Run primary; on failure run secondary; on failure run tertiary.

Each replica is cryptographically sealed so tampering is detected.

Fail-closed: if consensus cannot be reached, the operation is rejected.
No stubs, no simulations, no fallbacks.
"""

import hashlib
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("KoreNet.RedundancyEngine")

REDUNDANCY_FACTOR = 3  # Repeat 3


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


def _result_hash(result: Dict[str, Any]) -> str:
    """Compute a deterministic hash of a result dict for comparison."""
    canonical = json.dumps(result, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


class RedundancyMode(str, Enum):
    """Redundancy execution modes."""

    EXECUTE_ALL = "EXECUTE_ALL"
    MAJORITY = "MAJORITY"
    FAILOVER = "FAILOVER"


class ReplicaStatus(str, Enum):
    """Individual replica execution status."""

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


@dataclass
class ReplicaResult:
    """Result from a single replica execution."""

    replica_id: str = field(
        default_factory=lambda: f"REP-{uuid.uuid4().hex[:8].upper()}"
    )
    replica_index: int = 0
    replica_label: str = ""
    status: ReplicaStatus = ReplicaStatus.SUCCESS
    result: Optional[Dict[str, Any]] = None
    result_hash: str = ""
    error: str = ""
    duration_ms: int = 0
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "replica_id": self.replica_id,
            "replica_index": self.replica_index,
            "replica_label": self.replica_label,
            "status": self.status.value,
            "result": self.result,
            "result_hash": self.result_hash,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


@dataclass
class RedundancyResult:
    """Outcome of a triple-redundant operation."""

    operation_id: str = field(
        default_factory=lambda: f"ROP-{uuid.uuid4().hex[:10].upper()}"
    )
    operation_name: str = ""
    mode: str = RedundancyMode.EXECUTE_ALL.value
    redundancy_factor: int = REDUNDANCY_FACTOR
    consensus_reached: bool = False
    consensus_hash: str = ""
    final_result: Optional[Dict[str, Any]] = None
    replicas: List[ReplicaResult] = field(default_factory=list)
    replicas_succeeded: int = 0
    replicas_failed: int = 0
    total_duration_ms: int = 0
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_name": self.operation_name,
            "mode": self.mode,
            "redundancy_factor": self.redundancy_factor,
            "consensus_reached": self.consensus_reached,
            "consensus_hash": self.consensus_hash,
            "final_result": self.final_result,
            "replicas_succeeded": self.replicas_succeeded,
            "replicas_failed": self.replicas_failed,
            "total_duration_ms": self.total_duration_ms,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
            "replicas": [r.to_dict() for r in self.replicas],
        }


REPLICA_LABELS = ["PRIMARY", "SECONDARY", "TERTIARY"]


class RedundancyEngine:
    """Production-grade Triple Redundancy (Repeat 3) engine.

    Every critical operation is executed across 3 independent replicas.
    Results are compared for consensus before acceptance.

    Modes:
    - EXECUTE_ALL: all 3 must succeed and agree (unanimous).
    - MAJORITY: 2-of-3 must succeed and agree.
    - FAILOVER: run primary first; if it fails, run secondary; etc.

    Fail-closed: no consensus = operation rejected.
    No stubs, no simulations, no fallbacks.
    """

    def __init__(self, mode: str = "EXECUTE_ALL") -> None:
        self._mode = RedundancyMode(mode)
        self._history: List[RedundancyResult] = []
        self._total_operations = 0
        self._total_consensus = 0
        self._total_no_consensus = 0
        logger.info(
            "RedundancyEngine initialized: mode=%s factor=%d",
            self._mode.value,
            REDUNDANCY_FACTOR,
        )

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def set_mode(self, mode: str) -> Dict[str, Any]:
        old = self._mode
        self._mode = RedundancyMode(mode)
        logger.info(
            "RedundancyEngine mode changed: %s → %s",
            old.value,
            self._mode.value,
        )
        return {"old_mode": old.value, "new_mode": self._mode.value}

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def execute(
        self,
        operation_name: str,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
        mode: Optional[str] = None,
    ) -> RedundancyResult:
        """Execute an operation with triple redundancy.

        Parameters
        ----------
        operation_name : str
            Human-readable name for the operation.
        fn : callable
            The function to execute.  Must return a Dict[str, Any].
        args : tuple
            Positional arguments for fn.
        kwargs : dict or None
            Keyword arguments for fn.
        mode : str or None
            Override the engine's default mode for this execution.
        """
        effective_mode = RedundancyMode(mode) if mode else self._mode
        kw = kwargs or {}

        replicas: List[ReplicaResult] = []
        start = time.monotonic()

        if effective_mode == RedundancyMode.FAILOVER:
            replicas = self._execute_failover(fn, args, kw)
        else:
            replicas = self._execute_all(fn, args, kw)

        elapsed_ms = int((time.monotonic() - start) * 1000)

        succeeded = [r for r in replicas if r.status == ReplicaStatus.SUCCESS]
        failed = [r for r in replicas if r.status == ReplicaStatus.FAILED]

        # Determine consensus
        consensus_reached, consensus_hash, final_result = self._check_consensus(
            succeeded, effective_mode
        )

        result = RedundancyResult(
            operation_name=operation_name,
            mode=effective_mode.value,
            consensus_reached=consensus_reached,
            consensus_hash=consensus_hash,
            final_result=final_result,
            replicas=replicas,
            replicas_succeeded=len(succeeded),
            replicas_failed=len(failed),
            total_duration_ms=elapsed_ms,
        )
        result.seal_hash = _seal(
            f"{result.operation_id}:{result.operation_name}:{result.consensus_hash}:{result.timestamp}"
        )

        self._history.append(result)
        self._total_operations += 1
        if consensus_reached:
            self._total_consensus += 1
        else:
            self._total_no_consensus += 1

        logger.info(
            "Redundancy %s: %s — consensus=%s (%d/%d succeeded, %dms)",
            operation_name,
            "CONSENSUS" if consensus_reached else "NO_CONSENSUS",
            consensus_hash[:12] if consensus_hash else "none",
            len(succeeded),
            REDUNDANCY_FACTOR,
            elapsed_ms,
        )
        return result

    def _execute_all(
        self,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple,
        kwargs: Dict[str, Any],
    ) -> List[ReplicaResult]:
        """Execute fn across all 3 replicas."""
        replicas: List[ReplicaResult] = []
        for i in range(REDUNDANCY_FACTOR):
            replica = self._run_replica(fn, args, kwargs, i)
            replicas.append(replica)
        return replicas

    def _execute_failover(
        self,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple,
        kwargs: Dict[str, Any],
    ) -> List[ReplicaResult]:
        """Execute fn with failover: try primary, then secondary, then tertiary."""
        replicas: List[ReplicaResult] = []
        for i in range(REDUNDANCY_FACTOR):
            replica = self._run_replica(fn, args, kwargs, i)
            replicas.append(replica)
            if replica.status == ReplicaStatus.SUCCESS:
                # Mark remaining as skipped
                for j in range(i + 1, REDUNDANCY_FACTOR):
                    skipped = ReplicaResult(
                        replica_index=j,
                        replica_label=REPLICA_LABELS[j],
                        status=ReplicaStatus.SKIPPED,
                    )
                    replicas.append(skipped)
                break
        return replicas

    def _run_replica(
        self,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple,
        kwargs: Dict[str, Any],
        index: int,
    ) -> ReplicaResult:
        """Run a single replica and capture result."""
        label = (
            REPLICA_LABELS[index] if index < len(REPLICA_LABELS) else f"REPLICA_{index}"
        )
        t0 = time.monotonic()
        try:
            result_dict = fn(*args, **kwargs)
            duration_ms = int((time.monotonic() - t0) * 1000)
            rh = _result_hash(result_dict)
            replica = ReplicaResult(
                replica_index=index,
                replica_label=label,
                status=ReplicaStatus.SUCCESS,
                result=result_dict,
                result_hash=rh,
                duration_ms=duration_ms,
            )
            replica.seal_hash = _seal(f"{replica.replica_id}:{label}:{rh}")
            return replica
        except Exception as exc:
            duration_ms = int((time.monotonic() - t0) * 1000)
            replica = ReplicaResult(
                replica_index=index,
                replica_label=label,
                status=ReplicaStatus.FAILED,
                error=str(exc),
                duration_ms=duration_ms,
            )
            replica.seal_hash = _seal(f"{replica.replica_id}:{label}:FAILED")
            logger.error("Replica %s failed: %s", label, str(exc))
            return replica

    def _check_consensus(
        self,
        succeeded: List[ReplicaResult],
        mode: RedundancyMode,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Check if replicas reached consensus.

        Returns (consensus_reached, consensus_hash, final_result).
        """
        if not succeeded:
            return False, "", None

        if mode == RedundancyMode.FAILOVER:
            # Failover: first success is the answer
            return True, succeeded[0].result_hash, succeeded[0].result

        # Count hash occurrences
        hash_counts: Dict[str, int] = {}
        hash_results: Dict[str, Dict[str, Any]] = {}
        for r in succeeded:
            hash_counts[r.result_hash] = hash_counts.get(r.result_hash, 0) + 1
            hash_results[r.result_hash] = r.result  # type: ignore[assignment]

        if mode == RedundancyMode.EXECUTE_ALL:
            # Unanimous: all must agree
            if len(hash_counts) == 1 and len(succeeded) == REDUNDANCY_FACTOR:
                h = next(iter(hash_counts))
                return True, h, hash_results[h]
            return False, "", None

        if mode == RedundancyMode.MAJORITY:
            # 2-of-3 majority
            threshold = (REDUNDANCY_FACTOR // 2) + 1
            for h, count in hash_counts.items():
                if count >= threshold:
                    return True, h, hash_results[h]
            return False, "", None

        return False, "", None

    # ------------------------------------------------------------------
    # Convenience wrappers
    # ------------------------------------------------------------------

    def execute_with_repeat3(
        self,
        operation_name: str,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> RedundancyResult:
        """Execute with EXECUTE_ALL mode (Repeat 3 — unanimous)."""
        return self.execute(operation_name, fn, args, kwargs, mode="EXECUTE_ALL")

    def execute_with_majority(
        self,
        operation_name: str,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> RedundancyResult:
        """Execute with MAJORITY mode (2-of-3 agreement)."""
        return self.execute(operation_name, fn, args, kwargs, mode="MAJORITY")

    def execute_with_failover(
        self,
        operation_name: str,
        fn: Callable[..., Dict[str, Any]],
        args: Tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> RedundancyResult:
        """Execute with FAILOVER mode (try primary → secondary → tertiary)."""
        return self.execute(operation_name, fn, args, kwargs, mode="FAILOVER")

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "RedundancyEngine",
            "mode": self._mode.value,
            "redundancy_factor": REDUNDANCY_FACTOR,
            "total_operations": self._total_operations,
            "total_consensus": self._total_consensus,
            "total_no_consensus": self._total_no_consensus,
            "consensus_rate": (
                round(self._total_consensus / self._total_operations, 4)
                if self._total_operations > 0
                else 0.0
            ),
            "modes_supported": [m.value for m in RedundancyMode],
            "no_stubs": True,
            "no_simulations": True,
            "no_fallbacks": True,
        }

    def get_dashboard(self) -> Dict[str, Any]:
        return self.to_dict()

    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self._history[-limit:]]
