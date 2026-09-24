"""
Bridge: an authenticated bank callback becomes a ledger posting, or nothing.

``bank_node`` decides whether a callback is authentic. ``bank_posting_adapter``
decides whether a posting may touch the core ledger. Neither knows about the
other, which is deliberate — authentication and accounting fail for different
reasons and should be reasoned about separately. This module is the only place
they meet.

It exists mainly to make one rule structural: a callback that was not accepted
cannot post. The adapter already refuses unverified evidence, but relying on a
caller to construct ``PostingEvidence`` honestly puts the guarantee in the
caller's hands. Here the evidence is derived from the node's own outcome, so
``signature_verified`` cannot be set by anyone who did not pass the node.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Mapping, Optional, Sequence

from korenet_infrastructure.banking_rails.bank_posting_adapter import (
    BankPostingAdapter,
    BankPostingError,
    EvidenceKind,
    PostingEntry,
    PostingEvidence,
    PostingResult,
)


class CallbackBridgeError(RuntimeError):
    """Raised when an authentic callback still cannot become a posting."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class BridgeOutcome:
    """What the bridge did. ``posted`` is None when nothing reached the ledger."""

    accepted: bool
    reason: str = ""
    posted: Optional[PostingResult] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"accepted": self.accepted}
        if self.reason:
            payload["reason"] = self.reason
        if self.posted is not None:
            payload["posting"] = self.posted.to_dict()
        return payload


def _require(payload: Mapping[str, Any], key: str) -> Any:
    value = payload.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise CallbackBridgeError(
            "CALLBACK_FIELD_MISSING",
            f"callback payload has no {key!r}; refusing to infer it",
        )
    return value


def _entries_from(payload: Mapping[str, Any]) -> List[PostingEntry]:
    raw = payload.get("entries")
    if not isinstance(raw, list) or not raw:
        raise CallbackBridgeError(
            "CALLBACK_ENTRIES_MISSING",
            "callback carries no entries; an empty posting is not a posting",
        )
    entries: List[PostingEntry] = []
    for index, item in enumerate(raw):
        if not isinstance(item, Mapping):
            raise CallbackBridgeError(
                "CALLBACK_ENTRY_SHAPE", f"entry {index} is not an object"
            )
        direction = str(item.get("direction", "")).upper()
        if direction not in ("CREDIT", "DEBIT"):
            raise CallbackBridgeError(
                "CALLBACK_ENTRY_DIRECTION",
                f"entry {index} direction must be CREDIT or DEBIT, got "
                f"{direction!r}; a missing direction must not default to credit",
            )
        try:
            # str() first: a JSON float has already lost exactness, and accepting
            # one here would hide that behind a Decimal.
            amount = Decimal(str(_require(item, "amount")))
        except (InvalidOperation, ValueError) as exc:
            raise CallbackBridgeError(
                "CALLBACK_ENTRY_AMOUNT", f"entry {index} amount is not a number: {exc}"
            ) from exc
        entries.append(
            PostingEntry(
                entry_ref=str(_require(item, "entryRef")),
                amount=amount,
                is_credit=direction == "CREDIT",
                value_date=str(_require(item, "valueDate")),
                counterparty=str(item.get("counterparty", "")),
                remittance=str(item.get("remittance", "")),
            )
        )
    return entries


def _optional_money(payload: Mapping[str, Any], key: str) -> Optional[Decimal]:
    value = payload.get(key)
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise CallbackBridgeError(
            "CALLBACK_BALANCE_INVALID", f"{key} is not a number: {exc}"
        ) from exc


def bridge_callback(
    outcome: Any,
    body: bytes,
    adapter: BankPostingAdapter,
) -> BridgeOutcome:
    """Turn an accepted callback into a posting.

    ``outcome`` is the node's ``CallbackOutcome``. It is the only thing that can
    authorise a posting here; a caller cannot assert verification themselves.
    """
    if not getattr(outcome, "accepted", False):
        return BridgeOutcome(
            accepted=False,
            reason=(
                "callback was not accepted by the bank node; a refused callback "
                "never reaches the ledger"
            ),
        )

    body_sha256 = getattr(outcome, "body_sha256", "") or ""
    if not body_sha256:
        raise CallbackBridgeError(
            "OUTCOME_HASH_MISSING",
            "accepted outcome carries no body_sha256; the posting would have "
            "nothing to trace back to",
        )

    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, Mapping):
        raise CallbackBridgeError(
            "CALLBACK_BODY_SHAPE", "callback body must be a JSON object"
        )

    bic = getattr(outcome, "bic", "")
    if bic and adapter.profile.bic != bic:
        raise CallbackBridgeError(
            "BIC_ADAPTER_MISMATCH",
            f"callback is for {bic} but the adapter is bound to "
            f"{adapter.profile.bic}; refusing to post one bank's entries against "
            "another's vault",
        )

    evidence = PostingEvidence(
        kind=EvidenceKind.CALLBACK,
        source_sha256=body_sha256,
        bank_reference=str(_require(payload, "bankReference")),
        received_at=str(_require(payload, "receivedAt")),
        signature_verified=True,
    )

    result = adapter.post(
        statement_id=str(_require(payload, "statementId")),
        entries=_entries_from(payload),
        evidence=evidence,
        currency=str(_require(payload, "currency")),
        opening_balance=_optional_money(payload, "openingBalance"),
        closing_balance=_optional_money(payload, "closingBalance"),
    )
    return BridgeOutcome(accepted=True, posted=result)
