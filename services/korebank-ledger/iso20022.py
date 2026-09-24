"""KoreBank ISO 20022 payments module — real validation & message building.

Implements the actual algorithms and message structures used on the payment rails:

  * IBAN validation via the real ISO 13616 mod-97-10 checksum (rearrange + convert
    letters to digits + mod 97 == 1).
  * BIC (ISO 9362) structural validation (8 or 11 chars: bank/country/location[/branch]).
  * UETR generation (RFC 4122 v4 UUID — the SWIFT gpi unique end-to-end reference).
  * pacs.008 (FIToFICustomerCreditTransfer) and pacs.002 (PaymentStatusReport)
    XML builders with correct namespaces, and a camt.053-style statement line.

This module BUILDS and VALIDATES messages only. It never transmits to a rail and
never executes a payment — transmission/settlement is a gated runbook action.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from xml.sax.saxutils import escape

from money import Money

__all__ = [
    "Iso20022Error", "validate_iban", "validate_bic", "generate_uetr",
    "build_pacs008", "build_pacs002", "build_camt053_entry",
]

_BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
_IBAN_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{1,30}$")


class Iso20022Error(Exception):
    """Raised on malformed identifiers or message inputs (fail-closed)."""


# --------------------------------------------------------------------------- IBAN

def validate_iban(iban: str) -> bool:
    """Validate an IBAN using the ISO 13616 mod-97-10 checksum (real)."""
    s = re.sub(r"\s+", "", iban).upper()
    if not _IBAN_RE.match(s) or len(s) < 15 or len(s) > 34:
        return False
    # move first 4 chars to the end, convert letters A-Z -> 10-35, mod 97 == 1
    rearranged = s[4:] + s[:4]
    digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)
    return int(digits) % 97 == 1


# --------------------------------------------------------------------------- BIC

def validate_bic(bic: str) -> bool:
    """Validate a BIC/SWIFT code structurally (ISO 9362)."""
    return bool(_BIC_RE.match((bic or "").upper()))


# --------------------------------------------------------------------------- UETR

def generate_uetr() -> str:
    """Generate a SWIFT gpi UETR (RFC 4122 v4 UUID, lowercase)."""
    return str(uuid.uuid4())


# --------------------------------------------------------------------------- pacs.008

def build_pacs008(
    *,
    msg_id: str,
    uetr: str,
    amount: Money,
    debtor_name: str,
    debtor_iban: str,
    debtor_agent_bic: str,
    creditor_name: str,
    creditor_iban: str,
    creditor_agent_bic: str,
    remittance_info: str = "",
    settlement_date: Optional[str] = None,
) -> str:
    """Build a pacs.008.001.08 FI-to-FI Customer Credit Transfer XML.

    Validates every identifier before emitting; raises Iso20022Error on any
    structural problem so a malformed message can never be produced.
    """
    _require(validate_iban(debtor_iban), f"invalid debtor IBAN: {debtor_iban}")
    _require(validate_iban(creditor_iban), f"invalid creditor IBAN: {creditor_iban}")
    _require(validate_bic(debtor_agent_bic), f"invalid debtor BIC: {debtor_agent_bic}")
    _require(validate_bic(creditor_agent_bic), f"invalid creditor BIC: {creditor_agent_bic}")
    _require(_is_uuid_v4(uetr), f"invalid UETR: {uetr}")
    _require(not amount.is_negative and not amount.is_zero, "amount must be positive")

    now = datetime.now(timezone.utc)
    sttl = settlement_date or now.date().isoformat()
    amt = amount.to_string()
    ccy = amount.currency
    ns = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{ns}">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{escape(msg_id)}</MsgId>
      <CreDtTm>{now.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{escape(msg_id)}</InstrId>
        <EndToEndId>{escape(msg_id)}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{ccy}">{amt}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{sttl}</IntrBkSttlmDt>
      <Dbtr><Nm>{escape(debtor_name)}</Nm></Dbtr>
      <DbtrAcct><Id><IBAN>{debtor_iban.upper()}</IBAN></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{debtor_agent_bic.upper()}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{creditor_agent_bic.upper()}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{escape(creditor_name)}</Nm></Cdtr>
      <CdtrAcct><Id><IBAN>{creditor_iban.upper()}</IBAN></Id></CdtrAcct>
      <RmtInf><Ustrd>{escape(remittance_info)}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


# --------------------------------------------------------------------------- pacs.002

def build_pacs002(*, msg_id: str, original_msg_id: str, uetr: str,
                  status: str, reason_code: str = "") -> str:
    """Build a pacs.002.001.10 Payment Status Report.

    ``status`` is an ISO 20022 transaction status: ACSP (accepted, settlement in
    process), ACCC (settlement completed), RJCT (rejected), PDNG (pending).
    """
    _require(status in {"ACSP", "ACCC", "RJCT", "PDNG", "ACSC"},
             f"invalid status: {status}")
    _require(_is_uuid_v4(uetr), f"invalid UETR: {uetr}")
    now = datetime.now(timezone.utc)
    ns = "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10"
    reason = (f"<StsRsnInf><Rsn><Cd>{escape(reason_code)}</Cd></Rsn></StsRsnInf>"
              if reason_code else "")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{ns}">
  <FIToFIPmtStsRpt>
    <GrpHdr>
      <MsgId>{escape(msg_id)}</MsgId>
      <CreDtTm>{now.isoformat()}</CreDtTm>
    </GrpHdr>
    <TxInfAndSts>
      <OrgnlEndToEndId>{escape(original_msg_id)}</OrgnlEndToEndId>
      <UETR>{uetr}</UETR>
      <TxSts>{status}</TxSts>
      {reason}
    </TxInfAndSts>
  </FIToFIPmtStsRpt>
</Document>"""


# --------------------------------------------------------------------------- camt.053

def build_camt053_entry(*, amount: Money, credit_debit: str, booking_date: str,
                        reference: str) -> Dict[str, str]:
    """Build a single camt.053 statement entry (bank-to-customer statement line)."""
    _require(credit_debit in {"CRDT", "DBIT"}, "credit_debit must be CRDT|DBIT")
    return {
        "amount": amount.to_string(),
        "currency": amount.currency,
        "creditDebitIndicator": credit_debit,
        "status": "BOOK",
        "bookingDate": booking_date,
        "reference": reference,
    }


# --------------------------------------------------------------------------- helpers

def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise Iso20022Error(msg)


def _is_uuid_v4(value: str) -> bool:
    try:
        return uuid.UUID(value).version == 4
    except (ValueError, AttributeError, TypeError):
        return False
