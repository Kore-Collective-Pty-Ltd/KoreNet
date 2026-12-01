"""Five-layer L.I.F.E. append-only ledger for the bridge.

Layers (authoritative, append-only): Rail, Core, GL, Nostro, Vault Mirror.

Every value-bearing settlement posts a balanced debit+credit pair into each of
the five layers. The batch is hash-chained and committed as a single
append-only event (all-or-nothing) into the production audit-trail event store
(``persist_event`` - PostgreSQL, with the AGENTS.md dev-volatile fallback when
``KORENET_SQL_CONNECTION_STRING`` is unset). Reversals are *compensating
entries*, never mutations.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import List, Tuple

from korenet_infrastructure.api.business_module_base import persist_event, utc_now

from .models import BridgeError, BridgeErrorCode, BridgeRequest, LedgerEntry

LAYERS: Tuple[str, ...] = ("RAIL", "CORE", "GL", "NOSTRO", "VAULT_MIRROR")

_LEDGER_MODULE = "life-bridge-ledger"


@dataclass
class LedgerPosting:
    transfer_id: str
    entries: List[LedgerEntry]
    merkle_root: str
    event_id: str
    source_account: str
    dest_account: str
    amount: Decimal
    currency: str
    compensating: bool = False


def _entry_hash(
    *,
    layer: str,
    entry_id: str,
    transfer_id: str,
    account: str,
    direction: str,
    amount: Decimal,
    currency: str,
    sequence: int,
    previous_hash: str,
) -> str:
    payload = "|".join(
        [
            layer,
            entry_id,
            transfer_id,
            account,
            direction,
            f"{amount:f}",
            currency,
            str(sequence),
            previous_hash or "",
        ]
    )
    return "0x" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _merkle_root(leaf_hashes: List[str]) -> str:
    if not leaf_hashes:
        return "0x" + hashlib.sha256(b"").hexdigest()
    level = [bytes.fromhex(h[2:]) for h in leaf_hashes]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])  # duplicate last for odd count
        nxt: List[bytes] = []
        for i in range(0, len(level), 2):
            nxt.append(hashlib.sha256(level[i] + level[i + 1]).digest())
        level = nxt
    return "0x" + level[0].hex()


class LifeLedger:
    """Real, append-only five-layer ledger writer."""

    def _build_batch(
        self,
        *,
        transfer_id: str,
        source_account: str,
        dest_account: str,
        amount: Decimal,
        currency: str,
        compensating: bool,
    ) -> List[LedgerEntry]:
        entries: List[LedgerEntry] = []
        previous_hash = ""
        sequence = 0
        ts = utc_now()
        for layer in LAYERS:
            # Compensation swaps debit/credit so net effect reverses the original.
            debit_acct = dest_account if compensating else source_account
            credit_acct = source_account if compensating else dest_account
            for direction, account in (("DEBIT", debit_acct), ("CREDIT", credit_acct)):
                entry_id = f"LE-{uuid.uuid4().hex[:14].upper()}"
                ehash = _entry_hash(
                    layer=layer,
                    entry_id=entry_id,
                    transfer_id=transfer_id,
                    account=account,
                    direction=direction,
                    amount=amount,
                    currency=currency,
                    sequence=sequence,
                    previous_hash=previous_hash,
                )
                entries.append(
                    LedgerEntry(
                        layer=layer,
                        entry_id=entry_id,
                        transfer_id=transfer_id,
                        account=account,
                        direction=direction,
                        amount=amount,
                        currency=currency,
                        sequence=sequence,
                        previous_hash=previous_hash or None,
                        entry_hash=ehash,
                        timestamp=ts,
                        compensating=compensating,
                    )
                )
                previous_hash = ehash
                sequence += 1
        return entries

    @staticmethod
    def assert_balanced(entries: List[LedgerEntry]) -> None:
        """Each layer must net to zero (sum of debits == sum of credits)."""
        for layer in LAYERS:
            debit = sum(
                (
                    e.amount
                    for e in entries
                    if e.layer == layer and e.direction == "DEBIT"
                ),
                Decimal("0"),
            )
            credit = sum(
                (
                    e.amount
                    for e in entries
                    if e.layer == layer and e.direction == "CREDIT"
                ),
                Decimal("0"),
            )
            if debit != credit:
                raise BridgeError(
                    BridgeErrorCode.LEDGER_IMBALANCE,
                    f"Ledger layer {layer} imbalance: debit={debit} credit={credit}.",
                    http_status=500,
                    context={"layer": layer},
                )

    def post_settlement(
        self,
        request: BridgeRequest,
        *,
        source_account: str,
        dest_account: str,
        amount: Decimal,
        currency: str,
    ) -> LedgerPosting:
        """Atomically post a balanced 5-layer settlement. All-or-nothing."""
        entries = self._build_batch(
            transfer_id=request.transfer_id,
            source_account=source_account,
            dest_account=dest_account,
            amount=amount,
            currency=currency,
            compensating=False,
        )
        self.assert_balanced(entries)
        merkle_root = _merkle_root([e.entry_hash for e in entries])
        try:
            event_id = persist_event(
                _LEDGER_MODULE,
                "LEDGER_POSTING",
                request.transfer_id,
                {
                    "transferId": request.transfer_id,
                    "koreId": request.kore_id,
                    "merkleRoot": merkle_root,
                    "currency": currency,
                    "amount": f"{amount:f}",
                    "entries": [e.to_dict() for e in entries],
                },
            )
        except Exception as exc:  # noqa: BLE001 - fail-closed on commit failure
            raise BridgeError(
                BridgeErrorCode.LEDGER_COMMIT_FAILED,
                f"Five-layer ledger commit failed: {exc}",
                http_status=500,
                context={"transferId": request.transfer_id},
            ) from exc
        return LedgerPosting(
            transfer_id=request.transfer_id,
            entries=entries,
            merkle_root=merkle_root,
            event_id=event_id,
            source_account=source_account,
            dest_account=dest_account,
            amount=amount,
            currency=currency,
        )

    def compensate(
        self, request: BridgeRequest, posting: LedgerPosting, reason: str
    ) -> LedgerPosting:
        """Post reversing (compensating) entries. Never mutates the original."""
        entries = self._build_batch(
            transfer_id=request.transfer_id,
            source_account=posting.source_account,
            dest_account=posting.dest_account,
            amount=posting.amount,
            currency=posting.currency,
            compensating=True,
        )
        self.assert_balanced(entries)
        merkle_root = _merkle_root([e.entry_hash for e in entries])
        event_id = persist_event(
            _LEDGER_MODULE,
            "LEDGER_COMPENSATION",
            request.transfer_id,
            {
                "transferId": request.transfer_id,
                "reverses": posting.event_id,
                "reason": reason,
                "merkleRoot": merkle_root,
                "entries": [e.to_dict() for e in entries],
            },
        )
        return LedgerPosting(
            transfer_id=request.transfer_id,
            entries=entries,
            merkle_root=merkle_root,
            event_id=event_id,
            source_account=posting.source_account,
            dest_account=posting.dest_account,
            amount=posting.amount,
            currency=posting.currency,
            compensating=True,
        )
