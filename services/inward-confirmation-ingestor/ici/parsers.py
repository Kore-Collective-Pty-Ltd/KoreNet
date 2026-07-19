"""Parsers for genuine inbound bank confirmations.

Two real formats:

* **SWIFT MT910** (Confirmation of Credit) — block structure ``{1:}{2:}{3:}{4:..-}{5:}``.
  The UETR is in block 3 tag ``121``; the inward / account-servicer reference is
  text-block field ``:20:``; related reference is ``:21:``; value/ccy/amount is
  ``:32A:``.
* **ISO 20022 camt.054** (Bank-to-Customer Debit/Credit Notification) — the
  account-servicer reference is ``Ntry/NtryDtls/TxDtls/Refs/AcctSvcrRef`` (falling
  back to the ``Ntry`` level), the UETR is ``Refs/UETR``.

Both are strict: if the mandatory correlation key (UETR) or the inward reference
is absent, parsing raises — we never fabricate a reference.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Dict, Optional

from .models import AckSource, BankRole, InwardConfirmation, payload_hash

_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


class ParseError(ValueError):
    """Raised when a payload is malformed or missing a mandatory field."""


# ---------------------------------------------------------------------------
# MT910
# ---------------------------------------------------------------------------


def _mt_block3_uetr(raw: str) -> Optional[str]:
    # Block 3, tag 121 carries the UETR: {3:{121:uuid}...}
    m = re.search(r"\{121:(" + _UUID_RE.pattern + r")\}", raw)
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


def _parse_32a(value: Optional[str]) -> Dict[str, Optional[str]]:
    # :32A: = YYMMDD + 3-char currency + amount (comma decimal separator).
    if not value:
        return {"value_date": None, "currency": None, "amount": None}
    m = re.match(r"^(\d{6})([A-Z]{3})([0-9,]+)$", value.strip())
    if not m:
        return {"value_date": None, "currency": None, "amount": None}
    yymmdd, ccy, amt = m.groups()
    year = 2000 + int(yymmdd[0:2])
    iso_date = f"{year:04d}-{yymmdd[2:4]}-{yymmdd[4:6]}"
    return {"value_date": iso_date, "currency": ccy, "amount": amt.replace(",", ".")}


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
        raise ParseError("MT910 has no UETR (block-3 tag 121, field 21, or explicit)")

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

    entry = _find(root, "Ntry")
    if entry is None:
        raise ParseError("camt.054 has no Ntry (entry) element")

    # References live under Ntry/NtryDtls/TxDtls/Refs, with Ntry-level fallbacks.
    refs = _find(entry, "Refs")
    uetr = (explicit_uetr or "").strip().lower()
    if not uetr and refs is not None:
        uetr = (_find_text(refs, "UETR") or "").strip().lower()
    if not uetr:
        # some notifications carry UETR at the entry level
        uetr = (_find_text(entry, "UETR") or "").strip().lower()
    if not uetr:
        raise ParseError("camt.054 has no UETR reference")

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
    if cdt_dbt and cdt_dbt.upper() != "CRDT":
        raise ParseError(f"camt.054 entry is not a credit (CdtDbtInd={cdt_dbt})")

    amt_el = _find(entry, "Amt")
    amount = amt_el.text.strip() if amt_el is not None and amt_el.text else None
    currency = amt_el.get("Ccy") if amt_el is not None else None
    status = _find_text(entry, "Sts") or "BOOK"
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
