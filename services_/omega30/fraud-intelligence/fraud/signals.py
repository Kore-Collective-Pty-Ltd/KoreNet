"""Deterministic fraud-signal detection (exact Decimal arithmetic).

Four deterministic signals over an account's recent payment events:

  * velocity  — >= velocity_threshold events within any sliding
                velocity_window_minutes window.
  * amount    — any event amount >= baseline_avg_amount * amount_multiple.
  * geo       — distinct event countries > geo_max_countries, OR "impossible
                travel": two events in different countries within
                impossible_travel_minutes.
  * ato       — account-takeover: an event from a device not in known_devices
                that also creates a new beneficiary.

Each hit carries a weight; the subject score is the capped weighted sum (0..100).
SHADOW-MODE: nothing is blocked or held — findings feed PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .models import FraudSubject, SignalHit, SubjectFraud, SubjectStatus

_ZERO = Decimal("0")

W_VELOCITY = 25
W_AMOUNT = 30
W_GEO = 25
W_ATO = 35


def _velocity(subject: FraudSubject, settings: Settings) -> int:
    minutes = sorted(e.minute for e in subject.events)
    window = settings.velocity_window_minutes
    best = 0
    for i, start in enumerate(minutes):
        count = sum(1 for m in minutes[i:] if m < start + window)
        best = max(best, count)
    return best


def _impossible_travel(subject: FraudSubject, settings: Settings) -> bool:
    events = sorted(subject.events, key=lambda e: e.minute)
    limit = settings.impossible_travel_minutes
    for a, b in zip(events, events[1:]):
        if a.country != b.country and (b.minute - a.minute) <= limit:
            return True
    return False


def assess_subject(subject: FraudSubject, settings: Settings) -> SubjectFraud:
    hits: List[SignalHit] = []
    events = subject.events

    velocity_count = _velocity(subject, settings)
    if velocity_count >= settings.velocity_threshold:
        hits.append(
            SignalHit(
                signal="velocity",
                weight=W_VELOCITY,
                detail=(
                    f"{velocity_count} events within a "
                    f"{settings.velocity_window_minutes}-minute window "
                    f"(>= {settings.velocity_threshold})."
                ),
            )
        )

    baseline = subject.baseline_avg_amount
    if baseline > _ZERO:
        ceiling = baseline * settings.amount_multiple
        big = [e for e in events if e.amount >= ceiling]
        if big:
            worst = max(e.amount for e in big)
            hits.append(
                SignalHit(
                    signal="amount",
                    weight=W_AMOUNT,
                    detail=(
                        f"Event amount {worst} >= {settings.amount_multiple}x "
                        f"baseline ({baseline})."
                    ),
                )
            )

    distinct_countries = {e.country for e in events}
    if len(distinct_countries) > settings.geo_max_countries:
        hits.append(
            SignalHit(
                signal="geo",
                weight=W_GEO,
                detail=(
                    f"{len(distinct_countries)} distinct countries "
                    f"(> {settings.geo_max_countries})."
                ),
            )
        )
    elif _impossible_travel(subject, settings):
        hits.append(
            SignalHit(
                signal="geo",
                weight=W_GEO,
                detail=(
                    "Impossible travel: consecutive events in different countries "
                    f"within {settings.impossible_travel_minutes} minutes."
                ),
            )
        )

    known = set(subject.known_devices)
    ato_events = [e for e in events if e.device_id not in known and e.beneficiary_new]
    if ato_events:
        hits.append(
            SignalHit(
                signal="ato",
                weight=W_ATO,
                detail=(
                    f"{len(ato_events)} event(s) from an unrecognised device that "
                    "also created a new beneficiary (account-takeover pattern)."
                ),
            )
        )

    score = min(100, sum(h.weight for h in hits))
    if score >= settings.block_score:
        status = SubjectStatus.BLOCK_REVIEW
    elif score >= settings.review_score:
        status = SubjectStatus.REVIEW
    else:
        status = SubjectStatus.CLEAR

    rationale = (
        f"Score {score}: " + ", ".join(h.signal for h in hits) + "."
        if hits
        else "No fraud signal; behaviour within the account baseline."
    )

    return SubjectFraud(
        account=subject.account,
        status=status,
        score=score,
        signals=hits,
        eventCount=len(events),
        rationale=rationale,
    )


_STATUS_ORDER = {
    SubjectStatus.BLOCK_REVIEW: 0,
    SubjectStatus.REVIEW: 1,
    SubjectStatus.CLEAR: 2,
}


def assess_subjects(
    subjects: List[FraudSubject], settings: Settings
) -> List[SubjectFraud]:
    out = [assess_subject(s, settings) for s in subjects]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.account))
    return out
