"""
MT940 customer statement parser.

Maps a SWIFT MT940 statement onto :class:`BankStatement`, so a bank that
publishes MT940 reconciles through exactly the same balance check as one
publishing camt.053. Commonly used by South African banks.

Strict by design:

- Amounts use a **comma** decimal separator and carry no sign; direction comes
  from the ``C``/``D`` mark. Misreading either is a silent sign error on money,
  so both are parsed explicitly and anything unrecognised raises.
- A statement without an opening (``:60F:``/``:60M:``) and closing
  (``:62F:``/``:62M:``) balance is refused rather than defaulted to zero.
- Reversal marks ``RC``/``RD`` invert the direction, as the standard requires.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

from .bank_ledger_ingestion import BankStatement, LedgerEntry


class Mt940ParseError(ValueError):
    """The payload is not a readable MT940 statement."""


#: ``:61:`` statement line. RC/RD must be tried before C/D.
_LINE_61 = re.compile(
    r"^(?P<value_date>\d{6})"
    r"(?P<entry_date>\d{4})?"
    r"(?P<mark>RC|RD|C|D)"
    r"(?P<funds_code>[A-Z])?"
    r"(?P<amount>[\d,]+)"
    r"(?P<txn_type>[A-Z][A-Z0-9]{3})?"
    r"(?P<reference>[^/\r\n]*)"
    r"(?://(?P<bank_reference>[^\r\n]*))?"
)

#: ``:60F:`` / ``:62F:`` balance field.
_BALANCE = re.compile(
    r"^(?P<mark>[CD])(?P<date>\d{6})(?P<currency>[A-Z]{3})(?P<amount>[\d,]+)$"
)

_TAG = re.compile(r"^:(?P<tag>\d{2}[A-Z]?):(?P<value>.*)$")

#: Marks that mean money left the account.
_DEBIT_MARKS = {"D", "RC"}


def _amount(raw: str, where: str) -> Decimal:
    """MT940 amounts use a comma decimal separator and are never signed."""
    cleaned = raw.strip().replace(",", ".")
    if cleaned.endswith("."):
        cleaned += "00"
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise Mt940ParseError(f"unparseable amount {raw!r} in {where}") from exc
    if value < 0:
        raise Mt940ParseError(
            f"negative amount {raw!r} in {where}; direction is "
            "carried by the C/D mark, not a sign"
        )
    return value


def _yymmdd(raw: str) -> Optional[date]:
    try:
        return datetime.strptime(raw, "%y%m%d").date()
    except ValueError:
        return None


def _entry_date(raw: Optional[str], value_date: Optional[date]) -> Optional[date]:
    """``:61:`` entry date is MMDD; the year comes from the value date."""
    if not raw or value_date is None:
        return None
    try:
        return date(value_date.year, int(raw[:2]), int(raw[2:]))
    except ValueError:
        return None


def _tokenise(payload: str) -> List[Tuple[str, str]]:
    """Return (tag, value) pairs, folding continuation lines into their tag."""
    fields: List[Tuple[str, str]] = []
    for raw_line in payload.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.rstrip()
        if not line or line == "-":
            continue
        match = _TAG.match(line)
        if match:
            fields.append((match.group("tag"), match.group("value").strip()))
        elif fields:
            tag, value = fields[-1]
            fields[-1] = (tag, f"{value}\n{line.strip()}")
    return fields


def _parse_balance(value: str, tag: str) -> Tuple[Decimal, str, Optional[date]]:
    match = _BALANCE.match(value.strip())
    if not match:
        raise Mt940ParseError(f"malformed balance in :{tag}: {value!r}")
    amount = _amount(match.group("amount"), f":{tag}:")
    if match.group("mark") == "D":
        amount = -amount
    return amount, match.group("currency"), _yymmdd(match.group("date"))


def _build(
    fields: List[Tuple[str, str]], expected_currency: Optional[str]
) -> BankStatement:
    statement_ref = ""
    account = ""
    opening: Optional[Decimal] = None
    closing: Optional[Decimal] = None
    currency = ""
    statement_date: Optional[date] = None
    entries: List[LedgerEntry] = []
    pending: Optional[Dict[str, object]] = None

    def flush() -> None:
        nonlocal pending
        if pending is None:
            return
        # :60F: always precedes :61:, so an unknown currency here means the
        # opening balance is absent rather than that the entry is malformed.
        if not pending["currency"]:
            raise Mt940ParseError(
                "statement line :61: appears before an opening balance "
                "(:60F:/:60M:); the statement currency is unknown"
            )
        entries.append(LedgerEntry(**pending))  # type: ignore[arg-type]
        pending = None

    for tag, value in fields:
        if tag == "20":
            statement_ref = value.split("\n")[0]
        elif tag == "25":
            account = value.split("\n")[0].split("/")[-1].strip()
        elif tag in ("60F", "60M"):
            opening, currency, _ = _parse_balance(value, tag)
        elif tag in ("62F", "62M"):
            closing, ccy, statement_date = _parse_balance(value, tag)
            currency = currency or ccy
        elif tag == "61":
            flush()
            match = _LINE_61.match(value.split("\n")[0])
            if not match:
                raise Mt940ParseError(f"malformed statement line :61: {value!r}")
            value_date = _yymmdd(match.group("value_date"))
            mark = match.group("mark")
            reference = (match.group("reference") or "").strip()
            pending = {
                "entry_ref": reference
                or match.group("bank_reference")
                or f"ENTRY-{len(entries)}",
                "side": "DEBIT" if mark in _DEBIT_MARKS else "CREDIT",
                "amount": str(_amount(match.group("amount"), ":61:")),
                "currency": currency or "",
                "value_date": value_date.isoformat() if value_date else "",
                "counterparty": "",
                "remittance": "",
                "uetr": None,
                "booking_date": "",
                "end_to_end_id": "",
                "bank_reference": (match.group("bank_reference") or "").strip(),
                "counterparty_account": "",
            }
            booking = _entry_date(match.group("entry_date"), value_date)
            if booking:
                pending["booking_date"] = booking.isoformat()
                if not pending["value_date"]:
                    pending["value_date"] = booking.isoformat()
        elif tag == "86" and pending is not None:
            detail = " ".join(
                part.strip() for part in value.split("\n") if part.strip()
            )
            pending["remittance"] = detail[:512]
    flush()

    if not account:
        raise Mt940ParseError("statement has no :25: account identifier")
    if opening is None or closing is None:
        raise Mt940ParseError(
            "statement is missing an opening (:60F:/:60M:) or closing "
            "(:62F:/:62M:) balance; refusing to treat it as complete"
        )
    if not currency:
        raise Mt940ParseError("statement has no currency")
    if expected_currency and currency != expected_currency.upper():
        raise Mt940ParseError(
            f"statement currency {currency} is not the expected {expected_currency}"
        )
    for entry in entries:
        if not entry.currency:
            raise Mt940ParseError(f"entry {entry.entry_ref} has no currency")

    return BankStatement(
        statement_id=statement_ref or "MT940",
        account=account,
        currency=currency,
        opening_balance=opening,
        closing_balance=closing,
        entries=entries,
        as_of=statement_date.isoformat() if statement_date else None,
        # :62F:/:62M: carries the statement (closing) date — the closest MT940
        # has to a statement_date; there is no period range in MT940.
        statement_date=statement_date.isoformat() if statement_date else None,
    )


def parse_mt940_statements(
    payload: bytes | str, *, expected_currency: Optional[str] = None
) -> List[BankStatement]:
    """Parse every statement in an MT940 file. One file may carry several."""
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    fields = _tokenise(payload)
    if not fields:
        raise Mt940ParseError("no MT940 fields found")

    groups: List[List[Tuple[str, str]]] = []
    for tag, value in fields:
        if tag == "20" or not groups:
            groups.append([])
        groups[-1].append((tag, value))
    return [_build(group, expected_currency) for group in groups]


def parse_mt940(
    payload: bytes | str, *, expected_currency: Optional[str] = None
) -> BankStatement:
    """Parse a single-statement MT940 file."""
    statements = parse_mt940_statements(payload, expected_currency=expected_currency)
    if len(statements) != 1:
        raise Mt940ParseError(
            f"expected one statement, found {len(statements)}; use "
            "parse_mt940_statements for multi-statement files"
        )
    return statements[0]
