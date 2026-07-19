"""Deterministic liquidity buffer-breach & ratio-shortfall detection (exact Decimal).

For each currency bucket the engine computes LCR/NSFR proxy ratios and a
projected end-of-day buffer, then scores four deterministic liquidity findings:

  * lcr-breach     — LCR proxy below the configured floor AND the 30-day net
                     outflow is material (>= threshold).
  * nsfr-breach    — NSFR proxy below the configured floor.
  * buffer-breach  — a sufficiently-populated intraday window whose projected
                     end-of-day buffer falls below the minimum buffer.
  * funding-gap    — known prior buffer breaches >= threshold (bucket-level
                     signal input).

Each hit carries a weight; the bucket score is the capped weighted sum
(0..100). SHADOW-MODE: nothing is prefunded, reserved or transferred — findings
feed PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Tuple

from .config import Settings
from .intraday import peak_usage
from .models import (
    BucketStatus,
    CurrencyAlert,
    CurrencyBucket,
    FindingHit,
    FlowDirection,
)
from .ratios import compute_lcr, compute_nsfr

_ZERO = Decimal("0")
_Q = Decimal("0.0001")

# Finding weights (sum can exceed 100; score is capped).
W_LCR = 35
W_NSFR = 30
W_BUFFER = 25
W_FUNDING_GAP = 30


def buffer_forecast(bucket: CurrencyBucket) -> Tuple[Decimal, Decimal, Decimal]:
    """Project the end-of-day buffer, peak intraday usage and net outflow.

    Returns ``(projected_buffer, peak_usage, net_outflow_total)`` — all exact
    Decimal. ``projected_buffer`` = opening buffer + net signed flow (inflows
    add, outflows/reserved consume). Forecasts only; moves nothing.
    """

    total_in = sum(
        (f.amount for f in bucket.flows if f.direction == FlowDirection.INFLOW),
        _ZERO,
    )
    total_out = sum(
        (f.amount for f in bucket.flows if f.direction != FlowDirection.INFLOW),
        _ZERO,
    )
    projected_buffer = bucket.opening_buffer + total_in - total_out
    net_outflow_total = total_out - total_in
    return projected_buffer, peak_usage(bucket.flows), net_outflow_total


def _detect(
    bucket: CurrencyBucket, settings: Settings
) -> Tuple[List[FindingHit], Decimal, Decimal, Decimal, Decimal, Decimal]:
    hits: List[FindingHit] = []

    lcr = compute_lcr(bucket)
    nsfr = compute_nsfr(bucket)
    projected_buffer, peak, net_outflow_total = buffer_forecast(bucket)

    lcr_floor = Decimal(str(settings.lcr_floor))
    nsfr_floor = Decimal(str(settings.nsfr_floor))

    if lcr < lcr_floor and bucket.net_outflows_30d >= settings.materiality_threshold:
        hits.append(
            FindingHit(
                finding="lcr-breach",
                weight=W_LCR,
                detail=(
                    f"LCR proxy {lcr} below floor {lcr_floor} "
                    f"(HQLA {bucket.hqla} / net 30d outflows "
                    f"{bucket.net_outflows_30d}); net outflow is material "
                    f"(>= {settings.materiality_threshold})."
                ),
            )
        )

    if nsfr < nsfr_floor:
        hits.append(
            FindingHit(
                finding="nsfr-breach",
                weight=W_NSFR,
                detail=(
                    f"NSFR proxy {nsfr} below floor {nsfr_floor} "
                    f"(ASF {bucket.available_stable_funding} / RSF "
                    f"{bucket.required_stable_funding})."
                ),
            )
        )

    if (
        len(bucket.flows) >= settings.min_flows
        and bucket.min_buffer > _ZERO
        and projected_buffer < bucket.min_buffer
    ):
        hits.append(
            FindingHit(
                finding="buffer-breach",
                weight=W_BUFFER,
                detail=(
                    f"Projected end-of-day buffer {projected_buffer} below minimum "
                    f"buffer {bucket.min_buffer} over {len(bucket.flows)} flows "
                    f"(peak intraday usage {peak})."
                ),
            )
        )

    if bucket.known_breaches >= settings.funding_gap_threshold:
        hits.append(
            FindingHit(
                finding="funding-gap",
                weight=W_FUNDING_GAP,
                detail=(
                    f"{bucket.known_breaches} known prior buffer breaches "
                    f"(>= {settings.funding_gap_threshold})."
                ),
            )
        )

    return hits, lcr, nsfr, projected_buffer, peak, net_outflow_total


def assess_bucket(bucket: CurrencyBucket, settings: Settings) -> CurrencyAlert:
    hits, lcr, nsfr, projected_buffer, peak, net_outflow_total = _detect(
        bucket, settings
    )
    score = min(100, sum(h.weight for h in hits))

    if score >= settings.alert_score:
        status = BucketStatus.ALERT
    elif score >= settings.monitor_score:
        status = BucketStatus.MONITOR
    else:
        status = BucketStatus.CLEAR

    if hits:
        rationale = f"Score {score}: " + ", ".join(h.finding for h in hits) + "."
    else:
        rationale = "No liquidity finding matched; bucket within baseline."

    return CurrencyAlert(
        currency=bucket.currency,
        status=status,
        score=score,
        findings=hits,
        flowCount=len(bucket.flows),
        lcr=lcr,
        nsfr=nsfr,
        projectedBuffer=projected_buffer,
        minBuffer=bucket.min_buffer,
        peakUsage=peak,
        netOutflowTotal=net_outflow_total,
        rationale=rationale,
    )


_STATUS_ORDER = {
    BucketStatus.ALERT: 0,
    BucketStatus.MONITOR: 1,
    BucketStatus.CLEAR: 2,
}


def assess_buckets(
    buckets: List[CurrencyBucket], settings: Settings
) -> List[CurrencyAlert]:
    out = [assess_bucket(b, settings) for b in buckets]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.currency))
    return out


def funding_report(buckets: List[CurrencyBucket], settings: Settings) -> List[dict]:
    """Read-only funding-gap / buffer-forecast summary per bucket. Moves nothing."""

    rows: List[dict] = []
    for b in buckets:
        projected_buffer, peak, net_outflow_total = buffer_forecast(b)
        shortfall = b.min_buffer - projected_buffer
        rows.append(
            {
                "currency": b.currency,
                "tier": b.tier,
                "openingBuffer": str(b.opening_buffer),
                "projectedBuffer": str(projected_buffer),
                "minBuffer": str(b.min_buffer),
                "peakUsage": str(peak),
                "netOutflowTotal": str(net_outflow_total),
                "bufferShortfall": str(shortfall if shortfall > _ZERO else _ZERO),
                "knownBreaches": b.known_breaches,
                "fundingGapFlagged": b.known_breaches >= settings.funding_gap_threshold,
            }
        )
    rows.sort(
        key=lambda r: (
            r["bufferShortfall"] == "0",
            -r["knownBreaches"],
            r["currency"],
        )
    )
    return rows
