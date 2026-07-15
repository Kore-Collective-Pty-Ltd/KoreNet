from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Dict, Iterable, List

from proof.hash import merkle_root, sha256_hex


@dataclass
class FinalityRecord:
    transaction_id: str
    correlation_id: str
    settlement_hash: str
    evidence_merkle_root: str
    approvers: List[str]
    quorum_size: int
    timestamp_utc: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


class FinalityEngine:
    def __init__(self, quorum_size: int = 2) -> None:
        if quorum_size <= 0:
            raise ValueError("quorum_size must be positive")
        self._quorum_size = quorum_size

    def create_record(
        self,
        *,
        transaction_id: str,
        correlation_id: str,
        settlement_payload_hash: str,
        evidence_hashes: Iterable[str],
        approvers: Iterable[str],
    ) -> FinalityRecord:
        approver_list = sorted({a.strip() for a in approvers if a and a.strip()})
        if len(approver_list) < self._quorum_size:
            raise ValueError("Insufficient approvers for finality quorum")

        evidence_root = merkle_root(evidence_hashes)
        if not evidence_root:
            raise ValueError("Finality requires at least one evidence hash")

        settlement_hash = sha256_hex(f"{transaction_id}:{settlement_payload_hash}:{evidence_root}")
        return FinalityRecord(
            transaction_id=transaction_id,
            correlation_id=correlation_id,
            settlement_hash=settlement_hash,
            evidence_merkle_root=evidence_root,
            approvers=approver_list,
            quorum_size=self._quorum_size,
            timestamp_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )

    def verify_record(
        self,
        record: FinalityRecord,
        *,
        settlement_payload_hash: str,
        evidence_hashes: Iterable[str],
    ) -> bool:
        root = merkle_root(evidence_hashes)
        if root != record.evidence_merkle_root:
            return False

        expected_settlement_hash = sha256_hex(
            f"{record.transaction_id}:{settlement_payload_hash}:{record.evidence_merkle_root}"
        )
        return expected_settlement_hash == record.settlement_hash
