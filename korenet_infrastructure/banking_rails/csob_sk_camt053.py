"""
camt.053 bank statement parser for the ČSOB Slovakia inbound channel.

Maps an ISO 20022 ``camt.053`` XML document onto the repository's
:class:`BankStatement` so collected files reconcile through exactly the same
balance check as every other rail.

Parsing is deliberately strict — a statement that cannot be read is an error,
never an empty statement. XML is parsed with ``defusedxml`` so a hostile or
malformed bank file cannot trigger entity expansion or external fetches.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, List, Optional, Sequence

from defusedxml import ElementTree as SafeET

from .bank_ledger_ingestion import BankStatement, LedgerEntry

#: camt.053 balance type codes.
_OPENING_CODES = {"OPBD", "PRCD"}
_CLOSING_CODES = {"CLBD", "CLAV"}


class Camt053ParseError(ValueError):
    """The document is not a readable camt.053 statement."""


def _local(tag: str) -> str:
    """Strip the namespace so one parser handles every camt.053 minor version."""
    return tag.rsplit("}", 1)[-1]


def _find(node: Any, *path: str) -> Optional[Any]:
    current = node
    for want in path:
        if current is None:
            return None
        current = next((child for child in current if _local(child.tag) == want), None)
    return current


def _find_all(node: Any, want: str) -> List[Any]:
    return [child for child in node if _local(child.tag) == want]


def _text(node: Optional[Any]) -> str:
    return (node.text or "").strip() if node is not None else ""


def _balance(statement_node: Any, codes: set) -> Optional[Decimal]:
    """Signed balance for the first matching balance type."""
    for bal in _find_all(statement_node, "Bal"):
        code = _text(_find(bal, "Tp", "CdOrPrtry", "Cd")).upper()
        if code not in codes:
            continue
        amount_node = _find(bal, "Amt")
        if amount_node is None or not _text(amount_node):
            continue
        amount = Decimal(_text(amount_node))
        # A debit-side balance is negative from the account holder's view.
        if _text(_find(bal, "CdtDbtInd")).upper() == "DBIT":
            amount = -amount
        return amount
    return None


def _entry_date(entry: Any) -> str:
    for group in ("ValDt", "BookgDt"):
        node = _find(entry, group)
        if node is None:
            continue
        for kind in ("Dt", "DtTm"):
            value = _text(_find(node, kind))
            if value:
                return value[:10]
    return ""


def _entry_booking_date(entry: Any) -> str:
    """``BookgDt`` only — the bank's booking date, distinct from value date."""
    node = _find(entry, "BookgDt")
    if node is None:
        return ""
    for kind in ("Dt", "DtTm"):
        value = _text(_find(node, kind))
        if value:
            return value[:10]
    return ""


def _entry_party_account(entry: Any, is_credit: bool) -> str:
    """Counterparty account (IBAN or other id) from RltdPties."""
    party = "Dbtr" if is_credit else "Cdtr"
    node = _find(_find(entry, "NtryDtls", "TxDtls"), "RltdPties", party)
    if node is None:
        return ""
    for path in (("Id", "IBAN"), ("Id", "Othr", "Id"), ("IBAN",)):
        value = _text(_find(node, *path))
        if value:
            return value
    return ""


def _entry_detail(entry: Any, *path: str) -> str:
    """Read a field from the first transaction detail block, if present."""
    details = _find(entry, "NtryDtls", "TxDtls")
    return _text(_find(details, *path)) if details is not None else ""


def _counterparty(entry: Any, is_credit: bool) -> str:
    party = "Dbtr" if is_credit else "Cdtr"
    return _entry_detail(entry, "RltdPties", party, "Nm")


def parse_camt053(
    payload: bytes | str, *, expected_currency: Optional[str] = None
) -> BankStatement:
    """
    Parse one camt.053 statement.

    Raises :class:`Camt053ParseError` when the document is unreadable or is
    missing the balances needed to prove the statement is complete.
    """
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    try:
        root = SafeET.fromstring(payload)
    except Exception as exc:
        raise Camt053ParseError(f"not well-formed XML: {exc}") from exc

    statement_node = _find(root, "BkToCstmrStmt", "Stmt")
    if statement_node is None:
        # Tolerate a document rooted directly at the statement.
        statement_node = statement_node if _local(root.tag) != "Stmt" else root
    if statement_node is None:
        raise Camt053ParseError("no BkToCstmrStmt/Stmt element found")

    statement_id = _text(_find(statement_node, "Id")) or "CAMT053"
    account = _text(_find(statement_node, "Acct", "Id", "IBAN")) or _text(
        _find(statement_node, "Acct", "Id", "Othr", "Id")
    )
    if not account:
        raise Camt053ParseError("statement has no account identifier")

    currency = _text(_find(statement_node, "Acct", "Ccy")).upper()
    opening = _balance(statement_node, _OPENING_CODES)
    closing = _balance(statement_node, _CLOSING_CODES)
    if opening is None or closing is None:
        raise Camt053ParseError(
            "statement is missing an opening (OPBD/PRCD) or closing (CLBD/CLAV) "
            "balance; refusing to treat it as complete"
        )

    entries: List[LedgerEntry] = []
    for index, entry in enumerate(_find_all(statement_node, "Ntry")):
        amount_node = _find(entry, "Amt")
        amount_text = _text(amount_node)
        if not amount_text:
            continue
        indicator = _text(_find(entry, "CdtDbtInd")).upper()
        is_credit = indicator == "CRDT"
        entry_currency = (
            (amount_node.attrib.get("Ccy") if amount_node is not None else "")
            or currency
        ).upper()
        reference = (
            _text(_find(entry, "AcctSvcrRef"))
            or _entry_detail(entry, "Refs", "EndToEndId")
            or _text(_find(entry, "NtryRef"))
            or f"ENTRY-{index}"
        )
        entries.append(
            LedgerEntry(
                entry_ref=reference,
                side="CREDIT" if is_credit else "DEBIT",
                amount=amount_text,
                currency=entry_currency,
                value_date=_entry_date(entry),
                counterparty=_counterparty(entry, is_credit),
                remittance=_entry_detail(entry, "RmtInf", "Ustrd"),
                uetr=_entry_detail(entry, "Refs", "UETR") or None,
                booking_date=_entry_booking_date(entry),
                end_to_end_id=_entry_detail(entry, "Refs", "EndToEndId"),
                bank_reference=(
                    _entry_detail(entry, "Refs", "TxId")
                    or _entry_detail(entry, "Refs", "InstrId")
                ),
                counterparty_account=_entry_party_account(entry, is_credit),
            )
        )

    if not currency:
        currency = entries[0].currency if entries else ""
    if not currency:
        raise Camt053ParseError("statement has no currency")
    if expected_currency and currency != expected_currency.upper():
        raise Camt053ParseError(
            f"statement currency {currency} is not the expected {expected_currency}"
        )

    # Statement period dates (camt.053: CreDtTm creation date, FrToDt range).
    fr_to_dt = _find(statement_node, "FrToDt")
    statement_date = _text(_find(statement_node, "CreDtTm")) or None
    period_from = (
        _text(_find(fr_to_dt, "FrDtTm"))[:10] if fr_to_dt is not None else None
    ) or None
    period_to = (
        _text(_find(fr_to_dt, "ToDtTm"))[:10] if fr_to_dt is not None else None
    ) or None

    return BankStatement(
        statement_id=statement_id,
        account=account,
        currency=currency,
        opening_balance=opening,
        closing_balance=closing,
        entries=entries,
        statement_date=statement_date,
        period_from=period_from,
        period_to=period_to,
    )


def parse_latest(
    payloads: Sequence[bytes], *, expected_currency: Optional[str] = None
) -> BankStatement:
    """Parse the last statement in a collected batch, surfacing the real error."""
    if not payloads:
        raise Camt053ParseError("no statement payloads supplied")
    return parse_camt053(payloads[-1], expected_currency=expected_currency)
