"""Data Residency & Sovereignty Intelligence engine — the read-only pipeline.

Given a residency snapshot (data stores + data flows + policies), the engine
maps each store to its jurisdiction, scores region / replication / sovereignty
conformance, classifies every cross-border data flow, then PROPOSES (never
executes) relocate / pin / block / review runbooks. Every authoritative report
is LICK-signed. Scores use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .crossborder import analyze_flows
from .models import (
    CrossBorderFlow,
    FlowDisposition,
    OverallState,
    ResidencyReport,
    ResidencySnapshot,
    StoreConformance,
)
from .residencymap import analyze_conformance
from .runbooks import build_proposals
from .security import LickSigner

_R6 = Decimal("0.000001")


class ResidencyEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: ResidencySnapshot, correlation_id: str
    ) -> ResidencyReport:
        stores, store_findings, violations = analyze_conformance(
            snapshot.data_stores, snapshot.policies, self._settings
        )
        flows, flow_findings = analyze_flows(
            snapshot.data_flows, snapshot.policies, self._settings
        )
        findings = store_findings + flow_findings

        proposals = build_proposals(
            stores, findings, flows, violations, self._settings, correlation_id
        )

        overall = self._overall_state(stores, flows, violations, findings)
        conformance_score = self._score(stores, flows)

        report = ResidencyReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            storeCount=len(snapshot.data_stores),
            flowCount=len(snapshot.data_flows),
            overallState=overall,
            conformanceScore=conformance_score,
            allConformant=overall == OverallState.HEALTHY,
            stores=stores,
            findings=findings,
            crossBorderFlows=flows,
            violations=violations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    @staticmethod
    def _overall_state(
        stores: List[StoreConformance],
        flows: List[CrossBorderFlow],
        violations: list,
        findings: list,
    ) -> OverallState:
        regulated_disallowed = any(
            f.disposition == FlowDisposition.CROSS_BORDER_DISALLOWED
            and f.involves_regulated
            for f in flows
        )
        if violations or regulated_disallowed:
            return OverallState.FAILING

        store_degraded = any(
            not s.region_conformant or not s.replication_conformant for s in stores
        )
        nonregulated_disallowed = any(
            f.disposition == FlowDisposition.CROSS_BORDER_DISALLOWED
            and not f.involves_regulated
            for f in flows
        )
        missing_policy = any(f.code == "MISSING_POLICY" for f in findings)
        if store_degraded or nonregulated_disallowed or missing_policy:
            return OverallState.DEGRADED

        return OverallState.HEALTHY

    @staticmethod
    def _score(
        stores: List[StoreConformance], flows: List[CrossBorderFlow]
    ) -> Decimal:
        risks = [s.risk_score for s in stores] + [f.risk_score for f in flows]
        if not risks:
            return Decimal("1")
        mean = sum(risks, Decimal("0")) / Decimal(len(risks))
        score = (Decimal("1") - mean).quantize(_R6, rounding=ROUND_HALF_UP)
        if score < Decimal("0"):
            score = Decimal("0")
        return score
