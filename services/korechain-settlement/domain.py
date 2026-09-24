"""KoreChain settlement & tokenization domain — event-sourced, propose-only.

Two aggregates, both the fold of an immutable event stream:

  * ``TokenizedAsset`` — sovereign asset registry entry (treasury, carbon credit,
    precious metal, real estate, invoice, security, stablecoin). Holds per-holder
    balances (integer base units). Transfers are **compliance-aware**: both parties
    must be allowlisted or the transfer is rejected (fail-closed). Mint/burn are
    controlled by the issuer.
  * ``EscrowSwap`` — an atomic-swap / escrow smart contract between two legs. Each
    leg is funded independently; once BOTH are funded the swap becomes
    SETTLEMENT_PROPOSED and STOPS. The actual atomic exchange is **never executed
    in this service** — it is a gated runbook action (settlement guarantee is that
    it either both-legs-settle or neither, enforced by the gated executor).

No float, no money execution. Invalid transitions RAISE (``ChainError``).
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from tokenamount import TokenAmount, TokenError

__all__ = [
    "ChainError", "AssetClass", "SwapState", "DomainEvent",
    "AssetTokenized", "HolderAllowlisted", "TokensMinted", "TokensTransferred",
    "TokensBurned", "SwapCreated", "SwapLegFunded", "SwapSettlementProposed",
    "SwapCancelled", "TokenizedAsset", "EscrowSwap",
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ChainError(Exception):
    """Raised on any invalid chain/settlement transition (fail-closed)."""


class AssetClass(str, enum.Enum):
    TREASURY = "treasury"
    CARBON_CREDIT = "carbon_credit"
    PRECIOUS_METAL = "precious_metal"
    REAL_ESTATE = "real_estate"
    INVOICE = "invoice"
    SECURITY = "security"
    STABLECOIN = "stablecoin"
    BOND = "bond"


class SwapState(str, enum.Enum):
    CREATED = "created"
    PARTIALLY_FUNDED = "partially_funded"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # both legs funded — gated, terminal here
    CANCELLED = "cancelled"


# --------------------------------------------------------------------------- events

@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip("_")
        return f"korenet.chain.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {k: v for k, v in self.__dict__.items()
                   if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}}
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id, "eventType": self.event_type,
            "aggregateId": self.aggregate_id, "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(), "source": "korechain-settlement",
            "payload": _jsonable(payload),
        }


@dataclass(frozen=True)
class AssetTokenized(DomainEvent):
    asset_id: str = ""
    symbol: str = ""
    decimals: int = 2
    asset_class: str = AssetClass.TREASURY.value
    issuer_kore_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HolderAllowlisted(DomainEvent):
    holder: str = ""          # holder DID / KoreID
    allowed: bool = True


@dataclass(frozen=True)
class TokensMinted(DomainEvent):
    to_holder: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TokensTransferred(DomainEvent):
    from_holder: str = ""
    to_holder: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TokensBurned(DomainEvent):
    from_holder: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SwapCreated(DomainEvent):
    leg_a_asset: str = ""
    leg_a_amount: Dict[str, Any] = field(default_factory=dict)
    leg_a_from: str = ""
    leg_b_asset: str = ""
    leg_b_amount: Dict[str, Any] = field(default_factory=dict)
    leg_b_from: str = ""


@dataclass(frozen=True)
class SwapLegFunded(DomainEvent):
    leg: str = "a"            # "a" | "b"


@dataclass(frozen=True)
class SwapSettlementProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class SwapCancelled(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- TokenizedAsset

@dataclass
class TokenizedAsset:
    aggregate_id: str
    asset_id: str = ""
    symbol: str = ""
    decimals: int = 2
    asset_class: AssetClass = AssetClass.TREASURY
    issuer_kore_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    balances: Dict[str, int] = field(default_factory=dict)   # holder -> base_units
    allowlist: Dict[str, bool] = field(default_factory=dict)
    total_supply: int = 0
    version: int = 0

    @classmethod
    def tokenize(cls, *, asset_id: str, symbol: str, decimals: int, asset_class: str,
                 issuer_kore_id: str, metadata: Optional[Dict[str, Any]] = None,
                 correlation_id: str,
                 aggregate_id: Optional[str] = None) -> "tuple[TokenizedAsset, AssetTokenized]":
        try:
            AssetClass(asset_class)
        except ValueError as exc:
            raise ChainError(f"invalid asset_class: {asset_class}") from exc
        if not symbol or not symbol.isupper():
            raise ChainError(f"invalid symbol: {symbol!r}")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AssetTokenized(aggregate_id=agg_id, correlation_id=correlation_id,
                             asset_id=asset_id, symbol=symbol, decimals=decimals,
                             asset_class=asset_class, issuer_kore_id=issuer_kore_id,
                             metadata=metadata or {})
        asset = cls(aggregate_id=agg_id)
        asset.apply(evt)
        return asset, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "TokenizedAsset":
        a = cls(aggregate_id=aggregate_id)
        for e in events:
            a.apply(e)
        return a

    # -- commands ----------------------------------------------------------------

    def allowlist_holder(self, *, holder: str, allowed: bool,
                         correlation_id: str) -> HolderAllowlisted:
        evt = HolderAllowlisted(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                holder=holder, allowed=allowed)
        self.apply(evt)
        return evt

    def mint(self, *, to_holder: str, amount: TokenAmount,
             correlation_id: str) -> TokensMinted:
        self._require_token(amount)
        self._require_allowed(to_holder)
        if amount.is_zero:
            raise ChainError("mint amount must be positive")
        evt = TokensMinted(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                           to_holder=to_holder, amount=amount.to_dict())
        self.apply(evt)
        return evt

    def transfer(self, *, from_holder: str, to_holder: str, amount: TokenAmount,
                 correlation_id: str) -> TokensTransferred:
        self._require_token(amount)
        self._require_allowed(from_holder)
        self._require_allowed(to_holder)   # compliance-aware: both parties allowlisted
        if amount.is_zero:
            raise ChainError("transfer amount must be positive")
        if self.balances.get(from_holder, 0) < amount.base_units:
            raise ChainError(f"insufficient balance for {from_holder}")
        evt = TokensTransferred(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                from_holder=from_holder, to_holder=to_holder,
                                amount=amount.to_dict())
        self.apply(evt)
        return evt

    def burn(self, *, from_holder: str, amount: TokenAmount,
             correlation_id: str) -> TokensBurned:
        self._require_token(amount)
        if self.balances.get(from_holder, 0) < amount.base_units:
            raise ChainError(f"insufficient balance to burn for {from_holder}")
        evt = TokensBurned(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                           from_holder=from_holder, amount=amount.to_dict())
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ChainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AssetTokenized(self, e: AssetTokenized) -> None:
        self.asset_id = e.asset_id
        self.symbol = e.symbol
        self.decimals = e.decimals
        self.asset_class = AssetClass(e.asset_class)
        self.issuer_kore_id = e.issuer_kore_id
        self.metadata = dict(e.metadata)
        self.allowlist[e.issuer_kore_id] = True

    def _apply_HolderAllowlisted(self, e: HolderAllowlisted) -> None:
        self.allowlist[e.holder] = e.allowed

    def _apply_TokensMinted(self, e: TokensMinted) -> None:
        units = int(e.amount["baseUnits"])
        self.balances[e.to_holder] = self.balances.get(e.to_holder, 0) + units
        self.total_supply += units

    def _apply_TokensTransferred(self, e: TokensTransferred) -> None:
        units = int(e.amount["baseUnits"])
        self.balances[e.from_holder] -= units
        self.balances[e.to_holder] = self.balances.get(e.to_holder, 0) + units

    def _apply_TokensBurned(self, e: TokensBurned) -> None:
        units = int(e.amount["baseUnits"])
        self.balances[e.from_holder] -= units
        self.total_supply -= units

    # -- helpers -----------------------------------------------------------------

    def _require_token(self, amount: TokenAmount) -> None:
        if amount.symbol != self.symbol or amount.decimals != self.decimals:
            raise ChainError(f"token mismatch for asset {self.symbol}")

    def _require_allowed(self, holder: str) -> None:
        if not self.allowlist.get(holder, False):
            raise ChainError(f"holder not allowlisted (compliance): {holder}")

    def balance_of(self, holder: str) -> TokenAmount:
        return TokenAmount(self.balances.get(holder, 0), self.decimals, self.symbol)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "assetId": self.asset_id,
            "symbol": self.symbol, "decimals": self.decimals,
            "assetClass": self.asset_class.value, "issuerKoreId": self.issuer_kore_id,
            "totalSupply": str(self.total_supply),
            "balances": {h: str(b) for h, b in self.balances.items()},
            "allowlist": dict(self.allowlist), "version": self.version,
        }


# --------------------------------------------------------------------------- EscrowSwap

@dataclass
class EscrowSwap:
    aggregate_id: str
    state: SwapState = SwapState.CREATED
    leg_a_funded: bool = False
    leg_b_funded: bool = False
    runbook_id: str = ""
    detail: Dict[str, Any] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(cls, *, leg_a_asset: str, leg_a_amount: TokenAmount, leg_a_from: str,
               leg_b_asset: str, leg_b_amount: TokenAmount, leg_b_from: str,
               correlation_id: str,
               aggregate_id: Optional[str] = None) -> "tuple[EscrowSwap, SwapCreated]":
        if leg_a_amount.is_zero or leg_b_amount.is_zero:
            raise ChainError("both swap legs must be positive")
        if leg_a_from == leg_b_from:
            raise ChainError("swap legs must have different counterparties")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = SwapCreated(
            aggregate_id=agg_id, correlation_id=correlation_id,
            leg_a_asset=leg_a_asset, leg_a_amount=leg_a_amount.to_dict(), leg_a_from=leg_a_from,
            leg_b_asset=leg_b_asset, leg_b_amount=leg_b_amount.to_dict(), leg_b_from=leg_b_from)
        swap = cls(aggregate_id=agg_id)
        swap.apply(evt)
        return swap, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "EscrowSwap":
        s = cls(aggregate_id=aggregate_id)
        for e in events:
            s.apply(e)
        return s

    def fund_leg(self, *, leg: str, correlation_id: str) -> SwapLegFunded:
        if self.state not in (SwapState.CREATED, SwapState.PARTIALLY_FUNDED):
            raise ChainError(f"cannot fund in state {self.state.value}")
        if leg not in ("a", "b"):
            raise ChainError("leg must be 'a' or 'b'")
        if (leg == "a" and self.leg_a_funded) or (leg == "b" and self.leg_b_funded):
            raise ChainError(f"leg {leg} already funded")
        evt = SwapLegFunded(aggregate_id=self.aggregate_id, correlation_id=correlation_id, leg=leg)
        self.apply(evt)
        return evt

    def propose_settlement(self, *, runbook_id: str,
                           correlation_id: str) -> SwapSettlementProposed:
        """Both legs funded -> PROPOSE atomic settlement. Never executes here."""
        if not (self.leg_a_funded and self.leg_b_funded):
            raise ChainError("both legs must be funded before proposing settlement")
        if self.state == SwapState.SETTLEMENT_PROPOSED:
            raise ChainError("settlement already proposed")
        evt = SwapSettlementProposed(aggregate_id=self.aggregate_id,
                                     correlation_id=correlation_id, runbook_id=runbook_id)
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> SwapCancelled:
        if self.state == SwapState.SETTLEMENT_PROPOSED:
            raise ChainError("cannot cancel a proposed settlement")
        if self.state == SwapState.CANCELLED:
            raise ChainError("already cancelled")
        evt = SwapCancelled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                            reason=reason)
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ChainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_SwapCreated(self, e: SwapCreated) -> None:
        self.state = SwapState.CREATED
        self.detail = {
            "legA": {"asset": e.leg_a_asset, "amount": e.leg_a_amount, "from": e.leg_a_from},
            "legB": {"asset": e.leg_b_asset, "amount": e.leg_b_amount, "from": e.leg_b_from},
        }

    def _apply_SwapLegFunded(self, e: SwapLegFunded) -> None:
        if e.leg == "a":
            self.leg_a_funded = True
        else:
            self.leg_b_funded = True
        self.state = (SwapState.PARTIALLY_FUNDED
                      if not (self.leg_a_funded and self.leg_b_funded)
                      else SwapState.PARTIALLY_FUNDED)

    def _apply_SwapSettlementProposed(self, e: SwapSettlementProposed) -> None:
        self.state = SwapState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_SwapCancelled(self, e: SwapCancelled) -> None:
        self.state = SwapState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "legAFunded": self.leg_a_funded, "legBFunded": self.leg_b_funded,
            "bothFunded": self.leg_a_funded and self.leg_b_funded,
            "runbookId": self.runbook_id, "detail": self.detail, "version": self.version,
        }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
