"""Enhancement #19 — Lightning / channel factory.

Off-chain payment-channel state machine with balance-conservation and
per-side reserve enforcement, plus a channel factory that opens a batch of
channels from a single on-chain funding output (conservation of funding).

Fail-closed invariants (checked on every mutation):
* ``local_balance + remote_balance == capacity`` always holds;
* payments/receipts on a non-OPEN channel are refused;
* a payment that would push either side below its channel reserve is refused;
* the factory refuses to open a batch whose channel capacities exceed funding.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import List, Tuple

from .errors import SovereignCoreError


class LightningError(SovereignCoreError):
    code = "LIGHTNING_CHANNEL_ERROR"
    category = "settlement"


class ChannelState(str, Enum):
    PROPOSED = "PROPOSED"
    OPEN = "OPEN"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class ChannelParams:
    channel_id: str
    capacity_sat: int
    reserve_sat: int = 0

    def __post_init__(self) -> None:
        if not self.channel_id:
            raise LightningError("channel_id is required")
        if self.capacity_sat <= 0:
            raise LightningError("capacity_sat must be positive")
        if self.reserve_sat < 0:
            raise LightningError("reserve_sat must be non-negative")
        if self.reserve_sat * 2 > self.capacity_sat:
            raise LightningError(
                "combined reserves exceed capacity (both sides cannot be reserved)"
            )


class PaymentChannel:
    def __init__(self, params: ChannelParams) -> None:
        self._params = params
        self._lock = threading.RLock()
        self._state = ChannelState.PROPOSED
        self._local = 0
        self._remote = 0
        self._commitment_number = 0

    @property
    def channel_id(self) -> str:
        return self._params.channel_id

    @property
    def state(self) -> ChannelState:
        with self._lock:
            return self._state

    @property
    def local_balance(self) -> int:
        with self._lock:
            return self._local

    @property
    def remote_balance(self) -> int:
        with self._lock:
            return self._remote

    @property
    def commitment_number(self) -> int:
        with self._lock:
            return self._commitment_number

    def open(self, local_sat: int, remote_sat: int) -> None:
        with self._lock:
            if self._state != ChannelState.PROPOSED:
                raise LightningError("channel can only be opened from PROPOSED")
            if local_sat < 0 or remote_sat < 0:
                raise LightningError("balances must be non-negative")
            if local_sat + remote_sat != self._params.capacity_sat:
                raise LightningError("opening balances must sum to channel capacity")
            if (
                local_sat < self._params.reserve_sat
                or remote_sat < self._params.reserve_sat
            ):
                raise LightningError("opening balances must respect channel reserve")
            self._local = local_sat
            self._remote = remote_sat
            self._state = ChannelState.OPEN

    def pay(self, amount_sat: int) -> None:
        """Move ``amount_sat`` from local to remote (an outbound payment)."""
        self._move(amount_sat, outbound=True)

    def receive(self, amount_sat: int) -> None:
        """Move ``amount_sat`` from remote to local (an inbound payment)."""
        self._move(amount_sat, outbound=False)

    def _move(self, amount_sat: int, *, outbound: bool) -> None:
        with self._lock:
            if self._state != ChannelState.OPEN:
                raise LightningError("channel must be OPEN to route payments")
            if amount_sat <= 0:
                raise LightningError("amount_sat must be positive")
            reserve = self._params.reserve_sat
            if outbound:
                if self._local - amount_sat < reserve:
                    raise LightningError(
                        "payment would push local balance below reserve"
                    )
                self._local -= amount_sat
                self._remote += amount_sat
            else:
                if self._remote - amount_sat < reserve:
                    raise LightningError(
                        "receipt would push remote balance below reserve"
                    )
                self._remote -= amount_sat
                self._local += amount_sat
            # Balance-conservation invariant (defensive; must always hold).
            if self._local + self._remote != self._params.capacity_sat:
                raise LightningError("balance conservation violated")
            self._commitment_number += 1

    def can_route(self, amount_sat: int) -> bool:
        with self._lock:
            return (
                self._state == ChannelState.OPEN
                and amount_sat > 0
                and self._local - amount_sat >= self._params.reserve_sat
            )

    def close(self) -> Tuple[int, int]:
        """Cooperatively close; returns the final (local, remote) split."""
        with self._lock:
            if self._state not in (ChannelState.OPEN, ChannelState.CLOSING):
                raise LightningError("only an OPEN/CLOSING channel can be closed")
            self._state = ChannelState.CLOSED
            return (self._local, self._remote)


class ChannelFactory:
    """Opens a batch of channels from a single on-chain funding amount."""

    def open_batch(
        self,
        funding_sat: int,
        allocations: List[Tuple[ChannelParams, int, int]],
    ) -> List[PaymentChannel]:
        if funding_sat <= 0:
            raise LightningError("funding_sat must be positive")
        if not allocations:
            raise LightningError("at least one channel allocation is required")

        seen = set()
        total_capacity = 0
        for params, local, remote in allocations:
            if params.channel_id in seen:
                raise LightningError(f"duplicate channel_id: {params.channel_id}")
            seen.add(params.channel_id)
            if local + remote != params.capacity_sat:
                raise LightningError(
                    f"allocation for {params.channel_id} does not sum to capacity"
                )
            total_capacity += params.capacity_sat

        if total_capacity > funding_sat:
            raise LightningError(
                f"channel capacities {total_capacity} exceed funding {funding_sat}"
            )

        channels: List[PaymentChannel] = []
        for params, local, remote in allocations:
            ch = PaymentChannel(params)
            ch.open(local, remote)
            channels.append(ch)
        return channels
