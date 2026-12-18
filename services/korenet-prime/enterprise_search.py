"""Enterprise Semantic Search (capability #12) — unified ranked query across the
KoreNet Prime knowledge surfaces.

Federates the Unified Agent Memory Fabric (per scope) and the Knowledge Graph
behind ONE ranked query API, normalising heterogeneous hits into a single shape
and merging them with a deterministic, explainable ranking:

    rank key = (-matchQuality, mode_rank, source_priority, id)

  * matchQuality: the semantic cosine (0..1) when embeddings are configured,
    else a fixed lexical sentinel (a match with unknown strength).
  * mode_rank: semantic (0) sorts before lexical (1) at equal quality.
  * source_priority: declaration order of the sources (stable tie-break).
  * id: final deterministic tie-break.

Design: SOURCE ADAPTERS are injected (dependency-injection), so the engine is
fully unit-testable with in-memory fakes and never couples to a concrete backend.
Read-only: it queries and ranks; it never mutates memory, the graph, or any
financial/settlement state.

Doctrine: FAIL_CLOSED on invalid input (empty query / out-of-range limit); a
source that raises is surfaced in the report's ``errors`` list (NO_SILENT_FAILURES)
rather than silently dropped, and never aborts the whole federated query.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple

_MAX_LIMIT = 100
_SNIPPET_CHARS = 240
_LEXICAL_SENTINEL = 0.5  # a lexical hit is a match of unknown semantic strength
_MODE_RANK = {"semantic": 0, "lexical": 1}


class EnterpriseSearchError(ValueError):
    """Raised on invalid query input (fail-closed)."""


def _snippet(value: Any) -> str:
    try:
        text = value if isinstance(value, str) else json.dumps(value, default=str)
    except (TypeError, ValueError):
        text = str(value)
    text = " ".join(text.split())
    return text if len(text) <= _SNIPPET_CHARS else text[: _SNIPPET_CHARS - 1] + "\u2026"


class SearchSource(Protocol):
    """A federated source adapter."""

    name: str
    source_type: str

    def search(self, query: str, limit: int) -> Tuple[List[Dict[str, Any]], str]:
        """Return (unified_hits, mode). ``mode`` is 'semantic' or 'lexical'.
        Each unified hit: {id, title, snippet, matchQuality|None, ref}."""
        ...


class MemorySearchSource:
    """Adapter over one MemoryFabric scope."""

    source_type = "memory"

    def __init__(self, memory: Any, scope: str) -> None:
        self._memory = memory
        self._scope = scope
        self.name = f"memory:{scope}"

    def search(self, query: str, limit: int) -> Tuple[List[Dict[str, Any]], str]:
        raw, mode = self._memory.search(self._scope, query, limit)
        hits = [
            {
                "id": rec["key"],
                "title": rec["key"],
                "snippet": _snippet(rec.get("value")),
                "matchQuality": rec.get("score"),
                "ref": {"scope": self._scope, "key": rec["key"]},
            }
            for rec in raw
        ]
        return hits, mode


class GraphSearchSource:
    """Adapter over the KnowledgeGraph."""

    source_type = "graph"
    name = "graph"

    def __init__(self, graph: Any) -> None:
        self._graph = graph

    def search(self, query: str, limit: int) -> Tuple[List[Dict[str, Any]], str]:
        raw, mode = self._graph.search(query, limit)
        hits = [
            {
                "id": rec["id"],
                "title": f"{rec['type']}:{rec['id']}",
                "snippet": _snippet(rec.get("props")),
                "matchQuality": rec.get("score"),
                "ref": {"nodeId": rec["id"], "type": rec["type"]},
            }
            for rec in raw
        ]
        return hits, mode


class CallableSource:
    """Adapter wrapping any callable ``(query, limit) -> (unified_hits, mode)``.
    Useful for extending the federation (e.g. document/OCR indexes) without
    changing the engine."""

    def __init__(self, name: str, source_type: str,
                 fn: Callable[[str, int], Tuple[List[Dict[str, Any]], str]]) -> None:
        self.name = name
        self.source_type = source_type
        self._fn = fn

    def search(self, query: str, limit: int) -> Tuple[List[Dict[str, Any]], str]:
        return self._fn(query, limit)


class EnterpriseSearch:
    """Federated, deterministic, read-only ranked search over injected sources."""

    def __init__(self, sources: List[SearchSource]) -> None:
        if not sources:
            raise EnterpriseSearchError("at least one search source is required")
        # declaration order defines source_priority (stable tie-break)
        self._sources: List[SearchSource] = list(sources)
        self._priority = {s.name: i for i, s in enumerate(self._sources)}

    def source_names(self) -> List[str]:
        return [s.name for s in self._sources]

    def query(
        self,
        query: str,
        limit: int = 10,
        sources: Optional[List[str]] = None,
        per_source_limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            raise EnterpriseSearchError("query is required")
        if not isinstance(limit, int) or not (1 <= limit <= _MAX_LIMIT):
            raise EnterpriseSearchError(f"limit must be an int in [1, {_MAX_LIMIT}]")
        psl = per_source_limit if per_source_limit is not None else limit
        if not isinstance(psl, int) or not (1 <= psl <= _MAX_LIMIT):
            raise EnterpriseSearchError(f"per_source_limit must be an int in [1, {_MAX_LIMIT}]")

        selected = self._sources
        if sources is not None:
            wanted = set(sources)
            unknown = wanted - set(self._priority)
            if unknown:
                raise EnterpriseSearchError(f"unknown source(s): {sorted(unknown)}")
            selected = [s for s in self._sources if s.name in wanted]

        merged: List[Dict[str, Any]] = []
        source_reports: List[Dict[str, Any]] = []
        errors: List[Dict[str, Any]] = []
        modes: set = set()

        for src in selected:
            try:
                hits, mode = src.search(query.strip(), psl)
            except Exception as exc:  # NO_SILENT_FAILURES: record, keep going
                errors.append({"source": src.name, "error": str(exc)})
                source_reports.append({"source": src.name, "sourceType": src.source_type,
                                       "mode": "error", "hitCount": 0})
                continue
            if mode not in _MODE_RANK:
                mode = "lexical"
            modes.add(mode)
            source_reports.append({"source": src.name, "sourceType": src.source_type,
                                   "mode": mode, "hitCount": len(hits)})
            for h in hits:
                q = h.get("matchQuality")
                is_semantic = mode == "semantic" and isinstance(q, (int, float))
                quality = float(q) if is_semantic else _LEXICAL_SENTINEL
                merged.append({
                    "source": src.name,
                    "sourceType": src.source_type,
                    "id": h["id"],
                    "title": h["title"],
                    "snippet": h["snippet"],
                    "mode": mode,
                    "matchQuality": round(quality, 6),
                    "ref": h["ref"],
                    "_prio": self._priority[src.name],
                })

        # de-dupe within a source (defensive), keep highest quality
        seen: Dict[Tuple[str, str], int] = {}
        deduped: List[Dict[str, Any]] = []
        for h in merged:
            key = (h["source"], str(h["id"]))
            if key in seen:
                if h["matchQuality"] > deduped[seen[key]]["matchQuality"]:
                    deduped[seen[key]] = h
                continue
            seen[key] = len(deduped)
            deduped.append(h)

        deduped.sort(key=lambda h: (
            -h["matchQuality"],
            _MODE_RANK[h["mode"]],
            h["_prio"],
            str(h["id"]),
        ))
        results = deduped[:limit]
        for h in results:
            h.pop("_prio", None)

        if not modes:
            overall = "none"
        elif modes == {"semantic"}:
            overall = "semantic"
        elif modes == {"lexical"}:
            overall = "lexical"
        else:
            overall = "mixed"

        report: Dict[str, Any] = {
            "query": query.strip(),
            "limit": limit,
            "mode": overall,
            "count": len(results),
            "totalHits": len(deduped),
            "sources": source_reports,
            "results": results,
        }
        if errors:
            report["errors"] = errors
        return report
