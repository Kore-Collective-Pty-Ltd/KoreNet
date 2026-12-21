"""Enhancement #9 — Trust-minimized bridge framework.

Replaces ad-hoc bridge logic with a unified security model applied to every
lane: proof verification, per-window rate limits, replay protection (delegated
to the cross-chain message bus), destination allowlists, emergency halts, plus
bridge-risk scoring with automatic lane quarantine.

Fail-closed order of checks (any failure blocks the transfer):
  1. global emergency halt
  2. lane exists and is ACTIVE (not quarantined/halted)
  3. destination is on the lane allowlist
  4. rate limit for the current window not exceeded
  5. cross-chain message accepted (not expired, not a replay)
  6. proof verifies via the injected verifier
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, FrozenSet, List

from .cross_chain_message import CrossChainMessage, CrossChainMessageBus
from .errors import SovereignCoreError


class BridgeError(SovereignCoreError):
    code = "BRIDGE_ERROR"
    category = "settlement"


class LaneStatus(str, Enum):
    ACTIVE = "ACTIVE"
    QUARANTINED = "QUARANTINED"
    HALTED = "HALTED"


@dataclass(frozen=True)
class BridgeLane:
    lane_id: str
    source_domain: str
    dest_domain: str
    dest_allowlist: FrozenSet[str]
    rate_limit_per_window: int
    window_seconds: int

    def __post_init__(self) -> None:
        if self.rate_limit_per_window <= 0:
            raise BridgeError("rate_limit_per_window must be positive")
        if self.window_seconds <= 0:
            raise BridgeError("window_seconds must be positive")


@dataclass
class _LaneState:
    status: LaneStatus = LaneStatus.ACTIVE
    risk_score: int = 0
    window_start: int = 0
    window_count: int = 0


# ProofVerifier: (message) -> bool. Injected — never a fabricated success.
ProofVerifier = Callable[[CrossChainMessage], bool]


class TrustMinimizedBridge:
    def __init__(
        self,
        bus: CrossChainMessageBus,
        proof_verifier: ProofVerifier,
        *,
        quarantine_threshold: int = 3,
    ) -> None:
        if proof_verifier is None:
            raise BridgeError("a proof_verifier must be injected (fail-closed)")
        self._bus = bus
        self._verify = proof_verifier
        self._quarantine_threshold = quarantine_threshold
        self._lock = threading.RLock()
        self._lanes: Dict[str, BridgeLane] = {}
        self._state: Dict[str, _LaneState] = {}
        self.emergency_halt = False

    def register_lane(self, lane: BridgeLane) -> None:
        with self._lock:
            self._lanes[lane.lane_id] = lane
            self._state.setdefault(lane.lane_id, _LaneState())

    def quarantine(self, lane_id: str, reason: str = "manual") -> None:
        with self._lock:
            self._state_for(lane_id).status = LaneStatus.QUARANTINED

    def lane_status(self, lane_id: str) -> LaneStatus:
        with self._lock:
            return self._state_for(lane_id).status

    def risk_score(self, lane_id: str) -> int:
        with self._lock:
            return self._state_for(lane_id).risk_score

    def transfer(
        self,
        lane_id: str,
        message: CrossChainMessage,
        *,
        destination: str,
        now_epoch: int,
    ) -> Dict[str, object]:
        with self._lock:
            if self.emergency_halt:
                raise BridgeError("bridge emergency halt is armed — all lanes blocked")
            lane = self._lanes.get(lane_id)
            if lane is None:
                raise BridgeError(f"unknown lane '{lane_id}'")
            state = self._state_for(lane_id)
            if state.status != LaneStatus.ACTIVE:
                raise BridgeError(
                    f"lane '{lane_id}' is {state.status.value}; transfer blocked"
                )
            if destination not in lane.dest_allowlist:
                self._record_failure(lane_id)
                raise BridgeError(
                    f"destination '{destination}' not on allowlist for lane "
                    f"'{lane_id}'"
                )
            self._enforce_rate_limit(lane, state, now_epoch)

            # replay + expiry via the canonical bus (raises on violation)
            try:
                self._bus.accept(message, now_epoch=now_epoch)
            except Exception:
                self._record_failure(lane_id)
                raise

            if not self._verify(message):
                self._record_failure(lane_id)
                raise BridgeError(
                    f"proof verification failed for message "
                    f"{message.message_id} on lane '{lane_id}'"
                )

            state.window_count += 1
            return {
                "laneId": lane_id,
                "messageId": message.message_id,
                "destination": destination,
                "status": "ACCEPTED",
                "riskScore": state.risk_score,
            }

    # ── internals ───────────────────────────────────────────────────────
    def _state_for(self, lane_id: str) -> _LaneState:
        state = self._state.get(lane_id)
        if state is None:
            raise BridgeError(f"unknown lane '{lane_id}'")
        return state

    def _enforce_rate_limit(
        self, lane: BridgeLane, state: _LaneState, now_epoch: int
    ) -> None:
        if now_epoch - state.window_start >= lane.window_seconds:
            state.window_start = now_epoch
            state.window_count = 0
        if state.window_count >= lane.rate_limit_per_window:
            self._record_failure(lane.lane_id)
            raise BridgeError(
                f"rate limit exceeded on lane '{lane.lane_id}' "
                f"({lane.rate_limit_per_window}/{lane.window_seconds}s)"
            )

    def _record_failure(self, lane_id: str) -> None:
        state = self._state_for(lane_id)
        state.risk_score += 1
        if state.risk_score >= self._quarantine_threshold:
            state.status = LaneStatus.QUARANTINED
