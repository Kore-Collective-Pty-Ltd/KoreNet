"""Normalise a bank's own API response into the ICI statement shape.

The upstream JSON is carried through untouched as ``upstreamPayload`` so the
original is always recoverable and hashable. Nothing here invents a value:

  * direction comes from the bank's own ``type`` field; an unrecognised value
    raises rather than defaulting to credit or debit,
  * amounts are kept as exact strings taken from the response text,
  * Investec's transaction feed carries no bank-assigned reference per entry,
    so ``accountServicerReference`` stays absent rather than being synthesised,
  * ``statementReference`` is explicitly a COLLECTION id (source, account and
    window) - it is not, and must not be read as, a bank statement number.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

BANK_NAME = "Investec Bank Limited"
BANK_SWIFT = "IVESZAJJ"

_DIRECTION = {
    "CREDIT": "CRDT",
    "CRDT": "CRDT",
    "DEBIT": "DBIT",
    "DBIT": "DBIT",
}


class NormalisationError(ValueError):
    """Raised when a bank response cannot be normalised without guessing."""


def _amount_text(value: Any) -> str:
    """Exact decimal string. A float would already have lost precision."""
    if value is None:
        raise NormalisationError("transaction has no amount")
    if isinstance(value, bool):
        raise NormalisationError(f"transaction amount is not numeric: {value!r}")
    if isinstance(value, float):
        return f"{value:.2f}"
    text = str(value).strip().replace(",", "")
    if not text:
        raise NormalisationError("transaction has an empty amount")
    return text


def normalise_investec_transactions(
    account_id: str,
    currency: str,
    from_date: str,
    to_date: str,
    transactions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build the normalised bank-api statement payload for one account/window."""
    if not account_id:
        raise NormalisationError("account_id is required")

    entries: List[Dict[str, Any]] = []
    for i, t in enumerate(transactions, start=1):
        raw_type = str(t.get("type") or "").strip().upper()
        direction = _DIRECTION.get(raw_type)
        if direction is None:
            raise NormalisationError(
                f"transaction {i}: unrecognised type {raw_type!r}; "
                "direction must never be guessed"
            )
        entries.append(
            {
                "creditDebit": direction,
                "amount": _amount_text(t.get("amount")),
                "currency": currency,
                "valueDate": t.get("valueDate") or None,
                "entryDate": t.get("postingDate") or None,
                "transactionType": t.get("transactionType") or None,
                "narrative": t.get("description") or None,
                # Investec's feed carries no per-transaction bank reference.
                "accountServicerReference": None,
                "accountOwnerReference": None,
            }
        )

    return {
        "source": "investec",
        "bankName": BANK_NAME,
        "swift": BANK_SWIFT,
        "account": account_id,
        "currency": currency,
        # A collection id, not a bank statement number.
        "statementReference": f"investec-api:{account_id}:{from_date}:{to_date}",
        "entries": entries,
        # Canonical payment_truth EvidenceClass provenance (values pinned to
        # services/shared/payment_truth.py EvidenceClass). A bank-API account
        # statement is booking evidence on the serviced account —
        # destination_posting at most. It is NEVER beneficiary_credit or
        # end_to_end: the collector holds no registered instruction, and ICI
        # re-derives the label authoritatively at ingest.
        "canonicalEvidenceClass": "destination_posting",
        "beneficiaryCreditClaimed": False,
        "upstreamPayload": json.dumps(
            {"accountId": account_id, "transactions": transactions},
            sort_keys=True,
            separators=(",", ":"),
        ),
    }
