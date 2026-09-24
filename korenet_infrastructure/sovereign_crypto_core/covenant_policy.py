"""Enhancement #18 — BTC covenant-ready spend policy.

Composable spend-covenant templates that constrain *how* a UTXO may be spent:
an unvaulting delay, a destination allowlist, a per-spend value cap, and a
minimum-confirmation requirement. A proposed spend must satisfy every
constraint present on the covenant (logical AND).

Fail-closed:
* an unknown covenant id is denied;
* a covenant with no constraints is rejected at registration (a covenant that
  restricts nothing is a mis-configuration, not a permit);
* any single failing constraint denies the spend.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional

from .errors import SovereignCoreError


class CovenantError(SovereignCoreError):
    code = "BTC_COVENANT_ERROR"
    category = "compliance"


@dataclass(frozen=True)
class CovenantTemplate:
    covenant_id: str
    created_at_epoch: int
    unvault_delay_seconds: Optional[int] = None
    address_allowlist: Optional[FrozenSet[str]] = None
    value_cap_sat: Optional[int] = None
    min_confirmations: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.covenant_id:
            raise CovenantError("covenant_id is required")
        if self.created_at_epoch < 0:
            raise CovenantError("created_at_epoch must be non-negative")
        if self.unvault_delay_seconds is not None and self.unvault_delay_seconds < 0:
            raise CovenantError("unvault_delay_seconds must be non-negative")
        if self.value_cap_sat is not None and self.value_cap_sat <= 0:
            raise CovenantError("value_cap_sat must be positive when set")
        if self.min_confirmations is not None and self.min_confirmations < 0:
            raise CovenantError("min_confirmations must be non-negative")
        if self.address_allowlist is not None and not self.address_allowlist:
            raise CovenantError("address_allowlist must be non-empty when set")
        if not any(
            c is not None
            for c in (
                self.unvault_delay_seconds,
                self.address_allowlist,
                self.value_cap_sat,
                self.min_confirmations,
            )
        ):
            raise CovenantError(
                "covenant must declare at least one constraint (fail-closed)"
            )


@dataclass(frozen=True)
class SpendProposal:
    destination: str
    amount_sat: int
    requested_at_epoch: int
    confirmations: int

    def __post_init__(self) -> None:
        if not self.destination:
            raise CovenantError("destination is required")
        if self.amount_sat <= 0:
            raise CovenantError("amount_sat must be positive")
        if self.requested_at_epoch < 0:
            raise CovenantError("requested_at_epoch must be non-negative")
        if self.confirmations < 0:
            raise CovenantError("confirmations must be non-negative")


@dataclass(frozen=True)
class CovenantDecision:
    covenant_id: str
    allowed: bool
    reasons: List[str] = field(default_factory=list)


class CovenantPolicy:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._templates: Dict[str, CovenantTemplate] = {}

    def register(self, template: CovenantTemplate) -> None:
        with self._lock:
            if template.covenant_id in self._templates:
                raise CovenantError(
                    f"covenant already registered: {template.covenant_id}"
                )
            self._templates[template.covenant_id] = template

    def evaluate(
        self, covenant_id: str, proposal: SpendProposal, *, now_epoch: int
    ) -> CovenantDecision:
        with self._lock:
            template = self._templates.get(covenant_id)
        if template is None:
            return CovenantDecision(
                covenant_id=covenant_id,
                allowed=False,
                reasons=["unknown covenant (fail-closed)"],
            )

        reasons: List[str] = []

        if template.unvault_delay_seconds is not None:
            unlock_at = template.created_at_epoch + template.unvault_delay_seconds
            if now_epoch < unlock_at:
                reasons.append(
                    f"unvault delay not elapsed (now {now_epoch} < unlock {unlock_at})"
                )

        if template.address_allowlist is not None:
            if proposal.destination not in template.address_allowlist:
                reasons.append("destination not in covenant allowlist")

        if template.value_cap_sat is not None:
            if proposal.amount_sat > template.value_cap_sat:
                reasons.append(
                    f"amount {proposal.amount_sat} exceeds value cap "
                    f"{template.value_cap_sat}"
                )

        if template.min_confirmations is not None:
            if proposal.confirmations < template.min_confirmations:
                reasons.append(
                    f"confirmations {proposal.confirmations} below required "
                    f"{template.min_confirmations}"
                )

        allowed = not reasons
        return CovenantDecision(
            covenant_id=covenant_id,
            allowed=allowed,
            reasons=reasons if reasons else ["all constraints satisfied"],
        )
