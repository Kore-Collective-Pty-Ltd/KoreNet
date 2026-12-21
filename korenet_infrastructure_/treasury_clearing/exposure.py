"""Enhancement #20 — Counterparty & Corridor Exposure View.

Derives exposure by counterparty, corridor and currency from POSTED clearing
instructions (the settled truth), with configurable limits, breach detection and
drift-vs-baseline. External-facing flows carry the counterparty (the un-registered
external reference) and an optional corridor tag; internal flows (prefund/sweep)
are excluded because they carry no external exposure.

Net convention: INBOUND is +amount (received from counterparty), OUTBOUND and
PAYROLL are -amount (paid to counterparty). Gross is the absolute volume.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingControlOrchestrator, ClearingState
from .domains import DomainRegistry, FlowType

_EXTERNAL_FACING = {FlowType.INBOUND, FlowType.OUTBOUND, FlowType.PAYROLL}


@dataclass
class ExposurePosition:
    scope: str            # "COUNTERPARTY" | "CORRIDOR"
    key: str
    currency: str
    gross_minor: int
    net_minor: int
    count: int

    def to_dict(self) -> dict:
        return {
            "scope": self.scope,
            "key": self.key,
            "currency": self.currency,
            "gross_minor": self.gross_minor,
            "net_minor": self.net_minor,
            "count": self.count,
        }


class ExposureEngine:
    def __init__(self, registry: DomainRegistry, orchestrator: ClearingControlOrchestrator) -> None:
        self._registry = registry
        self._orchestrator = orchestrator
        self._lock = threading.RLock()
        self._baseline: Dict[str, int] = {}  # "COUNTERPARTY:key:ccy" -> net_minor

    def _counterparty_of(self, inst) -> str:
        if inst.flow_type is FlowType.INBOUND:
            ref = inst.source_id
        else:  # OUTBOUND / PAYROLL
            ref = inst.dest_id
        # Only un-registered references are true external counterparties.
        return ref if self._registry.try_get(ref) is None else ref

    def _signed(self, inst) -> int:
        if inst.flow_type is FlowType.INBOUND:
            return inst.amount.minor
        return -inst.amount.minor

    def _posted_external(self) -> List:
        return [
            i for i in self._orchestrator.list_instructions()
            if i.state is ClearingState.POSTED and i.flow_type in _EXTERNAL_FACING
        ]

    def by_counterparty(self) -> List[ExposurePosition]:
        agg: Dict[tuple, ExposurePosition] = {}
        for inst in self._posted_external():
            cp = self._counterparty_of(inst)
            key = (cp, inst.amount.currency)
            if key not in agg:
                agg[key] = ExposurePosition("COUNTERPARTY", cp, inst.amount.currency, 0, 0, 0)
            pos = agg[key]
            pos.gross_minor += inst.amount.minor
            pos.net_minor += self._signed(inst)
            pos.count += 1
        return sorted(agg.values(), key=lambda p: (p.currency, -p.gross_minor, p.key))

    def by_corridor(self) -> List[ExposurePosition]:
        agg: Dict[tuple, ExposurePosition] = {}
        for inst in self._posted_external():
            corridor = inst.corridor or "UNSPECIFIED"
            key = (corridor, inst.amount.currency)
            if key not in agg:
                agg[key] = ExposurePosition("CORRIDOR", corridor, inst.amount.currency, 0, 0, 0)
            pos = agg[key]
            pos.gross_minor += inst.amount.minor
            pos.net_minor += self._signed(inst)
            pos.count += 1
        return sorted(agg.values(), key=lambda p: (p.currency, -p.gross_minor, p.key))

    def breaches(self, limits: Dict[str, int], *, scope: str = "COUNTERPARTY") -> List[dict]:
        """limits maps key -> gross ceiling (minor units)."""
        positions = self.by_counterparty() if scope == "COUNTERPARTY" else self.by_corridor()
        out: List[dict] = []
        for pos in positions:
            ceiling = limits.get(pos.key)
            if ceiling is not None and pos.gross_minor > ceiling:
                out.append({
                    "scope": scope, "key": pos.key, "currency": pos.currency,
                    "gross_minor": pos.gross_minor, "ceiling_minor": ceiling,
                    "excess_minor": pos.gross_minor - ceiling,
                })
        return out

    # ── drift ───────────────────────────────────────────────────────────
    def record_baseline(self) -> dict:
        with self._lock:
            self._baseline = {
                f"COUNTERPARTY:{p.key}:{p.currency}": p.net_minor for p in self.by_counterparty()
            }
        return {"baseline_size": len(self._baseline),
                "recorded_at": datetime.now(timezone.utc).isoformat()}

    def drift(self) -> List[dict]:
        with self._lock:
            baseline = dict(self._baseline)
        current = {
            f"COUNTERPARTY:{p.key}:{p.currency}": p.net_minor for p in self.by_counterparty()
        }
        keys = set(baseline) | set(current)
        out: List[dict] = []
        for k in sorted(keys):
            base = baseline.get(k, 0)
            cur = current.get(k, 0)
            if base != cur:
                out.append({"key": k, "baseline_net_minor": base,
                            "current_net_minor": cur, "drift_minor": cur - base})
        return out

    def snapshot(self) -> dict:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "by_counterparty": [p.to_dict() for p in self.by_counterparty()],
            "by_corridor": [p.to_dict() for p in self.by_corridor()],
        }
