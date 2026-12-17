"""Provenance gate for the bank-statement store.

A statement line is evidence of what a BANK booked. It is only that if a bank
produced it. This module is the single chokepoint that decides whether a given
message source may land in ``settlement.inward_statements`` /
``settlement.inward_statement_entries`` at all, and it fails closed.

Two classes of genuine origin exist, and they are deliberately kept distinct so
a reader downstream can never mistake one for the other:

``DELIVERED_BANK_STATEMENT_SOURCES``
    SWIFT / ISO 20022 account statements the bank actually transmitted to us
    (MT940, MT942, MT950, camt.052, camt.053). These are counterparty
    statements in the strict sense.

``BANK_PULLED_STATEMENT_SOURCES``
    A bank's own JSON, retrieved by us from the bank's API (``bank.api``). The
    data is bank-sourced but no message was delivered, so it carries its own
    channel and is never presented as SWIFT/ISO traffic.

Everything else — including an internally generated acknowledgement, a KoreNet
ledger row, a "forced" release, or any per-payment confirmation type such as
MT910 / camt.054 / gpi — is refused. That refusal is the control that stops a
self-issued acknowledgement being re-ingested as bank evidence.

No imports from the rest of ``ici``: this module must be importable by
``models`` without a cycle, so it works on the raw ``AckSource`` *values*.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Optional

# --- channels -------------------------------------------------------------

#: The bank transmitted a SWIFT / ISO 20022 statement to us.
CHANNEL_DELIVERED_BANK_MESSAGE = "delivered-bank-message"
#: We retrieved the bank's own JSON from the bank's API.
CHANNEL_BANK_API_PULL = "bank-api-pull"

# --- genuine statement sources -------------------------------------------

DELIVERED_BANK_STATEMENT_SOURCES = frozenset(
    {"MT940", "MT942", "MT950", "camt.052", "camt.053"}
)
BANK_PULLED_STATEMENT_SOURCES = frozenset({"bank.api"})
GENUINE_STATEMENT_SOURCES = (
    DELIVERED_BANK_STATEMENT_SOURCES | BANK_PULLED_STATEMENT_SOURCES
)

_SOURCE_CHANNELS = {
    **{s: CHANNEL_DELIVERED_BANK_MESSAGE for s in DELIVERED_BANK_STATEMENT_SOURCES},
    **{s: CHANNEL_BANK_API_PULL for s in BANK_PULLED_STATEMENT_SOURCES},
}

# Tokens that name KoreNet talking to itself. A "statement" arriving under any
# of these is our own assertion wearing a bank's name.
_INTERNAL_SOURCE_TOKENS = frozenset(
    {
        "KORENET",
        "KORE",
        "SENTINEL",
        "INTERNAL",
        "SELF",
        "LOCAL",
        "SIMULATED",
        "SIMULATION",
        "FORCED",
        "FORCE",
        "MANUAL",
        "SYNTHETIC",
        "LEDGER",
        "VAULT",
        "ESCROW",
        "ACK",
        "ENV_ACK",
    }
)

# numeric(38,4) in settlement.inward_statement*: signed, at most 4 decimals.
_MONEY_RE = re.compile(r"^-?\d{1,34}(?:\.\d{1,4})?$")


class ProvenanceError(ValueError):
    """Raised when a statement's origin or money cannot be trusted (fail-closed)."""


def _normalise(source: Any) -> str:
    value = getattr(source, "value", source)
    return str(value or "").strip()


def is_internal_source(source: Any) -> bool:
    """True when the source names an internal/self-issued origin."""
    token = _normalise(source).upper().replace("-", "_").replace(".", "_")
    if not token:
        return False
    return bool(_INTERNAL_SOURCE_TOKENS.intersection(token.split("_")))


def statement_channel(source: Any) -> str:
    """Return the channel a genuine statement source arrived over."""
    return _SOURCE_CHANNELS[require_genuine_statement_source(source)]


def require_genuine_statement_source(source: Any) -> str:
    """Return the source value, or raise if it may not produce a statement line.

    Fail-closed: an unknown, internal, or per-payment-confirmation source is
    refused rather than downgraded.
    """
    value = _normalise(source)
    if not value:
        raise ProvenanceError(
            "statement source is required; a statement line may not be stored "
            "without a stated bank origin"
        )
    if value in GENUINE_STATEMENT_SOURCES:
        return value
    if is_internal_source(value):
        raise ProvenanceError(
            f"refusing statement source {value!r}: internally generated evidence "
            "cannot be stored as a bank statement"
        )
    raise ProvenanceError(
        f"refusing statement source {value!r}: not a bank-originated statement "
        f"message type (expected one of {sorted(GENUINE_STATEMENT_SOURCES)})"
    )


def exact_money(value: Any, *, field: str) -> Optional[str]:
    """Return money as the exact decimal string the bank stated, or raise.

    ``None`` passes through — banks legitimately omit balances on an MT942 and
    amounts on some camt entries, and an absent value is not a zero. A ``float``
    is refused outright: IEEE-754 has already lost the bank's exact figure by
    the time it reaches here, so accepting it would store a number no bank sent.
    """
    if value is None:
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ProvenanceError(
            f"{field}: monetary values must not be float ({value!r}); pass the "
            "exact decimal string the bank stated"
        )
    if isinstance(value, Decimal):
        text = format(value, "f")
    else:
        text = str(value).strip()
    if not text:
        return None
    if not _MONEY_RE.fullmatch(text):
        raise ProvenanceError(
            f"{field}: {text!r} is not an exact decimal amount (max 4 decimal places)"
        )
    return text
