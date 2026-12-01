"""Multilateral netting engine for KoreNet (Genesis Block 07, E085).

Reduces a set of bilateral gross obligations to minimal net positions so that
settlement moves the least possible value across rails/corridors. Given a list of
(debtor, creditor, amount) obligations, the engine computes each party's net
balance (credits - debits) and produces a minimal set of net transfers from
net-debtors to net-creditors using a deterministic greedy match.

Conservation is guaranteed: the sum of all net positions is zero and the produced
transfers exactly clear every net position (asserted, fail-closed).

Pure standard library, exact ``Decimal`` money, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

# Canonical payment-truth posture: netting produces PROPOSED net transfers
# only — it never dispatches or settles. Every emitted transfer/result
# therefore carries canonicalEvidenceClass=None with an explicit truth note;
# a netted instruction is never rail-settlement, destination-posting, or
# beneficiary-credit evidence.
try:
    import truth_wiring as _tw  # noqa: F401  (canonical vocabulary, optional)
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]  # noqa: F401
    except ImportError:
        _tw = None

_NETTING_TRUTH_NOTE = (
    "netted transfer proposal — internal computation only; not "
    "rail-settlement, destination-posting, or beneficiary-credit evidence"
)

__all__ = [
    "NettingError",
    "Obligation",
    "NetTransfer",
    "NettingResult",
    "NettingEngine",
]


class NettingError(Exception):
    """Raised on any netting rule violation. Fail-closed."""


@dataclass(frozen=True)
class Obligation:
    """A gross bilateral obligation: ``debtor`` owes ``creditor`` ``amount``."""

    debtor: str
    creditor: str
    amount: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "debtor": self.debtor,
            "creditor": self.creditor,
            "amount": str(self.amount),
        }


@dataclass(frozen=True)
class NetTransfer:
    """A single netted transfer from a net-debtor to a net-creditor."""

    payer: str
    payee: str
    amount: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "payer": self.payer,
            "payee": self.payee,
            "amount": str(self.amount),
            "canonicalEvidenceClass": None,
            "truthNote": _NETTING_TRUTH_NOTE,
        }


@dataclass(frozen=True)
class NettingResult:
    """The outcome of a netting cycle."""

    id: str
    net_positions: Dict[str, Decimal]
    transfers: Sequence[NetTransfer]
    gross_total: Decimal
    net_total: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "net_positions": {k: str(v) for k, v in self.net_positions.items()},
            "transfers": [t.as_dict() for t in self.transfers],
            "gross_total": str(self.gross_total),
            "net_total": str(self.net_total),
            "compression_ratio": (
                str((self.net_total / self.gross_total).quantize(Decimal("0.0001")))
                if self.gross_total > 0
                else "0"
            ),
            "canonicalEvidenceClass": None,
            "truthNote": _NETTING_TRUTH_NOTE,
        }


class NettingEngine:
    """Deterministic multilateral netting of bilateral obligations."""

    def __init__(
        self,
        *,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def net(self, obligations: Sequence[Obligation]) -> NettingResult:
        if not obligations:
            raise NettingError("at least one obligation required")

        positions: Dict[str, Decimal] = {}
        gross_total = Decimal(0)
        for ob in obligations:
            koreid.validate(ob.debtor)
            koreid.validate(ob.creditor)
            if ob.debtor == ob.creditor:
                raise NettingError("debtor and creditor must differ")
            amt = Decimal(str(ob.amount))
            if amt <= 0:
                raise NettingError("obligation amount must be positive")
            positions[ob.debtor] = positions.get(ob.debtor, Decimal(0)) - amt
            positions[ob.creditor] = positions.get(ob.creditor, Decimal(0)) + amt
            gross_total += amt

        # Conservation of value across the obligation set.
        if sum(positions.values(), Decimal(0)) != Decimal(0):
            raise NettingError("net positions do not sum to zero")

        # Deterministic greedy settlement: sorted debtors -> sorted creditors.
        debtors: List[Tuple[str, Decimal]] = sorted(
            ((p, -v) for p, v in positions.items() if v < 0), key=lambda x: x[0]
        )
        creditors: List[Tuple[str, Decimal]] = sorted(
            ((p, v) for p, v in positions.items() if v > 0), key=lambda x: x[0]
        )
        transfers: List[NetTransfer] = []
        i = j = 0
        d = list(debtors)
        c = list(creditors)
        while i < len(d) and j < len(c):
            debtor, owe = d[i]
            creditor, due = c[j]
            move = min(owe, due)
            if move > 0:
                transfers.append(NetTransfer(payer=debtor, payee=creditor, amount=move))
            owe -= move
            due -= move
            d[i] = (debtor, owe)
            c[j] = (creditor, due)
            if owe == 0:
                i += 1
            if due == 0:
                j += 1

        net_total = sum((t.amount for t in transfers), Decimal(0))

        # Fail-closed: the produced transfers must exactly clear every position.
        cleared: Dict[str, Decimal] = {}
        for t in transfers:
            cleared[t.payer] = cleared.get(t.payer, Decimal(0)) - t.amount
            cleared[t.payee] = cleared.get(t.payee, Decimal(0)) + t.amount
        for party, pos in positions.items():
            if cleared.get(party, Decimal(0)) != pos:
                raise NettingError(
                    f"netting integrity failure for {party}: "
                    f"{cleared.get(party, Decimal(0))} != {pos}"
                )

        kid = koreid.mint(
            "NETSET",
            "SETTLE",
            {
                "gross": str(gross_total),
                "net": str(net_total),
                "transfers": [t.as_dict() for t in transfers],
            },
        )
        result = NettingResult(
            id=kid,
            net_positions=positions,
            transfers=transfers,
            gross_total=gross_total,
            net_total=net_total,
        )
        self._emit("netting.cycle", result.as_dict())
        return result
