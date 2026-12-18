"""
Benjii VectorMesh — shared unified-memory corpus for aligned twins.

Implements the doctrine's VectorMesh semantics (``STORE_ALL`` /
``TRAIN_ONLY_KOREID_VALID``): the shared memory substrate that Benjii twin
instances read/write once they are ALIGNED to the single-authority prime.

Contract (fail-closed):
  * **STORE_ALL** — every submitted memory entry is appended to an immutable
    audit log, whether or not it is admissible.
  * **TRAIN_ONLY_KOREID_VALID** — only entries from an ALIGNED instance with a
    valid KoreID enter the *recallable* shared corpus. Anything else is
    quarantined (stored for audit, never recalled) and raises a
    ``koreid.policy.violation`` to ``korenet-compliance-errors``.

Self-contained (stdlib only): a deterministic hash-based embedding + cosine
similarity provides real recall without external services, so it runs in the
app's in-memory dev mode and under unit tests. No money, no customer data.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterator, List, Optional

from .shared_state_store import (
    interprocess_file_lock,
    read_json_state,
    write_json_state_atomic,
)

logger = logging.getLogger("KoreNet.BenjiiVectorMesh")

SOURCE = "benjii-vectormesh"
COMPLIANCE_TOPIC = "korenet-compliance-errors"
INFRA_TOPIC = "korenet-infrastructure-errors"

_EMBED_DIM = 64
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")

# Brain-layer unified-memory taxonomy (doctrine): episodic / semantic /
# procedural / economic / collective. An entry whose kind is outside this set
# is quarantined (not trained), matching the fail-closed posture.
MEMORY_KINDS = ("episodic", "semantic", "procedural", "economic", "collective")

# Durable persistence: when set to a path on a persistent volume (Azure Files
# RWX in prod), the corpus is restored on boot and atomically re-snapshotted
# after every mutation, so shared memory survives restarts. Fail-closed: a
# persist/restore error is reported to EventBus, never silently dropped.
_PERSIST_ENV = "BENJII_VECTORMESH_PATH"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def embed(text: str) -> List[float]:
    """Deterministic hash-based bag-of-tokens embedding, L2-normalized.

    Not a learned model — a stable, reproducible vector so recall is testable
    and identical across instances for identical text.
    """
    vec = [0.0] * _EMBED_DIM
    tokens = _TOKEN_RE.findall(text.lower())
    for tok in tokens:
        h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % _EMBED_DIM
        sign = 1.0 if (h >> 8) & 1 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def _cosine(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class BenjiiVectorMesh:
    """Thread-safe shared memory corpus with STORE_ALL / TRAIN_ONLY_KOREID_VALID."""

    def __init__(
        self,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        *,
        persist_path: Optional[str] = None,
        prime_bridge: Optional[Any] = None,
        mesh_fanout: Optional[Any] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._corpus: List[Dict[str, Any]] = []  # recallable (trained) entries
        self._audit: List[Dict[str, Any]] = []  # STORE_ALL immutable audit log
        self._events: List[Dict[str, Any]] = []
        self._event_sink = event_sink
        # Optional write-through bridge to the sovereign benjii-prime VectorMesh
        # (fusion: one corpus). None => local-only (dev). Best-effort, fail-closed.
        self._prime_bridge = prime_bridge
        # Optional multi-plane fan-out (KoreMesh / GlobalMesh / NEXUS fabric /
        # knowledge-graph / sovereign-gateway / control planes) through the
        # fabric-proxy write-gate. None => no fan-out. Best-effort, fail-closed.
        self._mesh_fanout = mesh_fanout
        # Durable persistence path (arg overrides env). None => ephemeral dev mode.
        self._persist_path = (
            persist_path
            if persist_path is not None
            else (os.getenv(_PERSIST_ENV) or "").strip()
        ) or None
        if self._persist_path:
            self._rehydrate()

    # -- events ----------------------------------------------------------- #
    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        data: Optional[Dict[str, Any]] = None,
        audit_topic: Optional[str] = None,
    ) -> Dict[str, Any]:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": audit_topic,
            "data": data or {},
        }
        with self._lock:
            self._events.append(event)
        logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("vectormesh event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- shared durable state --------------------------------------------- #
    def _snapshot_unlocked(self) -> Dict[str, Any]:
        return {
            "version": 1,
            "corpus": [dict(m) for m in self._corpus],
            "audit": [dict(a) for a in self._audit],
            "snapshotAt": _now_iso(),
        }

    def _refresh_unlocked(self) -> None:
        if not self._persist_path:
            return
        self.restore(
            read_json_state(
                self._persist_path,
                {"version": 1, "corpus": [], "audit": []},
            )
        )

    def _write_unlocked(self) -> None:
        if self._persist_path:
            write_json_state_atomic(self._persist_path, self._snapshot_unlocked())

    @contextmanager
    def _read_tx(self) -> Iterator[None]:
        with self._lock:
            if not self._persist_path:
                yield
                return
            with interprocess_file_lock(self._persist_path):
                self._refresh_unlocked()
                yield

    @contextmanager
    def _write_tx(self) -> Iterator[None]:
        with self._lock:
            if not self._persist_path:
                yield
                return
            with interprocess_file_lock(self._persist_path):
                self._refresh_unlocked()
                before = self._snapshot_unlocked()
                try:
                    yield
                    self._write_unlocked()
                except Exception:
                    self.restore(before)
                    raise

    # -- ingest ----------------------------------------------------------- #
    def ingest(
        self,
        *,
        instance_id: str,
        kore_id: Optional[str],
        aligned: bool,
        entries: List[Dict[str, Any]],
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ingest memory entries from a twin.

        ``aligned`` + a truthy ``kore_id`` => admissible (enters recallable
        corpus). Otherwise entries are STORE_ALL-audited but quarantined, and a
        compliance violation is raised. Each entry needs a ``text`` field.
        """
        correlation_id = correlation_id or str(uuid.uuid4())
        aligned_ok = bool(aligned) and bool(kore_id)
        trained = 0
        quarantined = 0
        ingested_ids: List[str] = []

        with self._write_tx():
            for e in entries:
                text = str(e.get("text", "")).strip()
                kind = str(e.get("kind", "semantic"))
                mem_id = str(uuid.uuid4())
                now = _now_iso()
                # Admissible = aligned + valid KoreID + non-empty text + valid kind.
                admissible = aligned_ok and bool(text) and kind in MEMORY_KINDS
                base = {
                    "memoryId": mem_id,
                    "instanceId": instance_id,
                    "koreId": kore_id if aligned_ok else None,
                    "kind": kind,
                    "text": text,
                    "metadata": e.get("metadata", {}),
                    "supersedes": e.get("supersedes"),
                    "ingestedAt": now,
                }
                # STORE_ALL: always audit.
                self._audit.append({**base, "admissible": admissible})
                if admissible:
                    # TRAIN_ONLY_KOREID_VALID: enters recallable corpus with
                    # brain-memory reinforcement/lineage fields.
                    self._corpus.append(
                        {
                            **base,
                            "embedding": embed(text),
                            "reinforcement": 1,
                            "lastAccessedAt": now,
                        }
                    )
                    trained += 1
                    ingested_ids.append(mem_id)
                else:
                    quarantined += 1

        if aligned_ok and trained:
            self._emit(
                "korenet.vectormesh.ingested.v1",
                correlation_id=correlation_id,
                severity="LOW",
                data={
                    "instanceId": instance_id,
                    "trained": trained,
                    "quarantined": quarantined,
                },
            )
        else:
            self._emit(
                "koreid.policy.violation",
                correlation_id=correlation_id,
                severity="MEDIUM",
                audit_topic=COMPLIANCE_TOPIC,
                data={
                    "instanceId": instance_id,
                    "reason": (
                        "not-aligned-or-missing-koreid"
                        if not aligned_ok
                        else "empty-text-or-invalid-kind"
                    ),
                    "quarantined": quarantined,
                },
            )
        # Fusion: write admissible entries through to the sovereign benjii-prime
        # VectorMesh (one corpus) when a bridge is configured. Best-effort.
        synced = 0
        if self._prime_bridge is not None and getattr(
            self._prime_bridge, "enabled", False
        ):
            with self._lock:
                fresh = [m for m in self._corpus if m["memoryId"] in set(ingested_ids)]
            synced = self._prime_bridge.mirror_entries(fresh, kore_id=kore_id)
        # Fan-out: mirror admissible entries across the configured ecosystem
        # planes (KoreMesh/GlobalMesh/NEXUS/graph/gateway/control planes); the
        # consolidated result is mirrored through the fabric-proxy MCP write-gate.
        # Best-effort, fail-closed.
        fanned_out = 0
        fanout_detail: Optional[Dict[str, Any]] = None
        if self._mesh_fanout is not None and getattr(
            self._mesh_fanout, "enabled", False
        ):
            with self._lock:
                fresh2 = [m for m in self._corpus if m["memoryId"] in set(ingested_ids)]
            fanout_detail = self._mesh_fanout.fan_out_batch(
                fresh2, correlation_id=correlation_id
            )
            fanned_out = fanout_detail.get("totalSynced", 0)
        return {
            "instanceId": instance_id,
            "admissible": aligned_ok and trained > 0,
            "trained": trained,
            "quarantined": quarantined,
            "primeSynced": synced,
            "fannedOut": fanned_out,
            "fanout": fanout_detail,
            "memoryIds": ingested_ids,
        }

    # -- recall ----------------------------------------------------------- #
    def recall(self, query: str, *, limit: int = 5) -> Dict[str, Any]:
        """Return the top-``limit`` recallable memories most similar to ``query``.

        Recall reinforces the returned memories (dream-cycle: accessed memories
        strengthen), tie-breaking similarity by reinforcement.
        """
        q = embed(query)
        now = _now_iso()
        with self._write_tx():
            scored = sorted(
                self._corpus,
                key=lambda m: (_cosine(q, m["embedding"]), m.get("reinforcement", 1)),
                reverse=True,
            )
            top = scored[:limit]
            for m in top:
                m["reinforcement"] = m.get("reinforcement", 1) + 1
                m["lastAccessedAt"] = now
            results = [
                {
                    "memoryId": m["memoryId"],
                    "instanceId": m["instanceId"],
                    "kind": m["kind"],
                    "text": m["text"],
                    "reinforcement": m["reinforcement"],
                    "score": round(_cosine(q, m["embedding"]), 6),
                }
                for m in top
            ]
        return {"query": query, "count": len(results), "results": results}

    # -- reinforcement / decay / lineage (dream-cycle semantics) ---------- #
    def reinforce(self, memory_id: str) -> Dict[str, Any]:
        """Explicitly strengthen a memory (increment reinforcement)."""
        with self._write_tx():
            for m in self._corpus:
                if m["memoryId"] == memory_id:
                    m["reinforcement"] = m.get("reinforcement", 1) + 1
                    m["lastAccessedAt"] = _now_iso()
                    result = {
                        "memoryId": memory_id,
                        "reinforcement": m["reinforcement"],
                    }
                    break
            else:
                raise KeyError(f"memory '{memory_id}' not in recallable corpus")
        return result

    def decay_stale(
        self, *, max_idle_seconds: int = 86_400, min_reinforcement: int = 2
    ) -> Dict[str, Any]:
        """Evict stale, weakly-reinforced memories from the recallable corpus.

        Dream-cycle decay: a memory idle longer than ``max_idle_seconds`` AND
        with reinforcement below ``min_reinforcement`` is dropped from recall
        (its STORE_ALL audit record is retained). Returns the evicted count.
        """
        now = datetime.now(timezone.utc)
        evicted: List[str] = []
        with self._write_tx():
            kept: List[Dict[str, Any]] = []
            for m in self._corpus:
                try:
                    last = datetime.fromisoformat(
                        m.get("lastAccessedAt", m["ingestedAt"])
                    )
                except ValueError:
                    last = now
                idle = (now - last).total_seconds()
                if (
                    idle > max_idle_seconds
                    and m.get("reinforcement", 1) < min_reinforcement
                ):
                    evicted.append(m["memoryId"])
                else:
                    kept.append(m)
            self._corpus = kept
        self._emit(
            "korenet.vectormesh.decayed.v1",
            correlation_id=str(uuid.uuid4()),
            severity="LOW",
            data={"evicted": len(evicted)},
        )
        return {"evicted": len(evicted), "memoryIds": evicted}

    def distill_duplicates(self) -> Dict[str, Any]:
        """Collapse duplicate memories (same kind + normalized text).

        Dream-cycle distillation: keeps the strongest (max reinforcement) member
        of each duplicate group and folds the others' reinforcement into it, so
        repeated knowledge strengthens rather than bloats the corpus.
        """
        collapsed: List[str] = []
        with self._write_tx():
            groups: Dict[tuple, List[Dict[str, Any]]] = {}
            for m in self._corpus:
                key = (m["kind"], " ".join(_TOKEN_RE.findall(m["text"].lower())))
                groups.setdefault(key, []).append(m)
            kept: List[Dict[str, Any]] = []
            for members in groups.values():
                if len(members) == 1:
                    kept.append(members[0])
                    continue
                winner = max(members, key=lambda x: x.get("reinforcement", 1))
                winner["reinforcement"] = sum(
                    x.get("reinforcement", 1) for x in members
                )
                kept.append(winner)
                collapsed.extend(x["memoryId"] for x in members if x is not winner)
            self._corpus = kept
        self._emit(
            "korenet.vectormesh.distilled.v1",
            correlation_id=str(uuid.uuid4()),
            severity="LOW",
            data={"collapsed": len(collapsed)},
        )
        return {"collapsed": len(collapsed), "memoryIds": collapsed}

    def lineage(self, memory_id: str) -> Dict[str, Any]:
        """Return the supersession chain for a memory (newest -> oldest)."""
        with self._read_tx():
            index = {m["memoryId"]: m for m in self._corpus}
            chain: List[Dict[str, Any]] = []
            cur = index.get(memory_id)
            seen = set()
            while cur is not None and cur["memoryId"] not in seen:
                seen.add(cur["memoryId"])
                chain.append(
                    {
                        "memoryId": cur["memoryId"],
                        "kind": cur["kind"],
                        "supersedes": cur.get("supersedes"),
                        "reinforcement": cur.get("reinforcement", 1),
                    }
                )
                nxt = cur.get("supersedes")
                cur = index.get(nxt) if nxt else None
        if not chain:
            raise KeyError(f"memory '{memory_id}' not in recallable corpus")
        return {"memoryId": memory_id, "depth": len(chain), "lineage": chain}

    # -- durable persistence (production) --------------------------------- #
    def snapshot(self) -> Dict[str, Any]:
        """Full serializable state (for persistence / backup)."""
        with self._read_tx():
            return self._snapshot_unlocked()

    def restore(self, snap: Dict[str, Any]) -> None:
        """Idempotently rehydrate state from a snapshot."""
        with self._lock:
            self._corpus = [dict(m) for m in snap.get("corpus", [])]
            self._audit = [dict(a) for a in snap.get("audit", [])]

    def _persist(self) -> None:
        """Atomically write the snapshot to the durable volume (fail-closed)."""
        if not self._persist_path:
            return
        try:
            snap = self.snapshot()
            tmp = f"{self._persist_path}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(snap, fh, separators=(",", ":"))
            os.replace(tmp, self._persist_path)
        except Exception as exc:  # fail-closed: report, never silently drop
            self._emit(
                "vectormesh.persist.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )

    def _rehydrate(self) -> None:
        """Restore from the durable volume on boot (idempotent, fail-closed)."""
        if not self._persist_path or not os.path.exists(self._persist_path):
            return
        try:
            with self._read_tx():
                pass
            self._emit(
                "vectormesh.restored.v1",
                correlation_id=str(uuid.uuid4()),
                severity="LOW",
                data={
                    "path": self._persist_path,
                    "recallableEntries": len(self._corpus),
                },
            )
        except Exception as exc:  # fail-closed
            self._emit(
                "vectormesh.restore.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )

    # -- stats ------------------------------------------------------------ #
    def stats(self) -> Dict[str, Any]:
        with self._read_tx():
            by_kind: Dict[str, int] = {}
            for m in self._corpus:
                by_kind[m["kind"]] = by_kind.get(m["kind"], 0) + 1
            return {
                "recallableEntries": len(self._corpus),
                "auditedEntries": len(self._audit),
                "quarantinedEntries": sum(
                    1 for a in self._audit if not a["admissible"]
                ),
                "byKind": by_kind,
                "contributingInstances": sorted(
                    {m["instanceId"] for m in self._corpus}
                ),
                "durable": bool(self._persist_path),
                "snapshotAt": _now_iso(),
            }
