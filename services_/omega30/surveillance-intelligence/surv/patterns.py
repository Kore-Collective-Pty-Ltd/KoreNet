"""Deterministic market-abuse pattern detection (exact Decimal arithmetic).

For each participant the engine scans its order events and trade prints and
scores four deterministic market-abuse patterns:

  * wash-trade       - the participant is both buyer and seller of the same
                       print, or trades with a linked (self-controlled) account
                       (no change in beneficial ownership).
  * spoofing         - a high fraction of the participant's LARGE orders are
                       cancelled without ever filling (place-to-move, not to
                       trade), above a cancel-ratio threshold.
  * layering         - multiple NEW orders stacked on ONE side across >= N
                       distinct price levels that are then cancelled while the
                       participant trades on the OPPOSITE side (false depth).
  * momentum-ignition - a burst of aggressive same-side orders on a symbol
                       intended to induce a price move (>= N news orders in the
                       window with few/zero offsetting fills).

Each hit carries a weight; the participant score is the capped weighted sum
(0..100). SHADOW-MODE: nothing is halted or filed - findings feed PROPOSE-ONLY
runbooks a human market-surveillance analyst must confirm.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Set, Tuple

from .config import Settings
from .models import (
    OrderAction,
    Participant,
    ParticipantAlert,
    ParticipantStatus,
    PatternHit,
    Side,
)

_ZERO = Decimal("0")

# Pattern weights (sum can exceed 100; score is capped).
W_WASH = 60
W_SPOOFING = 30
W_LAYERING = 25
W_MOMENTUM = 20


def _counts(participant: Participant) -> Tuple[int, int]:
    order_count = sum(1 for o in participant.orders if o.action == OrderAction.NEW)
    cancel_count = sum(1 for o in participant.orders if o.action == OrderAction.CANCEL)
    return order_count, cancel_count


def _detect_wash(participant: Participant, settings: Settings) -> PatternHit | None:
    linked: Set[str] = {participant.account, *participant.linked_accounts}
    wash = [
        t
        for t in participant.trades
        if t.buy_account in linked and t.sell_account in linked
    ]
    if len(wash) >= settings.wash_min_trades:
        vol = sum((t.qty for t in wash), _ZERO)
        return PatternHit(
            pattern="wash-trade",
            weight=W_WASH,
            detail=(
                f"{len(wash)} self-cross print(s) between controlled accounts "
                f"{sorted(linked)} (volume {vol}); no beneficial-ownership change."
            ),
        )
    return None


def _detect_spoofing(participant: Participant, settings: Settings) -> PatternHit | None:
    large = [
        o
        for o in participant.orders
        if o.action == OrderAction.NEW and o.qty >= settings.large_order_qty
    ]
    if len(large) < settings.spoof_min_orders:
        return None
    cancelled_ids = {o.id for o in participant.orders if o.action == OrderAction.CANCEL}
    filled_ids = {o.id for o in participant.orders if o.action == OrderAction.FILL}
    cancelled_large = [
        o for o in large if o.id in cancelled_ids and o.id not in filled_ids
    ]
    ratio = Decimal(len(cancelled_large)) / Decimal(len(large))
    if ratio >= Decimal(str(settings.spoof_cancel_ratio)):
        return PatternHit(
            pattern="spoofing",
            weight=W_SPOOFING,
            detail=(
                f"{len(cancelled_large)}/{len(large)} large orders "
                f"(>= {settings.large_order_qty}) cancelled without filling "
                f"(cancel ratio {ratio.quantize(Decimal('0.01'))} >= "
                f"{settings.spoof_cancel_ratio})."
            ),
        )
    return None


def _detect_layering(participant: Participant, settings: Settings) -> PatternHit | None:
    # NEW orders per side, distinct price levels that were later cancelled.
    cancelled_ids = {o.id for o in participant.orders if o.action == OrderAction.CANCEL}
    levels: Dict[Side, Set[Decimal]] = defaultdict(set)
    for o in participant.orders:
        if o.action == OrderAction.NEW and o.id in cancelled_ids:
            levels[o.side].add(o.price)
    # trades where the participant took the opposite side
    traded_sides: Set[Side] = set()
    for t in participant.trades:
        if t.buy_account == participant.account:
            traded_sides.add(Side.BUY)
        if t.sell_account == participant.account:
            traded_sides.add(Side.SELL)
    for stacked_side, price_levels in levels.items():
        opposite = Side.SELL if stacked_side == Side.BUY else Side.BUY
        if (
            len(price_levels) >= settings.layering_min_levels
            and opposite in traded_sides
        ):
            return PatternHit(
                pattern="layering",
                weight=W_LAYERING,
                detail=(
                    f"{len(price_levels)} cancelled {stacked_side.value}-side price "
                    f"levels (>= {settings.layering_min_levels}) creating false depth "
                    f"while the participant traded {opposite.value}-side."
                ),
            )
    return None


def _detect_momentum(participant: Participant, settings: Settings) -> PatternHit | None:
    per_symbol_side: Dict[Tuple[str, Side], int] = defaultdict(int)
    for o in participant.orders:
        if o.action == OrderAction.NEW:
            per_symbol_side[(o.symbol, o.side)] += 1
    fills = sum(1 for o in participant.orders if o.action == OrderAction.FILL)
    for (symbol, side), n in per_symbol_side.items():
        if n >= settings.momentum_min_orders and fills <= settings.momentum_max_fills:
            return PatternHit(
                pattern="momentum-ignition",
                weight=W_MOMENTUM,
                detail=(
                    f"{n} aggressive {side.value} orders on {symbol} "
                    f"(>= {settings.momentum_min_orders}) with only {fills} fills - "
                    "consistent with inducing a price move rather than trading."
                ),
            )
    return None


def assess_participant(
    participant: Participant, settings: Settings
) -> ParticipantAlert:
    hits: List[PatternHit] = []
    for detector in (
        _detect_wash,
        _detect_spoofing,
        _detect_layering,
        _detect_momentum,
    ):
        hit = detector(participant, settings)
        if hit is not None:
            hits.append(hit)

    score = min(100, sum(h.weight for h in hits))
    if score >= settings.alert_score:
        status = ParticipantStatus.ALERT
    elif score >= settings.monitor_score:
        status = ParticipantStatus.MONITOR
    else:
        status = ParticipantStatus.CLEAR

    order_count, cancel_count = _counts(participant)
    if hits:
        rationale = f"Score {score}: " + ", ".join(h.pattern for h in hits) + "."
    else:
        rationale = "No market-abuse pattern matched; order flow within baseline."

    return ParticipantAlert(
        account=participant.account,
        status=status,
        score=score,
        patterns=hits,
        orderCount=order_count,
        cancelCount=cancel_count,
        tradeCount=len(participant.trades),
        rationale=rationale,
    )


_STATUS_ORDER = {
    ParticipantStatus.ALERT: 0,
    ParticipantStatus.MONITOR: 1,
    ParticipantStatus.CLEAR: 2,
}


def assess_participants(
    participants: List[Participant], settings: Settings
) -> List[ParticipantAlert]:
    out = [assess_participant(p, settings) for p in participants]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.account))
    return out
