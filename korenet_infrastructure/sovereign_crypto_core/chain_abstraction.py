"""Enhancement #11 — Chain abstraction UX (chain-resolution middleware).

Resolves a chain-agnostic asset reference to a concrete (chain, rail) route so
callers never hard-code a chain. Routes carry a priority; the resolver returns
the highest-priority *available* route, honouring a caller's preferred chain
when that preferred route exists and is available.

Fail-closed:
* an asset with no registered route → raises;
* an asset whose every route is marked unavailable → raises;
* a preferred chain that has no route for the asset → falls back to priority
  (never silently resolves to an unrelated chain without a route).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Optional

from .errors import SovereignCoreError


class ChainAbstractionError(SovereignCoreError):
    code = "CHAIN_ABSTRACTION_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class ChainRoute:
    asset: str
    chain_id: str
    rail: str
    priority: int  # higher = preferred

    def __post_init__(self) -> None:
        if not self.asset or not self.chain_id or not self.rail:
            raise ChainAbstractionError("asset, chain_id and rail are required")


class ChainResolver:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._routes: Dict[str, List[ChainRoute]] = {}
        self._unavailable: set[str] = set()

    def register_route(self, route: ChainRoute) -> None:
        with self._lock:
            existing = self._routes.setdefault(route.asset, [])
            for r in existing:
                if r.chain_id == route.chain_id and r.rail == route.rail:
                    raise ChainAbstractionError(
                        f"duplicate route {route.asset}/{route.chain_id}/{route.rail}"
                    )
            existing.append(route)

    def mark_unavailable(self, chain_id: str) -> None:
        with self._lock:
            self._unavailable.add(chain_id)

    def mark_available(self, chain_id: str) -> None:
        with self._lock:
            self._unavailable.discard(chain_id)

    def resolve(
        self, asset: str, *, preferred_chain: Optional[str] = None
    ) -> ChainRoute:
        with self._lock:
            routes = self._routes.get(asset)
            if not routes:
                raise ChainAbstractionError(f"no route registered for asset '{asset}'")
            available = [r for r in routes if r.chain_id not in self._unavailable]
            if not available:
                raise ChainAbstractionError(
                    f"all routes for asset '{asset}' are unavailable"
                )
            if preferred_chain is not None:
                preferred = [r for r in available if r.chain_id == preferred_chain]
                if preferred:
                    return self._best(preferred)
            return self._best(available)

    @staticmethod
    def _best(routes: List[ChainRoute]) -> ChainRoute:
        # Highest priority; deterministic tie-break by (chain_id, rail).
        return sorted(routes, key=lambda r: (-r.priority, r.chain_id, r.rail))[0]
