"""The lineage intelligence engine.

Orchestrates graph construction, gap detection and propose-only runbook
building into a single LICK-signed :class:`LineageReport`. The engine performs
no I/O and mutates no state; it is pure computation over an inventory snapshot.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from .config import Settings
from .gaps import detect_gaps
from .graph import build_graph
from .models import LineageInventory, LineageReport, LineageStatus
from .runbooks import build_proposals
from .security import LickSigner


class LineageEngine:
    """Computes signed lineage reports from inventory snapshots."""

    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self,
        inventory: LineageInventory,
        correlation_id: str,
        now: Optional[datetime] = None,
    ) -> LineageReport:
        moment = now if now is not None else datetime.now(timezone.utc)

        graph = build_graph(inventory, self._settings, moment)
        gaps = detect_gaps(graph, self._settings)
        proposals = build_proposals(gaps, self._settings, correlation_id)

        failing_count = sum(
            1 for a in graph.assets if a.status == LineageStatus.FAILING
        )
        all_assets_ready = all(a.status == LineageStatus.HEALTHY for a in graph.assets)

        report = LineageReport(
            correlation_id=correlation_id,
            generated_at=moment,
            asset_count=len(inventory.assets),
            edge_count=len(inventory.edges),
            orphan_count=graph.orphan_count,
            all_assets_ready=all_assets_ready,
            failing_count=failing_count,
            assets=graph.assets,
            gaps=gaps,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
