"""Enhancement #6 — ISO 20022 Native Message Canonicalization.

A single canonical internal payment/reporting model plus real serializers /
parsers for the ISO 20022 messages KoreNet needs:

    pain.001  Customer Credit Transfer Initiation
    pain.002  Payment Status Report
    pacs.008  FI-to-FI Customer Credit Transfer
    camt.052  Bank-to-Customer Account Report       (intraday; generate + parse)
    camt.053  Bank-to-Customer Statement            (generate + parse, round-trip)
    camt.054  Bank-to-Customer Debit/Credit Notif.  (generate + parse)

Everything is driven from :class:`CanonicalPayment` / :class:`CanonicalEntry`
so the rest of the platform speaks one internal shape and ISO is a boundary
concern. Amounts use exact minor units (never float); the UETR is validated to
the KoreNet 36-alphanumeric canonical form on the way in.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from .money import Money, currency_exponent
from .uetr import UetrService

_NS = {
    "pain.001": "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09",
    "pain.002": "urn:iso:std:iso:20022:tech:xsd:pain.002.001.10",
    "pacs.008": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08",
    "camt.052": "urn:iso:std:iso:20022:tech:xsd:camt.052.001.08",
    "camt.053": "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08",
    "camt.054": "urn:iso:std:iso:20022:tech:xsd:camt.054.001.08",
}

_uetr = UetrService()


def _amount_str(money: Money) -> str:
    exp = currency_exponent(money.currency)
    return f"{money.as_decimal():.{exp}f}"


def _localname(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _sub(parent: ET.Element, tag: str, text: Optional[str] = None) -> ET.Element:
    el = ET.SubElement(parent, tag)
    if text is not None:
        el.text = text
    return el


def _append_camt_balance(parent: ET.Element, code: str, bal: "Money") -> None:
    """Append a camt Bal block (shared by camt.052 / camt.053)."""
    b = _sub(parent, "Bal")
    _sub(_sub(_sub(b, "Tp"), "CdOrPrtry"), "Cd", code)
    _sub(b, "Amt", _amount_str(bal)).set("Ccy", bal.currency)
    _sub(b, "CdtDbtInd", "CRDT" if bal.minor >= 0 else "DBIT")


def _append_camt_entry(parent: ET.Element, entry: "CanonicalEntry") -> None:
    """Append a camt Ntry block (shared by camt.052 / camt.053 / camt.054)."""
    ntry = _sub(parent, "Ntry")
    _sub(ntry, "Amt", _amount_str(entry.amount)).set("Ccy", entry.amount.currency)
    _sub(ntry, "CdtDbtInd", entry.credit_debit)
    _sub(ntry, "Sts", "BOOK")
    if entry.value_date:
        _sub(_sub(ntry, "ValDt"), "Dt", entry.value_date.isoformat())
    dtls = _sub(_sub(ntry, "NtryDtls"), "TxDtls")
    refs = _sub(dtls, "Refs")
    if entry.uetr:
        _sub(refs, "UETR", entry.uetr)
    if entry.reference:
        _sub(refs, "EndToEndId", entry.reference)
    if entry.counterparty:
        _sub(_sub(_sub(dtls, "RltdPties"), "Cdtr"), "Nm", entry.counterparty)


@dataclass
class CanonicalPayment:
    amount: Money
    debtor_name: str
    debtor_account: str
    debtor_agent_bic: str
    creditor_name: str
    creditor_account: str
    creditor_agent_bic: str
    uetr: str = ""
    end_to_end_id: str = ""
    instruction_id: str = ""
    remittance_info: str = ""
    value_date: Optional[date] = None
    corridor: str = ""
    purpose: str = ""

    def __post_init__(self) -> None:
        if self.uetr:
            self.uetr = _uetr.validate(self.uetr)
        else:
            self.uetr = _uetr.generate()
        self.end_to_end_id = self.end_to_end_id or self.uetr[:16]
        self.instruction_id = self.instruction_id or self.uetr[:20]
        self.value_date = self.value_date or datetime.now(timezone.utc).date()

    def to_dict(self) -> dict:
        return {
            "uetr": self.uetr,
            "end_to_end_id": self.end_to_end_id,
            "instruction_id": self.instruction_id,
            "amount": self.amount.to_dict(),
            "debtor": {"name": self.debtor_name, "account": self.debtor_account,
                       "agent_bic": self.debtor_agent_bic},
            "creditor": {"name": self.creditor_name, "account": self.creditor_account,
                         "agent_bic": self.creditor_agent_bic},
            "remittance_info": self.remittance_info,
            "value_date": self.value_date.isoformat() if self.value_date else None,
            "corridor": self.corridor,
            "purpose": self.purpose,
        }


@dataclass
class CanonicalEntry:
    amount: Money
    credit_debit: str          # "CRDT" | "DBIT"
    uetr: str = ""
    reference: str = ""
    value_date: Optional[date] = None
    counterparty: str = ""

    def to_dict(self) -> dict:
        return {
            "amount": self.amount.to_dict(),
            "credit_debit": self.credit_debit,
            "uetr": self.uetr,
            "reference": self.reference,
            "value_date": self.value_date.isoformat() if self.value_date else None,
            "counterparty": self.counterparty,
        }


class Iso20022Serializer:
    """Builds/parses ISO 20022 XML from/to the canonical model."""

    @staticmethod
    def _serialize(root: ET.Element) -> str:
        return ET.tostring(root, encoding="unicode")

    # ── pain.001 ────────────────────────────────────────────────────────
    def to_pain001(self, payment: CanonicalPayment, *, msg_id: Optional[str] = None) -> str:
        ns = _NS["pain.001"]
        doc = ET.Element("Document", {"xmlns": ns})
        cstmr = _sub(doc, "CstmrCdtTrfInitn")
        grp = _sub(cstmr, "GrpHdr")
        _sub(grp, "MsgId", msg_id or payment.uetr)
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        _sub(grp, "NbOfTxs", "1")
        _sub(grp, "CtrlSum", _amount_str(payment.amount))

        pmt = _sub(cstmr, "PmtInf")
        _sub(pmt, "PmtInfId", payment.instruction_id)
        _sub(pmt, "PmtMtd", "TRF")
        _sub(pmt, "ReqdExctnDt", payment.value_date.isoformat())
        dbtr = _sub(pmt, "Dbtr")
        _sub(dbtr, "Nm", payment.debtor_name)
        dbtr_acct = _sub(pmt, "DbtrAcct")
        _sub(_sub(dbtr_acct, "Id"), "IBAN", payment.debtor_account)
        _sub(_sub(_sub(pmt, "DbtrAgt"), "FinInstnId"), "BICFI", payment.debtor_agent_bic)

        tx = _sub(pmt, "CdtTrfTxInf")
        pmt_id = _sub(tx, "PmtId")
        _sub(pmt_id, "InstrId", payment.instruction_id)
        _sub(pmt_id, "EndToEndId", payment.end_to_end_id)
        _sub(pmt_id, "UETR", payment.uetr)
        amt = _sub(tx, "Amt")
        _sub(amt, "InstdAmt", _amount_str(payment.amount)).set("Ccy", payment.amount.currency)
        _sub(_sub(_sub(tx, "CdtrAgt"), "FinInstnId"), "BICFI", payment.creditor_agent_bic)
        cdtr = _sub(tx, "Cdtr")
        _sub(cdtr, "Nm", payment.creditor_name)
        _sub(_sub(_sub(tx, "CdtrAcct"), "Id"), "IBAN", payment.creditor_account)
        if payment.remittance_info:
            _sub(_sub(tx, "RmtInf"), "Ustrd", payment.remittance_info)
        return self._serialize(doc)

    # ── pacs.008 ────────────────────────────────────────────────────────
    def to_pacs008(self, payment: CanonicalPayment, *, msg_id: Optional[str] = None) -> str:
        ns = _NS["pacs.008"]
        doc = ET.Element("Document", {"xmlns": ns})
        fitofi = _sub(doc, "FIToFICstmrCdtTrf")
        grp = _sub(fitofi, "GrpHdr")
        _sub(grp, "MsgId", msg_id or payment.uetr)
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        _sub(grp, "NbOfTxs", "1")
        sttlm = _sub(grp, "SttlmInf")
        _sub(sttlm, "SttlmMtd", "CLRG")

        tx = _sub(fitofi, "CdtTrfTxInf")
        pmt_id = _sub(tx, "PmtId")
        _sub(pmt_id, "InstrId", payment.instruction_id)
        _sub(pmt_id, "EndToEndId", payment.end_to_end_id)
        _sub(pmt_id, "TxId", payment.uetr)
        _sub(pmt_id, "UETR", payment.uetr)
        amt = _sub(tx, "IntrBkSttlmAmt")
        _sub(amt, "Amt", _amount_str(payment.amount)).set("Ccy", payment.amount.currency)
        _sub(tx, "IntrBkSttlmDt", payment.value_date.isoformat())
        _sub(_sub(_sub(tx, "DbtrAgt"), "FinInstnId"), "BICFI", payment.debtor_agent_bic)
        _sub(_sub(_sub(tx, "CdtrAgt"), "FinInstnId"), "BICFI", payment.creditor_agent_bic)
        dbtr = _sub(tx, "Dbtr")
        _sub(dbtr, "Nm", payment.debtor_name)
        _sub(_sub(_sub(tx, "DbtrAcct"), "Id"), "IBAN", payment.debtor_account)
        cdtr = _sub(tx, "Cdtr")
        _sub(cdtr, "Nm", payment.creditor_name)
        _sub(_sub(_sub(tx, "CdtrAcct"), "Id"), "IBAN", payment.creditor_account)
        if payment.remittance_info:
            _sub(_sub(tx, "RmtInf"), "Ustrd", payment.remittance_info)
        return self._serialize(doc)

    # ── pain.002 ────────────────────────────────────────────────────────
    def to_pain002(self, payment: CanonicalPayment, *, status: str, reason: str = "",
                   msg_id: Optional[str] = None) -> str:
        ns = _NS["pain.002"]
        doc = ET.Element("Document", {"xmlns": ns})
        rpt = _sub(doc, "CstmrPmtStsRpt")
        grp = _sub(rpt, "GrpHdr")
        _sub(grp, "MsgId", msg_id or f"STS-{payment.uetr}")
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        info = _sub(rpt, "OrgnlPmtInfAndSts")
        _sub(info, "OrgnlPmtInfId", payment.instruction_id)
        tx = _sub(info, "TxInfAndSts")
        _sub(tx, "OrgnlEndToEndId", payment.end_to_end_id)
        _sub(tx, "UETR", payment.uetr)
        _sub(tx, "TxSts", status)  # ACSP | ACCC | RJCT | PDNG
        if reason:
            sts_rsn = _sub(tx, "StsRsnInf")
            _sub(_sub(sts_rsn, "Rsn"), "Cd", reason)
        return self._serialize(doc)

    # ── camt.053 (generate) ─────────────────────────────────────────────
    def to_camt053(self, *, account_id: str, currency: str, opening: Money,
                   closing: Money, entries: List[CanonicalEntry],
                   statement_id: Optional[str] = None) -> str:
        ns = _NS["camt.053"]
        doc = ET.Element("Document", {"xmlns": ns})
        stmt_root = _sub(doc, "BkToCstmrStmt")
        grp = _sub(stmt_root, "GrpHdr")
        _sub(grp, "MsgId", statement_id or f"STMT-{account_id}")
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        stmt = _sub(stmt_root, "Stmt")
        _sub(stmt, "Id", statement_id or f"STMT-{account_id}")
        acct = _sub(stmt, "Acct")
        othr = _sub(_sub(acct, "Id"), "Othr")
        _sub(othr, "Id", account_id)

        for code, bal in (("OPBD", opening), ("CLBD", closing)):
            _append_camt_balance(stmt, code, bal)

        for entry in entries:
            _append_camt_entry(stmt, entry)
        return self._serialize(doc)

    def to_camt052(self, *, account_id: str, currency: str, opening: Money,
                   closing: Money, entries: List[CanonicalEntry],
                   report_id: Optional[str] = None) -> str:
        """camt.052 Bank-to-Customer Account Report (intraday/interim)."""
        ns = _NS["camt.052"]
        doc = ET.Element("Document", {"xmlns": ns})
        rpt_root = _sub(doc, "BkToCstmrAcctRpt")
        grp = _sub(rpt_root, "GrpHdr")
        _sub(grp, "MsgId", report_id or f"RPT-{account_id}")
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        rpt = _sub(rpt_root, "Rpt")
        _sub(rpt, "Id", report_id or f"RPT-{account_id}")
        acct = _sub(rpt, "Acct")
        othr = _sub(_sub(acct, "Id"), "Othr")
        _sub(othr, "Id", account_id)

        # camt.052 uses an interim booked balance (ITBD) for the closing figure.
        for code, bal in (("OPBD", opening), ("ITBD", closing)):
            _append_camt_balance(rpt, code, bal)

        for entry in entries:
            _append_camt_entry(rpt, entry)
        return self._serialize(doc)

    def to_camt054(self, *, account_id: str, entries: List[CanonicalEntry],
                   notification_id: Optional[str] = None) -> str:
        """camt.054 Bank-to-Customer Debit/Credit Notification (entries only)."""
        ns = _NS["camt.054"]
        doc = ET.Element("Document", {"xmlns": ns})
        ntfctn_root = _sub(doc, "BkToCstmrDbtCdtNtfctn")
        grp = _sub(ntfctn_root, "GrpHdr")
        _sub(grp, "MsgId", notification_id or f"NTFCTN-{account_id}")
        _sub(grp, "CreDtTm", datetime.now(timezone.utc).isoformat())
        ntfctn = _sub(ntfctn_root, "Ntfctn")
        _sub(ntfctn, "Id", notification_id or f"NTFCTN-{account_id}")
        acct = _sub(ntfctn, "Acct")
        othr = _sub(_sub(acct, "Id"), "Othr")
        _sub(othr, "Id", account_id)

        for entry in entries:
            _append_camt_entry(ntfctn, entry)
        return self._serialize(doc)

    # ── camt.053 (parse) ────────────────────────────────────────────────
    def parse_camt053(self, xml: str) -> List[CanonicalEntry]:
        return self._parse_entries(xml)

    def parse_camt052(self, xml: str) -> List[CanonicalEntry]:
        return self._parse_entries(xml)

    def parse_camt054(self, xml: str) -> List[CanonicalEntry]:
        return self._parse_entries(xml)

    def _parse_entries(self, xml: str) -> List[CanonicalEntry]:
        """Extract canonical entries from any camt.05x report/statement/notif."""
        root = ET.fromstring(xml)
        entries: List[CanonicalEntry] = []
        for el in root.iter():
            if _localname(el.tag) == "Ntry":
                entries.append(self._parse_entry(el))
        return entries

    def _parse_entry(self, ntry: ET.Element) -> CanonicalEntry:
        credit_debit = "CRDT"
        uetr = ""
        reference = ""
        value_date: Optional[date] = None
        counterparty = ""
        amount_text = None
        currency = ""
        for el in ntry.iter():
            name = _localname(el.tag)
            if name == "Amt" and amount_text is None:
                amount_text = el.text
                currency = el.get("Ccy", "")
            elif name == "CdtDbtInd" and el.text:
                credit_debit = el.text
            elif name == "UETR" and el.text:
                uetr = el.text
            elif name == "EndToEndId" and el.text and not reference:
                reference = el.text
            elif name == "Dt" and el.text and value_date is None:
                try:
                    value_date = date.fromisoformat(el.text)
                except ValueError:
                    value_date = None
            elif name == "Nm" and el.text and not counterparty:
                counterparty = el.text
        money = Money.of(Decimal(amount_text or "0"), currency or "ZAR")
        return CanonicalEntry(
            amount=money, credit_debit=credit_debit, uetr=uetr,
            reference=reference, value_date=value_date, counterparty=counterparty,
        )
