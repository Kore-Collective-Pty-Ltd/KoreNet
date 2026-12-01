"""Parsers for genuine inbound bank confirmations, statements and acks.

Three families, each with its own correlation key — none of which is ever invented:

**Confirmations / status reports — correlate by UETR.**
``MT900`` (debit), ``MT910`` (credit), ``MT199``/``MT299`` (free-format gpi advice),
``camt.054`` (debit/credit notification), ``pacs.002`` / ``pain.002`` (payment status),
``camt.029`` (resolution of investigation), ``camt.056`` (cancellation request).
If the mandatory UETR or the inward reference is absent, parsing raises.

**Statements — correlate per entry, by the references the bank actually printed.**
``MT940`` / ``MT942`` / ``MT950`` and ``camt.053``. A statement line has no UETR of
its own; ``:61:`` subfield 7 carries OUR reference and ``//`` carries the BANK's.
A UETR is attached to an entry only when the bank genuinely stated one (e.g.
``/UETR/`` in the ``:86:`` narrative). SWIFT's ``NONREF`` is treated as no reference.

**Network system messages — correlate by MIR/MUR, not UETR.**
``MT012`` (delivered) and ``MT019`` (abort / NAK — the message was NOT delivered).
The abort reason code is passed through verbatim, never translated into an
outcome the network did not state.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from typing import Dict, Iterator, List, Optional, Tuple

from .models import (
    AckSource,
    BankRole,
    InwardConfirmation,
    InwardStatement,
    StatementEntry,
    SystemAck,
    payload_hash,
)

_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


class ParseError(ValueError):
    """Raised when a payload is malformed or missing a mandatory field."""


def _validated_uetr(value: Optional[str], *, source: str, where: str) -> Optional[str]:
    """Return a lowercase UETR, or raise if the value is present but not a UUID.

    A UETR is a UUID by definition. Storing anything else (an internal KoreID,
    a bank's own reference) in the UETR field silently corrupts the correlation
    key and produces a reference no bank can look up in the gpi Tracker - so a
    malformed value is rejected rather than accepted.
    """
    val = (value or "").strip()
    if not val:
        return None
    if not _UUID_RE.fullmatch(val):
        raise ParseError(
            f"{source} {where} is not a valid UETR (must be a UUID): {val!r}"
        )
    return val.lower()


# ---------------------------------------------------------------------------
# MT910
# ---------------------------------------------------------------------------


def _mt_block3_uetr(raw: str) -> Optional[str]:
    """Read the UETR from block 3.

    Tag 121 is the correct home for a UETR. Some senders put it in tag 108 (the
    Message User Reference, normally 16x) instead, so that is accepted as a
    fallback - but ONLY when the value is a real UUID, never as a guess.
    """
    m = re.search(r"\{121:(" + _UUID_RE.pattern + r")\}", raw)
    if m:
        return m.group(1).lower()
    m = re.search(r"\{108:(" + _UUID_RE.pattern + r")\}", raw)
    return m.group(1).lower() if m else None


def _mt_text_block(raw: str) -> str:
    # Block 4 text: {4: ... -} (terminated by "-}").
    m = re.search(r"\{4:(.*?)-\}", raw, re.DOTALL)
    return m.group(1) if m else raw


def _mt_field(text: str, tag: str) -> Optional[str]:
    # Fields start ":TAG:" at the beginning of a line and run until the next ":NN"
    m = re.search(
        rf"(?m)^:{re.escape(tag)}:(.*?)(?=\r?\n:[0-9]{{2}}|\Z)", text, re.DOTALL
    )
    if not m:
        return None
    return m.group(1).replace("\r", "").replace("\n", "").strip()


def _mt_sender_bic(raw: str) -> Optional[str]:
    # Block 1: {1:F01BANKBICXAXXX...} -> chars 4..15 are the LT address (BIC + LT).
    m = re.search(r"\{1:F01([A-Z0-9]{12})", raw)
    if not m:
        return None
    lt = m.group(1)
    return lt[:8]  # institution BIC8


def _swift_amount(raw_amount: str) -> Optional[str]:
    """Normalise a SWIFT amount to an exact decimal string.

    Standard SWIFT uses a COMMA as the decimal separator and no grouping
    separator (``50000,00``). Real traffic also carries non-conformant variants,
    which are resolved by an explicit rule rather than a guess:

      * comma only          -> comma is the decimal separator  (``50000,00``)
      * period only         -> period is the decimal separator (``50000.00``)
      * BOTH, comma first   -> comma groups, period decimals   (``50,000.00``)
      * BOTH, period first  -> period groups, comma decimals    (``50.000,00``)

    Anything else is rejected rather than coerced into a number we invented.
    """
    amt = raw_amount.strip()
    if not amt:
        return None
    has_comma, has_period = "," in amt, "." in amt
    if has_comma and has_period:
        if amt.rfind(",") < amt.rfind("."):
            amt = amt.replace(",", "")
        else:
            amt = amt.replace(".", "").replace(",", ".")
    elif has_comma:
        amt = amt.replace(",", ".")
    if amt.count(".") > 1 or not re.fullmatch(r"\d+(?:\.\d+)?", amt):
        return None
    return amt


def _parse_32a(value: Optional[str]) -> Dict[str, Optional[str]]:
    # :32A: = YYMMDD + 3-char currency + amount.
    if not value:
        return {"value_date": None, "currency": None, "amount": None}
    m = re.match(r"^(\d{6})([A-Z]{3})([0-9,.]+)$", value.strip())
    if not m:
        return {"value_date": None, "currency": None, "amount": None}
    yymmdd, ccy, amt = m.groups()
    year = 2000 + int(yymmdd[0:2])
    iso_date = f"{year:04d}-{yymmdd[2:4]}-{yymmdd[4:6]}"
    return {"value_date": iso_date, "currency": ccy, "amount": _swift_amount(amt)}


def parse_mt910(raw: str, *, explicit_uetr: Optional[str] = None) -> InwardConfirmation:
    """Parse a SWIFT MT910 Confirmation of Credit into an InwardConfirmation."""
    if not raw or not raw.strip():
        raise ParseError("empty MT910 payload")

    text = _mt_text_block(raw)
    field20 = _mt_field(text, "20")  # sender's (account-servicer) reference
    field21 = _mt_field(text, "21")  # related reference (often our reference/UETR)

    uetr = (explicit_uetr or "").strip().lower() or _mt_block3_uetr(raw)
    if not uetr and field21 and _UUID_RE.fullmatch(field21):
        uetr = field21.lower()
    if not uetr:
        raise ParseError(
            "MT910 has no UETR (block-3 tag 121/108, field 21, or explicit)"
        )

    bank_reference = (field20 or "").strip()
    if not bank_reference:
        raise ParseError("MT910 has no field :20: (account-servicer reference)")

    money = _parse_32a(_mt_field(text, "32A"))
    return InwardConfirmation(
        uetr=uetr,
        bank_reference=bank_reference,
        source=AckSource.MT910,
        swift=_mt_sender_bic(raw),
        bank_role=BankRole.ACCOUNT_SERVICER,
        amount=money["amount"],
        currency=money["currency"],
        value_date=money["value_date"],
        ack_status="CREDITED",
        related_reference=field21,
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"MT910:{bank_reference}",
    )


# ---------------------------------------------------------------------------
# camt.054 (ISO 20022)
# ---------------------------------------------------------------------------


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find(elem: ET.Element, name: str) -> Optional[ET.Element]:
    for e in elem.iter():
        if _local(e.tag) == name:
            return e
    return None


def _find_text(elem: ET.Element, name: str) -> Optional[str]:
    e = _find(elem, name)
    if e is not None and e.text and e.text.strip():
        return e.text.strip()
    return None


def parse_camt054(
    raw: str, *, explicit_uetr: Optional[str] = None
) -> InwardConfirmation:
    """Parse an ISO 20022 camt.054 credit notification into an InwardConfirmation."""
    if not raw or not raw.strip():
        raise ParseError("empty camt.054 payload")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ParseError(f"camt.054 is not well-formed XML: {exc}") from exc

    entries = list(_iter_named(root, "Ntry"))
    if len(entries) != 1:
        raise ParseError("camt.054 requires exactly one Ntry (entry) element")
    entry = entries[0]
    if len(list(_iter_named(entry, "TxDtls"))) > 1:
        raise ParseError("camt.054 requires at most one TxDtls per notification")

    # References live under Ntry/NtryDtls/TxDtls/Refs, with Ntry-level fallbacks.
    refs = _find(entry, "Refs")
    uetr = _validated_uetr(explicit_uetr, source="camt.054", where="explicit uetr")
    if not uetr and refs is not None:
        uetr = _validated_uetr(
            _find_text(refs, "UETR"), source="camt.054", where="Refs/UETR"
        )
    if not uetr:
        # some notifications carry UETR at the entry level
        uetr = _validated_uetr(
            _find_text(entry, "UETR"), source="camt.054", where="Ntry/UETR"
        )
    if not uetr:
        raise ParseError("camt.054 has no UETR reference")
    embedded_uetr = _validated_uetr(
        _find_text(entry, "UETR"), source="camt.054", where="Ntry/UETR"
    )
    if embedded_uetr and embedded_uetr != uetr:
        raise ParseError("camt.054 explicit uetr conflicts with payload UETR")

    acct_svcr_ref = None
    if refs is not None:
        acct_svcr_ref = _find_text(refs, "AcctSvcrRef") or _find_text(
            refs, "EndToEndId"
        )
    if not acct_svcr_ref:
        acct_svcr_ref = _find_text(entry, "AcctSvcrRef")
    if not acct_svcr_ref:
        raise ParseError("camt.054 has no AcctSvcrRef (account-servicer reference)")

    cdt_dbt = _find_text(entry, "CdtDbtInd")
    if cdt_dbt and cdt_dbt.upper() not in ("CRDT", "DBIT"):
        raise ParseError("camt.054 CdtDbtInd must be CRDT or DBIT")

    amt_el = _find(entry, "Amt")
    amount = amt_el.text.strip() if amt_el is not None and amt_el.text else None
    currency = amt_el.get("Ccy") if amt_el is not None else None
    status = _find_text(entry, "Sts")
    status_element = _find(entry, "Sts")
    if not status and status_element is not None:
        status = _find_text(status_element, "Cd")
    if cdt_dbt and cdt_dbt.upper() == "DBIT":
        status = f"DBIT/{status}" if status else "DBIT"
    value_date = None
    val_dt = _find(entry, "ValDt")
    if val_dt is not None:
        value_date = _find_text(val_dt, "Dt") or _find_text(val_dt, "DtTm")

    # account-servicing institution BIC, if present
    svcr = None
    agt = _find(entry, "AcctSvcr")
    if agt is not None:
        svcr = _find_text(agt, "BICFI") or _find_text(agt, "BIC")

    return InwardConfirmation(
        uetr=uetr,
        bank_reference=acct_svcr_ref,
        source=AckSource.CAMT_054,
        swift=svcr,
        bank_role=BankRole.ACCOUNT_SERVICER,
        amount=amount,
        currency=currency,
        value_date=value_date,
        ack_status=status,
        related_reference=(
            _find_text(refs, "EndToEndId") if refs is not None else None
        ),
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"camt.054:{acct_svcr_ref}",
    )


# ---------------------------------------------------------------------------
# Shared SWIFT MT helpers (statements + system messages)
# ---------------------------------------------------------------------------

_FIELD_RE = re.compile(r"(?m)^:([0-9]{2}[A-Z]?):(.*?)(?=\r?\n:[0-9]{2}|\Z)", re.DOTALL)

# :61: prefix = value date, [entry date], D/C mark, [funds code], amount, type id
_ST_LINE_RE = re.compile(
    r"^(?P<vdate>\d{6})(?P<edate>\d{4})?(?P<mark>RC|RD|EC|ED|C|D)"
    r"(?P<funds>[A-Z])?(?P<amount>[\d,]+)(?P<ttype>[NFS][A-Z0-9]{3})"
)

# :60F:/:62F:/:64: = D/C mark + YYMMDD + currency + amount
_BALANCE_RE = re.compile(
    r"^(?P<mark>[CD])(?P<date>\d{6})(?P<ccy>[A-Z]{3})(?P<amount>[\d,]+)"
)

_MT_TYPE_RE = re.compile(r"\{2:[IO](?P<mt>\d{3})")


def _mt_iter_fields(text: str) -> Iterator[Tuple[str, str]]:
    """Yield ``(tag, value)`` for each MT field, preserving intra-field newlines."""
    for m in _FIELD_RE.finditer(text):
        yield m.group(1), m.group(2).strip("\r\n")


def _mt_amount(raw: Optional[str]) -> Optional[str]:
    """SWIFT amounts use a comma decimal separator; keep the exact digits."""
    if not raw:
        return None
    return raw.strip().replace(",", ".")


def _mt_date(yymmdd: Optional[str]) -> Optional[str]:
    if not yymmdd or len(yymmdd) != 6 or not yymmdd.isdigit():
        return None
    return f"{2000 + int(yymmdd[0:2]):04d}-{yymmdd[2:4]}-{yymmdd[4:6]}"


def _mt_message_type(raw: str) -> Optional[str]:
    """Extract the 3-digit message type from block 2 ({2:O940... -> '940')."""
    m = _MT_TYPE_RE.search(raw)
    return m.group("mt") if m else None


def _mt_brace_tag(raw: str, tag: str) -> Optional[str]:
    """Read a brace-delimited tag used by SWIFT system messages: ``{106:value}``."""
    m = re.search(r"\{" + re.escape(tag) + r":([^{}]*)\}", raw)
    if not m:
        return None
    return m.group(1).strip() or None


def _uetr_in(text: Optional[str]) -> Optional[str]:
    """Return a UETR only if one is genuinely present in the narrative."""
    if not text:
        return None
    m = re.search(r"/UETR/\s*(" + _UUID_RE.pattern + r")", text)
    if m:
        return m.group(1).lower()
    m = _UUID_RE.search(text)
    return m.group(0).lower() if m else None


def _parse_balance(value: Optional[str]) -> Dict[str, Optional[str]]:
    empty: Dict[str, Optional[str]] = {"amount": None, "date": None, "currency": None}
    if not value:
        return empty
    m = _BALANCE_RE.match(value.strip())
    if not m:
        return empty
    amount = _mt_amount(m.group("amount"))
    if m.group("mark") == "D" and amount:
        amount = f"-{amount}"  # debit balance = negative, as the bank stated it
    return {
        "amount": amount,
        "date": _mt_date(m.group("date")),
        "currency": m.group("ccy"),
    }


def _parse_statement_line(value: str) -> Optional[StatementEntry]:
    """Parse one ``:61:`` statement line. Returns None if it is not a statement line."""
    lines = value.replace("\r", "").split("\n")
    head = lines[0].strip()
    m = _ST_LINE_RE.match(head)
    if not m:
        return None

    remainder = head[m.end() :]
    owner_ref: Optional[str] = None
    servicer_ref: Optional[str] = None
    if "//" in remainder:
        owner_part, servicer_part = remainder.split("//", 1)
        owner_ref = owner_part.strip() or None
        servicer_ref = servicer_part.strip() or None
    else:
        owner_ref = remainder.strip() or None

    # 'NONREF' is SWIFT's explicit "no reference supplied" — not a real reference.
    if owner_ref and owner_ref.upper() == "NONREF":
        owner_ref = None

    mark = m.group("mark")
    supplementary = "\n".join(lines[1:]).strip() or None
    return StatementEntry(
        value_date=_mt_date(m.group("vdate")),
        entry_date=m.group("edate"),
        credit_debit="CRDT" if mark.endswith("C") else "DBIT",
        is_reversal=mark.startswith("R"),
        amount=_mt_amount(m.group("amount")),
        transaction_type=m.group("ttype"),
        account_owner_reference=owner_ref,
        account_servicer_reference=servicer_ref,
        supplementary=supplementary,
        uetr=_uetr_in(remainder) or _uetr_in(supplementary),
    )


def _parse_mt94x(
    raw: str, source: AckSource, *, require_balances: bool
) -> InwardStatement:
    """Parse an MT940 / MT942 / MT950 account statement.

    ``:61:`` lines are paired with the ``:86:`` narrative that follows them, which
    is where banks put the remittance detail (and sometimes the UETR).
    """
    if not raw or not raw.strip():
        raise ParseError(f"empty {source.value} payload")

    text = _mt_text_block(raw)
    fields = list(_mt_iter_fields(text))
    if not fields:
        raise ParseError(f"{source.value} has no parsable fields in block 4")

    reference: Optional[str] = None
    account: Optional[str] = None
    statement_no: Optional[str] = None
    sequence_no: Optional[str] = None
    opening: Dict[str, Optional[str]] = {}
    closing: Dict[str, Optional[str]] = {}
    entries: List[StatementEntry] = []

    for tag, value in fields:
        if tag == "20" and reference is None:
            reference = value.strip() or None
        elif tag == "25" and account is None:
            # :25: may be "account" or "BIC/account"
            account = value.strip().replace("\n", "") or None
        elif tag.startswith("28") and statement_no is None:
            parts = value.strip().split("/", 1)
            statement_no = parts[0].strip() or None
            if len(parts) > 1:
                sequence_no = parts[1].strip() or None
        elif tag in ("60F", "60M") and not opening:
            opening = _parse_balance(value)
        elif tag in ("62F", "62M") and not closing:
            closing = _parse_balance(value)
        elif tag == "61":
            entry = _parse_statement_line(value)
            if entry is not None:
                entries.append(entry)
        elif tag == "86" and entries:
            # :86: belongs to the immediately preceding :61: line.
            last = entries[-1]
            narrative = value.strip() or None
            entries[-1] = replace(
                last,
                narrative=narrative,
                uetr=last.uetr or _uetr_in(narrative),
            )

    if not reference:
        raise ParseError(f"{source.value} has no field :20: (statement reference)")
    if not account:
        raise ParseError(f"{source.value} has no field :25: (account identification)")
    if require_balances and not opening.get("amount") and not closing.get("amount"):
        raise ParseError(
            f"{source.value} has neither an opening (:60F:) nor a closing (:62F:) balance"
        )

    currency = closing.get("currency") or opening.get("currency")
    if currency:
        entries = [replace(e, currency=e.currency or currency) for e in entries]

    return InwardStatement(
        statement_reference=reference,
        account=account,
        source=source,
        statement_number=statement_no,
        sequence_number=sequence_no,
        opening_balance=opening.get("amount"),
        opening_balance_date=opening.get("date"),
        closing_balance=closing.get("amount"),
        closing_balance_date=closing.get("date"),
        currency=currency,
        swift=_mt_sender_bic(raw),
        entries=tuple(entries),
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"{source.value}:{account}:{statement_no or reference}",
    )


def parse_mt940(raw: str) -> InwardStatement:
    """Parse an MT940 Customer Statement Message."""
    return _parse_mt94x(raw, AckSource.MT940, require_balances=True)


def parse_mt950(raw: str) -> InwardStatement:
    """Parse an MT950 Statement Message (bank-to-bank)."""
    return _parse_mt94x(raw, AckSource.MT950, require_balances=True)


def parse_mt942(raw: str) -> InwardStatement:
    """Parse an MT942 Interim Transaction Report (no mandatory booked balances)."""
    return _parse_mt94x(raw, AckSource.MT942, require_balances=False)


def parse_mt900(raw: str, *, explicit_uetr: Optional[str] = None) -> InwardConfirmation:
    """Parse an MT900 Confirmation of Debit."""
    if not raw or not raw.strip():
        raise ParseError("empty MT900 payload")

    text = _mt_text_block(raw)
    field20 = _mt_field(text, "20")
    field21 = _mt_field(text, "21")

    uetr = (explicit_uetr or "").strip().lower() or _mt_block3_uetr(raw)
    if not uetr and field21 and _UUID_RE.fullmatch(field21):
        uetr = field21.lower()
    if not uetr:
        raise ParseError("MT900 has no UETR (block-3 tag 121, field 21, or explicit)")
    bank_reference = (field20 or "").strip()
    if not bank_reference:
        raise ParseError("MT900 has no field :20: (account-servicer reference)")

    money = _parse_32a(_mt_field(text, "32A"))
    return InwardConfirmation(
        uetr=uetr,
        bank_reference=bank_reference,
        source=AckSource.MT900,
        swift=_mt_sender_bic(raw),
        bank_role=BankRole.ACCOUNT_SERVICER,
        amount=money["amount"],
        currency=money["currency"],
        value_date=money["value_date"],
        ack_status="DEBITED",
        related_reference=field21,
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"MT900:{bank_reference}",
    )


def parse_mt19x(raw: str, *, explicit_uetr: Optional[str] = None) -> InwardConfirmation:
    """Parse an MT199 / MT299 free-format message (commonly a gpi status advice).

    Free-format text is NOT interpreted into a settlement outcome. The narrative
    is captured verbatim and the status is only set when the message states a
    recognised gpi status code in field ``:79:``.
    """
    if not raw or not raw.strip():
        raise ParseError("empty MT199/MT299 payload")

    mt = _mt_message_type(raw)
    source = AckSource.MT299 if mt == "299" else AckSource.MT199

    text = _mt_text_block(raw)
    field20 = _mt_field(text, "20")
    field21 = _mt_field(text, "21")
    narrative = _mt_field(text, "79") or ""

    uetr = (
        (explicit_uetr or "").strip().lower()
        or _mt_block3_uetr(raw)
        or _uetr_in(field21)
        or _uetr_in(narrative)
    )
    if not uetr:
        raise ParseError(f"{source.value} has no UETR to correlate on")
    bank_reference = (field20 or "").strip()
    if not bank_reference:
        raise ParseError(f"{source.value} has no field :20: (sender's reference)")

    status = None
    m = re.search(r"\b(ACCC|ACSC|ACSP|ACWC|RJCT|PDNG)\b", narrative.upper())
    if m:
        status = m.group(1)

    return InwardConfirmation(
        uetr=uetr,
        bank_reference=bank_reference,
        source=source,
        swift=_mt_sender_bic(raw),
        bank_role=BankRole.CORRESPONDENT,
        ack_status=status,
        related_reference=field21,
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"{source.value}:{bank_reference}",
    )


def parse_mt012(raw: str) -> SystemAck:
    """Parse an MT012 Sender Notification (the network delivered our message)."""
    if not raw or not raw.strip():
        raise ParseError("empty MT012 payload")
    mir = _mt_brace_tag(raw, "106")
    mur = _mt_brace_tag(raw, "108")
    if not mir and not mur:
        raise ParseError("MT012 has neither a MIR (tag 106) nor a MUR (tag 108)")
    return SystemAck(
        source=AckSource.MT012,
        mir=mir,
        mur=mur,
        receiver=_mt_brace_tag(raw, "102"),
        delivered=True,
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"MT012:{mir or mur}",
    )


def parse_mt019(raw: str) -> SystemAck:
    """Parse an MT019 Abort Notification — a NEGATIVE ack (message NOT delivered)."""
    if not raw or not raw.strip():
        raise ParseError("empty MT019 payload")
    mir = _mt_brace_tag(raw, "106")
    mur = _mt_brace_tag(raw, "108")
    if not mir and not mur:
        raise ParseError("MT019 has neither a MIR (tag 106) nor a MUR (tag 108)")
    return SystemAck(
        source=AckSource.MT019,
        mir=mir,
        mur=mur,
        reason_code=_mt_brace_tag(raw, "432"),
        receiver=_mt_brace_tag(raw, "102"),
        delivered=False,
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"MT019:{mir or mur}",
    )


# ---------------------------------------------------------------------------
# ISO 20022 status reports (pacs.002 / pain.002 / camt.029 / camt.056)
# ---------------------------------------------------------------------------


def _iter_named(elem: ET.Element, name: str) -> Iterator[ET.Element]:
    for e in elem.iter():
        if _local(e.tag) == name:
            yield e


def _child(elem: ET.Element, *path: str) -> Optional[ET.Element]:
    """Walk direct children by local name, so nested blocks are not confused."""
    cur: Optional[ET.Element] = elem
    for name in path:
        if cur is None:
            return None
        cur = next((c for c in cur if _local(c.tag) == name), None)
    return cur


def _child_text(elem: ET.Element, *path: str) -> Optional[str]:
    node = _child(elem, *path)
    if node is not None and node.text and node.text.strip():
        return node.text.strip()
    return None


def _first_el(elem: ET.Element, *names: str) -> Optional[ET.Element]:
    """First matching element by local name.

    Uses an explicit ``is not None`` test: an ``Element`` is falsy when it has no
    children, so ``_find(a) or _find(b)`` would skip leaf nodes such as ``Amt``.
    """
    for name in names:
        found = _find(elem, name)
        if found is not None:
            return found
    return None


def _root_xml(raw: str, label: str) -> ET.Element:
    if not raw or not raw.strip():
        raise ParseError(f"empty {label} payload")
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ParseError(f"{label} is not well-formed XML: {exc}") from exc


def _original_uetr(tx: ET.Element, explicit: Optional[str]) -> Optional[str]:
    uetr = _validated_uetr(explicit, source="ISO 20022", where="explicit uetr")
    for name in ("OrgnlUETR", "UETR"):
        val = _find_text(tx, name)
        if val:
            embedded = _validated_uetr(val, source="ISO 20022", where=name)
            if uetr and embedded != uetr:
                raise ParseError("ISO 20022 explicit uetr conflicts with payload UETR")
            uetr = embedded
    return uetr


def _iso_reason(tx: ET.Element, *containers: str) -> Optional[str]:
    """Return the reason code exactly as stated; never a paraphrase."""
    for container in containers:
        node = _find(tx, container)
        if node is None:
            continue
        rsn = _find(node, "Rsn")
        code = _find_text(rsn, "Cd") if rsn is not None else None
        if code:
            return code
        code = _find_text(node, "Cd")
        if code:
            return code
    return None


def _status_confirmation(
    raw: str,
    *,
    source: AckSource,
    tx: ET.Element,
    status: Optional[str],
    reference: Optional[str],
    explicit_uetr: Optional[str],
) -> InwardConfirmation:
    uetr = _original_uetr(tx, explicit_uetr)
    if not uetr:
        raise ParseError(f"{source.value} has no OrgnlUETR to correlate on")
    if not reference:
        raise ParseError(f"{source.value} has no usable original reference")

    amt_el = _first_el(tx, "IntrBkSttlmAmt", "Amt")
    amount = amt_el.text.strip() if amt_el is not None and amt_el.text else None
    currency = amt_el.get("Ccy") if amt_el is not None else None

    agt = _first_el(tx, "InstgAgt", "DbtrAgt")
    swift = None
    if agt is not None:
        swift = _find_text(agt, "BICFI") or _find_text(agt, "BIC")

    return InwardConfirmation(
        uetr=uetr,
        bank_reference=reference,
        source=source,
        swift=swift,
        bank_role=BankRole.CORRESPONDENT,
        amount=amount,
        currency=currency,
        ack_status=status,
        value_date=_find_text(tx, "IntrBkSttlmDt") or _find_text(tx, "AccptncDtTm"),
        related_reference=_find_text(tx, "OrgnlEndToEndId"),
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"{source.value}:{reference}",
    )


def parse_pacs002(
    raw: str, *, explicit_uetr: Optional[str] = None
) -> InwardConfirmation:
    """Parse a pacs.002 FI-to-FI Payment Status Report (ACSP / ACSC / RJCT ...)."""
    root = _root_xml(raw, "pacs.002")
    transactions = list(_iter_named(root, "TxInfAndSts"))
    if len(transactions) != 1:
        raise ParseError("pacs.002 requires exactly one TxInfAndSts element")
    tx = transactions[0]
    status = _find_text(tx, "TxSts")
    if not status:
        raise ParseError("pacs.002 has no TxSts (transaction status)")
    reference = (
        _find_text(tx, "AcctSvcrRef")
        or _find_text(tx, "OrgnlTxId")
        or _find_text(tx, "OrgnlInstrId")
        or _find_text(tx, "OrgnlEndToEndId")
        or _find_text(tx, "StsId")
    )
    conf = _status_confirmation(
        raw,
        source=AckSource.PACS_002,
        tx=tx,
        status=status.upper(),
        reference=reference,
        explicit_uetr=explicit_uetr,
    )
    reason = _iso_reason(tx, "StsRsnInf")
    return replace(
        conf, ack_status=f"{conf.ack_status}/{reason}" if reason else conf.ack_status
    )


def parse_pain002(
    raw: str, *, explicit_uetr: Optional[str] = None
) -> InwardConfirmation:
    """Parse a pain.002 Customer Payment Status Report."""
    root = _root_xml(raw, "pain.002")
    tx = _find(root, "TxInfAndSts")
    if tx is None:
        raise ParseError("pain.002 has no TxInfAndSts element")
    status = _find_text(tx, "TxSts")
    if not status:
        raise ParseError("pain.002 has no TxSts (transaction status)")
    reference = (
        _find_text(tx, "OrgnlEndToEndId")
        or _find_text(tx, "OrgnlInstrId")
        or _find_text(tx, "OrgnlTxId")
        or _find_text(tx, "StsId")
    )
    conf = _status_confirmation(
        raw,
        source=AckSource.PAIN_002,
        tx=tx,
        status=status.upper(),
        reference=reference,
        explicit_uetr=explicit_uetr,
    )
    reason = _iso_reason(tx, "StsRsnInf")
    return replace(
        conf, ack_status=f"{conf.ack_status}/{reason}" if reason else conf.ack_status
    )


def parse_camt029(
    raw: str, *, explicit_uetr: Optional[str] = None
) -> InwardConfirmation:
    """Parse a camt.029 Resolution of Investigation (recall/claim outcome)."""
    root = _root_xml(raw, "camt.029")
    tx = _first_el(root, "CxlDtls", "RsltnOfInvstgtn")
    if tx is None:
        tx = root
    status = (
        _find_text(root, "Conf")
        or _find_text(root, "CxlStsId")
        or _find_text(root, "Sts")
    )
    if not status:
        raise ParseError("camt.029 has no resolution status (Conf)")
    reference = (
        _find_text(root, "OrgnlEndToEndId")
        or _find_text(root, "OrgnlTxId")
        or _find_text(root, "OrgnlInstrId")
        or _find_text(root, "Id")
    )
    conf = _status_confirmation(
        raw,
        source=AckSource.CAMT_029,
        tx=tx,
        status=status.upper(),
        reference=reference,
        explicit_uetr=explicit_uetr,
    )
    reason = _iso_reason(root, "CxlStsRsnInf", "RsnInf")
    return replace(
        conf, ack_status=f"{conf.ack_status}/{reason}" if reason else conf.ack_status
    )


def parse_camt056(
    raw: str, *, explicit_uetr: Optional[str] = None
) -> InwardConfirmation:
    """Parse a camt.056 FI-to-FI Payment Cancellation Request.

    A cancellation REQUEST is not an outcome — it is captured with an explicit
    ``CANCELLATION_REQUESTED`` status so it can never be read as a settlement.
    """
    root = _root_xml(raw, "camt.056")
    tx = _find(root, "TxInf")
    if tx is None:
        raise ParseError("camt.056 has no TxInf element")
    reference = (
        _find_text(tx, "OrgnlEndToEndId")
        or _find_text(tx, "OrgnlTxId")
        or _find_text(tx, "OrgnlInstrId")
        or _find_text(tx, "CxlId")
    )
    conf = _status_confirmation(
        raw,
        source=AckSource.CAMT_056,
        tx=tx,
        status="CANCELLATION_REQUESTED",
        reference=reference,
        explicit_uetr=explicit_uetr,
    )
    reason = _iso_reason(tx, "CxlRsnInf")
    return replace(
        conf, ack_status=f"{conf.ack_status}/{reason}" if reason else conf.ack_status
    )


# ---------------------------------------------------------------------------
# camt.053 (Bank-to-Customer Statement)
# ---------------------------------------------------------------------------


def _camt_balance(stmt: ET.Element, *codes: str) -> Dict[str, Optional[str]]:
    """Return the balance whose type code matches, exactly as the bank stated it."""
    for bal in _iter_named(stmt, "Bal"):
        code = _find_text(bal, "Cd")
        if not code or code.upper() not in codes:
            continue
        amt = _child(bal, "Amt")
        amount = amt.text.strip() if amt is not None and amt.text else None
        if amount and (_child_text(bal, "CdtDbtInd") or "").upper() == "DBIT":
            amount = f"-{amount}"
        dt = _child(bal, "Dt")
        return {
            "amount": amount,
            "currency": amt.get("Ccy") if amt is not None else None,
            "date": (
                _find_text(dt, "Dt") or _find_text(dt, "DtTm")
                if dt is not None
                else None
            ),
        }
    return {"amount": None, "currency": None, "date": None}


def parse_camt053(raw: str) -> InwardStatement:
    """Parse an ISO 20022 camt.053 Bank-to-Customer Statement."""
    return _parse_camt_account_report(raw, AckSource.CAMT_053, "BkToCstmrStmt", "Stmt")


def parse_camt052(raw: str) -> InwardStatement:
    """Capture one ISO 20022 camt.052 account report without posting entries."""
    return _parse_camt_account_report(raw, AckSource.CAMT_052, "BkToCstmrAcctRpt", "Rpt")


def _parse_camt_account_report(
    raw: str, source: AckSource, envelope: str, report: str
) -> InwardStatement:
    root = _root_xml(raw, source.value)
    container = _find(root, envelope)
    if container is None:
        raise ParseError(f"{source.value} has no {envelope} element")
    reports = list(_iter_named(container, report))
    if len(reports) != 1:
        raise ParseError(f"{source.value} requires exactly one {report} element")
    stmt = reports[0]

    reference = _child_text(stmt, "Id")
    if not reference:
        raise ParseError(f"{source.value} has no {report}/Id (report reference)")

    acct = _child(stmt, "Acct")
    account = None
    if acct is not None:
        # Acct/Id is a container (Id/IBAN or Id/Othr/Id), so take the first
        # identifier that actually carries text rather than the first Id element.
        account = _find_text(acct, "IBAN")
        if not account:
            account = next(
                (
                    e.text.strip()
                    for e in _iter_named(acct, "Id")
                    if e.text and e.text.strip()
                ),
                None,
            )
    if not account:
        raise ParseError(f"{source.value} has no Acct/Id (account identification)")

    opening = _camt_balance(stmt, "OPBD", "PRCD")
    closing = _camt_balance(stmt, "CLBD", "CLAV")

    entries: List[StatementEntry] = []
    for ntry in _iter_named(stmt, "Ntry"):
        amt = _child(ntry, "Amt")
        refs = _find(ntry, "Refs")
        narrative = _find_text(ntry, "AddtlNtryInf") or _find_text(ntry, "RmtInf")
        owner_ref = None
        servicer_ref = _find_text(ntry, "AcctSvcrRef")
        uetr = None
        if refs is not None:
            owner_ref = _find_text(refs, "EndToEndId") or _find_text(refs, "InstrId")
            servicer_ref = servicer_ref or _find_text(refs, "AcctSvcrRef")
            # a statement entry is captured even when the UETR is malformed;
            # the bad value is simply not promoted into the correlation field.
            raw_uetr = (_find_text(refs, "UETR") or "").strip()
            uetr = raw_uetr.lower() if _UUID_RE.fullmatch(raw_uetr) else None
        val_dt = _child(ntry, "ValDt")
        book_dt = _child(ntry, "BookgDt")
        cdt_dbt = (_child_text(ntry, "CdtDbtInd") or "").upper() or None
        entries.append(
            StatementEntry(
                value_date=(
                    _find_text(val_dt, "Dt") or _find_text(val_dt, "DtTm")
                    if val_dt is not None
                    else None
                ),
                entry_date=(
                    _find_text(book_dt, "Dt") or _find_text(book_dt, "DtTm")
                    if book_dt is not None
                    else None
                ),
                credit_debit=cdt_dbt,
                is_reversal=(_child_text(ntry, "RvslInd") or "").lower() == "true",
                amount=amt.text.strip() if amt is not None and amt.text else None,
                currency=amt.get("Ccy") if amt is not None else None,
                transaction_type=_find_text(ntry, "Prtry") or _find_text(ntry, "Cd"),
                account_owner_reference=owner_ref,
                account_servicer_reference=servicer_ref,
                narrative=narrative,
                uetr=uetr or _uetr_in(narrative),
            )
        )

    svcr = _find(stmt, "Svcr")
    return InwardStatement(
        statement_reference=reference,
        account=account,
        source=source,
        statement_number=_child_text(stmt, "ElctrncSeqNb")
        or _child_text(stmt, "LglSeqNb"),
        opening_balance=opening["amount"],
        opening_balance_date=opening["date"],
        closing_balance=closing["amount"],
        closing_balance_date=closing["date"],
        currency=closing["currency"] or opening["currency"],
        swift=(
            _find_text(svcr, "BICFI") or _find_text(svcr, "BIC")
            if svcr is not None
            else None
        ),
        entries=tuple(entries),
        raw_payload_hash=payload_hash(raw),
        evidence_ref=f"{source.value}:{account}:{reference}",
    )


# ---------------------------------------------------------------------------
# Bank API pull (NOT a delivered bank message)
# ---------------------------------------------------------------------------

_MONEY_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


def _api_amount(value: object) -> Optional[str]:
    """Money from a JSON feed, as an exact string. Floats are rejected.

    A float has already lost the bank's exact figure by the time it arrives, so
    accepting it would store a number the bank never stated. Fail closed and
    make the feed send a string.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        raise ParseError(
            f"bank-api amount {value!r} is a float; send the exact decimal as a "
            "string so no precision is lost"
        )
    text = str(value).strip().replace(",", "")
    if not text or not _MONEY_RE.fullmatch(text):
        return None
    return text


def _uuid_or_none(value: object) -> Optional[str]:
    """A lowercase UETR when the value is exactly a UUID, otherwise None."""
    if not isinstance(value, str):
        return None
    val = value.strip()
    return val.lower() if _UUID_RE.fullmatch(val) else None


def _bank_api_entry_uetr(entry: Dict[str, object]) -> Optional[str]:
    """Best-effort UETR for a bank-API entry — never fabricated.

    Preference order:
      1. an explicit ``uetr`` field on the normalised entry;
      2. ``uetr`` / ``endToEndId`` inside the entry's upstream payload (the
         bank's own JSON object for this movement, when the collector carried
         it through);
      3. ``accountServicerReference`` when it is itself a UETR-format UUID —
         KoreNet instruction echoes use the UETR as the servicer reference.

    A non-UUID value is simply not a UETR, so it is left NULL rather than
    promoted into the correlation field (same convention as camt.053).
    """
    uetr = _uuid_or_none(entry.get("uetr"))
    if uetr:
        return uetr
    upstream = entry.get("upstreamPayload")
    if isinstance(upstream, str):
        try:
            upstream = json.loads(upstream)
        except (json.JSONDecodeError, TypeError):
            upstream = None
    if isinstance(upstream, dict):
        for key in ("uetr", "UETR", "endToEndId", "EndToEndId"):
            uetr = _uuid_or_none(upstream.get(key))
            if uetr:
                return uetr
    return _uuid_or_none(entry.get("accountServicerReference"))


def parse_bank_api_statement(raw: str) -> InwardStatement:
    """Parse a NORMALISED bank-API statement collected by the inward collector.

    This is deliberately NOT a bank message parser. The collector pulls a bank's
    own JSON (e.g. Investec ``/za/pb/v1/accounts/{id}/transactions``) and presents
    it in a normalised shape; the untouched upstream response travels alongside as
    ``rawPayload`` so the original is always recoverable.

    Strict: an entry without an amount is rejected rather than stored as a
    movement of unknown size, and no reference is ever synthesised.
    """
    if not raw or not raw.strip():
        raise ParseError("empty bank-api statement payload")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ParseError(f"bank-api statement is not valid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ParseError("bank-api statement must be a JSON object")

    account = str(doc.get("account") or "").strip()
    if not account:
        raise ParseError("bank-api statement has no account")
    reference = str(doc.get("statementReference") or "").strip()
    if not reference:
        raise ParseError("bank-api statement has no statementReference")
    bank_name = (doc.get("bankName") or "").strip() or None
    if not bank_name:
        raise ParseError("bank-api statement has no bankName (provenance required)")

    currency = (doc.get("currency") or "").strip() or None
    raw_entries = doc.get("entries")
    if not isinstance(raw_entries, list):
        raise ParseError("bank-api statement has no entries array")

    entries: List[StatementEntry] = []
    for i, e in enumerate(raw_entries, start=1):
        if not isinstance(e, dict):
            raise ParseError(f"bank-api entry {i} is not an object")
        amount = _api_amount(e.get("amount"))
        if amount is None:
            raise ParseError(f"bank-api entry {i} has no usable amount")
        transaction_type = (e.get("transactionType") or None)
        is_instruction_echo = (
            str(transaction_type or "").strip().upper() == "INSTRUCTION_ECHO"
        )
        cd = (e.get("creditDebit") or "").strip().upper()
        if is_instruction_echo:
            # An instruction echo is evidence of what was instructed, not a
            # bank-booked movement. Persisting CRDT/DBIT here makes it
            # indistinguishable from a beneficiary credit for consumers that
            # read direction alone, so the type and the absence of a movement
            # direction are both mandatory in the normalised evidence row.
            if cd:
                raise ParseError(
                    f"bank-api entry {i} instruction echo must not carry creditDebit"
                )
            cd = None
        elif cd not in ("CRDT", "DBIT"):
            raise ParseError(
                f"bank-api entry {i} creditDebit must be CRDT or DBIT, got {cd!r}"
            )
        narrative = (e.get("narrative") or None)
        entries.append(
            StatementEntry(
                value_date=(e.get("valueDate") or None),
                entry_date=(e.get("entryDate") or None),
                credit_debit=cd,
                amount=amount,
                currency=(e.get("currency") or currency),
                transaction_type=transaction_type,
                account_owner_reference=(e.get("accountOwnerReference") or None),
                account_servicer_reference=(e.get("accountServicerReference") or None),
                narrative=narrative,
                uetr=_bank_api_entry_uetr(e) or _uetr_in(narrative),
            )
        )

    upstream = doc.get("upstreamPayload")
    upstream_raw = (
        upstream
        if isinstance(upstream, str)
        else (json.dumps(upstream, separators=(",", ":"), sort_keys=True) if upstream else None)
    )
    return InwardStatement(
        statement_reference=reference,
        account=account,
        source=AckSource.BANK_API,
        opening_balance=_api_amount(doc.get("openingBalance")),
        closing_balance=_api_amount(doc.get("closingBalance")),
        currency=currency,
        swift=(doc.get("swift") or None),
        bank_name=bank_name,
        entries=tuple(entries),
        raw_payload_hash=payload_hash(upstream_raw if upstream_raw else raw),
        raw_payload=upstream_raw,
        evidence_ref=f"bank.api:{bank_name}:{account}:{reference}",
    )
