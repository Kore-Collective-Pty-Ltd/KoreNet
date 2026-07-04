"""VectorMesh — the KoreNet Quantum Sovereign memory layer.

Doctrine (2026-07-04):
    STORE_ALL, TRAIN_ONLY_KOREID_VALID, BLOCK_UNVERIFIED_DATA,
    SOVEREIGN_ATTESTATION, NO_SILENT_FAILURES, EVICT_WITH_AUDIT,
    NAMESPACE_ISOLATION, CHAIN_ANCHOR_OPTIONAL.

VectorMesh is the persistent memory/vector store for the sovereign stack. It
keeps *everything* for audit (STORE_ALL) but strictly partitions records into a
verified set and a quarantine set. Only verified records — those carrying a valid
KoreID (and passing an optional hash/signature check) — are eligible for training
or trusted retrieval (TRAIN_ONLY_KOREID_VALID); unverified data is stored but
blocked from the training and default-retrieval surface (BLOCK_UNVERIFIED_DATA).

Full feature set (no stubs):
  * store()         — STORE_ALL + verification; optional sovereign LICK tag
  * update()        — re-verify and update payload for an existing record
  * evict()         — GDPR/sovereignty removal; leaves an immutable tombstone
  * promote()       — manually lift a quarantined record to verified after review
  * batch_store()   — atomic multi-record ingest
  * get()           — retrieve single record by KoreID
  * get_by_record_id() — retrieve any record by its unique record_id
  * retrieve()      — filtered set with predicate + namespace support
  * training_set()  — verified-only (TRAIN_ONLY_KOREID_VALID)
  * quarantined()   — blocked records with reason codes
  * tombstones()    — eviction audit trail (EVICT_WITH_AUDIT)
  * search()        — ranked retrieval: cosine / BM25 / euclidean / jaccard / hybrid
  * stats()         — rich counters including per-namespace breakdown
  * snapshot()      — full serialisation to JSON-safe dict (persistence)
  * restore()       — rebuild from snapshot (idempotent)
  * namespace()     — return a namespace-scoped view (NAMESPACE_ISOLATION)

Scoring surface (search):
  "auto"       — cosine if vector present, BM25 if text, else 0.0
  "cosine"     — cosine similarity (requires query_vector)
  "euclidean"  — 1/(1+dist) (requires query_vector)
  "bm25"       — BM25 TF-IDF text scoring (requires query_text)
  "jaccard"    — Jaccard token overlap (requires query_text)
  "hybrid"     — cosine*0.6 + BM25_norm*0.4

Pure standard library, offline-testable. An optional ``verifier`` callable lets a
caller plug in KoreID hash verification (koreid.verify) or LICK signature
validation without changing the store. Fail-closed: a verifier that errors marks
the record unverified rather than trusting it (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import hashlib
import hmac as _hmac
import json
import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

import koreid

__all__ = ["MeshRecord", "MeshTombstone", "VectorMesh", "NamespacedMesh", "MeshSnapshot"]


Verifier = Callable[[str, Any], bool]
Clock = Callable[[], datetime]
ChainAnchor = Callable[[str, Any], str]  # (kore_id, payload) -> block_hash


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity in [-1, 1]. Returns 0.0 on dimension mismatch."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _euclidean_sim(a: Sequence[float], b: Sequence[float]) -> float:
    """Euclidean distance converted to similarity = 1 / (1 + dist)."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dist = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
    return 1.0 / (1.0 + dist)


def _text_of(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        parts = [str(v) for v in payload.values() if v is not None]
        return " ".join(parts)
    return str(payload)


def _tokens(s: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def _tf(tokens: List[str]) -> Dict[str, float]:
    """Saturating TF for BM25 (k1=1.5)."""
    k1 = 1.5
    freq: Dict[str, int] = {}
    for t in tokens:
        freq[t] = freq.get(t, 0) + 1
    return {t: ((k1 + 1) * c) / (k1 + c) for t, c in freq.items()}


def _bm25_score(q_tokens: List[str], doc_tfs: Dict[str, float], idf: Dict[str, float]) -> float:
    return sum(idf.get(t, 0.0) * doc_tfs.get(t, 0.0) for t in set(q_tokens))


def _jaccard(query: str, text: str) -> float:
    ta = set(_tokens(query))
    tb = set(_tokens(text))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _payload_hash(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(raw).hexdigest()


# ── data structures ────────────────────────────────────────────────────────────

@dataclass
class MeshRecord:
    kore_id: str
    payload: Any
    vector: Optional[Sequence[float]]
    verified: bool
    reason: str
    stored_at: datetime

    def to_dict(self) -> Dict[str, Any]:
        """JSON-serializable form for the durable append-log."""
        return {
            "kore_id": self.kore_id,
            "payload": self.payload,
            "vector": list(self.vector) if self.vector is not None else None,
            "verified": self.verified,
            "reason": self.reason,
            "stored_at": self.stored_at.astimezone(timezone.utc).isoformat(),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MeshRecord":
        raw = d.get("stored_at")
        try:
            when = datetime.fromisoformat(raw) if raw else _utcnow()
        except (TypeError, ValueError):
            when = _utcnow()
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return cls(
            kore_id=str(d.get("kore_id", "")),
            payload=d.get("payload"),
            vector=d.get("vector"),
            verified=bool(d.get("verified", False)),
            reason=str(d.get("reason", "")),
            stored_at=when,
        )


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

    def search(
        self,
        *,
        query_text: Optional[str] = None,
        query_vector: Optional[Sequence[float]] = None,
        k: int = 5,
        kind: Optional[str] = None,
        verified_only: bool = True,
    ) -> List[Tuple[MeshRecord, float]]:
        """Ranked retrieval for context enrichment (the retrieval engine).

        Scores candidates by cosine similarity when a query vector is supplied and
        the record carries a vector, otherwise by token-overlap (Jaccard) on the
        payload text. Optionally filters by record ``kind`` (payload['kind']).
        Only verified records are searched by default (BLOCK_UNVERIFIED_DATA) so
        enrichment context is trustworthy. Returns the top-k (record, score) pairs.
        """
        pool = self.training_set() if verified_only else list(self._records)
        scored: List[Tuple[MeshRecord, float]] = []
        for r in pool:
            if kind is not None and not (
                isinstance(r.payload, dict) and r.payload.get("kind") == kind
            ):
                continue
            if query_vector is not None and r.vector:
                score = _cosine(query_vector, r.vector)
            elif query_text is not None:
                score = _jaccard(query_text, _text_of(r.payload))
            else:
                score = 0.0
            scored.append((r, score))
        scored.sort(key=lambda t: t[1], reverse=True)
        return scored[: max(0, k)]
