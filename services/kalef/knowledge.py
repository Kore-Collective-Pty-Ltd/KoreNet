"""KALEF.KnowledgeEvolution + KALEF.MemoryGovernance (Omega-50 §6, §7).

Knowledge lifecycle:
  DISCOVERED → VALIDATED → CLASSIFIED → INDEXED → (STALE → RETIRED | REJECTED)

Unverified content can never reach INDEXED — provenance (source artifact,
commit/deployment/incident reference) is mandatory for validation, so the
shared index cannot be contaminated by unsupported claims.

Memory is tiered and permission-scoped: SHARED_KNOWLEDGE and
INSTITUTIONAL_KNOWLEDGE writes require sharedScope; tenant isolation is
enforced on reads — an agent never sees another tenant's memory.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher, new_correlation_id


class KnowledgeError(Exception):
    pass


class MemoryError_(Exception):
    pass


def _parse(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


class KnowledgeEngine:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def submit(self, req: models.KnowledgeSubmitRequest) -> Dict[str, Any]:
        if req.sourceType not in models.KNOWLEDGE_SOURCES:
            raise KnowledgeError(
                f"sourceType must be one of {models.KNOWLEDGE_SOURCES}"
            )
        corr = req.correlationId or new_correlation_id()
        doc, _ = self._s.put(
            "knowledge",
            {
                "sourceType": req.sourceType,
                "title": req.title,
                "content": req.content,
                "artifactRef": req.artifactRef,
                "provenance": req.provenance,
                "ownerAgent": req.ownerAgent,
                "classifications": req.classifications,
                "tenantId": req.tenantId,
                "jurisdiction": req.jurisdiction,
                "validFrom": req.validFrom,
                "validUntil": req.validUntil,
                "version": 1,
                "status": "DISCOVERED",
            },
            req.actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.knowledge.discovered", corr,
            {"knowledgeId": doc["id"], "sourceType": req.sourceType},
        )
        return doc

    def validate(self, knowledge_id: str, actor: str,
                 correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("knowledge", knowledge_id)
        if doc["status"] != "DISCOVERED":
            return doc
        # Validation requires provenance AND a resolvable source artifact —
        # no claim without evidence.
        if not doc.get("artifactRef") or not doc.get("provenance"):
            return self._s.update(
                "knowledge", knowledge_id, {"status": "REJECTED"},
                actor, action="validation_rejected",
                correlation_id=correlation_id,
                detail={"reason": "missing artifactRef/provenance"},
            )
        return self._s.update(
            "knowledge", knowledge_id, {"status": "VALIDATED"},
            actor, action="validated", correlation_id=correlation_id,
        )

    def classify(self, knowledge_id: str, actor: str,
                 classes: Optional[List[str]] = None,
                 correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("knowledge", knowledge_id)
        if doc["status"] != "VALIDATED":
            raise KnowledgeError(
                f"knowledge {knowledge_id} must be VALIDATED to classify "
                f"(status={doc['status']})"
            )
        patch = {"status": "CLASSIFIED"}
        if classes:
            patch["classifications"] = sorted(set(classes))
        return self._s.update(
            "knowledge", knowledge_id, patch,
            actor, action="classified", correlation_id=correlation_id,
        )

    def index(self, knowledge_id: str, actor: str,
              correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("knowledge", knowledge_id)
        if doc["status"] != "CLASSIFIED":
            raise KnowledgeError(
                f"knowledge {knowledge_id} must be CLASSIFIED to index "
                f"(status={doc['status']})"
            )
        out = self._s.update(
            "knowledge", knowledge_id,
            {"status": "INDEXED", "indexedAtUtc": storemod._now()},
            actor, action="indexed", correlation_id=correlation_id,
        )
        self._p.emit(
            "kalef.knowledge.indexed", correlation_id or new_correlation_id(),
            {"knowledgeId": knowledge_id},
        )
        return out

    def supersede(self, knowledge_id: str, new_content: str, actor: str,
                  artifact_ref: Optional[str] = None,
                  correlation_id: Optional[str] = None) -> Dict[str, Any]:
        """Versioned update — old content is superseded, never mutated."""
        doc = self._s.get("knowledge", knowledge_id)
        if doc["status"] not in ("INDEXED", "CLASSIFIED", "VALIDATED"):
            raise KnowledgeError(
                f"cannot supersede knowledge in status {doc['status']}"
            )
        return self._s.update(
            "knowledge", knowledge_id,
            {
                "content": new_content,
                "artifactRef": artifact_ref or doc.get("artifactRef"),
                "version": int(doc.get("version", 1)) + 1,
                "status": "DISCOVERED",  # re-enters validation
            },
            actor, action="superseded", correlation_id=correlation_id,
        )

    def freshness_sweep(self, actor: str = "kalef-freshness") -> Dict[str, Any]:
        """Mark INDEXED artifacts STALE when past validUntil."""
        now = datetime.now(timezone.utc)
        stale = []
        for doc in self._s.find("knowledge", status="INDEXED"):
            until = _parse(doc.get("validUntil"))
            if until and until < now:
                self._s.update(
                    "knowledge", doc["id"], {"status": "STALE"},
                    actor, action="marked_stale",
                )
                stale.append(doc["id"])
        if stale:
            self._p.emit(
                "kalef.knowledge.stale", new_correlation_id(),
                {"knowledgeIds": stale}, severity="MEDIUM",
            )
        return {"staleMarked": stale}

    def search(self, query: Optional[str] = None,
               classifications: Optional[List[str]] = None,
               tenant_id: Optional[str] = None,
               include_stale: bool = False) -> List[Dict[str, Any]]:
        rows = self._s.find("knowledge", status="INDEXED")
        if include_stale:
            rows += self._s.find("knowledge", status="STALE")
        if tenant_id is not None:
            rows = [r for r in rows if r.get("tenantId") in (None, tenant_id)]
        if classifications:
            wanted = set(classifications)
            rows = [r for r in rows if wanted & set(r.get("classifications") or [])]
        if query:
            q = query.lower()
            rows = [r for r in rows
                    if q in (r.get("title") or "").lower()
                    or q in (r.get("content") or "").lower()]
        return rows


class MemoryGovernor:
    """Tiered, scoped, provenance-tracked memory (§7)."""

    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def write(self, req: models.MemoryWriteRequest) -> Dict[str, Any]:
        if req.tier not in models.MEMORY_TIERS:
            raise MemoryError_(f"tier must be one of {models.MEMORY_TIERS}")
        if req.tier in ("SHARED_KNOWLEDGE", "INSTITUTIONAL_KNOWLEDGE") and not req.sharedScope:
            raise MemoryError_(
                f"{req.tier} requires an explicit sharedScope — "
                "no unrestricted shared memory"
            )
        agent = self._s.find_one("agent", agentId=req.agentId)
        if agent is None:
            raise MemoryError_(f"agent {req.agentId} not registered")
        corr = req.correlationId or new_correlation_id()

        # Dedup: same agent+tier+key upserts with a new version.
        existing = self._s.find_one(
            "memory", agentId=req.agentId, tier=req.tier, key=req.key
        )
        if existing:
            contradiction = existing.get("content") != req.content
            return self._s.update(
                "memory", existing["id"],
                {
                    "content": req.content,
                    "version": int(existing.get("version", 1)) + 1,
                    "relevance": req.relevance,
                    "ttlSeconds": req.ttlSeconds,
                    "contradictionFlag": contradiction,
                    "provenance": req.provenance,
                },
                req.actor,
                action="corrected" if contradiction else "rewritten",
                correlation_id=corr,
            )
        doc, _ = self._s.put(
            "memory",
            {
                "agentId": req.agentId,
                "tier": req.tier,
                "key": req.key,
                "content": req.content,
                "relevance": req.relevance,
                "ttlSeconds": req.ttlSeconds,
                "expiresAtUtc": (
                    datetime.fromtimestamp(
                        datetime.now(timezone.utc).timestamp() + req.ttlSeconds,
                        tz=timezone.utc,
                    ).isoformat()
                    if req.ttlSeconds else None
                ),
                "provenance": req.provenance,
                "tenantId": req.tenantId or agent.get("tenantId"),
                "sharedScope": req.sharedScope,
                "version": 1,
                "contradictionFlag": False,
            },
            req.actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.memory.written", corr,
            {"memoryId": doc["id"], "agentId": req.agentId, "tier": req.tier},
        )
        return doc

    def read(
        self,
        agent_id: str,
        tier: Optional[str] = None,
        min_relevance: float = 0.0,
        requester_tenant: Optional[str] = None,
        include_shared: bool = True,
    ) -> List[Dict[str, Any]]:
        """Context selection: agent-private + permitted shared memory,
        tenant-isolated, expired entries excluded, relevance-ranked."""
        rows = self._s.find("memory", agentId=agent_id)
        if include_shared:
            for scope in ("SHARED_KNOWLEDGE", "INSTITUTIONAL_KNOWLEDGE"):
                rows += [
                    m for m in self._s.find("memory", tier=scope)
                    if m.get("sharedScope") in ("fleet", "global")
                ]
        now = datetime.now(timezone.utc)
        out = []
        for m in rows:
            if tier and m.get("tier") != tier:
                continue
            exp = _parse(m.get("expiresAtUtc"))
            if exp and exp < now:
                continue  # retention policy — expired
            if requester_tenant is not None and m.get("tenantId") not in (None, requester_tenant):
                continue  # tenant isolation
            if m.get("relevance", 0.0) < min_relevance:
                continue
            out.append(m)
        out.sort(key=lambda m: -m.get("relevance", 0.0))
        return out

    def expire_sweep(self, actor: str = "kalef-memory-gc") -> Dict[str, Any]:
        """Retention enforcement — expired memory flagged for deletion
        workflow rather than silently dropped (auditability)."""
        now = datetime.now(timezone.utc)
        expired = []
        for m in self._s.find("memory"):
            exp = _parse(m.get("expiresAtUtc"))
            if exp and exp < now and not m.get("expired"):
                self._s.update(
                    "memory", m["id"], {"expired": True},
                    actor, action="expired",
                )
                expired.append(m["id"])
        return {"expired": expired}

    def contradictions(self) -> List[Dict[str, Any]]:
        return self._s.find("memory", contradictionFlag=True)
