"""Signal correlation — deduplicate and group fleet signals into incidents.

Two signals are correlated (belong to the same incident) when they occur within
the correlation window AND share at least one correlation dimension:
  * the same explicit correlationId, OR
  * the same affected service, OR
  * the same non-UNKNOWN category.

Correlated signals form connected components (union-find). Each component
becomes one incident, which deduplicates a storm of related errors into a
single actionable record.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import Category, IncidentSignal


class _UnionFind:
    def __init__(self, n: int) -> None:
        self._parent = list(range(n))

    def find(self, x: int) -> int:
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]
            x = self._parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self._parent[rb] = ra


class SignalCorrelator:
    def __init__(self, settings: Settings) -> None:
        self._window = settings.correlation_window_seconds

    def _correlated(self, a: IncidentSignal, b: IncidentSignal) -> bool:
        if abs((a.timestamp - b.timestamp).total_seconds()) > self._window:
            return False
        if a.correlation_id and a.correlation_id == b.correlation_id:
            return True
        if a.service and b.service and a.service == b.service:
            return True
        if (
            a.category == b.category
            and a.category != Category.UNKNOWN
        ):
            return True
        return False

    def correlate(self, signals: List[IncidentSignal]) -> List[List[IncidentSignal]]:
        n = len(signals)
        if n == 0:
            return []
        ordered = sorted(signals, key=lambda s: s.timestamp)
        uf = _UnionFind(n)
        for i in range(n):
            for j in range(i + 1, n):
                # Time is sorted; once beyond the window, later signals are too.
                if (
                    ordered[j].timestamp - ordered[i].timestamp
                ).total_seconds() > self._window:
                    break
                if self._correlated(ordered[i], ordered[j]):
                    uf.union(i, j)
        clusters: Dict[int, List[IncidentSignal]] = {}
        for idx in range(n):
            root = uf.find(idx)
            clusters.setdefault(root, []).append(ordered[idx])
        # Largest / most severe clusters first for deterministic ordering.
        result = list(clusters.values())
        result.sort(key=lambda c: (-len(c), c[0].timestamp))
        return result
