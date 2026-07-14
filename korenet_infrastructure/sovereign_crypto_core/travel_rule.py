"""Enhancement #32 — Travel-rule message pack (FATF Recommendation 16).

Builds and validates the originator / beneficiary VASP information that must
accompany a transfer at or above the travel-rule threshold, with replay
protection on submission.

Fail-closed:
* a transfer at/above threshold missing either party's VASP information is
  rejected;
* a duplicate ``message_id`` (or reused UETR) on submit is rejected as a replay;
* below-threshold transfers report ``required=False`` but still validate any
  supplied party data for structural correctness.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, Optional

from .errors import SovereignCoreError


class TravelRuleError(SovereignCoreError):
    code = "TRAVEL_RULE_ERROR"
    category = "compliance"


@dataclass(frozen=True)
class VaspInfo:
    vasp_id: str
    name: str
    jurisdiction: str

    def __post_init__(self) -> None:
        if not self.vasp_id or not self.name or not self.jurisdiction:
            raise TravelRuleError("vasp_id, name and jurisdiction are required")


@dataclass(frozen=True)
class Party:
    name: str
    account: str
    vasp: VaspInfo

    def __post_init__(self) -> None:
        if not self.name or not self.account:
            raise TravelRuleError("party name and account are required")


@dataclass(frozen=True)
class TravelRuleMessage:
    message_id: str
    uetr: str
    originator: Party
    beneficiary: Party
    amount_minor: int
    currency: str
    created_at_epoch: int

    def __post_init__(self) -> None:
        if not self.message_id or not self.uetr:
            raise TravelRuleError("message_id and uetr are required")
        if self.amount_minor <= 0:
            raise TravelRuleError("amount_minor must be positive")
        if not self.currency:
            raise TravelRuleError("currency is required")


@dataclass(frozen=True)
class TravelRuleVerdict:
    message_id: str
    required: bool
    valid: bool
    reason: str


class TravelRulePolicy:
    def __init__(self, threshold_minor: int) -> None:
        if threshold_minor <= 0:
            raise TravelRuleError("threshold_minor must be positive")
        self._threshold = threshold_minor

    def requires_travel_rule(self, amount_minor: int) -> bool:
        return amount_minor >= self._threshold

    def validate(self, message: TravelRuleMessage) -> TravelRuleVerdict:
        required = self.requires_travel_rule(message.amount_minor)
        # VaspInfo/Party construction already enforces field presence; a fully
        # constructed message therefore carries complete party + VASP data.
        # The remaining rule: same VASP on both legs is not, by itself, invalid,
        # but originator and beneficiary accounts must differ.
        if message.originator.account == message.beneficiary.account:
            return TravelRuleVerdict(
                message.message_id,
                required,
                False,
                "originator and beneficiary accounts must differ",
            )
        return TravelRuleVerdict(
            message.message_id,
            required,
            True,
            "travel-rule data complete" if required else "below threshold",
        )


class TravelRuleRegistry:
    """Records submitted travel-rule messages with replay protection."""

    def __init__(self, policy: TravelRulePolicy) -> None:
        self._policy = policy
        self._lock = threading.RLock()
        self._by_id: Dict[str, TravelRuleMessage] = {}
        self._seen_uetr: set[str] = set()

    def submit(self, message: TravelRuleMessage) -> TravelRuleVerdict:
        verdict = self._policy.validate(message)
        if not verdict.valid:
            raise TravelRuleError(
                f"invalid travel-rule message: {verdict.reason}"
            )
        with self._lock:
            if message.message_id in self._by_id:
                raise TravelRuleError(
                    f"replay: message_id already submitted: {message.message_id}"
                )
            if message.uetr in self._seen_uetr:
                raise TravelRuleError(
                    f"replay: uetr already submitted: {message.uetr}"
                )
            self._by_id[message.message_id] = message
            self._seen_uetr.add(message.uetr)
        return verdict

    def get(self, message_id: str) -> Optional[TravelRuleMessage]:
        with self._lock:
            return self._by_id.get(message_id)
