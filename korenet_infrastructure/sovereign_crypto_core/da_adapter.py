"""Enhancement #7 — Data-availability / rollup settlement adapter.

Gates the finality of a rollup batch on two independent conditions:

1. **Data availability** — the batch's DA commitment must be reported AVAILABLE
   by an injected DA checker (e.g. a DA-layer namespace inclusion proof).
2. **Proof finalization** —
   * VALIDITY (zk) rollups: a validity proof must verify via an injected
     proof verifier.
   * OPTIMISTIC rollups: the fraud-proof challenge window must have elapsed.

Returns an :class:`OperationStatus` (PENDING / PROVISIONAL / FINAL / REJECTED)
so it composes with the rest of ``sovereign_crypto_core``.

Fail-closed: DA unavailable → REJECTED; DA still pending → PENDING; a validity
proof that fails to verify → REJECTED; before the challenge window / before a
valid proof → PROVISIONAL (never FINAL).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional

from .envelope import OperationStatus
from .errors import SovereignCoreError


class DaError(SovereignCoreError):
    code = "DA_ADAPTER_ERROR"
    category = "settlement"


class DaStatus(str, Enum):
    PENDING = "PENDING"
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class RollupKind(str, Enum):
    OPTIMISTIC = "OPTIMISTIC"
    VALIDITY = "VALIDITY"


@dataclass(frozen=True)
class DaCommitment:
    batch_id: str
    namespace: str
    commitment_hash: str
    height: int

    def __post_init__(self) -> None:
        if not self.batch_id or not self.commitment_hash:
            raise DaError("batch_id and commitment_hash are required")
        if self.height < 0:
            raise DaError("height must be non-negative")


@dataclass(frozen=True)
class RollupBatch:
    batch_id: str
    uetr: str
    kind: RollupKind
    tx_root: str
    submitted_at_epoch: int
    challenge_window_seconds: int
    da_commitment: DaCommitment

    def __post_init__(self) -> None:
        if not self.uetr:
            raise DaError("uetr is required")
        if not self.tx_root:
            raise DaError("tx_root is required")
        if self.submitted_at_epoch < 0:
            raise DaError("submitted_at_epoch must be non-negative")
        if self.challenge_window_seconds < 0:
            raise DaError("challenge_window_seconds must be non-negative")
        if self.da_commitment.batch_id != self.batch_id:
            raise DaError("da_commitment.batch_id does not match batch_id")


# DaChecker: (commitment) -> DaStatus. Injected DA-layer inclusion checker.
DaChecker = Callable[[DaCommitment], DaStatus]
# ValidityVerifier: (batch, proof) -> bool. Injected validity-proof verifier.
ValidityVerifier = Callable[["RollupBatch", bytes], bool]


@dataclass(frozen=True)
class FinalizationResult:
    batch_id: str
    status: OperationStatus
    da_status: DaStatus
    reason: str


class DataAvailabilityAdapter:
    def __init__(
        self,
        da_checker: DaChecker,
        *,
        validity_verifier: Optional[ValidityVerifier] = None,
    ) -> None:
        if da_checker is None:
            raise DaError("a da_checker must be injected (fail-closed)")
        self._da = da_checker
        self._verify = validity_verifier

    def finalize(
        self,
        batch: RollupBatch,
        *,
        now_epoch: int,
        validity_proof: Optional[bytes] = None,
    ) -> FinalizationResult:
        da_status = self._da(batch.da_commitment)
        if da_status == DaStatus.UNAVAILABLE:
            return self._result(
                batch, OperationStatus.REJECTED, da_status, "data unavailable"
            )
        if da_status == DaStatus.PENDING:
            return self._result(
                batch, OperationStatus.PENDING, da_status, "data availability pending"
            )

        # DA is AVAILABLE — now gate on proof / challenge window.
        if batch.kind == RollupKind.VALIDITY:
            return self._finalize_validity(batch, da_status, validity_proof)
        return self._finalize_optimistic(batch, da_status, now_epoch)

    def _finalize_validity(
        self, batch: RollupBatch, da_status: DaStatus, proof: Optional[bytes]
    ) -> FinalizationResult:
        if self._verify is None:
            raise DaError(
                "validity rollup requires an injected validity_verifier (fail-closed)"
            )
        if not proof:
            return self._result(
                batch,
                OperationStatus.PROVISIONAL,
                da_status,
                "awaiting validity proof",
            )
        try:
            ok = bool(self._verify(batch, proof))
        except Exception as exc:  # fail-closed
            return self._result(
                batch,
                OperationStatus.REJECTED,
                da_status,
                f"validity verifier error (rejected): {exc}",
            )
        if not ok:
            return self._result(
                batch, OperationStatus.REJECTED, da_status, "validity proof invalid"
            )
        return self._result(
            batch, OperationStatus.FINAL, da_status, "validity proof verified"
        )

    def _finalize_optimistic(
        self, batch: RollupBatch, da_status: DaStatus, now_epoch: int
    ) -> FinalizationResult:
        elapsed = now_epoch - batch.submitted_at_epoch
        if elapsed < 0:
            raise DaError("now_epoch precedes batch submission time")
        if elapsed >= batch.challenge_window_seconds:
            return self._result(
                batch, OperationStatus.FINAL, da_status, "challenge window elapsed"
            )
        return self._result(
            batch,
            OperationStatus.PROVISIONAL,
            da_status,
            f"challenge window open ({elapsed}/{batch.challenge_window_seconds}s)",
        )

    @staticmethod
    def _result(
        batch: RollupBatch, status: OperationStatus, da: DaStatus, reason: str
    ) -> FinalizationResult:
        return FinalizationResult(
            batch_id=batch.batch_id, status=status, da_status=da, reason=reason
        )
