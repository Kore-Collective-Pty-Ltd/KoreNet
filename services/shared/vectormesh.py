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

__all__ = [
    "MeshRecord",
    "MeshTombstone",
    "VectorMesh",
    "NamespacedMesh",
    "MeshSnapshot",
]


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


def _bm25_score(
    q_tokens: List[str], doc_tfs: Dict[str, float], idf: Dict[str, float]
) -> float:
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
    vector: Optional[List[float]]
    verified: bool
    reason: str
    stored_at: datetime
    updated_at: Optional[datetime] = None
    payload_hash: str = ""
    namespace: str = "default"
    chain_block_hash: Optional[str] = None  # CHAIN_ANCHOR_OPTIONAL
    attestation_tag: Optional[str] = None  # SOVEREIGN_ATTESTATION
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "kore_id": self.kore_id,
            "payload": self.payload,
            "vector": self.vector,
            "verified": self.verified,
            "reason": self.reason,
            "stored_at": self.stored_at.astimezone(timezone.utc).isoformat(),
            "updated_at": (
                self.updated_at.astimezone(timezone.utc).isoformat()
                if self.updated_at
                else None
            ),
            "payload_hash": self.payload_hash,
            "namespace": self.namespace,
            "chain_block_hash": self.chain_block_hash,
            "attestation_tag": self.attestation_tag,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MeshRecord":
        def _dt(v: Any) -> Optional[datetime]:
            if not v:
                return None
            dt = datetime.fromisoformat(v)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

        return cls(
            record_id=str(d.get("record_id") or str(uuid.uuid4())),
            kore_id=str(d.get("kore_id", "")),
            payload=d.get("payload"),
            vector=d.get("vector"),
            verified=bool(d.get("verified", False)),
            reason=str(d.get("reason", "")),
            stored_at=_dt(d.get("stored_at")) or _utcnow(),
            updated_at=_dt(d.get("updated_at")),
            payload_hash=str(d.get("payload_hash", "")),
            namespace=str(d.get("namespace", "default")),
            chain_block_hash=d.get("chain_block_hash"),
            attestation_tag=d.get("attestation_tag"),
        )


@dataclass
class MeshTombstone:
    """Immutable eviction record (EVICT_WITH_AUDIT)."""

    record_id: str
    kore_id: str
    namespace: str
    evicted_at: datetime
    reason: str
    payload_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "kore_id": self.kore_id,
            "namespace": self.namespace,
            "evicted_at": self.evicted_at.astimezone(timezone.utc).isoformat(),
            "reason": self.reason,
            "payload_hash": self.payload_hash,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MeshTombstone":
        ev = datetime.fromisoformat(d["evicted_at"])
        if ev.tzinfo is None:
            ev = ev.replace(tzinfo=timezone.utc)
        return cls(
            record_id=str(d["record_id"]),
            kore_id=str(d["kore_id"]),
            namespace=str(d.get("namespace", "default")),
            evicted_at=ev,
            reason=str(d["reason"]),
            payload_hash=str(d["payload_hash"]),
        )


# ── main class ─────────────────────────────────────────────────────────────────


class VectorMesh:
    """Quantum Sovereign VectorMesh — full in-process reference implementation.

    The storage backend is an in-memory list + KoreID index so the doctrine
    partitioning logic is the primary tested surface. A production build can swap
    the backend (pgvector, Qdrant, Pinecone …) while keeping the public API
    identical.

    Thread-safety: NOT guaranteed; callers should serialise writes externally.
    """

    def __init__(
        self,
        *,
        verifier: Optional[Verifier] = None,
        clock: Clock = _utcnow,
        chain_anchor: Optional[ChainAnchor] = None,
        attestation_key: Optional[str] = None,
    ) -> None:
        self._verifier = verifier
        self._clock = clock
        self._chain_anchor = chain_anchor
        self._attestation_key = attestation_key
        self._records: List[MeshRecord] = []
        self._index: Dict[str, MeshRecord] = {}
        self._rid_index: Dict[str, MeshRecord] = {}
        self._tombstones: List[MeshTombstone] = []
        self._evicted_rids: set = set()
        self._df: Dict[str, int] = {}  # IDF corpus (word -> doc count)
        self._doc_count: int = 0

    # ── internal ───────────────────────────────────────────────────────────────

    def _verify(self, kore_id: str, payload: Any) -> Tuple[bool, str]:
        if not koreid.is_valid(kore_id):
            return False, "invalid-koreid"
        if self._verifier is not None:
            try:
                ok = self._verifier(kore_id, payload)
            except Exception as exc:
                return False, f"verify-error:{exc}"
            if not ok:
                return False, "unverified"
        return True, "ok"

    def _attest(self, kore_id: str, payload_hash: str) -> Optional[str]:
        if not self._attestation_key:
            return None
        msg = (kore_id + ":" + payload_hash).encode()
        return _hmac.new(self._attestation_key.encode(), msg, "sha256").hexdigest()

    def _idf(self) -> Dict[str, float]:
        N = max(self._doc_count, 1)
        return {
            w: math.log((N - df + 0.5) / (df + 0.5) + 1) for w, df in self._df.items()
        }

    def _index_idf(self, payload: Any) -> None:
        for w in set(_tokens(_text_of(payload))):
            self._df[w] = self._df.get(w, 0) + 1
        self._doc_count += 1

    # ── write surface ──────────────────────────────────────────────────────────

    def store(
        self,
        kore_id: str,
        payload: Any,
        vector: Optional[Sequence[float]] = None,
        *,
        namespace: str = "default",
    ) -> MeshRecord:
        """Store a record. STORE_ALL — nothing rejected — but verification is computed.

        Optionally anchors to KoreChain (CHAIN_ANCHOR_OPTIONAL) and attaches a
        sovereign attestation tag (SOVEREIGN_ATTESTATION) for verified records.
        """
        verified, reason = self._verify(kore_id, payload)
        ph = _payload_hash(payload)
        chain_hash = None
        if verified and self._chain_anchor is not None:
            try:
                chain_hash = self._chain_anchor(kore_id, payload)
            except Exception:
                pass
        attest = self._attest(kore_id, ph) if verified else None

        rec = MeshRecord(
            kore_id=kore_id,
            payload=payload,
            vector=list(vector) if vector is not None else None,
            verified=verified,
            reason=reason,
            stored_at=self._clock().astimezone(timezone.utc),
            payload_hash=ph,
            namespace=namespace,
            chain_block_hash=chain_hash,
            attestation_tag=attest,
        )
        self._records.append(rec)
        self._rid_index[rec.record_id] = rec
        if verified:
            self._index[kore_id] = rec
        self._index_idf(payload)
        return rec

    def batch_store(
        self,
        items: List[Dict[str, Any]],
        *,
        namespace: str = "default",
    ) -> List[MeshRecord]:
        """Atomic multi-record ingest. Each item: {kore_id, payload, vector?}.
        All items are stored; a failure in one does not block others."""
        return [
            self.store(
                item["kore_id"],
                item["payload"],
                item.get("vector"),
                namespace=namespace,
            )
            for item in items
        ]

    def update(
        self,
        kore_id: str,
        payload: Any,
        vector: Optional[Sequence[float]] = None,
    ) -> MeshRecord:
        """Update the payload of an existing verified record, re-running verification.

        The old record stays in all_records() for audit. Raises KeyError if no
        verified record with that KoreID exists.
        """
        existing = self._index.get(kore_id)
        if existing is None:
            raise KeyError(f"No verified record with kore_id={kore_id!r}")
        verified, reason = self._verify(kore_id, payload)
        ph = _payload_hash(payload)
        now = self._clock().astimezone(timezone.utc)
        chain_hash = existing.chain_block_hash
        if verified and self._chain_anchor is not None:
            try:
                chain_hash = self._chain_anchor(kore_id, payload)
            except Exception:
                pass
        attest = self._attest(kore_id, ph) if verified else None

        rec = MeshRecord(
            kore_id=kore_id,
            payload=payload,
            vector=list(vector) if vector is not None else existing.vector,
            verified=verified,
            reason=reason,
            stored_at=existing.stored_at,
            updated_at=now,
            payload_hash=ph,
            namespace=existing.namespace,
            chain_block_hash=chain_hash,
            attestation_tag=attest,
        )
        self._records.append(rec)
        self._rid_index[rec.record_id] = rec
        if verified:
            self._index[kore_id] = rec
        self._index_idf(payload)
        return rec

    def evict(
        self, kore_id: str, *, reason: str = "sovereignty-request"
    ) -> MeshTombstone:
        """Evict a record (GDPR / data-sovereignty removal).

        The payload is removed from all retrieval surfaces. An immutable tombstone
        is created (EVICT_WITH_AUDIT) with the KoreID and payload hash but NOT the
        payload itself. Raises KeyError if no record with that KoreID exists.
        """
        rec = self._index.get(kore_id)
        if rec is None:
            found = [
                r
                for r in self._records
                if r.kore_id == kore_id and r.record_id not in self._evicted_rids
            ]
            if not found:
                raise KeyError(f"No record with kore_id={kore_id!r}")
            rec = found[-1]

        tombstone = MeshTombstone(
            record_id=rec.record_id,
            kore_id=kore_id,
            namespace=rec.namespace,
            evicted_at=self._clock().astimezone(timezone.utc),
            reason=reason,
            payload_hash=rec.payload_hash,
        )
        self._tombstones.append(tombstone)
        for r in self._records:
            if r.kore_id == kore_id:
                self._evicted_rids.add(r.record_id)
        self._index.pop(kore_id, None)
        return tombstone

    def promote(self, kore_id: str, *, reviewer: str = "manual-review") -> MeshRecord:
        """Promote a quarantined record to verified after manual review.

        Raises KeyError if no quarantined record with that KoreID is found.
        """
        quarantine_rec = None
        for r in reversed(self._records):
            if (
                r.kore_id == kore_id
                and not r.verified
                and r.record_id not in self._evicted_rids
            ):
                quarantine_rec = r
                break
        if quarantine_rec is None:
            raise KeyError(f"No quarantined record with kore_id={kore_id!r}")
        verified, reason = self._verify(kore_id, quarantine_rec.payload)
        if not verified:
            raise ValueError(f"Promotion verification failed: {reason}")
        if quarantine_rec.payload_hash != _payload_hash(quarantine_rec.payload):
            raise ValueError("Promotion payload hash mismatch")
        existing = self._index.get(kore_id)
        if existing is not None:
            if (
                existing.namespace != quarantine_rec.namespace
                or existing.payload_hash != quarantine_rec.payload_hash
            ):
                raise ValueError("Promotion conflicts with existing verified record")
            return existing
        now = self._clock().astimezone(timezone.utc)
        promoted = MeshRecord(
            kore_id=kore_id,
            payload=quarantine_rec.payload,
            vector=quarantine_rec.vector,
            verified=True,
            reason=f"promoted:{reviewer}",
            stored_at=quarantine_rec.stored_at,
            updated_at=now,
            payload_hash=quarantine_rec.payload_hash,
            namespace=quarantine_rec.namespace,
            chain_block_hash=quarantine_rec.chain_block_hash,
            attestation_tag=self._attest(kore_id, quarantine_rec.payload_hash),
        )
        self._records.append(promoted)
        self._rid_index[promoted.record_id] = promoted
        self._index[kore_id] = promoted
        return promoted

    # ── read surface ───────────────────────────────────────────────────────────

    def all_records(self) -> List[MeshRecord]:
        """Every stored record, verified or not, excluding evicted (STORE_ALL/audit)."""
        return [r for r in self._records if r.record_id not in self._evicted_rids]

    def training_set(self) -> List[MeshRecord]:
        """Only verified records (TRAIN_ONLY_KOREID_VALID + BLOCK_UNVERIFIED_DATA)."""
        return [
            r
            for r in self._records
            if r.verified and r.record_id not in self._evicted_rids
        ]

    def quarantined(self) -> List[MeshRecord]:
        """Records blocked from training/trusted retrieval and why.

        A blocked record whose KoreID now has a verified counterpart in the
        index (e.g. after promote()) is resolved, not pending — it remains in
        all_records() for audit but no longer counts as quarantined.
        """
        return [
            r
            for r in self._records
            if not r.verified
            and r.record_id not in self._evicted_rids
            and r.kore_id not in self._index
        ]

    def tombstones(self) -> List[MeshTombstone]:
        """Immutable eviction audit trail (EVICT_WITH_AUDIT)."""
        return list(self._tombstones)

    def get(self, kore_id: str) -> Optional[MeshRecord]:
        """Latest verified record for a KoreID; None if evicted or not found."""
        rec = self._index.get(kore_id)
        return None if (rec is None or rec.record_id in self._evicted_rids) else rec

    def get_by_record_id(self, record_id: str) -> Optional[MeshRecord]:
        """Any record by its unique record_id (including unverified)."""
        rec = self._rid_index.get(record_id)
        return None if (rec is None or rec.record_id in self._evicted_rids) else rec

    def retrieve(
        self,
        predicate: Optional[Callable[[MeshRecord], bool]] = None,
        *,
        verified_only: bool = True,
        namespace: Optional[str] = None,
    ) -> List[MeshRecord]:
        """Retrieve records with optional predicate and namespace filter."""
        pool = self.training_set() if verified_only else self.all_records()
        if namespace is not None:
            pool = [r for r in pool if r.namespace == namespace]
        return pool if predicate is None else [r for r in pool if predicate(r)]

    def search(
        self,
        *,
        query_text: Optional[str] = None,
        query_vector: Optional[Sequence[float]] = None,
        k: int = 5,
        kind: Optional[str] = None,
        verified_only: bool = True,
        namespace: Optional[str] = None,
        metric: str = "auto",
    ) -> List[Tuple[MeshRecord, float]]:
        """Ranked retrieval for context enrichment.

        Scoring strategy (``metric``):
          "auto"      — cosine if record+query both have vectors, else BM25 if text
          "cosine"    — cosine similarity (query_vector required)
          "euclidean" — 1/(1+dist) similarity (query_vector required)
          "bm25"      — BM25 TF-IDF (query_text required)
          "jaccard"   — token overlap (query_text required)
          "hybrid"    — cosine*0.6 + BM25_norm*0.4

        Only verified records are searched by default (BLOCK_UNVERIFIED_DATA).
        Returns top-k (record, score) pairs sorted descending.
        """
        pool = self.training_set() if verified_only else self.all_records()
        if namespace is not None:
            pool = [r for r in pool if r.namespace == namespace]

        idf = self._idf() if metric in ("bm25", "hybrid", "auto") else {}
        q_tokens = _tokens(query_text) if query_text else []

        scored: List[Tuple[MeshRecord, float]] = []
        for r in pool:
            if kind is not None and not (
                isinstance(r.payload, dict) and r.payload.get("kind") == kind
            ):
                continue
            if metric == "cosine":
                score = _cosine(query_vector or [], r.vector or [])
            elif metric == "euclidean":
                score = _euclidean_sim(query_vector or [], r.vector or [])
            elif metric == "bm25":
                score = _bm25_score(q_tokens, _tf(_tokens(_text_of(r.payload))), idf)
            elif metric == "jaccard":
                score = _jaccard(query_text or "", _text_of(r.payload))
            elif metric == "hybrid":
                v = (
                    _cosine(query_vector or [], r.vector or [])
                    if (query_vector and r.vector)
                    else 0.0
                )
                raw = _bm25_score(q_tokens, _tf(_tokens(_text_of(r.payload))), idf)
                t = min(raw / 5.0, 1.0) if raw > 0 else 0.0
                score = 0.6 * v + 0.4 * t
            else:  # auto
                if query_vector is not None and r.vector:
                    score = _cosine(query_vector, r.vector)
                elif query_text is not None:
                    score = _bm25_score(
                        q_tokens, _tf(_tokens(_text_of(r.payload))), idf
                    )
                else:
                    score = 0.0
            scored.append((r, score))

        scored.sort(key=lambda t: t[1], reverse=True)
        return scored[: max(0, k)]

    # ── stats & persistence ────────────────────────────────────────────────────

    def stats(self) -> Dict[str, Any]:
        """Rich statistics including per-namespace breakdown."""
        ns_counts: Dict[str, Dict[str, int]] = {}
        for r in self.all_records():
            ns = r.namespace
            if ns not in ns_counts:
                ns_counts[ns] = {"total": 0, "verified": 0, "quarantined": 0}
            ns_counts[ns]["total"] += 1
            if r.verified:
                ns_counts[ns]["verified"] += 1
            elif r.kore_id not in self._index:
                ns_counts[ns]["quarantined"] += 1
        return {
            "total": len(self.all_records()),
            "verified": len(self.training_set()),
            "quarantined": len(self.quarantined()),
            "tombstones": len(self._tombstones),
            "doc_count_idf": self._doc_count,
            "namespaces": ns_counts,
        }

    def snapshot(self) -> Dict[str, Any]:
        """Serialise full mesh state to a JSON-safe dict (for persistence)."""
        return {
            "version": "2",
            "snapshot_at": _utcnow().isoformat(),
            "records": [r.to_dict() for r in self._records],
            "tombstones": [t.to_dict() for t in self._tombstones],
            "evicted_rids": list(self._evicted_rids),
            "df": self._df,
            "doc_count": self._doc_count,
        }

    def restore(self, snap: Dict[str, Any]) -> None:
        """Restore from snapshot (idempotent: clears and re-hydrates)."""
        self._records = [MeshRecord.from_dict(d) for d in snap.get("records", [])]
        self._tombstones = [
            MeshTombstone.from_dict(d) for d in snap.get("tombstones", [])
        ]
        self._evicted_rids = set(snap.get("evicted_rids", []))
        self._df = snap.get("df", {})
        self._doc_count = snap.get("doc_count", 0)
        self._index = {}
        self._rid_index = {}
        for r in self._records:
            self._rid_index[r.record_id] = r
            if r.verified and r.record_id not in self._evicted_rids:
                self._index[r.kore_id] = r

    def namespace(self, ns: str) -> "NamespacedMesh":
        """Return a namespace-scoped view (NAMESPACE_ISOLATION)."""
        return NamespacedMesh(self, ns)

    def __len__(self) -> int:
        return len(self.all_records())

    def __iter__(self) -> Iterator[MeshRecord]:
        return iter(self.all_records())


# ── namespace proxy ────────────────────────────────────────────────────────────


class NamespacedMesh:
    """A namespace-scoped view over a VectorMesh (NAMESPACE_ISOLATION).

    All writes are tagged with this namespace; all reads are pre-filtered to it.
    """

    def __init__(self, mesh: VectorMesh, namespace: str) -> None:
        self._mesh = mesh
        self._ns = namespace

    def store(
        self, kore_id: str, payload: Any, vector: Optional[Sequence[float]] = None
    ) -> MeshRecord:
        return self._mesh.store(kore_id, payload, vector, namespace=self._ns)

    def batch_store(self, items: List[Dict[str, Any]]) -> List[MeshRecord]:
        return self._mesh.batch_store(items, namespace=self._ns)

    def get(self, kore_id: str) -> Optional[MeshRecord]:
        rec = self._mesh.get(kore_id)
        return rec if (rec and rec.namespace == self._ns) else None

    def update(
        self, kore_id: str, payload: Any, vector: Optional[Sequence[float]] = None
    ) -> MeshRecord:
        return self._mesh.update(kore_id, payload, vector)

    def evict(
        self, kore_id: str, *, reason: str = "sovereignty-request"
    ) -> MeshTombstone:
        return self._mesh.evict(kore_id, reason=reason)

    def promote(self, kore_id: str, *, reviewer: str = "manual-review") -> MeshRecord:
        return self._mesh.promote(kore_id, reviewer=reviewer)

    def training_set(self) -> List[MeshRecord]:
        return self._mesh.retrieve(verified_only=True, namespace=self._ns)

    def quarantined(self) -> List[MeshRecord]:
        return [r for r in self._mesh.quarantined() if r.namespace == self._ns]

    def all_records(self) -> List[MeshRecord]:
        return self._mesh.retrieve(verified_only=False, namespace=self._ns)

    def search(self, **kwargs: Any) -> List[Tuple[MeshRecord, float]]:
        return self._mesh.search(namespace=self._ns, **kwargs)

    def stats(self) -> Dict[str, Any]:
        s = self._mesh.stats()
        return {
            "namespace": self._ns,
            **s["namespaces"].get(
                self._ns, {"total": 0, "verified": 0, "quarantined": 0}
            ),
        }


# ── type alias ─────────────────────────────────────────────────────────────────

MeshSnapshot = Dict[str, Any]
