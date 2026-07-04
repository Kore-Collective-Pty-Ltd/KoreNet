"""VectorMesh — the KoreNet memory layer.

Doctrine (2026-07-04):
    STORE_ALL, TRAIN_ONLY_KOREID_VALID, BLOCK_UNVERIFIED_DATA.

VectorMesh is the persistent memory/vector store. It keeps *everything* for audit
(STORE_ALL) but strictly partitions records into a verified set and a quarantine
set. Only verified records — those carrying a valid KoreID (and passing an optional
hash/signature check) — are eligible for training or trusted retrieval
(TRAIN_ONLY_KOREID_VALID); unverified data is stored but blocked from the training
and default-retrieval surface (BLOCK_UNVERIFIED_DATA).

Pure standard library, offline-testable. An optional ``verifier`` callable lets a
caller plug in KoreID hash verification (koreid.verify) or signature validation
without changing the store. Fail-closed: a verifier that errors marks the record
unverified rather than trusting it (NO_SILENT_FAILURES).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence

import koreid

__all__ = ["MeshRecord", "VectorMesh"]

Verifier = Callable[[str, Any], bool]
Clock = Callable[[], datetime]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class MeshRecord:
    kore_id: str
    payload: Any
    vector: Optional[Sequence[float]]
    verified: bool
    reason: str
    stored_at: datetime


class VectorMesh:
    """In-memory reference implementation of the VectorMesh memory layer.

    The storage backend is intentionally simple (a list + KoreID index) so the
    doctrine partitioning logic is the tested surface; a production build can swap
    the backend for a real vector DB while keeping ``store`` / ``training_set`` /
    ``retrieve`` semantics identical.
    """

    def __init__(
        self, *, verifier: Optional[Verifier] = None, clock: Clock = _utcnow
    ) -> None:
        self._verifier = verifier
        self._clock = clock
        self._records: List[MeshRecord] = []
        self._index: Dict[str, MeshRecord] = {}

    def store(
        self, kore_id: str, payload: Any, vector: Optional[Sequence[float]] = None
    ) -> MeshRecord:
        """Store a record. STORE_ALL — nothing is rejected — but verification is computed."""
        verified = True
        reason = "ok"

        if not koreid.is_valid(kore_id):
            verified, reason = False, "invalid-koreid"
        elif self._verifier is not None:
            try:
                ok = self._verifier(kore_id, payload)
            except Exception as exc:  # a failing verifier never yields trust
                ok, reason = False, f"verify-error:{exc}"
            if not ok:
                verified = False
                if reason == "ok":
                    reason = "unverified"

        rec = MeshRecord(
            kore_id=kore_id,
            payload=payload,
            vector=list(vector) if vector is not None else None,
            verified=verified,
            reason=reason,
            stored_at=self._clock().astimezone(timezone.utc),
        )
        self._records.append(rec)
        # Index by KoreID (valid ids only; last write wins for the same id).
        if verified or koreid.is_valid(kore_id):
            self._index[kore_id] = rec
        return rec

    def all_records(self) -> List[MeshRecord]:
        """Every stored record, verified or not (STORE_ALL / audit surface)."""
        return list(self._records)

    def training_set(self) -> List[MeshRecord]:
        """Only verified records (TRAIN_ONLY_KOREID_VALID + BLOCK_UNVERIFIED_DATA)."""
        return [r for r in self._records if r.verified]

    def quarantined(self) -> List[MeshRecord]:
        """Records blocked from training/trusted retrieval and why."""
        return [r for r in self._records if not r.verified]

    def get(self, kore_id: str) -> Optional[MeshRecord]:
        return self._index.get(kore_id)

    def retrieve(
        self,
        predicate: Optional[Callable[[MeshRecord], bool]] = None,
        *,
        verified_only: bool = True,
    ) -> List[MeshRecord]:
        """Retrieve records, defaulting to the verified set (BLOCK_UNVERIFIED_DATA)."""
        pool = self.training_set() if verified_only else list(self._records)
        if predicate is None:
            return pool
        return [r for r in pool if predicate(r)]
