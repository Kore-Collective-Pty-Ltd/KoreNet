"""EMP201 (Monthly Employer Declaration) model + channel payload builders.

EMP201 carries the month's PAYE, SDL and UIF liabilities less any Employment
Tax Incentive (ETI) utilised, plus penalties/interest. SARS assigns a Payment
Reference Number (PRN) on declaration; payment against that PRN rides the
employer's normal bank channel (consolidated PAYE account since the 2010
rework — a single PRN references PAYE+SDL+UIF).

Builders produce three artefact shapes:

  * ``to_canonical_dict`` — the platform's sealed internal representation.
  * ``to_easyfile_csv`` — the e@syFile Employer import layout (one record per
    period: employer refs, contact block, liability amounts, declaration). The
    operator imports the file in e@syFile and submits from the application —
    the human rail when no machine channel is enrolled.
  * ``to_https_envelope`` — the submission document POSTed over the SARS
    Secure Web: HTTPS (Direct Data Flow) channel. The channel contract is
    enrolment-based (client certificate + enrolled eFiling profile); the
    envelope follows the third-party data submission shape and the concrete
    BRS XSD revision is driven by ``SARS_CHANNEL_SCHEMA_VERSION``.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional

from money import Money

__all__ = [
    "Emp201Error",
    "Emp201Declaration",
    "Emp201Contact",
    "ZA_PERIOD_RE",
]

ZA_PERIOD_RE = re.compile(r"^\d{6}$")  # YYYYMM


class Emp201Error(ValueError):
    """Raised on an invalid EMP201 declaration."""


@dataclass(frozen=True)
class Emp201Contact:
    """Representative taxpayer block (SARS EMP201 Step 2 — mandatory)."""

    first_name: str
    surname: str
    position: str
    phone: str

    def validate(self) -> None:
        if not self.first_name.strip() or not self.surname.strip():
            raise Emp201Error("contact first name and surname are mandatory")
        if not self.position.strip():
            raise Emp201Error("contact position held at business is mandatory")
        if not self.phone.strip():
            raise Emp201Error("contact business/cell phone is mandatory")


@dataclass(frozen=True)
class Emp201Declaration:
    """A single EMP201 monthly employer declaration (one paying entity/period)."""

    paye_ref: str          # 10-digit PAYE employer reference
    uif_ref: str           # UIF employer reference ("U" series)
    sdl_ref: str           # SDL employer reference ("L" series)
    period: str            # YYYYMM
    paye: Money
    sdl: Money
    uif: Money
    eti_utilised: Money
    penalty_interest: Money
    contact: Emp201Contact
    eti_claimed: bool = False
    prn: Optional[str] = None  # SARS-assigned Payment Reference Number

    def validate(self) -> None:
        if not ZA_PERIOD_RE.match(self.period or ""):
            raise Emp201Error("period must be YYYYMM")
        for name, ref in (("paye_ref", self.paye_ref), ("uif_ref", self.uif_ref), ("sdl_ref", self.sdl_ref)):
            if not (ref or "").strip():
                raise Emp201Error(f"{name} is mandatory")
        for name, m in (("paye", self.paye), ("sdl", self.sdl), ("uif", self.uif),
                        ("eti_utilised", self.eti_utilised), ("penalty_interest", self.penalty_interest)):
            if m.currency != "ZAR":
                raise Emp201Error(f"{name} must be ZAR (EMP201 is a ZA declaration)")
            if m.amount < Decimal("0"):
                raise Emp201Error(f"{name} cannot be negative")
        self.contact.validate()
        if self.prn and not re.match(r"^PRN-\d{6}-[0-9A-F]{8}$", self.prn):
            raise Emp201Error("prn must match PRN-YYYYMM-XXXXXXXX")

    @property
    def total_liability(self) -> Money:
        """PAYE + SDL + UIF − ETI utilised + penalties/interest."""
        tot = self.paye + self.sdl + self.uif + self.penalty_interest - self.eti_utilised
        if tot.amount < Decimal("0"):
            raise Emp201Error("ETI utilised exceeds gross liability")
        return tot

    def to_canonical_dict(self) -> Dict[str, object]:
        return {
            "payeRef": self.paye_ref,
            "uifRef": self.uif_ref,
            "sdlRef": self.sdl_ref,
            "period": self.period,
            "paye": str(self.paye.amount),
            "sdl": str(self.sdl.amount),
            "uif": str(self.uif.amount),
            "etiUtilised": str(self.eti_utilised.amount),
            "etiClaimed": self.eti_claimed,
            "penaltyInterest": str(self.penalty_interest.amount),
            "totalLiability": str(self.total_liability.amount),
            "currency": "ZAR",
            "prn": self.prn,
            "contact": {
                "firstName": self.contact.first_name,
                "surname": self.contact.surname,
                "position": self.contact.position,
                "phone": self.contact.phone,
            },
        }

    def to_easyfile_rows(self) -> List[List[str]]:
        """e@syFile Employer EMP201 import rows.

        Layout: one EMP201 record per period — employer refs, contact block,
        liability columns, declaration flag. Column order follows the EMP201
        form structure (Step 1 employer refs → Step 2 contact → liabilities →
        ETI → declaration).
        """
        c = self.to_canonical_dict()
        contact = c["contact"]
        return [[
            "EMP201",
            str(c["payeRef"]),
            str(c["uifRef"]),
            str(c["sdlRef"]),
            str(c["period"]),
            contact["firstName"],
            contact["surname"],
            contact["position"],
            contact["phone"],
            str(c["paye"]),
            str(c["sdl"]),
            str(c["uif"]),
            str(c["etiUtilised"]),
            "Y" if c["etiClaimed"] else "N",
            str(c["penaltyInterest"]),
            str(c["totalLiability"]),
            str(c["prn"] or ""),
        ]]

    def to_https_envelope(self, schema_version: str = "1.0") -> bytes:
        """Submission document for the SARS Secure Web: HTTPS channel.

        The HTTPS channel is enrolment-gated (client certificate + eFiling
        profile); this builds the declaration document the channel carries.
        """
        self.validate()
        c = self.to_canonical_dict()
        root = ET.Element("emp201Declaration", {"schemaVersion": schema_version})
        emp = ET.SubElement(root, "employer")
        for tag, key in (("payeReference", "payeRef"), ("uifReference", "uifRef"), ("sdlReference", "sdlRef")):
            ET.SubElement(emp, tag).text = str(c[key])
        ET.SubElement(root, "period").text = str(c["period"])
        contact = ET.SubElement(root, "contact")
        for tag, key in (("firstName", "firstName"), ("surname", "surname"),
                         ("position", "position"), ("phone", "phone")):
            ET.SubElement(contact, tag).text = str(c["contact"][key])
        liab = ET.SubElement(root, "liabilities", {"currency": "ZAR"})
        for tag, key in (("paye", "paye"), ("sdl", "sdl"), ("uif", "uif"),
                         ("etiUtilised", "etiUtilised"), ("penaltyInterest", "penaltyInterest"),
                         ("total", "totalLiability")):
            ET.SubElement(liab, tag).text = str(c[key])
        ET.SubElement(root, "etiClaimed").text = "Y" if c["etiClaimed"] else "N"
        decl = ET.SubElement(root, "declaration")
        ET.SubElement(decl, "authorised").text = "true"
        ET.SubElement(decl, "prn").text = str(c["prn"] or "")
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)


Emp201Declaration.EASYFILE_HEADER = [
    "RecordType", "PayeRef", "UifRef", "SdlRef", "Period",
    "ContactFirstName", "ContactSurname", "ContactPosition", "ContactPhone",
    "Paye", "Sdl", "Uif", "EtiUtilised", "EtiClaimed",
    "PenaltyInterest", "TotalLiability", "Prn",
]
