"""LIFE Exchange Network for KoreNet (Genesis Block 07, E035 / E037 / E038).

The exchange layer where value powers commerce, built on the sovereign monetary
ledger:

  * ``EscrowService`` (E038)  -- trustless delivery-vs-payment. Buyer funds are
    locked into a per-escrow system account on order, released to the seller only
    on confirmed delivery, and refunded to the buyer on cancel/timeout. Atomic:
    funds are never in two places at once and every move is a balanced ledger
    posting.
  * ``Marketplace`` (E035)    -- listings + orders that open escrows automatically;
    optional reputation gating so only sufficiently-trusted buyers/sellers trade.
  * ``MatchingEngine`` (E037) -- pairs capital supply with vetted demand,
    deterministic best-fit (lowest cost, then earliest, then id).

Pure standard library, deterministic, exact ``Decimal`` money, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
    import monetary_ledger as ml
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from . import monetary_ledger as ml  # type: ignore[no-redef]

__all__ = [
    "ExchangeError",
    "Escrow",
    "EscrowService",
    "Listing",
    "Order",
    "Marketplace",
    "CapitalOffer",
    "CapitalNeed",
    "Match",
    "MatchingEngine",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExchangeError(Exception):
    """Raised on any exchange rule violation. Fail-closed."""


# ---------------------------------------------------------------------------
# E038 - Escrow & atomic delivery-vs-payment settlement
# ---------------------------------------------------------------------------


@dataclass
class Escrow:
    """A single escrow holding buyer funds pending delivery."""

    id: str
    buyer: str
    seller: str
    amount: Decimal
    account: str  # per-escrow system holding account (a KoreID)
    correlation_id: str
    expires_at: datetime
    status: str = "FUNDED"  # FUNDED | RELEASED | REFUNDED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "buyer": self.buyer,
            "seller": self.seller,
            "amount": str(self.amount),
            "account": self.account,
            "correlation_id": self.correlation_id,
            "expires_at": self.expires_at.isoformat(),
            "status": self.status,
        }


class EscrowService:
    """Atomic DvP escrow over the monetary ledger."""

    def __init__(
        self,
        ledger: "ml.MonetaryLedger",
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._ledger = ledger
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._escrows: Dict[str, Escrow] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def open(
        self,
        buyer: str,
        seller: str,
        amount: Any,
        correlation_id: str,
        *,
        ttl: timedelta = timedelta(days=7),
    ) -> Escrow:
        koreid.validate(buyer)
        koreid.validate(seller)
        if buyer == seller:
            raise ExchangeError("buyer and seller must differ")
        value = Decimal(str(amount))
        if value <= 0:
            raise ExchangeError("escrow amount must be positive")
        if self._ledger.balance(buyer) < value:
            raise ExchangeError("buyer has insufficient funds for escrow")

        now = self._clock().astimezone(timezone.utc)
        payload = {
            "buyer": buyer,
            "seller": seller,
            "amount": str(value),
            "correlation_id": correlation_id,
        }
        kid = koreid.mint("ESCRW", "EXCHANGE", payload, when=now)
        # Per-escrow holding account, deterministically derived + KoreID-valid.
        account = koreid.mint("ESCA", "EXCHANGE", {"escrow": kid}, when=now)
        self._ledger.open_account(account)
        # Lock buyer funds into the escrow holding account (atomic posting).
        self._ledger.transfer(
            buyer, account, value, correlation_id, memo=f"escrow:{kid}"
        )
        escrow = Escrow(
            id=kid,
            buyer=buyer,
            seller=seller,
            amount=value,
            account=account,
            correlation_id=correlation_id,
            expires_at=now + ttl,
        )
        self._escrows[kid] = escrow
        self._emit("escrow.opened", escrow.as_dict())
        return escrow

    def get(self, escrow_id: str) -> Escrow:
        if escrow_id not in self._escrows:
            raise ExchangeError(f"unknown escrow: {escrow_id}")
        return self._escrows[escrow_id]

    def release(self, escrow_id: str) -> Escrow:
        """Confirm delivery: release locked funds to the seller (DvP complete)."""
        escrow = self._require_funded(escrow_id)
        self._ledger.transfer(
            escrow.account,
            escrow.seller,
            escrow.amount,
            escrow.correlation_id,
            memo=f"escrow-release:{escrow.id}",
        )
        escrow.status = "RELEASED"
        self._emit("escrow.released", escrow.as_dict())
        return escrow

    def refund(self, escrow_id: str, reason: str = "") -> Escrow:
        """Return locked funds to the buyer (cancellation / dispute in buyer favour)."""
        escrow = self._require_funded(escrow_id)
        self._ledger.transfer(
            escrow.account,
            escrow.buyer,
            escrow.amount,
            escrow.correlation_id,
            memo=f"escrow-refund:{escrow.id}",
        )
        escrow.status = "REFUNDED"
        self._emit("escrow.refunded", {**escrow.as_dict(), "reason": reason})
        return escrow

    def expire_if_due(self, escrow_id: str) -> Escrow:
        """Auto-refund an escrow past its deadline (fail-safe for the buyer)."""
        escrow = self.get(escrow_id)
        if escrow.status != "FUNDED":
            return escrow
        if self._clock().astimezone(timezone.utc) >= escrow.expires_at:
            return self.refund(escrow_id, reason="expired")
        return escrow

    def _require_funded(self, escrow_id: str) -> Escrow:
        escrow = self.get(escrow_id)
        if escrow.status != "FUNDED":
            raise ExchangeError(f"escrow is {escrow.status}, not FUNDED")
        return escrow


# ---------------------------------------------------------------------------
# E035 - Marketplace framework
# ---------------------------------------------------------------------------


@dataclass
class Listing:
    """A marketplace listing offered by a seller."""

    id: str
    seller: str
    title: str
    price: Decimal
    unit: str
    active: bool = True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "seller": self.seller,
            "title": self.title,
            "price": str(self.price),
            "unit": self.unit,
            "active": self.active,
        }


@dataclass
class Order:
    """A buyer's order against a listing, backed by an escrow."""

    id: str
    listing_id: str
    buyer: str
    escrow_id: str
    correlation_id: str
    status: str = "OPEN"  # OPEN | FULFILLED | CANCELLED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "listing_id": self.listing_id,
            "buyer": self.buyer,
            "escrow_id": self.escrow_id,
            "correlation_id": self.correlation_id,
            "status": self.status,
        }


class Marketplace:
    """Listings + escrow-backed orders, with optional reputation gating."""

    def __init__(
        self,
        escrow: EscrowService,
        *,
        min_reputation: Optional[Decimal] = None,
        reputation_fn: Optional[Callable[[str], Decimal]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if min_reputation is not None and reputation_fn is None:
            raise ExchangeError("reputation_fn required when min_reputation is set")
        self._escrow = escrow
        self._min_rep = min_reputation
        self._rep_fn = reputation_fn
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._listings: Dict[str, Listing] = {}
        self._orders: Dict[str, Order] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _gate_reputation(self, entity: str) -> None:
        if self._min_rep is None:
            return
        score = self._rep_fn(entity)  # type: ignore[misc]
        if Decimal(str(score)) < self._min_rep:
            raise ExchangeError(
                f"{entity} reputation {score} below minimum {self._min_rep}"
            )

    def list_item(self, seller: str, title: str, price: Any, unit: str) -> Listing:
        koreid.validate(seller)
        if not title:
            raise ExchangeError("listing title required")
        value = Decimal(str(price))
        if value <= 0:
            raise ExchangeError("price must be positive")
        if not unit or not unit.isupper():
            raise ExchangeError("unit must be a non-empty UPPER token")
        self._gate_reputation(seller)
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "LSTNG",
            "EXCHANGE",
            {"seller": seller, "title": title, "price": str(value), "unit": unit},
            when=when,
        )
        listing = Listing(id=kid, seller=seller, title=title, price=value, unit=unit)
        self._listings[kid] = listing
        self._emit("market.listed", listing.as_dict())
        return listing

    def order(self, listing_id: str, buyer: str, correlation_id: str) -> Order:
        if listing_id not in self._listings:
            raise ExchangeError(f"unknown listing: {listing_id}")
        listing = self._listings[listing_id]
        if not listing.active:
            raise ExchangeError("listing is not active")
        koreid.validate(buyer)
        if buyer == listing.seller:
            raise ExchangeError("cannot order your own listing")
        self._gate_reputation(buyer)

        escrow = self._escrow.open(buyer, listing.seller, listing.price, correlation_id)
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "ORDER",
            "EXCHANGE",
            {"listing": listing_id, "buyer": buyer, "escrow": escrow.id},
            when=when,
        )
        order = Order(
            id=kid,
            listing_id=listing_id,
            buyer=buyer,
            escrow_id=escrow.id,
            correlation_id=correlation_id,
        )
        self._orders[kid] = order
        self._emit("market.ordered", order.as_dict())
        return order

    def fulfill(self, order_id: str) -> Order:
        """Confirm delivery: releases the escrow to the seller."""
        order = self._require_open(order_id)
        self._escrow.release(order.escrow_id)
        order.status = "FULFILLED"
        self._emit("market.fulfilled", order.as_dict())
        return order

    def cancel(self, order_id: str, reason: str = "") -> Order:
        order = self._require_open(order_id)
        self._escrow.refund(order.escrow_id, reason=reason)
        order.status = "CANCELLED"
        self._emit("market.cancelled", {**order.as_dict(), "reason": reason})
        return order

    def get_order(self, order_id: str) -> Order:
        if order_id not in self._orders:
            raise ExchangeError(f"unknown order: {order_id}")
        return self._orders[order_id]

    def _require_open(self, order_id: str) -> Order:
        order = self.get_order(order_id)
        if order.status != "OPEN":
            raise ExchangeError(f"order is {order.status}, not OPEN")
        return order


# ---------------------------------------------------------------------------
# E037 - Resource matching & capital routing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapitalOffer:
    """Capital available for deployment."""

    id: str
    provider: str
    amount: Decimal
    max_rate_bps: int  # max acceptable cost the provider will accept
    at: datetime


@dataclass(frozen=True)
class CapitalNeed:
    """Vetted demand for capital."""

    id: str
    borrower: str
    amount: Decimal
    offered_rate_bps: int
    at: datetime


@dataclass(frozen=True)
class Match:
    """A made match between an offer and a need."""

    id: str
    offer_id: str
    need_id: str
    amount: Decimal
    rate_bps: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "offer_id": self.offer_id,
            "need_id": self.need_id,
            "amount": str(self.amount),
            "rate_bps": self.rate_bps,
        }


class MatchingEngine:
    """Deterministic capital matcher: pairs needs to the cheapest compatible offer."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._offers: Dict[str, CapitalOffer] = {}
        self._needs: Dict[str, CapitalNeed] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def add_offer(self, provider: str, amount: Any, max_rate_bps: int) -> CapitalOffer:
        koreid.validate(provider)
        value = Decimal(str(amount))
        if value <= 0:
            raise ExchangeError("offer amount must be positive")
        if max_rate_bps < 0:
            raise ExchangeError("max_rate_bps must be non-negative")
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "OFFER",
            "EXCHANGE",
            {"provider": provider, "amount": str(value), "rate": max_rate_bps},
            when=when,
        )
        offer = CapitalOffer(kid, provider, value, max_rate_bps, when)
        self._offers[kid] = offer
        return offer

    def add_need(
        self, borrower: str, amount: Any, offered_rate_bps: int
    ) -> CapitalNeed:
        koreid.validate(borrower)
        value = Decimal(str(amount))
        if value <= 0:
            raise ExchangeError("need amount must be positive")
        if offered_rate_bps < 0:
            raise ExchangeError("offered_rate_bps must be non-negative")
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "NEED",
            "EXCHANGE",
            {"borrower": borrower, "amount": str(value), "rate": offered_rate_bps},
            when=when,
        )
        need = CapitalNeed(kid, borrower, value, offered_rate_bps, when)
        self._needs[kid] = need
        return need

    def match(self, need_id: str) -> Optional[Match]:
        """Match a need to the best compatible offer, or None if unmatched.

        Compatible = offer amount >= need amount AND the need's offered rate is
        within the offer's acceptable max rate. Best = lowest max_rate_bps, then
        earliest, then lexicographic offer id (fully deterministic).
        """
        if need_id not in self._needs:
            raise ExchangeError(f"unknown need: {need_id}")
        need = self._needs[need_id]
        candidates: List[CapitalOffer] = [
            o
            for o in self._offers.values()
            if o.amount >= need.amount and need.offered_rate_bps <= o.max_rate_bps
        ]
        if not candidates:
            self._emit("match.none", {"need_id": need_id})
            return None
        best = sorted(candidates, key=lambda o: (o.max_rate_bps, o.at, o.id))[0]
        kid = koreid.mint(
            "MATCH",
            "EXCHANGE",
            {"offer": best.id, "need": need_id, "amount": str(need.amount)},
        )
        rate = min(best.max_rate_bps, need.offered_rate_bps)
        made = Match(kid, best.id, need_id, need.amount, rate)
        # Consume matched capital so an offer is not double-allocated.
        del self._offers[best.id]
        del self._needs[need_id]
        self._emit("match.made", made.as_dict())
        return made
