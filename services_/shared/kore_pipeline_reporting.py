"""Kore Financial Pipeline — Reporting stage (Principle 5: full traceability).

This module implements the final canonical stage of the pipeline
(``kore -> vault -> execution -> settlement -> treasury -> reporting``): it
stitches every upstream control's KoreID anchor into a single, ordered,
immutable and *independently verifiable* end-to-end trace record.

It is a reporting/observability layer — it moves no money and changes no state.
It composes the already-merged controls:

  - validation + AML clearance  (``kore_financial_pipeline.KoreIdAmlValidator``)
  - independent screening + gate (``kore_pipeline_integration.SettlementPreRoutingGate``)
  - (optionally) the settlement instruction produced by a gate-cleared initiation.

The trace commits to the chain of upstream anchors with a final reporting KoreID
(``KID-PIPEREP-PIPE-*``). :meth:`PipelineReporter.verify` recomputes that anchor
from the recorded stage anchors, so any tampering with the recorded chain is
detectable — full, provable traceability (fail-closed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Protocol, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from kore_financial_pipeline import CANONICAL_STAGES, Clearance
    from kore_pipeline_integration import (
        GateOutcome,
        GateResult,
        ScreeningProvider,
        SettlementPreRoutingGate,
    )
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .kore_financial_pipeline import (  # type: ignore[no-redef]
        CANONICAL_STAGES,
        Clearance,
    )
    from .kore_pipeline_integration import (  # type: ignore[no-redef]
        GateOutcome,
        GateResult,
        ScreeningProvider,
        SettlementPreRoutingGate,
    )

__all__ = [
    "StageStatus",
    "StageRecord",
    "PipelineTraceRecord",
    "TreasuryRegistry",
    "PipelineReporter",
]


class TreasuryRegistry(Protocol):
    """Read-only treasury account registry (e.g. ``MultiEntityTreasury``).

    Only the read is used here; the reporting layer never registers or mutates
    treasury state. Any implementation exposing ``get_account(kore_id)`` (returning
    an object with ``entity_id`` / ``domain`` / ``currency`` and raising on an
    unknown account) satisfies this protocol.
    """

    def get_account(self, kore_id: str) -> Any: ...


class StageStatus(str, Enum):
    """Per-stage verdict in the end-to-end trace."""

    PASS = "PASS"  # stage satisfied
    HOLD = "HOLD"  # stage requires review before it can proceed
    BLOCK = "BLOCK"  # stage hard-stopped the object
    PENDING = "PENDING"  # stage not yet reached (downstream / gated elsewhere)


@dataclass(frozen=True)
class StageRecord:
    """One canonical pipeline stage and its outcome + anchor."""

    stage: str
    status: StageStatus
    anchor: str
    detail: str
    refs: Tuple[str, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "status": self.status.value,
            "anchor": self.anchor,
            "detail": self.detail,
            "refs": list(self.refs),
        }


@dataclass(frozen=True)
class PipelineTraceRecord:
    """Immutable, KoreID-anchored end-to-end trace across the canonical stages."""

    kore_id: str
    overall: StageStatus
    stages: Tuple[StageRecord, ...]
    trace_chain: Tuple[str, ...]
    anchor: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "koreId": self.kore_id,
            "overall": self.overall.value,
            "stages": [s.as_dict() for s in self.stages],
            "traceChain": list(self.trace_chain),
            "anchor": self.anchor,
        }


def _reporting_anchor(
    kore_id: str,
    overall: StageStatus,
    chain: Tuple[str, ...],
    *,
    when: Optional[datetime] = None,
) -> str:
    """Deterministically commit the whole stage chain to a reporting KoreID.

    ``when`` pins the KoreID DATE segment so the anchor is reproducible on
    :meth:`PipelineReporter.verify` regardless of the day verification runs.
    """
    return koreid.mint(
        "PIPEREP",
        "PIPE",
        {"kore_id": kore_id, "overall": overall.value, "chain": list(chain)},
        when=when,
    )


def _date_from_anchor(anchor: str) -> Optional[datetime]:
    """Parse the UTC DATE segment (YYYYMMDD) out of a KoreID anchor string."""
    parts = anchor.split("-")
    if len(parts) != 5:
        return None
    return datetime.strptime(parts[3], "%Y%m%d").replace(tzinfo=timezone.utc)


class PipelineReporter:
    """Builds and verifies the pipeline's end-to-end Reporting-stage trace.

    ``build_trace`` runs the gate (which itself validates + AML-assesses + screens),
    then derives a :class:`StageRecord` for each canonical stage and commits the
    ordered anchor chain to a final reporting KoreID. It never mutates state.
    """

    def __init__(
        self,
        *,
        gate: Optional[SettlementPreRoutingGate] = None,
        screening_provider: Optional[ScreeningProvider] = None,
        treasury_registry: Optional[TreasuryRegistry] = None,
    ) -> None:
        if gate is not None:
            self._gate = gate
        else:
            self._gate = SettlementPreRoutingGate(screening_provider=screening_provider)
        self._treasury = treasury_registry

    def build_trace(
        self,
        aml_raw: Mapping[str, Any],
        *,
        settlement: Any = None,
    ) -> PipelineTraceRecord:
        """Produce the full stage-by-stage trace for a KoreID/AML object.

        ``settlement`` (optional) is the instruction returned by a gate-cleared
        initiation; when present the settlement stage records its id and the
        treasury stage is PENDING (awaiting downstream finality/registration).
        """
        result: GateResult = self._gate.evaluate(aml_raw)
        obj = result.aml.obj

        # execution-stage status from the AML clearance
        exec_status = {
            Clearance.ALLOW: StageStatus.PASS,
            Clearance.REVIEW: StageStatus.HOLD,
            Clearance.BLOCK: StageStatus.BLOCK,
        }[result.clearance]

        # settlement-stage status from the pre-routing gate outcome
        gate_status = {
            GateOutcome.CLEARED: StageStatus.PASS,
            GateOutcome.HOLD_FOR_REVIEW: StageStatus.HOLD,
            GateOutcome.BLOCKED: StageStatus.BLOCK,
        }[result.outcome]

        settlement_id = getattr(settlement, "id", None)
        declared = set(obj.routing.path)

        stages: List[StageRecord] = []
        for stage in CANONICAL_STAGES:
            if stage == "kore":
                stages.append(
                    StageRecord(
                        stage,
                        StageStatus.PASS,
                        obj.kore_id,
                        f"identity validated: {obj.entity_type.value} {obj.legal_name}",
                        refs=(obj.kore_id,),
                    )
                )
            elif stage == "vault":
                stages.append(
                    StageRecord(
                        stage,
                        StageStatus.PASS,
                        obj.account.bank_kore_id,
                        f"bank vault: {obj.account.vault_type.value}",
                        refs=(obj.account.bank_kore_id,),
                    )
                )
            elif stage == "execution":
                stages.append(
                    StageRecord(
                        stage,
                        exec_status,
                        result.aml.anchor,
                        f"AML clearance {result.clearance.value}",
                        refs=tuple(result.aml.reasons),
                    )
                )
            elif stage == "settlement":
                if settlement_id is not None:
                    detail = f"pre-routing {result.outcome.value}; settlement {settlement_id}"
                    refs: Tuple[str, ...] = (result.anchor, settlement_id)
                else:
                    detail = f"pre-routing {result.outcome.value}; not initiated"
                    refs = (result.anchor,)
                stages.append(
                    StageRecord(stage, gate_status, result.anchor, detail, refs=refs)
                )
            elif stage == "treasury":
                t_status, t_detail = self._treasury_stage(
                    obj, gate_status, settlement_id
                )
                anchor = koreid.mint(
                    "PIPETRE",
                    "PIPE",
                    {"kore_id": obj.kore_id, "status": t_status.value},
                )
                stages.append(StageRecord(stage, t_status, anchor, t_detail))
            elif stage == "reporting":
                # placeholder anchor recomputed below once the chain is known
                stages.append(
                    StageRecord(
                        stage,
                        StageStatus.PASS,
                        "",
                        "end-to-end trace assembled",
                        refs=(
                            (f"declaredPath:{'|'.join(obj.routing.path)}",)
                            if declared
                            else ()
                        ),
                    )
                )

        overall = self._overall([s.status for s in stages if s.stage != "reporting"])
        upstream_chain = tuple(s.anchor for s in stages if s.stage != "reporting")
        report_anchor = _reporting_anchor(obj.kore_id, overall, upstream_chain)

        # finalise the reporting stage record with the computed anchor
        stages = tuple(
            (
                StageRecord(s.stage, s.status, report_anchor, s.detail, s.refs)
                if s.stage == "reporting"
                else s
            )
            for s in stages
        )
        trace_chain = tuple(s.anchor for s in stages)
        return PipelineTraceRecord(
            kore_id=obj.kore_id,
            overall=overall,
            stages=stages,
            trace_chain=trace_chain,
            anchor=report_anchor,
        )

    @staticmethod
    def _overall(statuses: List[StageStatus]) -> StageStatus:
        if any(s is StageStatus.BLOCK for s in statuses):
            return StageStatus.BLOCK
        if any(s is StageStatus.HOLD for s in statuses):
            return StageStatus.HOLD
        return StageStatus.PASS

    def _treasury_stage(
        self, obj: Any, gate_status: StageStatus, settlement_id: Optional[str]
    ) -> Tuple[StageStatus, str]:
        """Derive the treasury-stage verdict.

        Treasury registration is a downstream, separately-gated step reachable only
        once settlement PASSes. When a read-only :class:`TreasuryRegistry` is injected
        the stage reflects the ACTUAL registry state for the object's bank account
        (PASS = registered, PENDING = awaiting registration); with no registry it
        stays PENDING (not yet reached). A non-PASS gate short-circuits treasury.
        """
        if gate_status is not StageStatus.PASS:
            return (
                (
                    StageStatus.BLOCK
                    if gate_status is StageStatus.BLOCK
                    else StageStatus.HOLD
                ),
                f"treasury not reached: settlement {gate_status.value}",
            )

        bank_kore_id = obj.account.bank_kore_id
        if self._treasury is not None:
            try:
                account = self._treasury.get_account(bank_kore_id)
            except (
                Exception
            ):  # noqa: BLE001 - unknown account is a legitimate "not registered"
                account = None
            if account is not None:
                entity = getattr(account, "entity_id", "?")
                domain = getattr(getattr(account, "domain", None), "value", "?")
                currency = getattr(account, "currency", "?")
                return (
                    StageStatus.PASS,
                    f"treasury account registered: entity {entity} "
                    f"({domain}, {currency})",
                )
            return (
                StageStatus.PENDING,
                f"bank account {bank_kore_id} not registered in treasury; "
                "awaiting registration",
            )

        if settlement_id is not None:
            return (
                StageStatus.PENDING,
                "awaiting settlement finality before treasury registration",
            )
        return (
            StageStatus.PENDING,
            "settlement cleared but not initiated; treasury not reached",
        )

    def verify(self, record: PipelineTraceRecord) -> bool:
        """Recompute the reporting anchor from the recorded upstream chain.

        Returns True iff the record's ``anchor`` matches a fresh commitment over its
        own upstream stage anchors — i.e. the chain has not been tampered with.
        Fail-closed: any structural problem returns False rather than raising.
        """
        try:
            upstream = tuple(s.anchor for s in record.stages if s.stage != "reporting")
            when = _date_from_anchor(record.anchor)
            expected = _reporting_anchor(
                record.kore_id, record.overall, upstream, when=when
            )
            return expected == record.anchor
        except Exception:  # noqa: BLE001 - verification must never raise
            return False
