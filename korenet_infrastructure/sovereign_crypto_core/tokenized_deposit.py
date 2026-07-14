"""Enhancement #21 — Tokenized deposit engine.

Tokenized commercial-bank deposits are *issuer-specific* liabilities: a token
issued by bank A is not fungible with a token issued by bank B. Intra-issuer
transfers move balances directly; cross-issuer movement is NOT a token move —
it must be expressed as a pair of settlement legs (burn on the source issuer,
mint on the destination issuer) that a par-settlement rail executes.

Fail-closed:
* cross-issuer direct transfer is refused (must go through settlement legs);
* currency mismatch is refused;
* insufficient balance is refused;
* non-positive amounts are refused.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .errors import SovereignCoreError


class TokenizedDepositError(SovereignCoreError):
    code = "TOKENIZED_DEPOSIT_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class SettlementLegSpec:
    kind: str  # "BURN" | "MINT"
    issuer_id: str
    account: str
    amount_minor: int
    currency: str


def _key(issuer_id: str, account: str, currency: str) -> Tuple[str, str, str]:
    return (issuer_id, account, currency)


class TokenizedDepositLedger:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._balances: Dict[Tuple[str, str, str], int] = {}

    def balance(self, issuer_id: str, account: str, currency: str) -> int:
        with self._lock:
            return self._balances.get(_key(issuer_id, account, currency), 0)

    def mint(
        self, issuer_id: str, account: str, amount_minor: int, currency: str
    ) -> None:
        with self._lock:
            self._require_positive(amount_minor)
            self._require_ids(issuer_id, account, currency)
            k = _key(issuer_id, account, currency)
            self._balances[k] = self._balances.get(k, 0) + amount_minor

    def burn(
        self, issuer_id: str, account: str, amount_minor: int, currency: str
    ) -> None:
        with self._lock:
            self._require_positive(amount_minor)
            k = _key(issuer_id, account, currency)
            bal = self._balances.get(k, 0)
            if amount_minor > bal:
                raise TokenizedDepositError("burn amount exceeds balance")
            self._balances[k] = bal - amount_minor

    def transfer_same_issuer(
        self,
        issuer_id: str,
        from_account: str,
        to_account: str,
        amount_minor: int,
        currency: str,
    ) -> None:
        with self._lock:
            self._require_positive(amount_minor)
            if from_account == to_account:
                raise TokenizedDepositError("from and to accounts must differ")
            src = _key(issuer_id, from_account, currency)
            bal = self._balances.get(src, 0)
            if amount_minor > bal:
                raise TokenizedDepositError("insufficient balance for transfer")
            dst = _key(issuer_id, to_account, currency)
            self._balances[src] = bal - amount_minor
            self._balances[dst] = self._balances.get(dst, 0) + amount_minor

    def build_cross_issuer_settlement(
        self,
        source_issuer: str,
        source_account: str,
        dest_issuer: str,
        dest_account: str,
        amount_minor: int,
        currency: str,
    ) -> List[SettlementLegSpec]:
        """Cross-issuer movement -> burn on source, mint on destination.

        This does NOT mutate balances; it returns the leg specification that a
        par-settlement rail must execute atomically (e.g. via the DvP/PvP
        engine). Direct cross-issuer token transfer is never permitted.
        """
        with self._lock:
            self._require_positive(amount_minor)
            if source_issuer == dest_issuer:
                raise TokenizedDepositError(
                    "same-issuer movement must use transfer_same_issuer"
                )
            src = _key(source_issuer, source_account, currency)
            if amount_minor > self._balances.get(src, 0):
                raise TokenizedDepositError("insufficient balance at source issuer")
            return [
                SettlementLegSpec(
                    kind="BURN",
                    issuer_id=source_issuer,
                    account=source_account,
                    amount_minor=amount_minor,
                    currency=currency,
                ),
                SettlementLegSpec(
                    kind="MINT",
                    issuer_id=dest_issuer,
                    account=dest_account,
                    amount_minor=amount_minor,
                    currency=currency,
                ),
            ]

    @staticmethod
    def _require_positive(amount_minor: int) -> None:
        if amount_minor <= 0:
            raise TokenizedDepositError("amount_minor must be positive")

    @staticmethod
    def _require_ids(issuer_id: str, account: str, currency: str) -> None:
        if not issuer_id or not account or not currency:
            raise TokenizedDepositError(
                "issuer_id, account and currency are all required"
            )
