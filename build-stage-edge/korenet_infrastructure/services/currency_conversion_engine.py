"""
Currency Conversion Engine - Round 16 Feature 6.
Real-time conversion with spread management and rate locking.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

@dataclass
class ExchangeRate:
    pair: str = ""
    bid: float = 0.0
    ask: float = 0.0
    mid: float = 0.0
    spread_pct: float = 0.0
    source: str = "KORENET"
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"pair": self.pair, "bid": round(self.bid, 6), "ask": round(self.ask, 6), "mid": round(self.mid, 6), "spread_pct": round(self.spread_pct, 4), "source": self.source, "updated_at": self.updated_at}

@dataclass
class RateLock:
    lock_id: str = field(default_factory=lambda: f"RLK-{uuid.uuid4().hex[:10]}")
    pair: str = ""
    locked_rate: float = 0.0
    amount: float = 0.0
    converted_amount: float = 0.0
    expires_at: str = ""
    used: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"lock_id": self.lock_id, "pair": self.pair, "locked_rate": round(self.locked_rate, 6), "amount": round(self.amount, 2), "converted_amount": round(self.converted_amount, 2), "expires_at": self.expires_at, "used": self.used, "created_at": self.created_at}

@dataclass
class ConversionResult:
    conversion_id: str = field(default_factory=lambda: f"CVT-{uuid.uuid4().hex[:10]}")
    from_currency: str = ""
    to_currency: str = ""
    from_amount: float = 0.0
    to_amount: float = 0.0
    rate_used: float = 0.0
    spread_zar: float = 0.0
    lock_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"conversion_id": self.conversion_id, "from_currency": self.from_currency, "to_currency": self.to_currency, "from_amount": round(self.from_amount, 2), "to_amount": round(self.to_amount, 2), "rate_used": round(self.rate_used, 6), "spread_zar": round(self.spread_zar, 2), "created_at": self.created_at}

class CurrencyConversionEngine:
    """Real-time currency conversion with spread management."""
    def __init__(self, default_spread_pct: float = 0.5) -> None:
        self._rates: Dict[str, ExchangeRate] = {}
        self._locks: Dict[str, RateLock] = {}
        self._conversions: List[ConversionResult] = []
        self._default_spread = default_spread_pct
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def set_rate(self, from_currency: str, to_currency: str, mid_rate: float, spread_pct: Optional[float] = None) -> ExchangeRate:
        pair = f"{from_currency}/{to_currency}"
        spread = spread_pct if spread_pct is not None else self._default_spread
        half_spread = mid_rate * spread / 200
        rate = ExchangeRate(pair=pair, mid=mid_rate, bid=mid_rate - half_spread, ask=mid_rate + half_spread, spread_pct=spread)
        self._rates[pair] = rate
        return rate

    def get_rate(self, from_currency: str, to_currency: str) -> Optional[ExchangeRate]:
        return self._rates.get(f"{from_currency}/{to_currency}")

    def lock_rate(self, from_currency: str, to_currency: str, amount: float, lock_minutes: int = 15) -> RateLock:
        rate = self.get_rate(from_currency, to_currency)
        if not rate: raise ValueError(f"No rate for {from_currency}/{to_currency}")
        now = datetime.now(timezone.utc)
        lock = RateLock(pair=rate.pair, locked_rate=rate.ask, amount=amount, converted_amount=round(amount * rate.ask, 2), expires_at=(now + timedelta(minutes=lock_minutes)).isoformat())
        self._locks[lock.lock_id] = lock
        return lock

    def convert(self, from_currency: str, to_currency: str, amount: float, lock_id: Optional[str] = None) -> ConversionResult:
        if lock_id and lock_id in self._locks:
            lock = self._locks[lock_id]
            if not lock.used and datetime.fromisoformat(lock.expires_at) > datetime.now(timezone.utc):
                lock.used = True
                result = ConversionResult(from_currency=from_currency, to_currency=to_currency, from_amount=amount, to_amount=lock.converted_amount, rate_used=lock.locked_rate, lock_id=lock_id)
                self._conversions.append(result)
                return result
        rate = self.get_rate(from_currency, to_currency)
        if not rate: raise ValueError(f"No rate for {from_currency}/{to_currency}")
        converted = round(amount * rate.ask, 2)
        spread_cost = round(amount * (rate.ask - rate.mid), 2)
        result = ConversionResult(from_currency=from_currency, to_currency=to_currency, from_amount=amount, to_amount=converted, rate_used=rate.ask, spread_zar=spread_cost)
        self._conversions.append(result)
        return result

    def list_rates(self) -> List[ExchangeRate]:
        return list(self._rates.values())

    def list_conversions(self, limit: int = 100) -> List[ConversionResult]:
        return self._conversions[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_pairs": len(self._rates), "total_conversions": len(self._conversions), "total_converted": round(sum(c.from_amount for c in self._conversions), 2), "total_spread_revenue": round(sum(c.spread_zar for c in self._conversions), 2), "active_locks": sum(1 for l in self._locks.values() if not l.used), "initialized_at": self._initialized_at}
