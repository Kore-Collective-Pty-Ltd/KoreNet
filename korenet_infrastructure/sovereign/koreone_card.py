# -*- coding: utf-8 -*-
"""Deterministic KoreOne Black card generation - physical + virtual PAN, CVV, expiry."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, TypedDict


KOREONE_BLACK_PREFIX = "4916"
KOREONE_VIRTUAL_PREFIX = "4917"
KOREONE_BLACK_DEFAULT_CREDIT_USD = 5_000_000.00
CARD_FORM_PHYSICAL = "PHYSICAL"
CARD_FORM_VIRTUAL = "VIRTUAL"


class KoreOneCard(TypedDict):
    card_form: str
    card_number: str
    card_cvv: str
    card_expiry_mmyy: str
    card_expiry_display: str
    card_scheme: str
    amount_usd: float
    parent_load_ref: str
    load_ref: str


def luhn_check_digit(number: str) -> int:
    digits = [int(c) for c in number if c.isdigit()]
    total = 0
    alternate = True
    for digit in reversed(digits):
        if alternate:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
        alternate = not alternate
    return (10 - (total % 10)) % 10


def _pan_from_seed(prefix: str, seed_label: str, employee_id: str) -> str:
    seed = hashlib.sha256(f"{seed_label}:{employee_id}".encode()).digest()
    body = ""
    for byte in seed:
        body += str(byte % 10)
        if len(prefix) + len(body) >= 15:
            break
    partial = (prefix + body)[:15]
    return partial + str(luhn_check_digit(partial))


def generate_koreone_card_number(employee_id: str) -> str:
    """Return a stable 16-digit Visa-format PAN for the physical KoreOne Black card."""
    return _pan_from_seed(KOREONE_BLACK_PREFIX, "KOREONE-BLACK", employee_id)


def generate_virtual_koreone_card_number(employee_id: str) -> str:
    """Virtual card PAN linked to the physical KoreOne Black card (BIN 4917)."""
    return _pan_from_seed(KOREONE_VIRTUAL_PREFIX, "KOREONE-VIRTUAL", employee_id)


def generate_card_cvv(employee_id: str, pan: str, card_form: str) -> str:
    seed = hashlib.sha256(f"CVV:{card_form}:{employee_id}:{pan}".encode()).digest()
    val = int.from_bytes(seed[:2], "big") % 900 + 100
    return f"{val:03d}"


def generate_card_expiry(employee_id: str) -> Dict[str, str]:
    seed = hashlib.sha256(f"EXP:{employee_id}".encode()).digest()
    month = (seed[0] % 12) + 1
    year = 2030 + (seed[1] % 6)
    yy = str(year)[-2:]
    mm = f"{month:02d}"
    return {
        "mmyy": f"{mm}{yy}",
        "mm": mm,
        "yy": yy,
        "display": f"{mm}/{yy}",
        "year_full": str(year),
    }


def format_pan(pan: str, *, grouped: bool = True) -> str:
    digits = re.sub(r"\D", "", pan or "")
    if not grouped:
        return digits
    if len(digits) == 16:
        return f"{digits[:4]} {digits[4:8]} {digits[8:12]} {digits[12:]}"
    return digits


def _card_from_row(row: dict) -> KoreOneCard | None:
    pan = re.sub(r"\D", "", str(row.get("card_number") or ""))
    if len(pan) != 16:
        return None
    expiry = str(row.get("card_expiry_mmyy") or row.get("expiry_mmyy") or "")
    if len(expiry) == 4:
        display = f"{expiry[:2]}/{expiry[2:]}"
    else:
        display = str(row.get("card_expiry_display") or row.get("expiry_display") or "")
    cvv = str(row.get("card_cvv") or row.get("cvv") or "")
    if not cvv:
        cvv = generate_card_cvv(
            str(row.get("employee_id") or ""),
            pan,
            str(row.get("card_form") or CARD_FORM_PHYSICAL),
        )
    if not display:
        exp = generate_card_expiry(str(row.get("employee_id") or pan))
        display = exp["display"]
        expiry = exp["mmyy"]
    return KoreOneCard(
        card_form=str(row.get("card_form") or CARD_FORM_PHYSICAL).upper(),
        card_number=pan,
        card_cvv=cvv,
        card_expiry_mmyy=expiry,
        card_expiry_display=display,
        card_scheme=str(row.get("card_scheme") or "KOREONE-BLACK"),
        amount_usd=float(row.get("amount_usd") or KOREONE_BLACK_DEFAULT_CREDIT_USD),
        parent_load_ref=str(row.get("parent_load_ref") or ""),
        load_ref=str(row.get("load_ref") or ""),
    )


def build_koreone_card_pair(employee_id: str, *, amount_usd: float = KOREONE_BLACK_DEFAULT_CREDIT_USD) -> Dict[str, KoreOneCard]:
    """Build deterministic physical + virtual KoreOne Black card pair."""
    expiry = generate_card_expiry(employee_id)
    physical_pan = generate_koreone_card_number(employee_id)
    virtual_pan = generate_virtual_koreone_card_number(employee_id)
    physical_ref = f"PROV-PHYS-{employee_id}"
    virtual_ref = f"PROV-VIRT-{employee_id}"
    physical: KoreOneCard = {
        "card_form": CARD_FORM_PHYSICAL,
        "card_number": physical_pan,
        "card_cvv": generate_card_cvv(employee_id, physical_pan, CARD_FORM_PHYSICAL),
        "card_expiry_mmyy": expiry["mmyy"],
        "card_expiry_display": expiry["display"],
        "card_scheme": "KOREONE-BLACK",
        "amount_usd": amount_usd,
        "parent_load_ref": "",
        "load_ref": physical_ref,
    }
    virtual: KoreOneCard = {
        "card_form": CARD_FORM_VIRTUAL,
        "card_number": virtual_pan,
        "card_cvv": generate_card_cvv(employee_id, virtual_pan, CARD_FORM_VIRTUAL),
        "card_expiry_mmyy": expiry["mmyy"],
        "card_expiry_display": expiry["display"],
        "card_scheme": "KOREONE-BLACK-VIRTUAL",
        "amount_usd": amount_usd,
        "parent_load_ref": physical_ref,
        "load_ref": virtual_ref,
    }
    return {"physical": physical, "virtual": virtual}


def resolve_employee_cards(profile: dict, employee_id: str) -> Dict[str, KoreOneCard]:
    """Resolve physical + virtual cards from CRM profile or deterministic generation."""
    loads: List[dict] = list(profile.get("card_loads") or [])
    physical: KoreOneCard | None = None
    virtual: KoreOneCard | None = None

    for row in loads:
        form = str(row.get("card_form") or "").upper()
        scheme = str(row.get("card_scheme") or "").upper()
        parsed = _card_from_row({**row, "employee_id": employee_id})
        if not parsed:
            continue
        if form == CARD_FORM_VIRTUAL or "VIRTUAL" in scheme:
            virtual = parsed
        elif form == CARD_FORM_PHYSICAL or scheme == "KOREONE-BLACK":
            if physical is None:
                physical = parsed

    if physical is None:
        for row in loads:
            parsed = _card_from_row({**row, "employee_id": employee_id})
            if parsed and physical is None:
                physical = parsed
                break

    pair = build_koreone_card_pair(employee_id)
    if physical is None:
        physical = pair["physical"]
    if virtual is None:
        virtual = pair["virtual"]
        virtual["parent_load_ref"] = physical.get("load_ref") or virtual["parent_load_ref"]
    return {"physical": physical, "virtual": virtual}


def resolve_employee_pan(profile: dict, employee_id: str) -> str:
    cards = resolve_employee_cards(profile, employee_id)
    return cards["physical"]["card_number"]
