"""Nostro expectation + matching engine (spec §23-27).

EXPECTED: derived from the canonical payment — the correspondent movement we
should see. NEVER assumed to have happened.

ACTUAL: statement/ledger entries from the bank (inward_statement_entries) —
the only thing that counts as observed movement.

MATCH: deterministic keys first (UETR → external ref → bank ref), then
amount/currency/value-date/counterparty. Never amount-only (§27).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Optional


class MatchState(str, Enum):
    EXPECTED = "EXPECTED"
    OBSERVED = "OBSERVED"
    MATCHED = "MATCHED"
    PARTIAL_MATCH = "PARTIAL_MATCH"
    UNMATCHED_EXPECTED = "UNMATCHED_EXPECTED"
    UNMATCHED_ACTUAL = "UNMATCHED_ACTUAL"
    AMOUNT_BREAK = "AMOUNT_BREAK"
    CURRENCY_BREAK = "CURRENCY_BREAK"
    VALUE_DATE_BREAK = "VALUE_DATE_BREAK"
    REFERENCE_BREAK = "REFERENCE_BREAK"
    ACCOUNT_BREAK = "ACCOUNT_BREAK"
    FEE_VARIANCE = "FEE_VARIANCE"
    DUPLICATE = "DUPLICATE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ExpectedMovement:
    """What the nostro SHOULD show for this payment (§23)."""

    uetr: str
    direction: str  # DEBIT (outbound) / CREDIT (inbound)
    currency: str
    gross_amount: str
    value_date_expected: Optional[str]
    correspondent: Optional[str]  # payee BIC for outbound
    account: Optional[str]  # nostro_account_id / receiving account
    reference: str


def expectation(payment: Dict[str, Any]) -> Optional[ExpectedMovement]:
    """Derive the expected correspondent movement from a canonical payment.

    Outbound payment → expect DEBIT on our nostro at the correspondent.
    Returns None when the payment has no UETR (can't be tracked).
    """
    uetr = payment.get("uetr")
    if not uetr:
        return None
    return ExpectedMovement(
        uetr=str(uetr),
        direction=(
            "DEBIT"
            if str(payment.get("direction", "OUT")).upper()
            in ("OUT", "OUTBOUND", "DEBIT")
            else "CREDIT"
        ),
        currency=str(payment.get("currency") or ""),
        gross_amount=str(
            payment.get("expected_gross_amount")
            or payment.get("expected_net_amount")
            or ""
        ),
        value_date_expected=str(payment.get("value_date_expected") or "")[:10] or None,
        correspondent=payment.get("payee_bic") or payment.get("payer_bic"),
        account=str(
            payment.get("nostro_account_id") or payment.get("receiving_account") or ""
        )
        or None,
        reference=str(uetr),
    )


def destination_expectation(payment: Dict[str, Any]) -> Optional[ExpectedMovement]:
    """Mirror of `expectation` for the beneficiary side (§26): the CREDIT
    the beneficiary's bank should apply. Distinct evidence chain — nostro
    debit observed never implies beneficiary credit applied."""
    uetr = payment.get("uetr")
    if not uetr:
        return None
    return ExpectedMovement(
        uetr=str(uetr),
        direction="CREDIT",
        currency=str(payment.get("currency") or ""),
        gross_amount=str(
            payment.get("expected_net_amount")
            or payment.get("expected_gross_amount")
            or ""
        ),
        value_date_expected=str(payment.get("value_date_expected") or "")[:10] or None,
        correspondent=payment.get("payee_bic"),  # beneficiary's bank
        account=str(payment.get("payee_account") or "") or None,
        reference=str(uetr),
    )


def _num(v) -> Optional[Decimal]:
    try:
        return Decimal(str(v)) if v not in (None, "") else None
    except InvalidOperation:
        return None


def match(
    expected: ExpectedMovement, actual_entries: List[Dict[str, Any]]
) -> tuple[MatchState, Optional[Dict]]:
    """Match one expectation against observed statement entries (§25/§27).

    Returns (state, matched_entry|None). Deterministic UETR match first;
    secondary keys checked in order; amount alone never matches.
    """
    if not actual_entries:
        return MatchState.UNMATCHED_EXPECTED, None

    uetr_hits = [e for e in actual_entries if str(e.get("uetr") or "") == expected.uetr]
    if not uetr_hits:
        # secondary: narrative / references carrying the UETR
        uetr_hits = [
            e
            for e in actual_entries
            if expected.uetr in str(e.get("narrative") or "")
            or expected.uetr in str(e.get("account_servicer_reference") or "")
            or expected.uetr in str(e.get("account_owner_reference") or "")
        ]
    if not uetr_hits:
        return MatchState.UNMATCHED_EXPECTED, None
    if len(uetr_hits) > 1:
        return MatchState.DUPLICATE, uetr_hits[0]

    e = uetr_hits[0]

    # Account scope is part of the evidence identity. A UETR matching a
    # booking on another account proves movement there — it never proves the
    # instructed nostro/vostro leg. Missing account scope is a break, not a
    # successful fuzzy match.
    exp_acct = "".join(str(expected.account or "").split())
    act_acct = "".join(str(e.get("account") or "").split())
    if not exp_acct or not act_acct or act_acct != exp_acct:
        return MatchState.ACCOUNT_BREAK, e

    exp_cur = expected.currency.upper()
    act_cur = str(e.get("currency") or "").upper()
    if act_cur and exp_cur and act_cur != exp_cur:
        return MatchState.CURRENCY_BREAK, e

    exp_amt = _num(expected.gross_amount)
    act_amt = _num(e.get("amount"))
    if exp_amt is not None and act_amt is not None:
        diff = abs(act_amt - exp_amt)
        if diff == 0:
            pass
        elif diff > 0 and diff <= exp_amt * Decimal("0.005"):
            return MatchState.FEE_VARIANCE, e  # within 0.5% → likely fees
        else:
            return MatchState.AMOUNT_BREAK, e

    exp_vd = expected.value_date_expected
    act_vd = str(e.get("value_date") or "")[:10]
    if exp_vd and act_vd and exp_vd != act_vd:
        return MatchState.VALUE_DATE_BREAK, e

    want_dir = "D" if expected.direction == "DEBIT" else "C"
    act_dir = str(e.get("credit_debit") or "").upper()
    if act_dir and not act_dir.startswith(want_dir):
        return MatchState.PARTIAL_MATCH, e  # UETR matched, direction differs

    return MatchState.MATCHED, e


# ---------------------------------------------------------------------------
# §11 Nostro position reconciliation — expected (KoreNet) vs bank-reported
# ---------------------------------------------------------------------------


@dataclass
class NostroPosition:
    """One nostro account position. Every figure is Decimal; `source` says
    whose view it is (KORENET_EXPECTED or BANK_REPORTED)."""

    account_id: str
    currency: str
    source: str
    opening_balance: Decimal = Decimal(0)
    debits: Decimal = Decimal(0)
    credits: Decimal = Decimal(0)
    pending_entries: int = 0
    unmatched_entries: int = 0
    intraday_balance: Optional[Decimal] = None
    available_balance: Optional[Decimal] = None
    reserved_balance: Decimal = Decimal(0)
    closing_balance: Optional[Decimal] = None
    authority_level: int = 0

    @property
    def computed_closing(self) -> Decimal:
        return self.opening_balance + self.credits - self.debits

    def as_dict(self) -> Dict[str, Any]:
        def s(v):
            return None if v is None else str(v)

        return {
            "accountId": self.account_id,
            "currency": self.currency,
            "source": self.source,
            "openingBalance": s(self.opening_balance),
            "debits": s(self.debits),
            "credits": s(self.credits),
            "pendingEntries": self.pending_entries,
            "unmatchedEntries": self.unmatched_entries,
            "intradayBalance": s(self.intraday_balance),
            "availableBalance": s(self.available_balance),
            "reservedBalance": s(self.reserved_balance),
            "closingBalance": s(
                self.closing_balance
                if self.closing_balance is not None
                else self.computed_closing
            ),
            "authorityLevel": self.authority_level,
        }


def position_from_entries(
    account_id: str,
    currency: str,
    source: str,
    opening: Any,
    entries: List[Dict[str, Any]],
    *,
    closing: Any = None,
    intraday: Any = None,
    available: Any = None,
    reserved: Any = "0",
    authority_level: int = 0,
) -> NostroPosition:
    d = c = Decimal(0)
    pending = 0
    for e in entries:
        amt = _num(e.get("amount")) or Decimal(0)
        if str(e.get("status") or "BOOKED").upper() in ("PENDING", "PDNG"):
            pending += 1
            continue
        if str(e.get("credit_debit") or e.get("dc") or "D").upper().startswith("C"):
            c += amt
        else:
            d += amt
    return NostroPosition(
        account_id=account_id,
        currency=currency.upper(),
        source=source,
        opening_balance=_num(opening) or Decimal(0),
        debits=d,
        credits=c,
        pending_entries=pending,
        intraday_balance=_num(intraday),
        available_balance=_num(available),
        reserved_balance=_num(reserved) or Decimal(0),
        closing_balance=_num(closing),
        authority_level=authority_level,
    )


def reconcile_position(
    expected: NostroPosition,
    reported: Optional[NostroPosition],
    materiality: Any = "0.01",
    *,
    unmatched_expected: int = 0,
    unmatched_reported: int = 0,
) -> Dict[str, Any]:
    """NOSTRO_BREAK when |expected closing − bank closing| > materiality.

    No bank report → NOSTRO_UNOBSERVED (never BALANCED). A bank report below
    BANK_AUTHORITATIVE_LEDGER_EVENT (6) can only yield PROVISIONALLY_BALANCED.
    """
    mat = _num(materiality) or Decimal("0.01")
    if reported is None:
        return {
            "state": "NOSTRO_UNOBSERVED",
            "expected": expected.as_dict(),
            "reported": None,
            "difference": None,
            "materiality": str(mat),
            "break": False,
            "detail": "no bank-reported position — expected balance is not evidence",
        }
    if reported.currency != expected.currency:
        return {
            "state": "NOSTRO_BREAK",
            "breakType": "CURRENCY_MISMATCH",
            "expected": expected.as_dict(),
            "reported": reported.as_dict(),
            "difference": None,
            "materiality": str(mat),
            "break": True,
        }
    exp_close = (
        expected.closing_balance
        if expected.closing_balance is not None
        else expected.computed_closing
    )
    rep_close = (
        reported.closing_balance
        if reported.closing_balance is not None
        else reported.computed_closing
    )
    diff = rep_close - exp_close
    is_break = abs(diff) > mat
    reported.unmatched_entries = unmatched_reported
    expected.unmatched_entries = unmatched_expected
    if is_break:
        state = "NOSTRO_BREAK"
    elif reported.authority_level < 6:
        state = "PROVISIONALLY_BALANCED"
    elif unmatched_expected or unmatched_reported:
        state = "BALANCED_WITH_UNMATCHED_ENTRIES"
    else:
        state = "BALANCED"
    return {
        "state": state,
        "expected": expected.as_dict(),
        "reported": reported.as_dict(),
        "difference": str(diff),
        "materiality": str(mat),
        "break": is_break,
        "openingDifference": str(reported.opening_balance - expected.opening_balance),
    }
