"""Enhancement #25 — No-Bypass Transaction Gate.

Structurally blocks any settlement/payout that did not traverse Clearing and
governance. The gate is consulted by the orchestrator immediately before the
settlement leg: a movement can only settle if its clearing instruction exists,
is owned by the same correlation id + UETR, and is in the ``CLEARED`` state
(i.e. it passed policy validation and funding checks). Direct execution paths
that never created a clearing instruction therefore cannot settle — fail closed.
"""

from __future__ import annotations

from typing import Callable, Optional

from .errors import NoBypassViolation


class NoBypassTransactionGate:
    def __init__(self, clearing_state_lookup: Callable[[str], Optional[str]],
                 clearing_owner_lookup: Callable[[str], Optional[tuple]]) -> None:
        """
        Parameters
        ----------
        clearing_state_lookup:
            ``clearing_id -> state_name`` (or None if unknown).
        clearing_owner_lookup:
            ``clearing_id -> (correlation_id, uetr)`` (or None if unknown).
        """
        self._state_of = clearing_state_lookup
        self._owner_of = clearing_owner_lookup

    def assert_cleared(self, *, clearing_id: str, correlation_id: str, uetr: str,
                       required_state: str = "CLEARED") -> None:
        if not clearing_id:
            raise NoBypassViolation(
                "settlement attempted with no clearing reference — every flow "
                "must traverse the Clearing Control account"
            )
        state = self._state_of(clearing_id)
        if state is None:
            raise NoBypassViolation(
                f"clearing reference '{clearing_id}' is unknown; refusing to settle"
            )
        owner = self._owner_of(clearing_id)
        if owner is None or owner[0] != correlation_id or owner[1] != uetr:
            raise NoBypassViolation(
                f"clearing reference '{clearing_id}' does not belong to "
                f"correlation/UETR pair; possible bypass or replay"
            )
        if state != required_state:
            raise NoBypassViolation(
                f"clearing reference '{clearing_id}' is in state '{state}', "
                f"required '{required_state}' before settlement"
            )
