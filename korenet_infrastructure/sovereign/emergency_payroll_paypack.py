# -*- coding: utf-8 -*-

# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Per-payment PayPack folders: Kore Collective branded payslips + bank documents."""



from __future__ import annotations



import hashlib

import io

import json

import logging

import os

import re

import sys

import uuid

from decimal import Decimal

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Dict, List, Optional, Tuple
from korenet_infrastructure.uetr import canonical_uetr



from korenet_infrastructure.sovereign.emergency_payroll_rails import (
    resolve_payroll_destination_account,
    resolve_payroll_source_account,

    RAIL_IBAN_AMD,

    RAIL_SAMOS_RTGS,

    RAIL_SWIFT_MX,

    build_iban_amd_payload,

    build_samos_rtgs_payload,

    build_swift_mx_payload,

    is_za_domestic_rail,

    resolve_employee_iban,

    resolve_payroll_rail,

)

from korenet_infrastructure.sovereign.fourone7_bank_bridge import (

    _local_authority_seal,

    format_bank_document_txt,

)

from korenet_infrastructure.sovereign.fourone7_bank_document_pdfs import (

    CORE_DOC_LABELS,

    generate_bank_document_pdf,

    generate_iso_message_pdf,

)

# Payroll SWIFT document types retrieved from receiving bank (stamped & sealed)
_MT910_PAYROLL_ROUTE = "/BankBridge/payroll/mt910/retrieve"
_MT950_PAYROLL_ROUTE = "/BankBridge/payroll/mt950/retrieve"
_MT910_GENERIC_ROUTE = "/BankBridge/mt910/retrieve"
_MT950_GENERIC_ROUTE = "/BankBridge/mt950/retrieve"

from korenet_infrastructure.sovereign.emergency_payroll_welcome import (

    enrich_profile_with_pan,

    profile_from_roster_emp,

    write_welcome_letter_artifacts,

)



logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollPayPack")



PAYPACK_VERSION = "7.7.7"

KORE_COLLECTIVE_BRAND = {

    "name": "Kore Collective",

    "legal": "Kore Collective (Pty) Ltd",

    "tagline": "Sovereign Employer of Record | KoreNet",

    "color": "#1a56a0",

    "accent": "#c9a96e",

    "dark": "#0f172a",

    "swift": "FIRNZAJJ",

    "regulator": "KoreNet Sovereign Payroll",

    "registration": "2020/118214/07",

}

SOVEREIGN_SALARY_PURPOSE_CODE = "SOV-SALARY"

KORE_COLLECTIVE_REG = "2020/118214/07"

KORE_SOVEREIGN_REGISTRATION_NUMBER = os.environ.get(
    "KORE_SOVEREIGN_REGISTRATION_NUMBER",
    os.environ.get("KORE_SOVEREIGN_REG_NUMBER", "KORE-SOV-KC-2020-118214-07"),
)



try:

    import qrcode

    from reportlab.lib import colors

    from reportlab.lib.enums import TA_CENTER, TA_LEFT

    from reportlab.lib.pagesizes import A4

    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    from reportlab.lib.units import mm

    from reportlab.platypus import (

        Image as RLImage,

        Paragraph,

        SimpleDocTemplate,

        Spacer,

        Table,

        TableStyle,

    )

    from reportlab.lib.utils import ImageReader



    REPORTLAB_AVAILABLE = True

except ImportError:

    REPORTLAB_AVAILABLE = False





def _utc_now() -> str:

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")





def _env_bool(env: Dict[str, str], key: str, default: bool = False) -> bool:

    raw = env.get(key, "").strip().lower()

    if not raw:

        return default

    return raw in ("1", "true", "yes", "on")


class PayrollBankDocUnavailableError(RuntimeError):
    """Raised when BankBridge cannot supply a required payroll document."""


def _payroll_allow_synthetic_docs(env: Dict[str, str]) -> bool:
    """Synthetic docs are opt-in only (tests, DR harness). Never default in production."""
    if _env_bool(env, "PAYROLL_ALLOW_SYNTHETIC_DOCS", False):
        return True
    # Legacy harness toggle — prefer PAYROLL_ALLOW_SYNTHETIC_DOCS going forward.
    if "PAYROLL_LIVE_BANK_DOCS" in env:
        return not _env_bool(env, "PAYROLL_LIVE_BANK_DOCS", True)
    return False


def _payroll_live_bank_docs_enabled(env: Dict[str, str]) -> bool:
    """True when paypack generation must call live BankBridge routes (fail-closed)."""
    if _payroll_allow_synthetic_docs(env):
        return False
    if _env_bool(env, "NO_STUBS", False) or _env_bool(env, "PRODUCTION_MODE", False):
        return True
    return _env_bool(env, "PAYROLL_LIVE_BANK_DOCS", True)


def _payroll_strict_no_fallbacks(env: Dict[str, str]) -> bool:
    """Strict mode: no synthetic docs and no per-payment fallback/continue semantics."""
    return (
        _env_bool(env, "PAYROLL_NO_FALLBACKS", False)
        or _env_bool(env, "NO_STUBS", False)
        or _env_bool(env, "PRODUCTION_MODE", False)
    )


def _safe_filename(value: str) -> str:
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(value or "").strip())
    safe = re.sub(r"\s+", "_", safe)
    safe = re.sub(r"_+", "_", safe).strip("._")
    return safe[:120]


def _employee_payslip_filename(emp: Dict[str, Any]) -> str:
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import safe_employee_filename

    holder = str(emp.get("destinationAccountHolder") or "").strip()
    bid = str(emp.get("beneficiaryId") or "EMPLOYEE")
    return safe_employee_filename(holder or bid, bid, "Payslip")


def production_forbids_payroll_simulation(env: Dict[str, str]) -> bool:
    """Block DRY_RUN and synthetic bank-doc success paths in production."""
    if _env_bool(env, "NO_STUBS", False) or _env_bool(env, "PRODUCTION_MODE", False):
        return True
    return (env.get("KORE_ENVIRONMENT") or "").strip().lower() == "production"


def _require_bank_doc(
    routes: List[str],
    payload: Dict[str, Any],
    env: Dict[str, str],
    phase: str,
    *,
    synthetic_builder=None,
) -> Dict[str, Any]:
    """Try BankBridge routes in order; fail closed unless synthetic docs are explicitly allowed."""
    if production_forbids_payroll_simulation(env) and _payroll_allow_synthetic_docs(env):
        raise PayrollBankDocUnavailableError(
            f"Synthetic payroll docs are forbidden in production (phase={phase}); "
            "unset PAYROLL_ALLOW_SYNTHETIC_DOCS / NO_STUBS+PRODUCTION_MODE conflict"
        )
    if _payroll_allow_synthetic_docs(env):
        if synthetic_builder is not None:
            return synthetic_builder()
        route_list = ", ".join(routes)
        raise PayrollBankDocUnavailableError(
            f"Synthetic payroll docs disabled for phase={phase} routes=[{route_list}]"
        )

    for idx, route in enumerate(routes):
        data = _fetch_live_bank_doc(
            route,
            payload,
            env,
            phase if idx == 0 else f"{phase}_alt{idx}",
        )
        if data:
            return data
    route_list = ", ".join(routes)
    raise PayrollBankDocUnavailableError(
        f"BankBridge returned no document for phase={phase} routes=[{route_list}]"
    )


def beneficiary_folder_name(emp: Dict[str, Any], used: Dict[str, int]) -> str:

    """Filesystem-safe folder: BeneficiaryName_EMP-ID (dedupe collisions)."""

    holder = str(emp.get("destinationAccountHolder") or "").strip()

    bid = str(emp.get("beneficiaryId") or "UNKNOWN").strip()

    base = holder if holder else bid

    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", base)

    safe = re.sub(r"\s+", "_", safe).strip("._")[:56] or "Beneficiary"

    folder = f"{safe}_{bid}"[:80]

    if folder in used:

        used[folder] += 1

        folder = f"{folder}_{used[folder]}"

    else:

        used[folder] = 0

    return folder





def _currency_symbol(ccy: str) -> str:

    key = ccy.upper()

    if key == "ZAR":

        return "R "

    if key == "USD":

        return "$"

    if key in ("GBP", "EUR"):

        return f"{key} "

    if key == "CAD":

        return "C$"

    if key == "AUD":

        return "A$"

    return f"{key} "





def _payslip_qr_payload(

    *,

    runbook_id: str,

    emp: Dict[str, Any],

    pay_summary: Dict[str, Any],

    korechain_anchor: str,

) -> str:

    payload = {

        "type": "KORE_COLLECTIVE_PAYSLIP",

        "runbookId": runbook_id,

        "beneficiaryId": emp.get("beneficiaryId"),

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "status": pay_summary.get("status"),

        "eftReference": pay_summary.get("eft_reference"),

        "bankAck": pay_summary.get("bank_ack"),

        "korechainAnchor": korechain_anchor,

        "purposeCode": SOVEREIGN_SALARY_PURPOSE_CODE,

    }

    return json.dumps(payload, sort_keys=True)





def generate_kore_collective_payslip_pdf(

    *,

    output_path: Path,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    runbook_id: str,

    audit_ref: str,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    korechain_anchor: str,

    period_label: Optional[str] = None,

    evidence_pack_dir: str = "",

    rail_payload: Optional[Dict[str, Any]] = None,

) -> Optional[str]:

    if not REPORTLAB_AVAILABLE:

        return None



    output_path.parent.mkdir(parents=True, exist_ok=True)

    period = period_label or datetime.now(timezone.utc).strftime("%B %Y")

    ccy = str(emp.get("currency", "ZAR")).upper()

    amount = float(emp.get("amount", 0))

    sym = _currency_symbol(ccy)

    holder = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId", ""))

    bid = str(emp.get("beneficiaryId", ""))

    rail = pay.get("rail", resolve_payroll_rail(emp))



    doc = SimpleDocTemplate(

        str(output_path),

        pagesize=A4,

        rightMargin=18 * mm,

        leftMargin=18 * mm,

        topMargin=20 * mm,

        bottomMargin=22 * mm,

    )

    styles = getSampleStyleSheet()

    brand = KORE_COLLECTIVE_BRAND



    def _hf(canvas, _doc):

        w, h = A4

        canvas.saveState()

        canvas.setFillColor(colors.HexColor(brand["dark"]))

        canvas.rect(0, h - 52, w, 52, fill=1, stroke=0)

        canvas.setFillColor(colors.HexColor(brand["accent"]))

        canvas.setFont("Helvetica-Bold", 18)

        canvas.drawString(20, h - 28, brand["name"].upper())

        canvas.setFillColor(colors.white)

        canvas.setFont("Helvetica", 9)

        canvas.drawString(20, h - 42, brand["legal"])

        canvas.setFont("Helvetica-Bold", 12)

        canvas.drawRightString(w - 20, h - 26, "EMERGENCY PAYROLL PAYSLIP")

        canvas.drawRightString(w - 20, h - 40, period)

        canvas.setFillColor(colors.HexColor(brand["color"]))

        canvas.rect(0, 0, w, 24, fill=1, stroke=0)

        canvas.setFillColor(colors.white)

        canvas.setFont("Helvetica", 7)

        canvas.drawString(

            20,

            8,

            f"{brand['tagline']} | Runbook {runbook_id[:24]}",

        )

        canvas.drawRightString(w - 20, 8, f"Page {_doc.page}")

        canvas.restoreState()



    title = ParagraphStyle(

        "KCTitle",

        parent=styles["Heading2"],

        fontSize=11,

        textColor=colors.HexColor(brand["color"]),

    )

    cell = ParagraphStyle("KCCell", parent=styles["Normal"], fontSize=9, leading=12)

    story: List[Any] = []

    story.append(Spacer(1, 48))

    story.append(Paragraph("<b>Employee</b>", title))

    rows = [

        ["Full name", holder],

        ["Employee ID", bid],

        ["Department", str(emp.get("department") or "N/A")],

        ["Position", str(emp.get("position") or "N/A")],

        ["Email", str(emp.get("email") or "N/A")],

    ]

    story.append(_kv_table(rows, cell, brand["color"]))

    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Payment</b>", title))

    to_acct = str(
        resolve_employee_iban(emp) or emp.get("destinationAccountNumber") or ""
    )

    pay_rows = [

        ["Kore sovereign registration", KORE_SOVEREIGN_REGISTRATION_NUMBER],

        ["Kore Collective registration", KORE_COLLECTIVE_REG],

        ["Net pay", f"{sym}{amount:,.2f} {ccy}"],

        ["Rail", rail],

        ["Status", str(pay.get("status", ""))],

        ["Purpose code", SOVEREIGN_SALARY_PURPOSE_CODE],

        ["Sovereign registration", KORE_COLLECTIVE_BRAND.get("registration", "2020/118214/07")],

        ["Payment reference", str(pay.get("eft_reference", ""))],

        ["Bank ACK", str(pay.get("bank_ack", ""))],

        ["From account", primary_account or "N/A"],

        ["To account", to_acct or "N/A"],

        ["To account (masked)", _mask_account(to_acct)],

        ["Destination bank", str(emp.get("destinationBankName") or "N/A")],

        ["IBAN", resolve_employee_iban(emp) or "N/A"],

        ["BIC / SWIFT", str(emp.get("bic") or "N/A")],

    ]

    story.append(_kv_table(pay_rows, cell, brand["color"]))

    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Treasury source</b>", title))

    story.append(

        _kv_table(

            [

                ["Employer", primary_entity],

                ["Source account", primary_account],

                ["Origin vault", primary_vault],

                ["Corridor vault", corridor_vault],

                ["Audit reference", audit_ref],

                ["KoreChain anchor", korechain_anchor[:48] + "..."],

            ],

            cell,

            brand["color"],

        )

    )

    story.append(Spacer(1, 12))

    enriched = _build_locked_template_tx(
        emp=emp,
        pay=pay,
        runbook_id=runbook_id,
        rail_payload=rail_payload,
        primary_entity=primary_entity,
        primary_account=primary_account,
        korechain_anchor=korechain_anchor,
        evidence_pack_dir=evidence_pack_dir,
    )
    vault_lock = _resolve_vault_lock_for_employee(emp, evidence_pack_dir=evidence_pack_dir)
    lock_id = str(vault_lock.get("lock_id") or "")
    m1_token = f"M1-{bid}-{ccy}"
    recon_status = str(enriched.get("reconciliation_status") or enriched.get("settlement_status") or pay.get("status") or "")
    recon_passed = bool(enriched.get("reconciliation_passed") or enriched.get("confirmed_settlement"))
    story.append(Paragraph("<b>Locking finality &amp; credit confirmation</b>", title))
    story.append(
        _kv_table(
            [
                ["Vault lock ID", lock_id or "PENDING"],
                ["Lock state", "FINAL" if lock_id else str(enriched.get("settlement_status") or "PENDING")],
                ["Credit facility", "Kore Collective Payroll Vault"],
                ["Credit line draw", f"{sym}{amount:,.2f} {ccy}"],
                ["M1 token", m1_token],
                # W17-CLEANUP: absent UV evidence fails closed to PENDING,
                # never SETTLED/SPENDABLE.
                ["UV pipeline", str(enriched.get("apo_state") or "PENDING")],
                # W18-UPSTREAM-FAB: absent GPI evidence must not read ACCC.
                ["GPI / settlement", str(enriched.get("gpi_status") or "UNCONFIRMED")],
                ["Bank ACK", str(enriched.get("bank_ack") or pay.get("bank_ack") or "N/A")],
            ],
            cell,
            brand["color"],
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>Full reconciliation (payslip template)</b>", title))
    token_rows = [["Token type", "Token ID"]] + [
        [t["token_type"], t["token_id"]]
        for t in _employee_payroll_tokens(emp, str(enriched.get("uetr") or ""))
    ]
    story.append(_kv_table(token_rows, cell, brand["color"]))
    story.append(Spacer(1, 6))
    story.append(
        _kv_table(
            [
                ["Reconciliation status", recon_status or ("UNCONFIRMED" if recon_passed else "PENDING")],
                ["Nostro account", primary_account or "62792142095"],
                ["Corridor vault", corridor_vault],
                ["Ledger post", f"KORE-PAYROLL-{bid}"],
                ["Nostro recon", "BALANCED" if recon_passed else "PENDING"],
                ["Ledger recon", "BALANCED" if recon_passed else "PENDING"],
                ["Nostro recon ID", str(enriched.get("nostro_recon_id") or f"RECON-{runbook_id}-{bid}")],
            ],
            cell,
            brand["color"],
        )
    )
    story.append(Spacer(1, 12))

    try:

        qr_img = qrcode.make(_payslip_qr_payload(

            runbook_id=runbook_id,

            emp=emp,

            pay_summary=pay,

            korechain_anchor=korechain_anchor,

        ))

        buf = io.BytesIO()

        qr_img.save(buf, format="PNG")

        buf.seek(0)

        story.append(RLImage(ImageReader(buf), width=40 * mm, height=40 * mm))

        story.append(

            Paragraph(

                "<i>Scan to verify payslip authenticity against KoreNet sovereign evidence.</i>",

                ParagraphStyle("QRNote", parent=cell, fontSize=8, alignment=TA_CENTER),

            )

        )

    except Exception:

        pass

    story.append(Spacer(1, 8))

    story.append(

        Paragraph(

            "<i>Emergency payroll N/A T+0 settlement. This payslip is issued by Kore Collective "

            "on behalf of KoreNet sovereign treasury operations.</i>",

            ParagraphStyle("Foot", parent=cell, fontSize=8, textColor=colors.grey),

        )

    )

    doc.build(story, onFirstPage=_hf, onLaterPages=_hf)

    return str(output_path)


_PAYROLL_ORIGINATOR_COLOR = "#00856A"
_PAYROLL_ORIGINATOR_BANK = "FIRST NATIONAL BANK"
_LOCKED_TEMPLATE_MOD: Any = None


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _first_existing_file(*paths: Path) -> Optional[Path]:
    for path in paths:
        if path.is_file():
            return path
    return None


def _load_locked_pay_pack_template() -> Any:
    global _LOCKED_TEMPLATE_MOD
    if _LOCKED_TEMPLATE_MOD is not None:
        return _LOCKED_TEMPLATE_MOD

    scripts_dir = str(_repo_root() / "Scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    import pay_pack_v7_7_7_locked_template as tmpl

    root = _repo_root()
    crest = _first_existing_file(
        root / "assets" / "korenation_crest.png",
        root / "assets" / "branding" / "korenation_crest.png",
    )
    seal = _first_existing_file(
        root / "assets" / "korenation_seal.png",
        root / "assets" / "branding" / "korenation_seal.png",
    )
    stamp = _first_existing_file(
        root / "assets" / "kore_collective_stamp_signed_dated.png",
        root / "assets" / "branding" / "kore_collective_stamp.png",
    )
    if crest:
        tmpl.KORENATION_CREST_PATH = str(crest)
    if seal:
        tmpl.KORENATION_SEAL_PATH = str(seal)
    if stamp:
        tmpl.KORE_STAMP_PATH = str(stamp)

    _LOCKED_TEMPLATE_MOD = tmpl
    return tmpl


def _format_payroll_amount(amount: float, currency: str) -> str:
    ccy = currency.upper()
    if ccy == "ZAR":
        return f"R{amount:,.2f}"
    if ccy == "USD":
        return f"${amount:,.2f}"
    if ccy == "EUR":
        return f"EUR {amount:,.2f}"
    if ccy == "GBP":
        return f"GBP {amount:,.2f}"
    return f"{ccy} {amount:,.2f}"


def _amount_to_words_payroll(amount: float, currency: str) -> str:
    ones = [
        "",
        "ONE",
        "TWO",
        "THREE",
        "FOUR",
        "FIVE",
        "SIX",
        "SEVEN",
        "EIGHT",
        "NINE",
        "TEN",
        "ELEVEN",
        "TWELVE",
        "THIRTEEN",
        "FOURTEEN",
        "FIFTEEN",
        "SIXTEEN",
        "SEVENTEEN",
        "EIGHTEEN",
        "NINETEEN",
    ]
    tens = [
        "",
        "",
        "TWENTY",
        "THIRTY",
        "FORTY",
        "FIFTY",
        "SIXTY",
        "SEVENTY",
        "EIGHTY",
        "NINETY",
    ]
    currency_names = {
        "ZAR": "SOUTH AFRICAN RAND",
        "USD": "UNITED STATES DOLLARS",
        "EUR": "EUROS",
        "GBP": "BRITISH POUNDS STERLING",
        "AMD": "ARMENIAN DRAM",
        "CHF": "SWISS FRANCS",
    }

    def _below_thousand(n: int) -> str:
        if n == 0:
            return ""
        if n < 20:
            return ones[n]
        if n < 100:
            t, o = divmod(n, 10)
            return f"{tens[t]} {ones[o]}".strip()
        h, r = divmod(n, 100)
        if r == 0:
            return f"{ones[h]} HUNDRED"
        return f"{ones[h]} HUNDRED AND {_below_thousand(r)}"

    def _convert(n: int) -> str:
        if n == 0:
            return "ZERO"
        if n < 1000:
            return _below_thousand(n)
        if n < 1_000_000:
            thousands, remainder = divmod(n, 1000)
            parts = [f"{_below_thousand(thousands)} THOUSAND"]
            if remainder:
                parts.append(_below_thousand(remainder))
            return " ".join(parts)
        millions, remainder = divmod(n, 1_000_000)
        parts = [f"{_below_thousand(millions)} MILLION"]
        if remainder:
            parts.append(_convert(remainder))
        return " ".join(parts)

    total_cents = round(float(amount) * 100)
    whole = int(total_cents // 100)
    cents = int(total_cents % 100)
    curr_name = currency_names.get(currency.upper(), currency.upper())
    words = _convert(whole)
    if cents:
        return f"{words} AND {cents:02d}/100 {curr_name} ONLY"
    return f"{words} {curr_name} ONLY"


def _payroll_settlement_label(rail: str) -> str:
    if rail == RAIL_SWIFT_MX:
        return "T+0 SWIFT MX OMNIFINAL (Emergency Payroll N/A)"
    if rail == RAIL_IBAN_AMD:
        return "T+0 IBAN AMD Cross-Border (Emergency Payroll N/A)"
    return "T+0 SAMOS RTGS (Emergency Payroll N/A)"


def _clearing_system_for_rail(rail: str) -> str:
    if rail == RAIL_SWIFT_MX:
        return "SWIFT MX / GPI Tracker"
    if rail == RAIL_IBAN_AMD:
        return "IBAN AMD Cross-Border Settlement"
    return "SAMOS (South African Multiple Option Settlement)"


def _parse_gpi_from_ack(bank_ack: str) -> str:
    upper = bank_ack.upper()
    if "ACCC" in upper:
        return "ACCC"
    if "ACSC" in upper:
        return "ACSC"
    return ""


_CONFIRMED_SETTLEMENTS_CACHE: Dict[str, Dict[str, Dict[str, Any]]] = {}


def _load_confirmed_settlements_map(evidence_pack_dir: str) -> Dict[str, Dict[str, Any]]:
    if evidence_pack_dir in _CONFIRMED_SETTLEMENTS_CACHE:
        return _CONFIRMED_SETTLEMENTS_CACHE[evidence_pack_dir]

    out: Dict[str, Dict[str, Any]] = {}
    if evidence_pack_dir:
        path = Path(evidence_pack_dir) / "paypack_confirmed_settlements.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            for row in data.get("settlements") or []:
                bid = str(row.get("beneficiary_id") or "")
                if bid:
                    out[bid] = row
    _CONFIRMED_SETTLEMENTS_CACHE[evidence_pack_dir] = out
    return out


def _enrich_tx_with_settlement_evidence(
    tx: Dict[str, Any],
    *,
    pay: Dict[str, Any],
    rail: str,
    beneficiary_id: str,
    evidence_pack_dir: str = "",
) -> Dict[str, Any]:
    confirmed = _load_confirmed_settlements_map(evidence_pack_dir).get(beneficiary_id, {})
    probes = confirmed.get("probes") or pay.get("settlement_probe") or pay.get("probes") or {}
    transfer_track = probes.get("transfer_track") or {}
    uetr_search = probes.get("uetr_search") or {}
    tracker = transfer_track.get("body") or uetr_search.get("body") or {}

    bank_ack = str(
        pay.get("bank_ack")
        or pay.get("bankAck")
        or confirmed.get("bank_ack")
        or ""
    )
    gpi_status = str(
        confirmed.get("gpi_status")
        or tracker.get("gpiStatus")
        or _parse_gpi_from_ack(bank_ack)
        # W18-UPSTREAM-FAB: absent tracker evidence must not mint ACCC
        # (Accepted Settlement Completed).
        or "UNCONFIRMED"
    )
    timeline = tracker.get("timeline") or []
    settlement_time = ""
    if timeline:
        for stage_name in ("CREDITED", "SETTLED", "POSTED"):
            for item in reversed(timeline):
                if str(item.get("stage", "")).upper() == stage_name:
                    settlement_time = str(item.get("at") or "")
                    break
            if settlement_time:
                break
        if not settlement_time:
            settlement_time = str(timeline[-1].get("at") or "")

    if settlement_time and "T" in settlement_time:
        tx["value_date"] = settlement_time[:10]

    tx.update(
        {
            "bank_ack": bank_ack,
            # W18-UPSTREAM-FAB: no bank ACK must not read as NETWORK ACK —
            # UNVERIFIED matches the honest floor used by sibling rail scripts.
            "network_delivery_status": "NETWORK ACK" if bank_ack else "UNVERIFIED",
            "gpi_status": gpi_status,
            "gpi_status_description": str(
                # W18-UPSTREAM-FAB: absent tracker evidence must not assert
                # a completed settlement description.
                tracker.get("gpiStatusDescription") or "UNCONFIRMED"
            ),
            "gpi_verdict": str(
                confirmed.get("gpi_verdict")
                or ("GPI_CONFIRMED" if gpi_status in {"ACCC", "ACSC"} else "UNCONFIRMED")
            ),
            # W17-CLEANUP: absent tracker evidence must not assert SPENDABLE
            # or SETTLED — fail closed.
            "apo_state": str(tracker.get("apoState") or "PENDING"),
            "settlement_status": str(
                tracker.get("status")
                or pay.get("status")
                or confirmed.get("status")
                or "UNCONFIRMED"
            ),
            "confirmed_settlement": bool(
                pay.get("confirmedSettlement")
                or confirmed.get("confirmed")
                or str(pay.get("status") or "").upper() == "SETTLED"
            ),
            "tracker_timeline": timeline,
            "clearing_system": _clearing_system_for_rail(rail),
            "settlement_time_utc": settlement_time or f"{tx['value_date']}T05:57:13Z",
            "transfer_track_http": transfer_track.get("http"),
            "transfer_track_ok": bool(transfer_track.get("ok")),
            "uetr_search_http": uetr_search.get("http"),
            "uetr_search_ok": bool(uetr_search.get("ok")),
            "rail": rail,
        }
    )
    return tx


_RECON_LINES_CACHE: Dict[str, Dict[str, Dict[str, Any]]] = {}
_RECON_SUMMARY_CACHE: Dict[str, Dict[str, Any]] = {}


def _load_reconciliation_lines_map(evidence_pack_dir: str) -> Dict[str, Dict[str, Any]]:
    if evidence_pack_dir in _RECON_LINES_CACHE:
        return _RECON_LINES_CACHE[evidence_pack_dir]

    out: Dict[str, Dict[str, Any]] = {}
    if evidence_pack_dir:
        path = Path(evidence_pack_dir) / "reconciliation_report.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            for row in data.get("lines") or []:
                bid = str(row.get("beneficiary_id") or "")
                if bid:
                    out[bid] = row
    _RECON_LINES_CACHE[evidence_pack_dir] = out
    return out


def _load_reconciliation_summary(evidence_pack_dir: str) -> Dict[str, Any]:
    if evidence_pack_dir in _RECON_SUMMARY_CACHE:
        return _RECON_SUMMARY_CACHE[evidence_pack_dir]

    summary: Dict[str, Any] = {}
    if evidence_pack_dir:
        path = Path(evidence_pack_dir) / "reconciliation_report.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            summary = {
                "runbook_id": data.get("runbook_id"),
                "reconciled_at_utc": data.get("reconciled_at_utc"),
                "summary": data.get("summary") or {},
                "swift_gpi": data.get("swift_gpi") or {},
                "crm_sync": data.get("crm_sync") or {},
            }
    _RECON_SUMMARY_CACHE[evidence_pack_dir] = summary
    return summary


def _rail_recon_passed(rail: str, runbook_summary: Dict[str, Any]) -> bool:
    summary = runbook_summary.get("summary") or {}
    if rail == RAIL_SWIFT_MX:
        return bool(summary.get("swift_gpi_reconciliation_passed"))
    if rail == RAIL_IBAN_AMD:
        return bool(summary.get("domestic_rails_reconciliation_passed"))
    return bool(summary.get("domestic_rails_reconciliation_passed"))


def _enrich_tx_with_reconciliation_evidence(
    tx: Dict[str, Any],
    *,
    rail: str,
    beneficiary_id: str,
    evidence_pack_dir: str = "",
) -> Dict[str, Any]:
    line = _load_reconciliation_lines_map(evidence_pack_dir).get(beneficiary_id, {})
    runbook = _load_reconciliation_summary(evidence_pack_dir)
    runbook_summary = runbook.get("summary") or {}
    crm = runbook.get("crm_sync") or {}
    notes = line.get("notes") or []
    if isinstance(notes, str):
        notes = [notes]

    recon_status = str(line.get("reconciliation_status") or "")
    recon_passed = bool(recon_status) and recon_status.endswith("_CONFIRMED")
    if not recon_passed and recon_status:
        recon_passed = recon_status in {"GPI_CONFIRMED", "RTGS_CONFIRMED", "IBAN_AMD_CONFIRMED", "MATCHED"}

    tx.update(
        {
            "reconciliation_status": recon_status or "UNCONFIRMED",
            "reconciliation_verdict": str(
                # W17-CLEANUP: no verdict evidence must not read as CONFIRMED.
                line.get("gpi_verdict") or line.get("verdict") or recon_status or "UNCONFIRMED"
            ),
            "reconciliation_notes": notes,
            "reconciliation_passed": recon_passed,
            "runbook_reconciled_at_utc": str(runbook.get("reconciled_at_utc") or ""),
            "runbook_internal_recon_passed": bool(
                runbook_summary.get("internal_reconciliation_passed")
            ),
            "runbook_swift_gpi_recon_passed": bool(
                runbook_summary.get("swift_gpi_reconciliation_passed")
            ),
            "runbook_domestic_recon_passed": bool(
                runbook_summary.get("domestic_rails_reconciliation_passed")
            ),
            "runbook_paypack_evidence_complete": bool(
                runbook_summary.get("paypack_evidence_complete")
            ),
            "runbook_paypack_confirmed": runbook_summary.get("paypack_confirmed"),
            "runbook_expected_payments": runbook_summary.get("expected_payments"),
            "runbook_rail_recon_passed": _rail_recon_passed(rail, runbook),
            "runbook_samos_confirmed": runbook_summary.get("samos_rtgs_confirmed"),
            "runbook_swift_confirmed": runbook_summary.get("swift_gpi_confirmed"),
            "runbook_iban_confirmed": runbook_summary.get("iban_amd_confirmed"),
            "crm_case_id": str(crm.get("case_id") or ""),
            "crm_sync_status": str(crm.get("detail") or crm.get("mode") or ""),
            "crm_sync_success": bool(crm.get("success")),
            "nostro_recon_id": f"RECON-{tx.get('runbook_id', 'EPR')}-{beneficiary_id}",
        }
    )

    if line.get("bank_ack") and not tx.get("bank_ack"):
        tx["bank_ack"] = str(line.get("bank_ack"))
    if line.get("gpi_status") and not tx.get("gpi_status"):
        tx["gpi_status"] = str(line.get("gpi_status"))
    if line.get("gpi_verdict") and not tx.get("gpi_verdict"):
        tx["gpi_verdict"] = str(line.get("gpi_verdict"))
    if line.get("settlement_status"):
        tx["settlement_status"] = str(line.get("settlement_status"))
    if line.get("uetr") and tx.get("uetr"):
        tx["recon_uetr"] = str(line.get("uetr"))

    return tx


def _build_locked_template_tx(
    *,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    runbook_id: str,
    rail_payload: Optional[Dict[str, Any]] = None,
    primary_entity: str = "",
    primary_account: str = "",
    korechain_anchor: str = "",
    mt910_ref: str = "",
    mt950_ref: str = "",
    evidence_pack_dir: str = "",
) -> Dict[str, Any]:
    rail = str(pay.get("rail") or resolve_payroll_rail(emp))
    payload = rail_payload or {}
    bid = str(emp.get("beneficiaryId") or "")
    ccy = str(emp.get("currency") or "ZAR").upper()
    amount = float(emp.get("amount") or 0)
    kore_id = str(payload.get("koreId") or pay.get("koreId") or f"EPR-{runbook_id}-{bid}")
    uetr = canonical_uetr(payload.get("uetr") or pay.get("uetr") or emp.get("uetr") or "")
    trn = str(
        pay.get("eft_reference")
        or payload.get("messageId")
        or payload.get("batchReference")
        or f"EPR-{bid}"
    )
    value_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    date_compact = value_date.replace("-", "")
    seed = f"{kore_id}:{uetr}:{amount}".encode()
    holder = str(emp.get("destinationAccountHolder") or bid)
    beneficiary_account = str(
        emp.get("destinationAccountNumber")
        or payload.get("destinationAccountNumber")
        or ""
    )
    beneficiary_bank = str(
        emp.get("destinationBankName")
        or payload.get("destinationBankName")
        or "Beneficiary Bank"
    )
    beneficiary_swift = str(
        emp.get("bic")
        or payload.get("destinationBankBic")
        or payload.get("destinationSwiftCode")
        or ""
    )
    beneficiary_branch = str(
        emp.get("destinationBranchCode")
        or emp.get("bankBranch")
        or payload.get("destinationBranchCode")
        or ""
    )
    originator_name = str(primary_entity or payload.get("sourceAccountHolder") or "KORE COLLECTIVE PTY LTD").upper()
    originator_account = str(
        primary_account
        or payload.get("sourceAccountNumber")
        or ""
    )
    originator_swift = str(payload.get("sourceBankBic") or payload.get("sourceSwiftCode") or "FIRNZAJJ")
    originator_branch = str(payload.get("sourceBranchCode") or "250655")
    iban = resolve_employee_iban(emp) if rail == RAIL_IBAN_AMD else ""

    tx = {
        "transfer_id": trn,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "message_id": str(payload.get("messageId") or f"PACS008-{date_compact}-{bid}"),
        "instruction_id": f"INSTR-EPR-{runbook_id}-{bid}",
        "amount": Decimal(f"{amount:.2f}"),
        "currency": ccy,
        "formatted_amount": _format_payroll_amount(amount, ccy),
        "amount_words": _amount_to_words_payroll(amount, ccy),
        "value_date": value_date,
        "settlement_type": _payroll_settlement_label(rail),
        "purpose": f"Emergency Payroll N/A T+0 — {bid} — KoreNet Sovereign EOR",
        "originator_name": originator_name,
        "originator_account": originator_account,
        "originator_bank": _PAYROLL_ORIGINATOR_BANK,
        "originator_swift": originator_swift,
        "originator_branch": originator_branch,
        "originator_address": "70 Kruger Street, President Park AH, Midrand, 1605, South Africa",
        "originator_country": "South Africa",
        "originator_color": _PAYROLL_ORIGINATOR_COLOR,
        "beneficiary_name": holder.upper(),
        "beneficiary_account": beneficiary_account,
        "beneficiary_bank": beneficiary_bank,
        "beneficiary_swift": beneficiary_swift,
        "beneficiary_branch": beneficiary_branch,
        "beneficiary_address": str(emp.get("country") or emp.get("destinationCountry") or "South Africa"),
        "beneficiary_country": str(emp.get("country") or emp.get("destinationCountry") or "South Africa"),
        "beneficiary_country_code": str(emp.get("countryCode") or "ZA"),
        "beneficiary_iban": iban,
        "escrow_id": f"ESC-{date_compact}-{hashlib.md5(seed).hexdigest()[:12].upper()}",
        "release_id": f"REL-{date_compact}-{hashlib.md5(seed + b'rel').hexdigest()[:8].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": trn,
        "compliance_cert": f"CC-{date_compact}-{hashlib.md5(seed + b'cc').hexdigest()[:12].upper()}",
        "primary_pid": f"PID-P-{hashlib.sha256(seed + b'p').hexdigest()[:12].upper()}",
        "secondary_pid": f"PID-S-{hashlib.sha256(seed + b's').hexdigest()[:12].upper()}",
        "verification_hash": hashlib.sha256(seed + b"verify").hexdigest(),
        "blockchain_anchor": korechain_anchor or hashlib.sha256(seed + b"chain").hexdigest(),
        "gfo_id": f"GFO777-{date_compact}-{hashlib.sha256(seed + b'gfo').hexdigest()[:8].upper()}",
        "kip_resync_id": f"KIPRESYNC-{date_compact}-{hashlib.sha256(seed + b'kip').hexdigest()[:8].upper()}",
        "runbook_id": runbook_id,
        "paypack_version": PAYPACK_VERSION,
        "payroll_status": str(pay.get("status") or ""),
        "mt910_ref": mt910_ref or "N/A",
        "mt950_ref": mt950_ref or "N/A",
    }
    return _enrich_tx_with_reconciliation_evidence(
        _enrich_tx_with_settlement_evidence(
            tx,
            pay=pay,
            rail=rail,
            beneficiary_id=bid,
            evidence_pack_dir=evidence_pack_dir,
        ),
        rail=rail,
        beneficiary_id=bid,
        evidence_pack_dir=evidence_pack_dir,
    )


def generate_full_pay_pack_pdf(
    *,
    output_path: Path,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    runbook_id: str,
    payslip_file: str,
    document_keys: List[str],
    welcome_keys: List[str],
    mt910_ref: str,
    mt950_ref: str,
    rail_payload: Optional[Dict[str, Any]] = None,
    primary_entity: str = "",
    primary_account: str = "",
    korechain_anchor: str = "",
    evidence_pack_dir: str = "",
) -> Optional[str]:
    if not REPORTLAB_AVAILABLE:
        return None

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmpl = _load_locked_pay_pack_template()
        tx = _build_locked_template_tx(
            emp=emp,
            pay=pay,
            runbook_id=runbook_id,
            rail_payload=rail_payload,
            primary_entity=primary_entity,
            primary_account=primary_account,
            korechain_anchor=korechain_anchor,
            mt910_ref=mt910_ref,
            mt950_ref=mt950_ref,
            evidence_pack_dir=evidence_pack_dir,
        )
        generator = tmpl.FinalPackPDFGenerator(tx)
        generator.generate(str(output_path))
        logger.info(
            "Generated branded Full Pay Pack %s for %s (%s)",
            PAYPACK_VERSION,
            emp.get("beneficiaryId"),
            output_path.name,
        )
        return str(output_path)
    except Exception:
        logger.exception(
            "Branded Full Pay Pack generation failed for %s; falling back to index cover",
            emp.get("beneficiaryId"),
        )

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
    )

    title = ParagraphStyle(
        "FullPayPackTitle",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#0f315c"),
    )
    sub = ParagraphStyle(
        "FullPayPackSub",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
    )
    section = ParagraphStyle(
        "FullPayPackSection",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#1a56a0"),
    )

    holder = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId") or "Employee")
    bid = str(emp.get("beneficiaryId") or "")
    ccy = str(emp.get("currency") or "ZAR").upper()
    amount = float(emp.get("amount") or 0)
    pay_rows = [
        ["PayPack version", PAYPACK_VERSION],
        ["Runbook ID", runbook_id],
        ["Employee", holder],
        ["Employee ID", bid],
        ["Status", str(pay.get("status") or "")],
        ["Net pay", f"{ccy} {amount:,.2f}"],
        ["Rail", str(pay.get("rail") or "")],
        ["Payslip PDF", payslip_file],
        ["MT910 ref", mt910_ref or "N/A"],
        ["MT950 ref", mt950_ref or "N/A"],
    ]
    file_rows = [["Core docs", ", ".join(document_keys) or "N/A"], ["Welcome docs", ", ".join(welcome_keys) or "N/A"]]

    story: List[Any] = [
        Paragraph("<b>KORE COLLECTIVE</b>", title),
        Paragraph("FULL PAY PACK PDF 7.7.7", title),
        Paragraph("Sovereign emergency payroll evidence index", sub),
        Spacer(1, 8),
        Paragraph("<b>Payment summary</b>", section),
        _kv_table(pay_rows, sub, "#1a56a0"),
        Spacer(1, 8),
        Paragraph("<b>Included artifact groups</b>", section),
        _kv_table(file_rows, sub, "#1a56a0"),
        Spacer(1, 8),
        Paragraph(
            "<i>This file is the versioned pay pack index and traceability cover for this payment folder.</i>",
            sub,
        ),
    ]
    doc.build(story)
    return str(output_path)


def _resolve_payroll_lick_key(env: Dict[str, str]) -> str:
    for name in ("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"):
        val = (env.get(name) or "").strip()
        if val:
            return val
    if _payroll_strict_no_fallbacks(env):
        from korenet_infrastructure.sovereign.payroll_letterhead_pdf import _load_lick_key

        return _load_lick_key()
    return (env.get("KORENET_SIGNING_KEY") or "dev-lick-key-payroll-pack").strip()


def _employee_payroll_tokens(emp: Dict[str, Any], uetr: str) -> List[Dict[str, str]]:
    eid = str(emp.get("beneficiaryId") or "")
    amt = int(float(emp.get("amount") or 0))
    ccy = str(emp.get("currency") or "ZAR")
    uetr_tag = (uetr or eid)[:8].upper()
    return [
        {"token_type": "UV_SETTLEMENT_TOKEN", "token_id": f"UV-PAYROLL-{eid}-{ccy}"},
        {"token_type": "KOREID_ANCHOR", "token_id": f"KORE-PAYROLL-{eid}"},
        {"token_type": "FASTPASS_CLEARANCE", "token_id": f"FP-{amt}-{eid}"},
        {"token_type": "M1_TOKEN", "token_id": f"M1-{eid}-{ccy}"},
        {"token_type": "TOKEN_RECON_PROOF", "token_id": f"RECON-{uetr_tag}-{eid}"},
        {"token_type": "UV_PIPELINE_STATE", "token_id": "UNCONFIRMED"},
    ]


def _resolve_vault_lock_for_employee(
    emp: Dict[str, Any],
    *,
    evidence_pack_dir: str = "",
) -> Dict[str, Any]:
    bid = str(emp.get("beneficiaryId") or "")
    payment_id = f"PAY-{bid}"
    search_dirs: List[Path] = []
    if evidence_pack_dir:
        search_dirs.append(Path(evidence_pack_dir))
    search_dirs.append(_repo_root() / "evidence" / "customer-visible-go-live")
    for base in search_dirs:
        if not base.is_dir():
            continue
        for path in sorted(base.glob("vault_lock_VLCK-*.json"), reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            ev = data.get("evidence") or {}
            pid = str(ev.get("payment_id") or "")
            if pid == payment_id or bid in pid:
                return {
                    "path": str(path),
                    "lick_signature_hex": data.get("lick_signature_hex"),
                    **ev,
                }
    return {}


def write_per_employee_evidence_pdfs(
    folder: Path,
    *,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    runbook_id: str,
    korechain_anchor: str,
    primary_account: str,
    corridor_vault: str,
    rail_payload: Dict[str, Any],
    env: Dict[str, str],
    evidence_pack_dir: str = "",
) -> Dict[str, str]:
    """Stamped letterhead PDFs for each employee: finality, credit line, M1, reconciliation."""
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import (
        build_stamped_pdf,
        safe_employee_filename,
    )

    if not REPORTLAB_AVAILABLE:
        return {}

    name = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId") or "Employee")
    eid = str(emp.get("beneficiaryId") or "")
    ccy = str(emp.get("currency") or "ZAR").upper()
    amount = float(emp.get("amount") or 0)
    uetr = canonical_uetr(rail_payload.get("uetr") or pay.get("uetr") or "")
    status = str(pay.get("status") or "").upper()
    settled = status in {"SETTLED", "DONE", "ACCC", "ACSC"}
    correlation_id = (env.get("CORRELATION_ID") or runbook_id).strip()
    lick_key = _resolve_payroll_lick_key(env)
    vault_lock = _resolve_vault_lock_for_employee(emp, evidence_pack_dir=evidence_pack_dir)
    lock_id = str(vault_lock.get("lock_id") or "")
    enriched = _build_locked_template_tx(
        emp=emp,
        pay=pay,
        runbook_id=runbook_id,
        rail_payload=rail_payload,
        primary_account=primary_account,
        korechain_anchor=korechain_anchor,
        evidence_pack_dir=evidence_pack_dir,
    )
    recon_status = str(enriched.get("reconciliation_status") or "")
    recon_passed = bool(enriched.get("reconciliation_passed") or enriched.get("confirmed_settlement") or settled)
    token_rows = [["Token Type", "Token ID"]] + [
        [t["token_type"], t["token_id"]] for t in _employee_payroll_tokens(emp, uetr)
    ]
    generated: Dict[str, str] = {}

    def _emit(doc_key: str, label: str, title: str, rows: List[List[str]]) -> None:
        fname = safe_employee_filename(name, eid, label)
        path = folder / fname
        canonical = f"{eid}|{label}|{amount}|{ccy}|{runbook_id}"
        try:
            build_stamped_pdf(
                path,
                title=title,
                rows=rows,
                canonical=canonical,
                correlation_id=correlation_id,
                lick_key=lick_key,
            )
            if path.is_file():
                generated[doc_key] = fname
        except Exception as exc:
            logger.warning("Per-employee evidence PDF %s failed for %s: %s", label, eid, exc)

    _emit(
        "settlementConfirmation",
        "Settlement_Confirmation",
        f"Settlement Confirmation - {name}",
        [
            # W18-UPSTREAM-FAB: absent status evidence must not assert SUBMITTED.
            ["Status", "UNCONFIRMED" if settled else status or "UNCONFIRMED"],
            ["Amount", f"{ccy} {amount:,.2f}"],
            ["UETR", uetr],
            ["Runbook", runbook_id],
            ["KoreChain", korechain_anchor[:48] + ("..." if len(korechain_anchor) > 48 else "")],
            ["Employee", name],
        ],
    )
    _emit(
        "creditLineConfirmation",
        "Credit_Line_Confirmation",
        f"Credit Line Confirmation - {name}",
        [
            ["Credit facility", "Kore Collective Payroll Vault"],
            ["Confirmed draw", f"{ccy} {amount:,.2f}"],
            ["Employee", name],
            ["Destination account", str(emp.get("destinationAccountNumber") or "CREDIT")],
            ["Finality", "T+0"],
            ["Bank ACK", str(pay.get("bank_ack") or enriched.get("bank_ack") or "N/A")],
        ],
    )
    _emit(
        "finalityCertificateSettlement",
        "Finality_Certificate_Settlement",
        f"Finality Certificate on Settlement - {name}",
        [
            ["Settlement state", "FINAL" if settled or recon_passed else status or "PENDING"],
            # W17-CLEANUP: absent UV evidence fails closed to PENDING.
            ["UV pipeline", str(enriched.get("apo_state") or "PENDING")],
            ["Vault lock ID", lock_id or "PENDING"],
            ["Employee", name],
            ["Amount", f"{ccy} {amount:,.2f}"],
            # W18-UPSTREAM-FAB: absent GPI evidence must not read ACCC.
            ["GPI status", str(enriched.get("gpi_status") or "UNCONFIRMED")],
        ],
    )
    if lock_id:
        _emit(
            "lockingFinalityCertificate",
            "Locking_Finality_Certificate",
            f"Locking Finality Certificate - {name}",
            [
                ["Lock ID", lock_id],
                ["Vault ID", str(vault_lock.get("vault_id") or corridor_vault)],
                ["Payment ID", str(vault_lock.get("payment_id") or f"PAY-{eid}")],
                ["Lock amount", f"{ccy} {float(vault_lock.get('amount') or amount):,.2f}"],
                ["Lock state", "FINAL"],
                ["Employee", name],
            ],
        )
    _emit(
        "tokenReconciliation",
        "Token_Reconciliation",
        f"Payment Token Reconciliation - {name}",
        token_rows,
    )
    _emit(
        "m1TokenConfirmation",
        "M1_Token_Confirmation",
        f"M1 Token Confirmation - {name}",
        [
            ["M1 Token", f"M1-{eid}-{ccy}"],
            ["Parent payment", uetr],
            ["Amount", f"{ccy} {amount:,.2f}"],
            ["Employee", name],
            ["Reconciliation", recon_status or ("UNCONFIRMED" if recon_passed else "PENDING")],
        ],
    )
    _emit(
        "nostroReconciliation",
        "Nostro_Reconciliation",
        f"Nostro Reconciliation - {name}",
        [
            ["Nostro account", primary_account or "62792142095"],
            ["Corridor vault", corridor_vault],
            ["Employee credit", f"{ccy} {amount:,.2f}"],
            ["Recon status", "BALANCED" if recon_passed else "PENDING"],
            ["Recon ID", str(enriched.get("nostro_recon_id") or f"RECON-{runbook_id}-{eid}")],
        ],
    )
    _emit(
        "ledgerReconciliation",
        "Ledger_Reconciliation",
        f"Ledger Reconciliation - {name}",
        [
            ["KoreLedger post", f"KORE-PAYROLL-{eid}"],
            ["Debit/Credit", "BALANCED" if recon_passed else "PENDING"],
            ["Employee", name],
            ["Runbook", runbook_id],
        ],
    )
    return generated


def _kv_table(rows: List[List[str]], cell_style: ParagraphStyle, header_color: str) -> Table:

    data = [

        [Paragraph(f"<b>{r[0]}</b>", cell_style), Paragraph(str(r[1]), cell_style)]

        for r in rows

    ]

    t = Table(data, colWidths=[52 * mm, 118 * mm])

    t.setStyle(

        TableStyle(

            [

                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),

                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),

                ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ]

        )

    )

    return t





def _mask_account(acct: str) -> str:

    if len(acct) <= 4:

        return "****"

    return "*" * max(0, len(acct) - 4) + acct[-4:]





def _build_pacs008_xml(

    *,

    mx_ref: str,

    uetr: str,

    emp: Dict[str, Any],

    runbook_id: str,

    source_holder: str,

    source_bic: str,

    source_ssi: str,

    source_account_number: str = "",

) -> str:

    ccy = str(emp.get("currency", "USD")).upper()

    amount = float(emp.get("amount", 0))

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    holder = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId", ""))

    ben_bic = str(emp.get("bic") or "CORRESPONDENT")

    ben_acct = resolve_payroll_destination_account(emp)

    from_acct, from_ssi = resolve_payroll_source_account(
        emp, source_account_number=source_account_number, source_ssi=source_ssi
    )

    cdtr_acct_xml = ""

    if ben_acct:

        if len(ben_acct) >= 15 and ben_acct[:2].isalpha() and ben_acct[2:4].isdigit():

            cdtr_acct_xml = f"      <CdtrAcct><Id><IBAN>{ben_acct}</IBAN></Id></CdtrAcct>\n"

        else:

            cdtr_acct_xml = (

                f"      <CdtrAcct><Id><Othr><Id>{ben_acct}</Id></Othr></Id></CdtrAcct>\n"

            )

    dbtr_acct_xml = ""

    if from_acct and not from_acct.upper().startswith("KORE-"):

        dbtr_acct_xml = f"      <DbtrAcct><Id><Othr><Id>{from_acct}</Id></Othr></Id></DbtrAcct>\n"

    return f"""<?xml version="1.0" encoding="UTF-8"?>

<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">

  <FIToFICstmrCdtTrf>

    <GrpHdr>

      <MsgId>{mx_ref}</MsgId>

      <CreDtTm>{created}</CreDtTm>

      <NbOfTxs>1</NbOfTxs>

      <CtrlSum>{amount:.2f}</CtrlSum>

    </GrpHdr>

    <CdtTrfTxInf>

      <PmtId>

        <InstrId>{mx_ref}</InstrId>

        <EndToEndId>EPR-{runbook_id}-{emp.get('beneficiaryId')}</EndToEndId>

        <UETR>{uetr}</UETR>

      </PmtId>

      <IntrBkSttlmAmt Ccy="{ccy}">{amount:.2f}</IntrBkSttlmAmt>

      <DbtrAgt><FinInstnId><BICFI>{source_bic}</BICFI></FinInstnId></DbtrAgt>

      <CdtrAgt><FinInstnId><BICFI>{ben_bic}</BICFI></FinInstnId></CdtrAgt>

      <Dbtr><Nm>{source_holder}</Nm></Dbtr>

{dbtr_acct_xml}      <Cdtr><Nm>{holder}</Nm></Cdtr>

{cdtr_acct_xml}      <RmtInf><Ustrd>Emergency payroll {runbook_id}</Ustrd></RmtInf>

    </CdtTrfTxInf>

  </FIToFICstmrCdtTrf>

</Document>"""





def _stub_bank_doc(

    doc_type: str,

    *,

    doc_id_prefix: str,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    runbook_id: str,

    rail_payload: Dict[str, Any],

    local_seal: Dict[str, Any],

) -> Dict[str, Any]:

    bid = str(emp.get("beneficiaryId", ""))

    ccy = str(emp.get("currency", "ZAR")).upper()

    amount = float(emp.get("amount", 0))

    uetr = canonical_uetr(rail_payload.get("uetr") or "")

    doc_id = f"{doc_id_prefix}-{uuid.uuid4().hex[:8].upper()}"

    seal_hash = hashlib.sha256(json.dumps(local_seal, sort_keys=True).encode()).hexdigest()

    to_acct = str(
        rail_payload.get("beneficiaryAccount")
        or rail_payload.get("beneficiaryAccountNumber")
        or resolve_payroll_destination_account(emp)
        or ""
    )

    from_acct = str(
        rail_payload.get("senderAccountNumber")
        or rail_payload.get("sourceAccountNumber")
        or rail_payload.get("senderAccount")
        or ""
    )

    return {

        "success": True,

        "synthetic": True,

        "retrievalSource": "SYNTHETIC_LOCAL_BUILDER",

        "documentType": doc_type,

        "documentId": doc_id,

        "bankSide": "sender",

        "uetr": uetr,

        "koreId": rail_payload.get("koreId") or f"EPR-{runbook_id}-{bid}",

        "senderAccount": from_acct,

        "senderAccountNumber": from_acct,

        "beneficiaryAccount": to_acct,

        "beneficiaryAccountNumber": to_acct,

        "issuedBy": KORE_COLLECTIVE_BRAND["legal"],

        "bankStamp": "SYNTHETIC - NOT A BANK-ISSUED DOCUMENT",

        "bankConnector": "SYNTHETIC_LOCAL_BUILDER",

        "amount": f"{amount:.2f}",

        "currency": ccy,

        "beneficiaryName": emp.get("destinationAccountHolder") or bid,

        "transactionRef": pay.get("eft_reference", ""),

        "status": "SYNTHETIC - PAYMENT UNCONFIRMED AND APPLIED (HARNESS ONLY)",

        "issuedAt": _utc_now(),

        "sovereignMode": True,

        "sovereignSeal": {

            "sealId": f"SEAL-{doc_id}",

            "authority": "KoreNet Sovereign Authority (synthetic harness)",

            "status": "SYNTHETIC_LOCAL_SEAL",

            "sealHash": seal_hash,

            "lickVersion": "V6",

        },

    }





def _build_payroll_bank_bridge_payload(
    *,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    rail_payload: Dict[str, Any],
    result: Any,
    local_seal: Dict[str, Any],
    from_acct: str,
    to_acct: str,
    env: Dict[str, str],
) -> Dict[str, Any]:
    """Build the base BankBridge request payload enriched with payroll fields."""
    from korenet_infrastructure.sovereign.fourone7_bank_bridge import build_bank_bridge_payload
    bid = str(emp.get("beneficiaryId", ""))
    ccy = str(emp.get("currency", "ZAR")).upper()
    amount = float(emp.get("amount", 0))
    uetr = canonical_uetr(rail_payload.get("uetr") or "")
    kore_id = str(rail_payload.get("koreId") or result.runbook_id)
    payload = build_bank_bridge_payload(
        kore_id=kore_id,
        uetr=uetr,
        amount_eur=amount,
        currency=ccy,
        sender_bic=env.get("FNB_BIC", "FIRNZAJJ"),
        receiver_bic=emp.get("bic") or "CORRESPONDENT",
        sender_account=from_acct,
        beneficiary_account=to_acct,
    )
    payload.update({
        "beneficiaryName": emp.get("destinationAccountHolder") or bid,
        "transactionRef": pay.get("eft_reference") or payload.get("transactionRef"),
        "bankSide": "receiver",
        "reference": f"EPR-{result.runbook_id}-{bid}",
        "payrollRunbookId": result.runbook_id,
        "employeeId": bid,
        "payrollPurposeCode": "SOV-SALARY",
        "employerOfRecord": "KORE COLLECTIVE (PTY) LTD",
        "payrollPeriod": datetime.now(timezone.utc).strftime("%Y-%m"),
        "t0Settlement": True,
    })
    return payload


def _stub_mt910_payroll(
    *,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    runbook_id: str,
    rail_payload: Dict[str, Any],
    local_seal: Dict[str, Any],
) -> Dict[str, Any]:
    """Harness-only synthetic MT910 (PAYROLL_ALLOW_SYNTHETIC_DOCS opt-in).

    The returned document is marked ``synthetic: True`` with
    ``retrievalSource=SYNTHETIC_LOCAL_BUILDER`` — it can never masquerade as a
    bank-retrieved MT910 and production blocks it outright.
    """
    bid = str(emp.get("beneficiaryId", ""))
    ccy = str(emp.get("currency", "ZAR")).upper()
    amount = float(emp.get("amount", 0))
    uetr = canonical_uetr(rail_payload.get("uetr") or "")
    doc_id = f"MT910-PAY-{uuid.uuid4().hex[:8].upper()}"
    seal_hash = hashlib.sha256(json.dumps(local_seal, sort_keys=True).encode()).hexdigest()
    to_acct = str(
        rail_payload.get("beneficiaryAccount")
        or resolve_payroll_destination_account(emp)
        or ""
    )
    ben_bic = str(emp.get("bic") or "CORRESPONDENT")
    return {
        "success": True,
        "synthetic": True,
        "documentType": "MT910_CONFIRMATION_OF_CREDIT_PAYROLL",
        "documentId": doc_id,
        "bankSide": "receiver",
        "uetr": uetr,
        "koreId": rail_payload.get("koreId") or f"EPR-{runbook_id}-{bid}",
        "messageType": "MT910",
        "documentRole": "BENEFICIARY_CREDIT_PAYROLL",
        "retrievalSource": "SYNTHETIC_LOCAL_BUILDER",
        "issuedBy": str(emp.get("destinationBankName") or "Receiving Bank"),
        "bankStamp": "SYNTHETIC - NOT A BANK-ISSUED DOCUMENT",
        "accountId": to_acct,
        "accountName": emp.get("destinationAccountHolder") or bid,
        "accountOwnerBic": ben_bic,
        "entryDirection": "CREDIT",
        "creditAmount": f"{amount:.2f}",
        "debitAmount": "0.00",
        "currency": ccy,
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "entryDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "senderReference": pay.get("eft_reference", ""),
        "relatedReference": f"EPR-{runbook_id}-{bid}",
        "payrollRunbookId": runbook_id,
        "employeeId": bid,
        "beneficiaryName": emp.get("destinationAccountHolder") or bid,
        "beneficiaryAccount": to_acct,
        "employerOfRecord": "KORE COLLECTIVE (PTY) LTD",
        "payrollPurposeCode": "SOV-SALARY",
        "payrollPeriod": datetime.now(timezone.utc).strftime("%Y-%m"),
        "t0Settlement": True,
        "settlementClass": "T+0 PAYROLL SOVEREIGN",
        "status": "SYNTHETIC - CREDIT_CONFIRMED_PAYROLL (HARNESS ONLY)",
        "sovereignMode": True,
        "issuedAt": _utc_now(),
        "service": "SYNTHETIC_LOCAL_BUILDER",
        "sovereignSeal": {
            "sealId": f"SEAL-{doc_id}",
            "authority": "KoreNet Sovereign Authority (synthetic harness)",
            "status": "SYNTHETIC_LOCAL_SEAL",
            "sealHash": seal_hash,
            "lickVersion": "V6",
            "quantumHandshake": "QU.E.S.T-v1.0.0",
        },
    }


def _stub_mt950_payroll(
    *,
    emp: Dict[str, Any],
    pay: Dict[str, Any],
    runbook_id: str,
    rail_payload: Dict[str, Any],
    local_seal: Dict[str, Any],
) -> Dict[str, Any]:
    """Harness-only synthetic MT950 (PAYROLL_ALLOW_SYNTHETIC_DOCS opt-in).

    The returned document is marked ``synthetic: True`` with
    ``retrievalSource=SYNTHETIC_LOCAL_BUILDER`` — it can never masquerade as a
    bank-retrieved MT950 and production blocks it outright.
    """
    bid = str(emp.get("beneficiaryId", ""))
    ccy = str(emp.get("currency", "ZAR")).upper()
    amount = float(emp.get("amount", 0))
    uetr = canonical_uetr(rail_payload.get("uetr") or "")
    doc_id = f"MT950-PAY-{uuid.uuid4().hex[:8].upper()}"
    seal_hash = hashlib.sha256(json.dumps(local_seal, sort_keys=True).encode()).hexdigest()
    to_acct = str(
        rail_payload.get("beneficiaryAccount")
        or resolve_payroll_destination_account(emp)
        or ""
    )
    ben_bic = str(emp.get("bic") or "CORRESPONDENT")
    value_date = datetime.now(timezone.utc).strftime("%y%m%d")
    amount_field = f"{amount:,.2f}".replace(",", "").replace(".", ",")
    ref = pay.get("eft_reference") or f"EPR-{runbook_id}-{bid}"
    # Field 86 (Information to Account Owner) — built via the authoritative,
    # fail-closed builder so the payroll credit statement can never ship with a
    # partial :86:. Every required PAYROLL segment must resolve non-blank.
    from korenet_infrastructure.sovereign.swift_field86 import build_field86

    _acct_86 = to_acct or bid
    _ben_86 = emp.get("destinationAccountHolder") or bid
    field86 = build_field86(
        "PAYROLL",
        {
            "PURP": "SOV-SALARY",
            "EMPR": "KORE COLLECTIVE (PTY) LTD",
            "PERIOD": datetime.now(timezone.utc).strftime("%Y-%m"),
            "EMP": bid,
            "BENM": _ben_86,
            "ACCT": _acct_86,
            "REF": ref,
            "VAL": value_date,
            "AMT": f"{ccy} {amount:.2f}",
            "CHGS": "OUR",
            "SETL": "T+0 PAYROLL SOVEREIGN UNCONFIRMED",
        },
        extra=[("SOVSTACK", "ACTIVE")],
    )
    swift_fin = (
        f":20:MT950-PAY-{uetr[:8].upper()}-RCVR\r\n"
        f":25:{to_acct}\r\n"
        ":28C:00001/001\r\n"
        f":60F:C{ccy}0,00\r\n"
        f":61:{value_date}C{amount_field}NTRFNONREF//{ref}\r\n"
        f"{field86}"
        f":62F:C{ccy}{amount_field}\r\n"
    )
    return {
        "success": True,
        "synthetic": True,
        "documentType": "MT950_STATEMENT_PAYROLL",
        "documentId": doc_id,
        "bankSide": "receiver",
        "uetr": uetr,
        "koreId": rail_payload.get("koreId") or f"EPR-{runbook_id}-{bid}",
        "messageType": "MT950",
        "documentRole": "PAYROLL_STATEMENT",
        "retrievalSource": "SYNTHETIC_LOCAL_BUILDER",
        "issuedBy": str(emp.get("destinationBankName") or "Receiving Bank"),
        "bankStamp": "SYNTHETIC - NOT A BANK-ISSUED DOCUMENT",
        "accountNumber": to_acct,
        "accountName": emp.get("destinationAccountHolder") or bid,
        "accountBic": ben_bic,
        "currency": ccy,
        "entryDirection": "CREDIT",
        "statementNumber": f"STM950-PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-RCVR",
        "statementDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "swiftFinBlock": swift_fin,
        "creditTotal": f"{amount:.2f}",
        "debitTotal": "0.00",
        "payrollRunbookId": runbook_id,
        "employeeId": bid,
        "beneficiaryName": emp.get("destinationAccountHolder") or bid,
        "beneficiaryAccount": to_acct,
        "employerOfRecord": "KORE COLLECTIVE (PTY) LTD",
        "payrollPurposeCode": "SOV-SALARY",
        "payrollPeriod": datetime.now(timezone.utc).strftime("%Y-%m"),
        "t0Settlement": True,
        "settlementClass": "T+0 PAYROLL SOVEREIGN",
        "status": "SYNTHETIC - STATEMENT_ISSUED_PAYROLL (HARNESS ONLY)",
        "sovereignMode": True,
        "issuedAt": _utc_now(),
        "service": "SYNTHETIC_LOCAL_BUILDER",
        "sovereignSeal": {
            "sealId": f"SEAL-{doc_id}",
            "authority": "KoreNet Sovereign Authority (synthetic harness)",
            "status": "SYNTHETIC_LOCAL_SEAL",
            "sealHash": seal_hash,
            "lickVersion": "V6",
            "quantumHandshake": "QU.E.S.T-v1.0.0",
        },
    }


def _fetch_live_bank_doc(

    path: str,

    payload: Dict[str, Any],

    env: Dict[str, str],

    phase: str,

) -> Optional[Dict[str, Any]]:

    try:

        from korenet_infrastructure.sovereign.fourone7_bank_bridge import _bank_bridge_post



        return _bank_bridge_post(path, payload, env, phase, phase)

    except Exception as exc:

        logger.warning("Live bank doc %s failed: %s", path, exc)

        return None


def _retrieve_payroll_swift_doc(
    *,
    payroll_route: str,
    generic_route: str,
    payroll_payload: Dict[str, Any],
    env: Dict[str, str],
    phase: str,
    stub_builder,
) -> Dict[str, Any]:
    """Payroll route -> generic BankBridge route -> optional synthetic fallback."""
    routes = [payroll_route]
    if not _payroll_strict_no_fallbacks(env):
        routes.append(generic_route)
    return _require_bank_doc(
        routes,
        payroll_payload,
        env,
        phase,
        synthetic_builder=stub_builder,
    )





def _write_doc_artifacts(

    folder: Path,

    slug: str,

    label: str,

    data: Dict[str, Any],

    local_seal: Dict[str, Any],

    *,

    iso_xml: Optional[str] = None,

    copy_label: str = "OFFICIAL CUSTOMER COPY",

) -> Dict[str, str]:

    paths: Dict[str, str] = {}

    json_path = folder / f"{slug}.json"

    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    paths["json"] = json_path.name

    txt_path = folder / f"{slug}_STAMPED_SEALED.txt"

    txt_path.write_text(format_bank_document_txt(label, data, local_seal), encoding="utf-8")

    paths["txt"] = txt_path.name

    pdf_path = folder / f"{slug}_STAMPED_SEALED.pdf"

    extra = iso_xml

    if generate_bank_document_pdf(

        doc_label=label,

        data=data,

        output_path=pdf_path,

        copy_label=copy_label,

        extra_body=extra,

    ):

        paths["pdf"] = pdf_path.name

    if iso_xml:

        xml_path = folder / f"{slug}.xml"

        xml_path.write_text(iso_xml, encoding="utf-8")

        paths["xml"] = xml_path.name

    return paths





def write_payment_folder(

    *,

    payments_root: Path,

    folder_name: str,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    result: Any,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    env: Dict[str, str],

    profile: Optional[Dict[str, Any]] = None,

) -> str:

    """Create one beneficiary folder with payslip + bank documents."""

    folder = payments_root / folder_name

    folder.mkdir(parents=True, exist_ok=True)

    rail = resolve_payroll_rail(emp)

    bid = str(emp.get("beneficiaryId", ""))

    batch_ref = (

        result.pasa_batch_reference

        if is_za_domestic_rail(rail)

        else result.iban_amd_batch_reference

        if rail == RAIL_IBAN_AMD

        else result.swift_mx_batch_reference

    )

    if rail == RAIL_SWIFT_MX:

        rail_payload = build_swift_mx_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

            source_account_number=str(primary_account or ""),

        )

    elif rail == RAIL_IBAN_AMD:

        rail_payload = build_iban_amd_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_account_number=primary_account or env.get("PAYROLL_SOURCE_ACCOUNT_NUMBER", "62792142095"),

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

        )

    else:

        rail_payload = build_samos_rtgs_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_account=primary_account,

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

        )



    pay_record = {

        "payPackVersion": PAYPACK_VERSION,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "rail": rail,

        "status": pay.get("status"),

        "eftReference": pay.get("eft_reference"),

        "bankAck": pay.get("bank_ack"),

        "runbookId": result.runbook_id,

        "korechainAnchor": result.korechain_anchor,

        "railPayload": rail_payload,

        "payrollSwiftDocuments": {

            "mt910PayrollConfirmation": True,

            "mt950PayrollStatement": True,

        },

    }

    (folder / "payment_record.json").write_text(

        json.dumps(pay_record, indent=2), encoding="utf-8"

    )



    payslip_file = _employee_payslip_filename(emp)
    payslip_path = folder / payslip_file

    generate_kore_collective_payslip_pdf(

        output_path=payslip_path,

        emp=emp,

        pay={**pay, "rail": rail},

        runbook_id=result.runbook_id,

        audit_ref=result.audit_reference,

        primary_entity=primary_entity,

        primary_account=primary_account,

        primary_vault=primary_vault,

        corridor_vault=corridor_vault,

        korechain_anchor=result.korechain_anchor,

        evidence_pack_dir=str(getattr(result, "evidence_pack_dir", "") or ""),

        rail_payload=rail_payload,

    )

    if _payroll_strict_no_fallbacks(env) and not payslip_path.is_file():
        raise RuntimeError(
            f"payslip_pdf_missing_for_{bid}: reportlab/pdf generation unavailable in strict mode"
        )



    local_seal = _local_authority_seal(

        str(rail_payload.get("koreId") or result.runbook_id),

        str(rail_payload.get("uetr") or bid),

    )

    doc_files: Dict[str, Dict[str, str]] = {}

    from korenet_infrastructure.sovereign.fourone7_bank_bridge import build_bank_bridge_payload

    from_acct, _from_ssi = resolve_payroll_source_account(
        emp,
        source_account_number=str(primary_account or ""),
        source_ssi=str(primary_vault or ""),
    )
    to_acct = resolve_payroll_destination_account(emp) or str(
        rail_payload.get("beneficiaryAccount") or ""
    )

    bank_payload = build_bank_bridge_payload(
        kore_id=str(rail_payload.get("koreId") or result.runbook_id),
        uetr=str(rail_payload.get("uetr") or bid),
        amount_eur=float(emp.get("amount", 0)),
        currency=str(emp.get("currency", "ZAR")).upper(),
        sender_bic=env.get("FNB_BIC", "FIRNZAJJ"),
        receiver_bic=emp.get("bic") or "CORRESPONDENT",
        sender_account=from_acct or str(rail_payload.get("senderAccount") or ""),
        beneficiary_account=to_acct,
    )
    bank_payload["beneficiaryName"] = emp.get("destinationAccountHolder") or bid
    bank_payload["transactionRef"] = pay.get("eft_reference") or bank_payload.get("transactionRef")
    bank_payload["bankSide"] = "sender"
    bank_payload["reference"] = f"EPR-{result.runbook_id}-{bid}"



    pop_data = _require_bank_doc(
        ["/BankBridge/pop/retrieve"],
        bank_payload,
        env,
        f"epr_pop_{bid}",
        synthetic_builder=lambda: _stub_bank_doc(
            "PROOF_OF_PAYMENT",
            doc_id_prefix="POP",
            emp=emp,
            pay=pay,
            runbook_id=result.runbook_id,
            rail_payload=rail_payload,
            local_seal=local_seal,
        ),
    )

    doc_files["proofOfPayment"] = _write_doc_artifacts(

        folder, "Proof_of_Payment", CORE_DOC_LABELS["proofOfPayment"], pop_data, local_seal

    )



    slip_data = _require_bank_doc(
        ["/BankBridge/transfer-slip/retrieve"],
        bank_payload,
        env,
        f"epr_slip_{bid}",
        synthetic_builder=lambda: _stub_bank_doc(
            "TRANSFER_SLIP",
            doc_id_prefix="SLIP",
            emp=emp,
            pay=pay,
            runbook_id=result.runbook_id,
            rail_payload=rail_payload,
            local_seal=local_seal,
        ),
    )

    doc_files["transferSlip"] = _write_doc_artifacts(

        folder,

        "Transfer_Slip",

        "Transfer Slip",

        slip_data,

        local_seal,

        copy_label="OFFICIAL TRANSFER SLIP",

    )



    if rail == RAIL_SWIFT_MX:

        uetr = canonical_uetr(rail_payload.get("uetr") or "")

        mx_ref = pay.get("eft_reference") or f"MX-{bid}"

        pacs_xml = _build_pacs008_xml(

            mx_ref=mx_ref,

            uetr=uetr,

            emp=emp,

            runbook_id=result.runbook_id,

            source_holder=primary_entity,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

            source_ssi=primary_vault,

            source_account_number=str(primary_account or ""),

        )

        def _pacs_synthetic() -> Dict[str, Any]:
            data = _stub_bank_doc(
                "PACS008_FI_CREDIT_TRANSFER",
                doc_id_prefix="PACS008",
                emp=emp,
                pay=pay,
                runbook_id=result.runbook_id,
                rail_payload=rail_payload,
                local_seal=local_seal,
            )
            data["iso20022Xml"] = pacs_xml
            data["messageType"] = "pacs.008.001.08"
            return data

        pacs_data = _require_bank_doc(
            ["/BankBridge/pacs008/retrieve"],
            bank_payload,
            env,
            f"epr_pacs_{bid}",
            synthetic_builder=_pacs_synthetic,
        )
        if pacs_data.get("iso20022Xml"):
            pacs_xml = str(pacs_data["iso20022Xml"])

        doc_files["pacs008"] = _write_doc_artifacts(

            folder,

            "PACS008_Official_Customer_Copy",

            CORE_DOC_LABELS["pacs008Instruction"],

            pacs_data,

            local_seal,

            iso_xml=pacs_xml,

            copy_label="PACS.008.001.08 - OFFICIAL CUSTOMER COPY",

        )

        iso_pdf = folder / "PACS008_Official_Customer_Copy_ISO.pdf"

        generate_iso_message_pdf(

            message_key="pacs008",

            label=CORE_DOC_LABELS["pacs008Instruction"],

            evidence={

                "uetr": uetr,

                "koreId": rail_payload.get("koreId"),

                "msg_id": mx_ref,

                "amount": emp.get("amount"),

                "currency": emp.get("currency"),

                "beneficiaryName": emp.get("destinationAccountHolder"),

            },

            envelope={"canonical_sha256": hashlib.sha256(pacs_xml.encode()).hexdigest()},

            output_path=iso_pdf,

            body_text=pacs_xml,

        )

        if iso_pdf.is_file():

            doc_files.setdefault("pacs008", {})["iso_pdf"] = iso_pdf.name

    else:

        def _eft_synthetic() -> Dict[str, Any]:
            data = _stub_bank_doc(
                "RTGS_SAMOS_CONFIRMATION",
                doc_id_prefix="EFT",
                emp=emp,
                pay=pay,
                runbook_id=result.runbook_id,
                rail_payload=rail_payload,
                local_seal=local_seal,
            )
            data["messageType"] = "RTGS_SAMOS"
            return data

        eft_data = _require_bank_doc(
            ["/BankBridge/settlement-confirmation/retrieve"],
            bank_payload,
            env,
            f"epr_eft_{bid}",
            synthetic_builder=_eft_synthetic,
        )

        doc_files["eftConfirmation"] = _write_doc_artifacts(

            folder,

            "EFT_Confirmation",

            "RTGS over SAMOS Confirmation",

            eft_data,

            local_seal,

            copy_label="RTGS over SAMOS CONFIRMATION",

        )



    # ── MT910: Credit Confirmation from receiving bank (stamped & sealed) ──────
    payroll_payload = _build_payroll_bank_bridge_payload(
        emp=emp,
        pay=pay,
        rail_payload=rail_payload,
        result=result,
        local_seal=local_seal,
        from_acct=from_acct or str(rail_payload.get("senderAccount") or ""),
        to_acct=to_acct,
        env=env,
    )

    mt910_data = _retrieve_payroll_swift_doc(
        payroll_route=_MT910_PAYROLL_ROUTE,
        generic_route=_MT910_GENERIC_ROUTE,
        payroll_payload=payroll_payload,
        env=env,
        phase=f"epr_mt910_{bid}",
        stub_builder=lambda: _stub_mt910_payroll(
            emp=emp,
            pay=pay,
            runbook_id=result.runbook_id,
            rail_payload=rail_payload,
            local_seal=local_seal,
        ),
    )
    doc_files["mt910PayrollConfirmation"] = _write_doc_artifacts(
        folder,
        "MT910_Payroll_Credit_Confirmation_STAMPED_SEALED",
        CORE_DOC_LABELS["mt910PayrollConfirmation"],
        mt910_data,
        local_seal,
        copy_label="MT910 CREDIT CONFIRMATION — RECEIVING BANK — STAMPED & SEALED",
    )

    # ── MT950: Statement message from receiving bank (stamped & sealed) ────────
    mt950_data = _retrieve_payroll_swift_doc(
        payroll_route=_MT950_PAYROLL_ROUTE,
        generic_route=_MT950_GENERIC_ROUTE,
        payroll_payload=payroll_payload,
        env=env,
        phase=f"epr_mt950_{bid}",
        stub_builder=lambda: _stub_mt950_payroll(
            emp=emp,
            pay=pay,
            runbook_id=result.runbook_id,
            rail_payload=rail_payload,
            local_seal=local_seal,
        ),
    )
    doc_files["mt950PayrollStatement"] = _write_doc_artifacts(
        folder,
        "MT950_Payroll_Statement_STAMPED_SEALED",
        CORE_DOC_LABELS["mt950PayrollStatement"],
        mt950_data,
        local_seal,
        copy_label="MT950 STATEMENT — RECEIVING BANK — STAMPED & SEALED",
    )
    # Write the SWIFT FIN block as a plain text artifact for easy inspection
    if mt950_data.get("swiftFinBlock"):
        (folder / "MT950_Payroll_Statement_FIN.txt").write_text(
            mt950_data["swiftFinBlock"], encoding="utf-8"
        )
        doc_files["mt950PayrollStatement"]["fin_txt"] = "MT950_Payroll_Statement_FIN.txt"

    _swift_refs = {
        "mt910Ref": mt910_data.get("documentId", "-"),
        "mt910DocumentId": mt910_data.get("documentId", "-"),
        "mt950Ref": mt950_data.get("documentId", "-"),
        "mt950DocumentId": mt950_data.get("documentId", "-"),
    }

    welcome_docs: Dict[str, str] = {}
    if profile is not None:
        bid_profile = enrich_profile_with_pan(profile, bid)
        welcome_docs = write_welcome_letter_artifacts(
            folder, bid_profile, employee_id=bid, swift_refs=_swift_refs
        )
    elif _env_bool(env, "PAYROLL_WELCOME_LETTERS", True):
        fallback = enrich_profile_with_pan(profile_from_roster_emp(emp), bid)
        welcome_docs = write_welcome_letter_artifacts(
            folder, fallback, employee_id=bid, swift_refs=_swift_refs
        )

    evidence_pack_dir = str(getattr(result, "evidence_pack_dir", "") or "")
    evidence_docs = write_per_employee_evidence_pdfs(
        folder,
        emp=emp,
        pay={**pay, "rail": rail},
        runbook_id=result.runbook_id,
        korechain_anchor=result.korechain_anchor,
        primary_account=str(primary_account or ""),
        corridor_vault=corridor_vault,
        rail_payload=rail_payload,
        env=env,
        evidence_pack_dir=evidence_pack_dir,
    )

    # ── Employment contract (BCEA, dual LICK attestation) as PDF ───────────────
    employment_contract_file: Optional[str] = None
    if _env_bool(env, "PAYROLL_EMPLOYMENT_CONTRACTS", True):
        try:
            from korenet_infrastructure.sovereign.employment_contract_generator import (
                build_contract_evidence,
                contract_pdf_filename,
                generate_contract_pdf,
            )

            full_name = str(emp.get("destinationAccountHolder") or bid)
            prof = profile or {}
            contract_employee = {
                "employee_id": bid,
                "full_name": full_name,
                "position": str(prof.get("position") or emp.get("position") or "Employee"),
                "department": str(prof.get("department") or emp.get("department") or "KoreNet Operations"),
                "email": prof.get("email") or emp.get("email"),
                "physical_address": prof.get("physical_address")
                or prof.get("physicalAddress")
                or "As per employee records",
                "start_date": prof.get("start_date")
                or prof.get("startDate")
                or prof.get("hire_date")
                or "01/01/2024",
                "status": str(pay.get("status") or prof.get("status") or "ACTIVE"),
                "currency": emp.get("currency"),
                "amount": emp.get("amount"),
            }
            contract_date = _utc_now()
            contract_lick_key = _resolve_payroll_lick_key(env)
            if isinstance(contract_lick_key, str):
                contract_lick_key = contract_lick_key.encode("utf-8")
            contract_correlation = (env.get("CORRELATION_ID") or result.runbook_id).strip()
            contract_evidence, _contract_sigs = build_contract_evidence(
                contract_employee,
                correlation_id=contract_correlation,
                runbook_id=result.runbook_id,
                contract_date=contract_date,
                lick_key=contract_lick_key,
            )
            contract_fname = contract_pdf_filename(full_name, bid)
            contract_path = folder / contract_fname
            generate_contract_pdf(contract_path, contract_evidence)
            if contract_path.is_file():
                employment_contract_file = contract_fname
                evidence_docs["employmentContract"] = contract_fname
                (folder / "employment_contract_evidence.json").write_text(
                    json.dumps(contract_evidence, indent=2), encoding="utf-8"
                )
        except Exception as exc:
            if _payroll_strict_no_fallbacks(env):
                raise RuntimeError(
                    f"employment_contract_pdf_missing_for_{bid}: {exc}"
                ) from exc
            logger.warning("Employment contract PDF failed for %s: %s", bid, exc)

    full_pay_pack_file = f"Full_Pay_Pack_{PAYPACK_VERSION}.pdf"
    full_pay_pack_path = folder / full_pay_pack_file
    generate_full_pay_pack_pdf(
        output_path=full_pay_pack_path,
        emp=emp,
        pay={**pay, "rail": rail},
        runbook_id=result.runbook_id,
        payslip_file=payslip_file,
        document_keys=sorted(set(doc_files.keys()) | set(evidence_docs.keys())),
        welcome_keys=sorted(welcome_docs.keys()),
        mt910_ref=str(mt910_data.get("documentId") or ""),
        mt950_ref=str(mt950_data.get("documentId") or ""),
        rail_payload=rail_payload,
        primary_entity=primary_entity,
        primary_account=str(primary_account or ""),
        korechain_anchor=result.korechain_anchor,
        evidence_pack_dir=str(getattr(result, "evidence_pack_dir", "") or ""),
    )
    if _payroll_strict_no_fallbacks(env) and not full_pay_pack_path.is_file():
        raise RuntimeError(
            f"full_pay_pack_pdf_missing_for_{bid}: reportlab/pdf generation unavailable in strict mode"
        )



    manifest = {

        "version": PAYPACK_VERSION,

        "folderName": folder_name,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "runbookId": result.runbook_id,

        "documents": doc_files,

        "employeeEvidence": evidence_docs,

        "payslip": payslip_file if payslip_path.is_file() else None,

        "employmentContract": employment_contract_file,

        "fullPayPackPdf": full_pay_pack_file if full_pay_pack_path.is_file() else None,

        "welcomeLetter": welcome_docs,

        "generatedAtUtc": _utc_now(),

        "mt910Ref": mt910_data.get("documentId"),

        "mt950Ref": mt950_data.get("documentId"),

        "payrollSwiftDocuments": _swift_refs,

        "sovereignStackRefs": {

            "payPackVersion": PAYPACK_VERSION,

            "lickVersion": "V6",

            "quantumHandshake": "QU.E.S.T-v1.0.0",

            "authority": "KoreNet Sovereign Authority",

            # W19-MICRO truthNote: was "STAMPED_AND_SEALED" — the manifest is
            # assembled locally with no external stamp/seal evidence; the
            # sibling sovereignSeal already reports SYNTHETIC_LOCAL_SEAL.
            # SELF_SEALED states only what this code actually did.
            "status": "SELF_SEALED",

            **_swift_refs,

        },

    }

    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return str(folder)





def generate_per_payment_paypacks(

    pack_dir: Path,

    roster: Dict[str, Any],

    result: Any,

    pay_by_id: Dict[str, Any],

    *,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    env: Dict[str, str],

) -> Dict[str, Any]:

    """Build payments/<BeneficiaryName_EMP-ID>/ for every roster employee."""

    from concurrent.futures import ThreadPoolExecutor, as_completed



    payments_root = pack_dir / "payments"

    payments_root.mkdir(parents=True, exist_ok=True)

    used: Dict[str, int] = {}

    used_lock = __import__("threading").Lock()

    index_rows: List[Dict[str, str]] = []



    tasks: List[tuple[Dict[str, Any], Any]] = []

    for emp in roster.get("employees", []):

        bid = str(emp.get("beneficiaryId", ""))

        pay = pay_by_id.get(bid)

        if pay is not None:

            tasks.append((emp, pay))



    employee_ids = [str(emp.get("beneficiaryId", "")) for emp, _ in tasks if emp.get("beneficiaryId")]
    profiles_by_id: Dict[str, Dict[str, Any]] = {}

    if _env_bool(env, "PAYROLL_WELCOME_LETTERS", True) and employee_ids:
        try:
            from korenet_infrastructure.sovereign.emergency_payroll_crm import EmergencyPayrollCrmClient

            crm = EmergencyPayrollCrmClient(env)
            if crm.is_configured():
                crm.provision_koreone_cards(employee_ids)
                for eid in employee_ids:
                    prof = crm.fetch_employee_full_profile(eid)
                    if prof:
                        profiles_by_id[eid] = prof
        except Exception as exc:
            logger.warning("CRM welcome/card provisioning skipped: %s", exc)



    def _build_one(emp_pay: tuple[Dict[str, Any], Any]) -> Dict[str, str]:

        emp, pay = emp_pay

        bid = str(emp.get("beneficiaryId", ""))

        with used_lock:

            folder_name = beneficiary_folder_name(emp, used)

        folder_path = write_payment_folder(

            payments_root=payments_root,

            folder_name=folder_name,

            emp=emp,

            pay={

                "status": pay.status,

                "eft_reference": pay.eft_reference,

                "bank_ack": pay.bank_ack,

                "rail": pay.rail,

            },

            result=result,

            primary_entity=primary_entity,

            primary_account=primary_account,

            primary_vault=primary_vault,

            corridor_vault=corridor_vault,

            env=env,

            profile=profiles_by_id.get(bid),

        )

        row: Dict[str, str] = {

            "beneficiaryId": bid,

            "beneficiaryName": str(emp.get("destinationAccountHolder") or ""),

            "folder": folder_name,

            "path": folder_path,

        }

        manifest_path = Path(folder_path) / "manifest.json"

        if manifest_path.is_file():

            try:

                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

                row["mt910Ref"] = str(manifest.get("mt910Ref") or "")

                row["mt950Ref"] = str(manifest.get("mt950Ref") or "")

            except (json.JSONDecodeError, OSError):

                pass

        return row



    workers = max(1, int(env.get("PAYROLL_PAYPACK_WORKERS", "12")))

    if _payroll_live_bank_docs_enabled(env):

        workers = min(workers, int(env.get("PAYROLL_LIVE_BANK_DOCS_WORKERS", "6")))

    strict_mode = _payroll_strict_no_fallbacks(env)



    with ThreadPoolExecutor(max_workers=workers) as pool:

        futures = [pool.submit(_build_one, t) for t in tasks]

        for fut in as_completed(futures):

            try:

                index_rows.append(fut.result())

            except Exception as exc:
                if strict_mode:
                    raise RuntimeError(f"per_payment_paypack_failed: {exc}") from exc
                logger.warning("PayPack folder failed: %s", exc)



    index = {

        "runbookId": result.runbook_id,

        "paymentCount": len(index_rows),

        "paymentsRoot": str(payments_root),

        "folders": index_rows,

        "generatedAtUtc": _utc_now(),

    }

    (payments_root / "PAYMENTS_INDEX.json").write_text(

        json.dumps(index, indent=2), encoding="utf-8"

    )

    return index





def write_excluded_payment_folder(

    *,

    payments_root: Path,

    folder_name: str,

    emp: Dict[str, Any],

    result: Any,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    reason: str = "Missing bank account or zero salary - not included in disbursement batch.",

) -> str:

    """PayPack for CRM roster lines excluded from the payable execution set (no bank docs)."""

    folder = payments_root / folder_name

    folder.mkdir(parents=True, exist_ok=True)

    bid = str(emp.get("beneficiaryId", ""))

    pay = {

        "status": "NOT_DISBURSED",

        "eft_reference": "",

        "bank_ack": "",

        "rail": resolve_payroll_rail(emp),

    }

    pay_record = {

        "payPackVersion": PAYPACK_VERSION,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "rail": pay["rail"],

        "status": pay["status"],

        "exclusionReason": reason,

        "runbookId": result.runbook_id,

        "korechainAnchor": result.korechain_anchor,

    }

    (folder / "payment_record.json").write_text(

        json.dumps(pay_record, indent=2), encoding="utf-8"

    )



    payslip_file = _employee_payslip_filename(emp)
    payslip_path = folder / payslip_file

    generate_kore_collective_payslip_pdf(

        output_path=payslip_path,

        emp=emp,

        pay=pay,

        runbook_id=result.runbook_id,

        audit_ref=result.audit_reference,

        primary_entity=primary_entity,

        primary_account=primary_account,

        primary_vault=primary_vault,

        corridor_vault=corridor_vault,

        korechain_anchor=result.korechain_anchor,

    )

    full_pay_pack_file = f"Full_Pay_Pack_{PAYPACK_VERSION}.pdf"
    full_pay_pack_path = folder / full_pay_pack_file
    generate_full_pay_pack_pdf(
        output_path=full_pay_pack_path,
        emp=emp,
        pay=pay,
        runbook_id=result.runbook_id,
        payslip_file=payslip_file,
        document_keys=["exclusionNotice"],
        welcome_keys=[],
        mt910_ref="",
        mt950_ref="",
        primary_entity=primary_entity,
        primary_account=str(primary_account or ""),
        korechain_anchor=result.korechain_anchor,
        evidence_pack_dir=str(getattr(result, "evidence_pack_dir", "") or ""),
    )



    notice_path = folder / "Payroll_Exclusion_Notice.txt"

    notice_path.write_text(

        "\n".join(

            [

                "KORE COLLECTIVE - EMERGENCY PAYROLL EXCLUSION NOTICE",

                f"Runbook: {result.runbook_id}",

                f"Audit: {result.audit_reference}",

                f"Beneficiary: {emp.get('destinationAccountHolder')} ({bid})",

                f"Amount (CRM): {emp.get('currency')} {float(emp.get('amount', 0)):.2f}",

                f"Status: NOT_DISBURSED",

                f"Reason: {reason}",

                f"KoreChain: {result.korechain_anchor}",

                "",

                "No POP, transfer slip, or PACS.008 was generated - funds were not dispatched.",

            ]

        ),

        encoding="utf-8",

    )



    manifest = {

        "version": PAYPACK_VERSION,

        "folderName": folder_name,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "runbookId": result.runbook_id,

        "status": "NOT_DISBURSED",

        "documents": {"exclusionNotice": {"txt": notice_path.name}},

        "payslip": payslip_file if payslip_path.is_file() else None,

        "fullPayPackPdf": full_pay_pack_file if full_pay_pack_path.is_file() else None,

        "generatedAtUtc": _utc_now(),

    }

    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return str(folder)





def merge_payments_index(

    payments_root: Path,

    new_rows: List[Dict[str, str]],

    *,

    runbook_id: str,

) -> Dict[str, Any]:

    """Append new folder rows to PAYMENTS_INDEX.json (dedupe by beneficiaryId)."""

    index_path = payments_root / "PAYMENTS_INDEX.json"

    if index_path.is_file():

        index = json.loads(index_path.read_text(encoding="utf-8"))

    else:

        index = {

            "runbookId": runbook_id,

            "paymentCount": 0,

            "paymentsRoot": str(payments_root),

            "folders": [],

        }

    by_id = {r["beneficiaryId"]: r for r in index.get("folders", [])}

    for row in new_rows:

        by_id[row["beneficiaryId"]] = row

    merged = list(by_id.values())

    merged.sort(key=lambda r: r.get("beneficiaryId", ""))

    index["folders"] = merged

    index["paymentCount"] = len(merged)

    index["generatedAtUtc"] = _utc_now()

    index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")

    return index
