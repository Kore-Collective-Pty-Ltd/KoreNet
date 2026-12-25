"""Ledger Live reconciliation engine (§10).

Order of evaluation per run:

1. Manual matches supplied by an authorised operator (actor + reason recorded).
2. Deterministic key matching — UETR → InstructionId → PaymentId →
   CorrelationId → ExternalReference → RailId. One expectation may match
   several actuals (split settlement) and several expectations may match one
   aggregated actual (``aggregates`` list on the actual).
3. Probabilistic candidates for what is left. They are returned as
   ``PROPOSED_MATCH`` and NEVER counted as matched — a human confirms them
   through a manual match on a later run. Amount alone never proposes (§27).

Fees, FX differences, timing differences, reversals and returns are
classified, not absorbed. A run's RECONCILED_FINAL event is minted only for
items whose actual side carries bank-authoritative evidence (>= level 6).
"""

from __future__ import annotations

import difflib
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .ledger_live import (
    AuthorityLevel,
    EvidenceType,
    LedgerEvent,
    LedgerEventType,
    LedgerType,
    SourceRegistry,
    build_event,
    canonical_json,
    sha256,
)


class ItemType(str, Enum):
    INSTRUCTION = "INSTRUCTION"
    PAYMENT = "PAYMENT"
    SETTLEMENT = "SETTLEMENT"
    LEDGER_ENTRY = "LEDGER_ENTRY"
    NOSTRO_ENTRY = "NOSTRO_ENTRY"
    BANK_POSTING = "BANK_POSTING"
    BENEFICIARY_CREDIT = "BENEFICIARY_CREDIT"
    STATEMENT_ENTRY = "STATEMENT_ENTRY"
    DLT_TRANSACTION = "DLT_TRANSACTION"


class ItemKind(str, Enum):
    NORMAL = "NORMAL"
    FEE = "FEE"
    FX = "FX"
    REVERSAL = "REVERSAL"
    RETURN = "RETURN"


class MatchOutcome(str, Enum):
    EXACT = "EXACT"
    MANUAL_MATCH = "MANUAL_MATCH"
    SPLIT_SETTLEMENT = "SPLIT_SETTLEMENT"
    AGGREGATED_SETTLEMENT = "AGGREGATED_SETTLEMENT"
    PARTIAL_SETTLEMENT = "PARTIAL_SETTLEMENT"
    FEE_DIFFERENCE = "FEE_DIFFERENCE"
    FX_DIFFERENCE = "FX_DIFFERENCE"
    TIMING_DIFFERENCE = "TIMING_DIFFERENCE"
    RETURNED = "RETURNED"
    REVERSED = "REVERSED"
    AMOUNT_BREAK = "AMOUNT_BREAK"
    CURRENCY_BREAK = "CURRENCY_BREAK"
    VALUE_DATE_BREAK = "VALUE_DATE_BREAK"
    OVER_SETTLEMENT = "OVER_SETTLEMENT"
    DUPLICATE_ACTUAL = "DUPLICATE_ACTUAL"
    PROPOSED_MATCH = "PROPOSED_MATCH"
    UNMATCHED_EXPECTED = "UNMATCHED_EXPECTED"
    UNMATCHED_ACTUAL = "UNMATCHED_ACTUAL"


MATCHED_OUTCOMES = frozenset(
    {
        MatchOutcome.EXACT,
        MatchOutcome.MANUAL_MATCH,
        MatchOutcome.SPLIT_SETTLEMENT,
        MatchOutcome.AGGREGATED_SETTLEMENT,
        MatchOutcome.FEE_DIFFERENCE,
        MatchOutcome.FX_DIFFERENCE,
        MatchOutcome.TIMING_DIFFERENCE,
    }
)
EXCEPTION_OUTCOMES = frozenset(
    {
        MatchOutcome.PARTIAL_SETTLEMENT,
        MatchOutcome.AMOUNT_BREAK,
        MatchOutcome.CURRENCY_BREAK,
        MatchOutcome.VALUE_DATE_BREAK,
        MatchOutcome.OVER_SETTLEMENT,
        MatchOutcome.DUPLICATE_ACTUAL,
        MatchOutcome.RETURNED,
        MatchOutcome.REVERSED,
    }
)

KEY_PRIORITY = (
    "uetr",
    "instruction_id",
    "payment_id",
    "correlation_id",
    "external_reference",
    "rail_id",
)


@dataclass
class ReconItem:
    item_id: str
    item_type: ItemType
    amount: Decimal
    currency: str
    direction: str = "D"  # D / C
    kind: ItemKind = ItemKind.NORMAL
    value_date: Optional[str] = None
    counterparty: Optional[str] = None
    account: Optional[str] = None
    reference: Optional[str] = None
    keys: Dict[str, str] = field(default_factory=dict)
    aggregates: List[str] = field(
        default_factory=list
    )  # actual covering several expected key values
    authority_level: int = 0
    fx_rate: Optional[Decimal] = None  # actual-currency per expected-currency unit
    ledger_event_id: Optional[str] = None

    @classmethod
    def from_mapping(cls, m: Mapping[str, Any]) -> "ReconItem":
        keys = {k: str(m[k]) for k in KEY_PRIORITY if m.get(k)}
        keys.update({k: str(v) for k, v in (m.get("keys") or {}).items() if v})
        return cls(
            item_id=str(m.get("itemId") or m.get("item_id") or uuid.uuid4()),
            item_type=ItemType(
                m.get("itemType") or m.get("item_type") or "LEDGER_ENTRY"
            ),
            amount=Decimal(str(m["amount"])),
            currency=str(m.get("currency") or "").upper(),
            direction=str(m.get("direction") or "D").upper()[:1],
            kind=ItemKind(m.get("kind") or "NORMAL"),
            value_date=(
                str(m.get("valueDate") or m.get("value_date") or "")[:10] or None
            ),
            counterparty=m.get("counterparty"),
            account=m.get("account"),
            reference=m.get("reference"),
            keys=keys,
            aggregates=list(m.get("aggregates") or []),
            authority_level=int(
                m.get("authorityLevel") or m.get("authority_level") or 0
            ),
            fx_rate=Decimal(str(m["fxRate"])) if m.get("fxRate") else None,
            ledger_event_id=m.get("ledgerEventId"),
        )

    @classmethod
    def from_ledger_event(
        cls, e: LedgerEvent, item_type: ItemType = ItemType.LEDGER_ENTRY
    ) -> "ReconItem":
        kind = (
            ItemKind.REVERSAL
            if e.event_type == LedgerEventType.REVERSED.value
            else (
                ItemKind.RETURN
                if e.event_type == LedgerEventType.RETURNED.value
                else ItemKind.NORMAL
            )
        )
        return cls(
            item_id=e.ledger_event_id,
            item_type=item_type,
            amount=Decimal(e.amount or "0"),
            currency=(e.currency or "").upper(),
            direction=(e.debit_credit_indicator or "D")[:1],
            kind=kind,
            value_date=e.value_date,
            account=e.account_id,
            reference=e.external_reference or e.evidence_reference,
            keys=e.keys(),
            authority_level=e.source_authority_level,
            ledger_event_id=e.ledger_event_id,
        )


@dataclass
class ReconPolicy:
    fee_tolerance_pct: Decimal = Decimal("0.005")
    fee_tolerance_abs: Decimal = Decimal("50")
    fx_tolerance_pct: Decimal = Decimal("0.01")
    timing_window_days: int = 3
    probabilistic_threshold: Decimal = Decimal("0.75")

    @classmethod
    def from_mapping(cls, m: Optional[Mapping[str, Any]]) -> "ReconPolicy":
        m = m or {}
        p = cls()
        for k_json, attr, conv in (
            ("feeTolerancePct", "fee_tolerance_pct", lambda v: Decimal(str(v))),
            ("feeToleranceAbs", "fee_tolerance_abs", lambda v: Decimal(str(v))),
            ("fxTolerancePct", "fx_tolerance_pct", lambda v: Decimal(str(v))),
            ("timingWindowDays", "timing_window_days", int),
            (
                "probabilisticThreshold",
                "probabilistic_threshold",
                lambda v: Decimal(str(v)),
            ),
        ):
            if k_json in m:
                setattr(p, attr, conv(m[k_json]))
        return p


@dataclass
class MatchResult:
    outcome: MatchOutcome
    expected_ids: List[str]
    actual_ids: List[str]
    key: Optional[str] = None
    difference: Optional[str] = None
    score: Optional[str] = None
    actor: Optional[str] = None
    reason: Optional[str] = None
    detail: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            k: v
            for k, v in {
                "outcome": self.outcome.value,
                "expectedIds": self.expected_ids,
                "actualIds": self.actual_ids,
                "key": self.key,
                "difference": self.difference,
                "score": self.score,
                "actor": self.actor,
                "reason": self.reason,
                "detail": self.detail,
            }.items()
            if v is not None
        }


@dataclass
class ReconciliationRun:
    run_id: str
    results: List[MatchResult]
    input_hash: str

    @property
    def matched(self) -> List[MatchResult]:
        return [r for r in self.results if r.outcome in MATCHED_OUTCOMES]

    @property
    def exceptions(self) -> List[MatchResult]:
        return [r for r in self.results if r.outcome in EXCEPTION_OUTCOMES]

    @property
    def unmatched(self) -> List[MatchResult]:
        return [
            r
            for r in self.results
            if r.outcome
            in (MatchOutcome.UNMATCHED_EXPECTED, MatchOutcome.UNMATCHED_ACTUAL)
        ]

    @property
    def proposed(self) -> List[MatchResult]:
        return [r for r in self.results if r.outcome is MatchOutcome.PROPOSED_MATCH]

    @property
    def status(self) -> str:
        if self.exceptions or self.unmatched or self.proposed:
            return "COMPLETED_WITH_EXCEPTIONS"
        return "COMPLETED"

    def summary(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        for r in self.results:
            counts[r.outcome.value] = counts.get(r.outcome.value, 0) + 1
        return {
            "runId": self.run_id,
            "status": self.status,
            "inputHash": self.input_hash,
            "matched": len(self.matched),
            "unmatched": len(self.unmatched),
            "exceptions": len(self.exceptions),
            "proposed": len(self.proposed),
            "outcomeCounts": counts,
            "results": [r.as_dict() for r in self.results],
        }


def _days(a: Optional[str], b: Optional[str]) -> Optional[int]:
    if not a or not b:
        return None
    try:
        return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)
    except ValueError:
        return None


def _signed(items: Sequence[ReconItem]) -> Decimal:
    """Reversals/returns net against the movement they reverse."""
    total = Decimal(0)
    for i in items:
        total += (
            -i.amount if i.kind in (ItemKind.REVERSAL, ItemKind.RETURN) else i.amount
        )
    return total


class ReconciliationEngine:
    def __init__(self, policy: Optional[ReconPolicy] = None):
        self.policy = policy or ReconPolicy()

    # ------------------------------------------------------------------
    def _classify(
        self, exp: Sequence[ReconItem], act: Sequence[ReconItem], key: str
    ) -> MatchResult:
        p = self.policy
        e_ids, a_ids = [e.item_id for e in exp], [a.item_id for a in act]
        reversing = [a for a in act if a.kind in (ItemKind.REVERSAL, ItemKind.RETURN)]
        movements = [
            a
            for a in act
            if a.kind not in (ItemKind.REVERSAL, ItemKind.RETURN, ItemKind.FEE)
        ]
        fees = [a for a in act if a.kind is ItemKind.FEE]
        exp_total = sum((e.amount for e in exp), Decimal(0))
        if reversing and movements and _signed(movements + reversing) == 0:
            kind = (
                ItemKind.RETURN
                if any(r.kind is ItemKind.RETURN for r in reversing)
                else ItemKind.REVERSAL
            )
            return MatchResult(
                (
                    MatchOutcome.RETURNED
                    if kind is ItemKind.RETURN
                    else MatchOutcome.REVERSED
                ),
                e_ids,
                a_ids,
                key,
                detail="movement netted to zero by reversal/return",
            )
        if not movements:
            return MatchResult(
                MatchOutcome.UNMATCHED_EXPECTED,
                e_ids,
                a_ids,
                key,
                detail="only non-movement items carry the key",
            )

        exp_ccy = {e.currency for e in exp}
        act_ccy = {a.currency for a in movements}
        net = _signed(movements + reversing)
        if exp_ccy != act_ccy:
            rates = {a.fx_rate for a in movements}
            if (
                len(exp_ccy) == 1
                and len(act_ccy) == 1
                and len(rates) == 1
                and None not in rates
            ):
                converted = exp_total * rates.pop()
                diff = net - converted
                if abs(diff) <= abs(converted) * p.fx_tolerance_pct:
                    return MatchResult(
                        MatchOutcome.FX_DIFFERENCE,
                        e_ids,
                        a_ids,
                        key,
                        difference=str(diff),
                    )
            return MatchResult(
                MatchOutcome.CURRENCY_BREAK,
                e_ids,
                a_ids,
                key,
                detail=f"{sorted(exp_ccy)} vs {sorted(act_ccy)}",
            )

        diff = net - exp_total
        fee_total = sum((f.amount for f in fees), Decimal(0))
        explained_by_fees = fees and (net + fee_total) == exp_total
        within_fee_tol = diff < 0 and abs(diff) <= min(
            exp_total * p.fee_tolerance_pct, p.fee_tolerance_abs
        )

        if diff == 0 or explained_by_fees:
            if len(exp) > 1:
                outcome = MatchOutcome.AGGREGATED_SETTLEMENT
            elif len(movements) > 1:
                outcome = MatchOutcome.SPLIT_SETTLEMENT
            else:
                outcome = (
                    MatchOutcome.FEE_DIFFERENCE
                    if explained_by_fees
                    else MatchOutcome.EXACT
                )
        elif within_fee_tol:
            outcome = MatchOutcome.FEE_DIFFERENCE
        elif diff < 0:
            return MatchResult(
                MatchOutcome.PARTIAL_SETTLEMENT, e_ids, a_ids, key, difference=str(diff)
            )
        elif len(movements) > 1 and any(m.amount == exp_total for m in movements):
            return MatchResult(
                MatchOutcome.DUPLICATE_ACTUAL, e_ids, a_ids, key, difference=str(diff)
            )
        else:
            return MatchResult(
                (
                    MatchOutcome.OVER_SETTLEMENT
                    if len(movements) > 1
                    else MatchOutcome.AMOUNT_BREAK
                ),
                e_ids,
                a_ids,
                key,
                difference=str(diff),
            )

        gaps = [_days(e.value_date, a.value_date) for e in exp for a in movements]
        gaps = [g for g in gaps if g is not None]
        if gaps and max(gaps) > 0:
            if max(gaps) > p.timing_window_days:
                return MatchResult(
                    MatchOutcome.VALUE_DATE_BREAK,
                    e_ids,
                    a_ids,
                    key,
                    detail=f"{max(gaps)}d > window {p.timing_window_days}d",
                )
            if outcome is MatchOutcome.EXACT:
                outcome = MatchOutcome.TIMING_DIFFERENCE
        return MatchResult(
            outcome, e_ids, a_ids, key, difference=(str(diff) if diff else None)
        )

    def _score(self, e: ReconItem, a: ReconItem) -> Decimal:
        if e.currency != a.currency or e.direction != a.direction:
            return Decimal(0)
        p = self.policy
        non_amount = Decimal(0)
        gap = _days(e.value_date, a.value_date)
        if gap is not None and gap <= p.timing_window_days:
            non_amount += Decimal("0.2") * (
                1 - Decimal(gap) / Decimal(p.timing_window_days + 1)
            )
        if (
            e.counterparty
            and a.counterparty
            and e.counterparty.upper() == a.counterparty.upper()
        ):
            non_amount += Decimal("0.2")
        if e.reference and a.reference:
            ratio = difflib.SequenceMatcher(
                None, e.reference.upper(), a.reference.upper()
            ).ratio()
            non_amount += Decimal("0.2") * Decimal(str(round(ratio, 4)))
        if e.account and a.account and e.account == a.account:
            non_amount += Decimal("0.1")
        if non_amount < Decimal("0.15"):
            return Decimal(0)  # amount alone never proposes a match
        amt = (
            Decimal("0.3")
            if e.amount == a.amount
            else (
                Decimal("0.15")
                if e.amount
                and abs(a.amount - e.amount) <= e.amount * p.fee_tolerance_pct
                else Decimal(0)
            )
        )
        return (amt + non_amount).quantize(Decimal("0.0001"))

    # ------------------------------------------------------------------
    def run(
        self,
        expected: Iterable[ReconItem],
        actual: Iterable[ReconItem],
        manual_matches: Sequence[Mapping[str, Any]] = (),
    ) -> ReconciliationRun:
        expected, actual = list(expected), list(actual)
        exp = {e.item_id: e for e in expected}
        act = {a.item_id: a for a in actual}
        if len(exp) != len(expected) or len(act) != len(actual):
            raise ValueError("Duplicate reconciliation item identities")
        input_hash = sha256(
            canonical_json(
                {
                    "e": [asdict(exp[key]) for key in sorted(exp)],
                    "a": [asdict(act[key]) for key in sorted(act)],
                    "p": asdict(self.policy),
                    "m": list(manual_matches),
                }
            )
        )
        results: List[MatchResult] = []
        open_e, open_a = set(exp), set(act)

        for m in manual_matches:
            e_ids = [i for i in m.get("expectedIds", []) if i in open_e]
            a_ids = [i for i in m.get("actualIds", []) if i in open_a]
            if not (m.get("actor") and m.get("reason")) or not e_ids or not a_ids:
                continue  # manual match without actor + reason is not a match
            results.append(
                MatchResult(
                    MatchOutcome.MANUAL_MATCH,
                    e_ids,
                    a_ids,
                    actor=m["actor"],
                    reason=m["reason"],
                )
            )
            open_e -= set(e_ids)
            open_a -= set(a_ids)

        for key in KEY_PRIORITY:
            # aggregated actuals: one actual whose `aggregates` lists several expected key values
            for aid in sorted(open_a):
                a = act[aid]
                if not a.aggregates:
                    continue
                group = [
                    eid
                    for eid in sorted(open_e)
                    if exp[eid].keys.get(key) in a.aggregates
                ]
                if len(group) > 1:
                    results.append(self._classify([exp[g] for g in group], [a], key))
                    open_e -= set(group)
                    open_a.discard(aid)
            by_key: Dict[str, List[str]] = {}
            for aid in sorted(open_a):
                v = act[aid].keys.get(key)
                if v:
                    by_key.setdefault(v, []).append(aid)
            for eid in sorted(open_e):
                v = exp[eid].keys.get(key)
                if not v or v not in by_key:
                    continue
                a_ids = [a for a in by_key[v] if a in open_a]
                if not a_ids:
                    continue
                results.append(self._classify([exp[eid]], [act[a] for a in a_ids], key))
                open_e.discard(eid)
                open_a -= set(a_ids)

        # probabilistic proposals — never auto-matched
        proposals: List[Tuple[Decimal, str, str]] = []
        for eid in open_e:
            for aid in open_a:
                s = self._score(exp[eid], act[aid])
                if s >= self.policy.probabilistic_threshold:
                    proposals.append((s, eid, aid))
        used_e, used_a = set(), set()
        for s, eid, aid in sorted(proposals, key=lambda x: (-x[0], x[1], x[2])):
            if eid in used_e or aid in used_a:
                continue
            used_e.add(eid)
            used_a.add(aid)
            results.append(
                MatchResult(
                    MatchOutcome.PROPOSED_MATCH,
                    [eid],
                    [aid],
                    score=str(s),
                    detail="requires manual confirmation",
                )
            )

        for eid in sorted(open_e - used_e):
            results.append(MatchResult(MatchOutcome.UNMATCHED_EXPECTED, [eid], []))
        for aid in sorted(open_a - used_a):
            results.append(MatchResult(MatchOutcome.UNMATCHED_ACTUAL, [], [aid]))

        return ReconciliationRun(
            run_id=f"RR-{input_hash[:24]}", results=results, input_hash=input_hash
        )


def reconciled_events(
    run: ReconciliationRun,
    expected: Mapping[str, ReconItem],
    actual: Mapping[str, ReconItem],
    registry: SourceRegistry,
) -> List[LedgerEvent]:
    """Mint RECONCILED_FINAL events only for matched items whose actual side is
    bank-authoritative (>= BANK_AUTHORITATIVE_LEDGER_EVENT). Probabilistic and
    KoreNet-internal matches never mint level 9."""
    out = []
    for r in run.matched:
        acts = [actual[a] for a in r.actual_ids if a in actual]
        if (
            not acts
            or min(a.authority_level for a in acts)
            < AuthorityLevel.BANK_AUTHORITATIVE_LEDGER_EVENT
        ):
            continue
        for eid in r.expected_ids:
            e = expected.get(eid)
            if not e:
                continue
            out.append(
                build_event(
                    evidence_type=EvidenceType.RECONCILIATION_RESULT,
                    event_type=LedgerEventType.RECONCILED,
                    payload={"runId": run.run_id, "result": r.as_dict()},
                    source_system="pcf.ledger-reconciliation",
                    source_id=None,
                    registry=registry,
                    allow_internal_types=True,
                    ledger_type=LedgerType.KORENET,
                    evidence_reference=f"{run.run_id}:{eid}",
                    amount=str(e.amount),
                    currency=e.currency,
                    reconciliation_state=r.outcome.value,
                    **{k: v for k, v in e.keys.items() if k != "rail_id"},
                )
            )
    return out
