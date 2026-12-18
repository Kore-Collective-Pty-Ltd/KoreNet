"""Deterministic AML typology detection (exact Decimal arithmetic).

For each subject the engine scans its transaction window and scores four
deterministic laundering typologies:

  * structuring   — >= N transactions "just below" the reporting threshold
                    (amount in [band*threshold, threshold)).
  * smurfing      — fan-in from >= M distinct inbound counterparties.
  * layering      — pass-through: outbound/inbound >= ratio with a high txn count
                    (money flows in and straight back out).
  * mule-network  — known mule-network links >= threshold (graph signal input).

Each hit carries a weight; the subject score is the capped weighted sum (0..100).
SHADOW-MODE: nothing is frozen or filed — findings feed PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    Direction,
    Subject,
    SubjectAlert,
    SubjectStatus,
    Transaction,
    TypologyHit,
)

_ZERO = Decimal("0")

# Typology weights (sum can exceed 100; score is capped).
W_STRUCTURING = 35
W_SMURFING = 30
W_LAYERING = 25
W_MULE = 30


def _totals(txns: List[Transaction]) -> Tuple[Decimal, Decimal]:
    inbound = sum((t.amount for t in txns if t.direction == Direction.CREDIT), _ZERO)
    outbound = sum((t.amount for t in txns if t.direction == Direction.DEBIT), _ZERO)
    return inbound, outbound


def _detect(
    subject: Subject, settings: Settings
) -> Tuple[List[TypologyHit], Decimal, Decimal]:
    hits: List[TypologyHit] = []
    txns = subject.transactions
    inbound, outbound = _totals(txns)

    threshold = settings.structuring_threshold
    band_floor = (threshold * Decimal(str(settings.structuring_band))).quantize(
        Decimal("0.01")
    )
    near_threshold = [t for t in txns if band_floor <= t.amount < threshold]
    if len(near_threshold) >= settings.structuring_min_count:
        hits.append(
            TypologyHit(
                typology="structuring",
                weight=W_STRUCTURING,
                detail=(
                    f"{len(near_threshold)} transactions in "
                    f"[{band_floor}, {threshold}) just below the reporting threshold."
                ),
            )
        )

    inbound_cps = {t.counterparty for t in txns if t.direction == Direction.CREDIT}
    if len(inbound_cps) >= settings.smurf_min_counterparties:
        hits.append(
            TypologyHit(
                typology="smurfing",
                weight=W_SMURFING,
                detail=(
                    f"Fan-in from {len(inbound_cps)} distinct inbound counterparties "
                    f"(>= {settings.smurf_min_counterparties})."
                ),
            )
        )

    if inbound > _ZERO and len(txns) >= settings.layering_min_txns:
        ratio = outbound / inbound
        if ratio >= Decimal(str(settings.layering_passthrough_ratio)):
            hits.append(
                TypologyHit(
                    typology="layering",
                    weight=W_LAYERING,
                    detail=(
                        f"Pass-through flow: outbound/inbound = "
                        f"{ratio.quantize(Decimal('0.01'))} over {len(txns)} txns "
                        "(funds in then straight out)."
                    ),
                )
            )

    if subject.mule_links >= settings.mule_link_threshold:
        hits.append(
            TypologyHit(
                typology="mule-network",
                weight=W_MULE,
                detail=(
                    f"{subject.mule_links} known mule-network links "
                    f"(>= {settings.mule_link_threshold})."
                ),
            )
        )

    return hits, inbound, outbound


def assess_subject(subject: Subject, settings: Settings) -> SubjectAlert:
    hits, inbound, outbound = _detect(subject, settings)
    score = min(100, sum(h.weight for h in hits))

    if score >= settings.alert_score:
        status = SubjectStatus.ALERT
    elif score >= settings.monitor_score:
        status = SubjectStatus.MONITOR
    else:
        status = SubjectStatus.CLEAR

    if hits:
        rationale = f"Score {score}: " + ", ".join(h.typology for h in hits) + "."
    else:
        rationale = "No laundering typology matched; behaviour within baseline."

    return SubjectAlert(
        account=subject.account,
        status=status,
        score=score,
        typologies=hits,
        inboundTotal=inbound,
        outboundTotal=outbound,
        txnCount=len(subject.transactions),
        rationale=rationale,
    )


_STATUS_ORDER = {
    SubjectStatus.ALERT: 0,
    SubjectStatus.MONITOR: 1,
    SubjectStatus.CLEAR: 2,
}


def assess_subjects(subjects: List[Subject], settings: Settings) -> List[SubjectAlert]:
    out = [assess_subject(s, settings) for s in subjects]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.account))
    return out
