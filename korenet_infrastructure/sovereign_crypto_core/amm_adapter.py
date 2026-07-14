"""Enhancement #41 — exchange / AMM adapter hardening.

A hardened constant-product (x*y=k) AMM adapter with:

  * **deterministic integer quoting** — no floats; output, fee and price-impact
    are computed in integer minor units;
  * **slippage protection** — ``execute_swap`` refuses to fill below the
    caller's ``min_amount_out`` (fail-closed, no partial fills);
  * **venue scoring** — pools are scored by depth so a router can prefer the
    deepest venue for a pair;
  * **signed command log** — every executed swap is appended to a hash-chained
    command log (optional injected signer), giving a tamper-evident audit trail.

Fail-closed:
  * unknown pool, non-positive input, empty reserves → raise;
  * computed output below ``min_amount_out`` → raise (slippage breach);
  * a swap for an asset the pool does not hold → raise.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from .errors import SovereignCoreError

_BPS = 10_000
_GENESIS_HASH = "0" * 64

# canonical-command string -> signature
CommandSigner = Callable[[str], str]


class AmmAdapterError(SovereignCoreError):
    code = "AMM_ADAPTER_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class AmmPool:
    pool_id: str
    asset_x: str
    asset_y: str
    reserve_x_minor: int
    reserve_y_minor: int
    fee_bps: int

    def __post_init__(self) -> None:
        if not self.pool_id or not self.asset_x or not self.asset_y:
            raise AmmAdapterError("pool_id, asset_x and asset_y are required")
        if self.asset_x == self.asset_y:
            raise AmmAdapterError("asset_x and asset_y must differ")
        if self.reserve_x_minor <= 0 or self.reserve_y_minor <= 0:
            raise AmmAdapterError("pool reserves must be positive")
        if not (0 <= self.fee_bps < _BPS):
            raise AmmAdapterError("fee_bps must be in [0, 10000)")


@dataclass(frozen=True)
class AmmQuote:
    pool_id: str
    asset_in: str
    asset_out: str
    amount_in_minor: int
    amount_out_minor: int
    fee_minor: int
    price_impact_bps: int  # includes fee + curve slippage

    def to_dict(self) -> dict:
        return {
            "pool_id": self.pool_id,
            "asset_in": self.asset_in,
            "asset_out": self.asset_out,
            "amount_in_minor": self.amount_in_minor,
            "amount_out_minor": self.amount_out_minor,
            "fee_minor": self.fee_minor,
            "price_impact_bps": self.price_impact_bps,
        }


@dataclass(frozen=True)
class SwapReceipt:
    quote: AmmQuote
    new_reserve_in_minor: int
    new_reserve_out_minor: int
    command_seq: int
    command_hash: str
    signature: Optional[str]


@dataclass(frozen=True)
class CommandLogEntry:
    seq: int
    prev_hash: str
    entry_hash: str
    command: dict
    signature: Optional[str]


class AmmAdapter:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._pools: Dict[str, AmmPool] = {}
        self._reserves: Dict[str, List[int]] = {}  # pool_id -> [x, y]
        self._log: List[CommandLogEntry] = []

    def register_pool(self, pool: AmmPool) -> None:
        with self._lock:
            if pool.pool_id in self._pools:
                raise AmmAdapterError(f"duplicate pool '{pool.pool_id}'")
            self._pools[pool.pool_id] = pool
            self._reserves[pool.pool_id] = [
                pool.reserve_x_minor,
                pool.reserve_y_minor,
            ]

    def _orient(self, pool: AmmPool, asset_in: str) -> Tuple[int, int, str]:
        """Return (reserve_in_idx, reserve_out_idx, asset_out)."""
        if asset_in == pool.asset_x:
            return 0, 1, pool.asset_y
        if asset_in == pool.asset_y:
            return 1, 0, pool.asset_x
        raise AmmAdapterError(
            f"asset '{asset_in}' not in pool '{pool.pool_id}'"
        )

    def quote(self, pool_id: str, asset_in: str, amount_in_minor: int) -> AmmQuote:
        if amount_in_minor <= 0:
            raise AmmAdapterError("amount_in_minor must be positive")
        with self._lock:
            pool = self._pools.get(pool_id)
            if pool is None:
                raise AmmAdapterError(f"unknown pool '{pool_id}'")
            in_idx, out_idx, asset_out = self._orient(pool, asset_in)
            reserves = self._reserves[pool_id]
            reserve_in, reserve_out = reserves[in_idx], reserves[out_idx]
            fee_minor = (amount_in_minor * pool.fee_bps) // _BPS
            amount_in_net = amount_in_minor - fee_minor
            if amount_in_net <= 0:
                raise AmmAdapterError("amount too small after fee")
            amount_out = (reserve_out * amount_in_net) // (
                reserve_in + amount_in_net
            )
            if amount_out <= 0:
                raise AmmAdapterError("insufficient liquidity for this size")
            # Ideal (mid-price, no fee/slippage) output for impact measurement.
            ideal_out = (amount_in_minor * reserve_out) // reserve_in
            impact_bps = 0
            if ideal_out > 0:
                impact_bps = ((ideal_out - amount_out) * _BPS) // ideal_out
            return AmmQuote(
                pool_id=pool_id,
                asset_in=asset_in,
                asset_out=asset_out,
                amount_in_minor=amount_in_minor,
                amount_out_minor=amount_out,
                fee_minor=fee_minor,
                price_impact_bps=impact_bps,
            )

    def execute_swap(
        self,
        pool_id: str,
        asset_in: str,
        amount_in_minor: int,
        min_amount_out_minor: int,
        *,
        signer: Optional[CommandSigner] = None,
    ) -> SwapReceipt:
        if min_amount_out_minor < 0:
            raise AmmAdapterError("min_amount_out_minor must be >= 0")
        with self._lock:
            q = self.quote(pool_id, asset_in, amount_in_minor)
            if q.amount_out_minor < min_amount_out_minor:
                raise AmmAdapterError(
                    f"slippage breach: out {q.amount_out_minor} < min "
                    f"{min_amount_out_minor}"
                )
            pool = self._pools[pool_id]
            in_idx, out_idx, _ = self._orient(pool, asset_in)
            reserves = self._reserves[pool_id]
            reserves[in_idx] += amount_in_minor
            reserves[out_idx] -= q.amount_out_minor
            command = {
                "pool_id": pool_id,
                "asset_in": asset_in,
                "asset_out": q.asset_out,
                "amount_in_minor": amount_in_minor,
                "amount_out_minor": q.amount_out_minor,
                "min_amount_out_minor": min_amount_out_minor,
            }
            entry = self._append_command(command, signer)
            return SwapReceipt(
                quote=q,
                new_reserve_in_minor=reserves[in_idx],
                new_reserve_out_minor=reserves[out_idx],
                command_seq=entry.seq,
                command_hash=entry.entry_hash,
                signature=entry.signature,
            )

    def _append_command(
        self, command: dict, signer: Optional[CommandSigner]
    ) -> CommandLogEntry:
        prev = self._log[-1].entry_hash if self._log else _GENESIS_HASH
        seq = len(self._log)
        canonical = json.dumps(command, sort_keys=True, separators=(",", ":"))
        entry_hash = hashlib.sha256(
            f"{prev}|{seq}|{canonical}".encode("utf-8")
        ).hexdigest()
        signature: Optional[str] = None
        if signer is not None:
            try:
                signature = signer(f"{seq}|{entry_hash}|{canonical}")
            except Exception as exc:  # fail-closed on signer failure
                raise AmmAdapterError(f"command signer raised: {exc}") from exc
            if not signature:
                raise AmmAdapterError("command signer returned an empty signature")
        entry = CommandLogEntry(
            seq=seq,
            prev_hash=prev,
            entry_hash=entry_hash,
            command=dict(command),
            signature=signature,
        )
        self._log.append(entry)
        return entry

    def command_log(self) -> Tuple[CommandLogEntry, ...]:
        with self._lock:
            return tuple(self._log)

    def verify_command_log(self) -> bool:
        with self._lock:
            prev = _GENESIS_HASH
            for i, entry in enumerate(self._log):
                if entry.seq != i or entry.prev_hash != prev:
                    return False
                canonical = json.dumps(
                    entry.command, sort_keys=True, separators=(",", ":")
                )
                expect = hashlib.sha256(
                    f"{prev}|{entry.seq}|{canonical}".encode("utf-8")
                ).hexdigest()
                if expect != entry.entry_hash:
                    return False
                prev = entry.entry_hash
            return True

    def score_pool(self, pool_id: str) -> int:
        """Depth score for venue selection — the min-side reserve (higher is
        deeper / less slippage). Fail-closed on unknown pool."""
        with self._lock:
            if pool_id not in self._reserves:
                raise AmmAdapterError(f"unknown pool '{pool_id}'")
            x, y = self._reserves[pool_id]
            return min(x, y)

    def best_pool(self, asset_a: str, asset_b: str) -> str:
        with self._lock:
            pair = {asset_a, asset_b}
            candidates = [
                pid
                for pid, p in self._pools.items()
                if {p.asset_x, p.asset_y} == pair
            ]
            if not candidates:
                raise AmmAdapterError(
                    f"no pool for pair {asset_a}/{asset_b}"
                )
            return sorted(
                candidates, key=lambda pid: (-self.score_pool(pid), pid)
            )[0]
