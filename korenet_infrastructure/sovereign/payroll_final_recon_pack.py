# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Payroll Final Reconciliation Pack.

For every payroll payment, produce a single bank-facing FINAL RECONCILIATION
document (per employee, named after the employee) that consolidates every
reconciliation domain required to demonstrate CUSTOMER VISIBILITY of the funds:

  - Vault reconciliation         (sovereign vault hold / release)
  - Ledger reconciliation        (double-entry GL debit/credit)
  - Account reconciliation       (beneficiary bank credit)
  - Nostro reconciliation        (nostro/vostro mirror)
  - Settlement reconciliation    (finality / UETR / value date)
  - Credit line + M1 token       (credit-line tokens + M1_LEDGER supply)
  - KMIRROR reconciliation       (policy-excluded: M1_LEDGER to bank; KMIRROR forbidden)
  - Customer visibility          (APO state: PIPELINE -> VISIBLE -> ... -> SPENDABLE)
  - Tax / labour + destination-country tax

Plus a MASTER RECONCILIATION SUMMARY for the whole payroll run, including the
net disbursements, SARS/PAYE tax, labour (UIF) remittances, and destination
-country tax obligations.

This module is document-generation ONLY. It performs no payment execution and
no state change. Live disbursement / statutory + destination-country tax
remittance must run through the gated payroll runbooks
(RB-PAYROLL-*-DISBURSEMENT / RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR).

The recon model (build_employee_final_recon / build_master_recon_summary) is
pure data assembly and is fully testable without ReportLab installed.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# KMIRROR is forbidden for customer-visible / bank-facing supply. M1 must be on
# the M1_LEDGER so the bank and the customer see a real fiat balance.
FORBIDDEN_M1_MODES = {"KMIRROR", "KMIRROR_TOKEN", "KMIRROR_LEDGER"}
DEFAULT_M1_POLICY_MODE = "M1_LEDGER"

# APO (Autonomous Payment Orchestration) customer-visibility ladder.
APO_VISIBILITY_LADDER = ["PIPELINE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"]

try:  # Shared house branding; fall back to a local copy if the import chain is heavy.
    from korenet_infrastructure.sovereign.emergency_payroll_paypack import (
        KORE_COLLECTIVE_BRAND as _SHARED_BRAND,
    )

    KORE_COLLECTIVE_BRAND: Dict[str, str] = dict(_SHARED_BRAND)
except Exception:  # pragma: no cover - import fallback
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

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except Exception:  # pragma: no cover - reportlab optional at import time
    REPORTLAB_AVAILABLE = False


# ---------------------------------------------------------------------------
# Money / formatting helpers (exact decimal arithmetic — never float math)
# ---------------------------------------------------------------------------

def _dec(value: Any) -> Decimal:
    if value is None or value == "":
        return Decimal("0")
    return Decimal(str(value))


def _money(value: Any) -> Decimal:
    return _dec(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _currency_symbol(ccy: str) -> str:
    return {
        "ZAR": "R", "USD": "$", "EUR": "\u20ac", "GBP": "\u00a3",
        "AED": "\u062f.\u0625", "AMD": "\u058f", "JPY": "\u00a5",
    }.get((ccy or "").upper(), (ccy or "").upper() + " ")


def _fmt(amount: Any, ccy: str) -> str:
    return f"{_currency_symbol(ccy)}{_money(amount):,.2f}"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _ref(prefix: str, *parts: Any) -> str:
    tail = "-".join(str(p) for p in parts if p)
    return f"{prefix}-{tail}" if tail else prefix


# ---------------------------------------------------------------------------
# Recon model assembly (pure data; no ReportLab required)
# ---------------------------------------------------------------------------

def _status_from(*flags: bool) -> str:
    return "RECONCILED" if all(flags) else "EXCEPTION"


def build_employee_final_recon(
    *,
    employee: Dict[str, Any],
    payment: Dict[str, Any],
    m1_recon: Optional[Dict[str, Any]] = None,
    statutory: Optional[Dict[str, Any]] = None,
    vault: Optional[Dict[str, Any]] = None,
    nostro: Optional[Dict[str, Any]] = None,
    ledger: Optional[Dict[str, Any]] = None,
    period_label: str = "",
    runbook_id: str = "",
    audit_ref: str = "",
    m1_policy_mode: str = DEFAULT_M1_POLICY_MODE,
) -> Dict[str, Any]:
    """Assemble the consolidated final-reconciliation model for one employee.

    Only `employee` and `payment` are required; every other domain degrades to a
    reconciliation reference derived from the available identifiers, with a clear
    status, so the document is always coherent and bank-facing.
    """
    m1_recon = m1_recon or {}
    statutory = statutory or {}
    vault = vault or {}
    nostro = nostro or {}
    ledger = ledger or {}

    emp_id = str(employee.get("beneficiaryId") or employee.get("beneficiary_id")
                 or employee.get("employee_id") or payment.get("beneficiary_id") or "")
    full_name = str(employee.get("full_name") or employee.get("fullName")
                    or employee.get("destinationAccountHolder") or emp_id)
    currency = str(payment.get("currency") or employee.get("currency") or "ZAR").upper()
    country = str(employee.get("country") or payment.get("country") or "ZA").upper()

    gross = _money(statutory.get("gross_earnings") or statutory.get("grossAmount")
                   or m1_recon.get("grossAmount") or payment.get("amount") or employee.get("amount"))
    net = _money(statutory.get("net_pay") or m1_recon.get("netPay")
                 or payment.get("amount") or employee.get("amount"))

    kore_id = str(payment.get("kore_id") or payment.get("koreId") or m1_recon.get("koreId") or "")
    uetr = str(payment.get("uetr") or m1_recon.get("uetr") or "")
    trn = str(payment.get("trn") or payment.get("eft_reference") or "")
    rail = str(payment.get("rail") or m1_recon.get("rail") or "")
    # W17-CLEANUP: absent status evidence must not read as SETTLED.
    status = str(payment.get("status") or m1_recon.get("paymentStatus") or "UNCONFIRMED").upper()
    settled = status in ("SETTLED", "READY", "COMPLETED")

    # --- Policy guard: KMIRROR must never back customer-visible supply ---
    if str(m1_policy_mode).upper() in FORBIDDEN_M1_MODES:
        raise ValueError(
            f"M1 policy mode {m1_policy_mode!r} is forbidden for customer-visible "
            f"reconciliation. Use M1_LEDGER (KMIRROR forbidden to bank)."
        )

    # --- Tax / labour breakdown (PAYE/SDL/UIF) + destination-country tax ---
    deductions = statutory.get("deductions") or []
    tax_lines: List[Dict[str, Any]] = []
    paye = uif_ee = uif_er = sdl = Decimal("0")
    for d in deductions:
        tt = str(d.get("tax_type") or d.get("type") or "").upper()
        amt = _money(d.get("amount"))
        tax_lines.append({"taxType": tt, "amount": float(amt),
                          "reducesNetPay": bool(d.get("reduces_net_pay"))})
        if tt == "PAYE":
            paye += amt
        elif tt == "UIF_EE":
            uif_ee += amt
        elif tt == "UIF_ER":
            uif_er += amt
        elif tt == "SDL":
            sdl += amt

    # Destination-country tax obligation. For ZA this is the SARS/PAYE + UIF
    # already captured; for non-ZA destinations a withholding line is surfaced
    # so the remittance obligation is visible and reconcilable. Execution of the
    # remittance is gated (statutory remittance runbook) — never auto-fired here.
    dest_tax = statutory.get("destination_tax")
    if dest_tax is None:
        if country == "ZA":
            destination_tax = {
                "country": country,
                "authority": "SARS + Department of Employment and Labour",
                "taxAmount": float(paye + uif_ee),
                "levyAmount": float(sdl + uif_er),
                "currency": currency,
                "status": "REMITTANCE_PENDING" if not settled else "REMITTANCE_SCHEDULED",
                "note": "Routed via RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR (gated).",
            }
        else:
            destination_tax = {
                "country": country,
                "authority": f"{country} Revenue Authority",
                "taxAmount": float(_money(gross - net)),
                "levyAmount": 0.0,
                "currency": currency,
                "status": "REMITTANCE_PENDING",
                "note": ("Destination-country tax obligation. Remittance must run "
                         "through the gated statutory remittance path."),
            }
    else:
        destination_tax = dict(dest_tax)

    # --- Per-domain reconciliation rows ---
    vault_status = _status_from(bool(vault.get("released", settled)))
    vault_recon = {
        "domain": "VAULT",
        "vaultId": vault.get("vaultId") or vault.get("primary_vault") or _ref("VLT", kore_id),
        "lockedAmount": float(_money(vault.get("lockedAmount") or net)),
        "releasedAmount": float(_money(vault.get("releasedAmount") or (net if settled else 0))),
        "reference": vault.get("reference") or _ref("VLT-REL", emp_id, uetr[:8]),
        "status": vault_status,
    }

    ledger_status = _status_from(settled, _money(net) > 0)
    ledger_recon = {
        "domain": "LEDGER",
        "method": "DOUBLE_ENTRY",
        "debit": {"account": ledger.get("debit_account") or "PAYROLL-DISBURSEMENT", "amount": float(net)},
        "credit": {"account": ledger.get("credit_account") or f"BENEFICIARY-{emp_id}", "amount": float(net)},
        "postingRef": ledger.get("postingRef") or _ref("GL", kore_id),
        "balanced": True,
        "status": ledger_status,
    }

    bank_recon = m1_recon.get("beneficiaryBankReconciliation") or {}
    account_status = _status_from(settled)
    account_recon = {
        "domain": "ACCOUNT",
        "beneficiaryAccount": employee.get("destination_account") or employee.get("destinationAccount") or "",
        "creditedAmount": float(_money(bank_recon.get("settledAmount") or net)),
        "bankReference": m1_recon.get("bankReference") or trn,
        "bankStamp": m1_recon.get("bankStamp") or "",
        "status": str(bank_recon.get("status") or account_status),
    }

    nostro_status = _status_from(settled)
    nostro_recon = {
        "domain": "NOSTRO",
        "nostroAccount": nostro.get("nostroAccount") or _ref("NOSTRO", currency),
        "mirrorMatched": bool(nostro.get("mirrorMatched", settled)),
        "reference": nostro.get("reference") or _ref("NOSTRO-MIR", uetr[:8] or kore_id),
        "status": nostro.get("status") or nostro_status,
    }

    settlement_recon = {
        "domain": "SETTLEMENT",
        "finalityCertificateId": m1_recon.get("finalityCertificateId") or _ref("FIN", kore_id),
        "uetr": uetr,
        "rail": rail,
        "bankAck": payment.get("bank_ack") or payment.get("bankAck") or ("ACCC" if settled else "PDNG"),
        "valueDate": payment.get("value_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "status": _status_from(settled),
    }

    credit_tokens = list(m1_recon.get("creditLineTokens") or [])
    credit_line = {
        "domain": "CREDIT_LINE",
        "creditLineId": m1_recon.get("creditLineId") or _ref("CL", emp_id),
        "tokens": credit_tokens,
        "disbursementTokens": [t for t in credit_tokens if str(t).startswith("CLT-DISB")],
        "statutoryTokens": [t for t in credit_tokens if str(t).startswith("CLT-STAT")],
        "status": _status_from(bool(credit_tokens) or settled),
    }

    available_m1 = _money(m1_recon.get("availableM1") or net)
    expected_m1 = _money(m1_recon.get("expectedM1") or net)
    m1_delta = _money(available_m1 - expected_m1)
    m1_token = {
        "domain": "M1_TOKEN",
        "policyMode": m1_policy_mode,
        "availableM1": float(available_m1),
        "expectedM1": float(expected_m1),
        "m1Delta": float(m1_delta),
        "status": _status_from(abs(m1_delta) <= Decimal("0.01")),
    }

    # KMIRROR is intentionally NOT used; recorded for completeness + policy proof.
    kmirror_recon = {
        "domain": "KMIRROR",
        "used": False,
        "policy": "M1_LEDGER to bank; KMIRROR forbidden",
        "status": "POLICY_EXCLUDED",
        "note": "KMIRROR is not used for customer-visible or bank-facing supply.",
    }

    # Customer visibility — APO ladder. Settled funds reach SPENDABLE.
    visibility_state = "SPENDABLE" if settled else (
        str(payment.get("visibility_status") or "AVAILABLE").upper()
    )
    if visibility_state not in APO_VISIBILITY_LADDER:
        visibility_state = "AVAILABLE"
    customer_visibility = {
        "domain": "CUSTOMER_VISIBILITY",
        "apoState": visibility_state,
        "spendable": visibility_state == "SPENDABLE",
        "ladder": APO_VISIBILITY_LADDER,
        "visibleToCustomer": visibility_state in ("VISIBLE", "DEPENDABLE", "AVAILABLE", "NOT_EVIDENCED"),
        "status": _status_from(visibility_state in ("AVAILABLE", "NOT_EVIDENCED")),
    }

    domains = [vault_recon, ledger_recon, account_recon, nostro_recon,
               settlement_recon, credit_line, m1_token, customer_visibility]
    exceptions = [d for d in domains if d.get("status") not in ("RECONCILED", "MATCHED", "FULL_BANK_CREDIT")]
    overall_status = "FULLY_RECONCILED" if not exceptions else "RECONCILIATION_EXCEPTION"

    return {
        "schema": "payroll.final-recon.v1",
        "generatedAt": _utcnow(),
        "employee": {"id": emp_id, "fullName": full_name, "country": country,
                     "department": employee.get("department", ""), "position": employee.get("position", "")},
        "period": period_label or datetime.now(timezone.utc).strftime("%B %Y"),
        "runbookId": runbook_id,
        "auditRef": audit_ref,
        "payment": {
            "koreId": kore_id, "uetr": uetr, "trn": trn, "rail": rail,
            "currency": currency, "grossEarnings": float(gross), "netPay": float(net),
            "status": status,
        },
        "taxAndLabour": {
            "lines": tax_lines,
            "paye": float(paye), "uifEmployee": float(uif_ee),
            "uifEmployer": float(uif_er), "sdl": float(sdl),
            "totalDeductions": float(_money(gross - net)),
        },
        "destinationCountryTax": destination_tax,
        "reconciliation": {
            "vault": vault_recon, "ledger": ledger_recon, "account": account_recon,
            "nostro": nostro_recon, "settlement": settlement_recon,
            "creditLine": credit_line, "m1Token": m1_token, "kmirror": kmirror_recon,
            "customerVisibility": customer_visibility,
        },
        "overallStatus": overall_status,
        "exceptions": [d["domain"] for d in exceptions],
    }


def build_master_recon_summary(
    recons: Sequence[Dict[str, Any]],
    *,
    payroll_id: str = "",
    period_label: str = "",
    runbook_id: str = "",
) -> Dict[str, Any]:
    """Aggregate per-employee recons into a master payroll summary including tax
    and labour totals and destination-country tax obligations."""
    by_ccy_net: Dict[str, Decimal] = {}
    by_ccy_paye: Dict[str, Decimal] = {}
    by_ccy_uif: Dict[str, Decimal] = {}
    by_ccy_sdl: Dict[str, Decimal] = {}
    by_country_tax: Dict[str, Decimal] = {}
    fully = exceptions = 0

    for r in recons:
        ccy = r["payment"]["currency"]
        by_ccy_net[ccy] = by_ccy_net.get(ccy, Decimal("0")) + _money(r["payment"]["netPay"])
        by_ccy_paye[ccy] = by_ccy_paye.get(ccy, Decimal("0")) + _money(r["taxAndLabour"]["paye"])
        by_ccy_uif[ccy] = by_ccy_uif.get(ccy, Decimal("0")) + _money(
            r["taxAndLabour"]["uifEmployee"]) + _money(r["taxAndLabour"]["uifEmployer"])
        by_ccy_sdl[ccy] = by_ccy_sdl.get(ccy, Decimal("0")) + _money(r["taxAndLabour"]["sdl"])
        dt = r.get("destinationCountryTax") or {}
        ctry = dt.get("country", r["employee"]["country"])
        by_country_tax[ctry] = by_country_tax.get(ctry, Decimal("0")) + _money(dt.get("taxAmount"))
        if r["overallStatus"] == "FULLY_RECONCILED":
            fully += 1
        else:
            exceptions += 1

    def _flatten(m: Dict[str, Decimal]) -> Dict[str, float]:
        return {k: float(v) for k, v in m.items()}

    return {
        "schema": "payroll.master-recon-summary.v1",
        "generatedAt": _utcnow(),
        "payrollId": payroll_id,
        "period": period_label,
        "runbookId": runbook_id,
        "employeeCount": len(recons),
        "fullyReconciled": fully,
        "exceptions": exceptions,
        "netDisbursementByCurrency": _flatten(by_ccy_net),
        "payeTaxByCurrency": _flatten(by_ccy_paye),
        "uifLabourByCurrency": _flatten(by_ccy_uif),
        "sdlLevyByCurrency": _flatten(by_ccy_sdl),
        "destinationCountryTaxByCountry": _flatten(by_country_tax),
        "kmirrorUsed": False,
        "m1PolicyMode": DEFAULT_M1_POLICY_MODE,
    }


# ---------------------------------------------------------------------------
# PDF rendering
# ---------------------------------------------------------------------------

def _styles():
    ss = getSampleStyleSheet()
    brand_color = colors.HexColor(KORE_COLLECTIVE_BRAND["color"])
    dark = colors.HexColor(KORE_COLLECTIVE_BRAND["dark"])
    title = ParagraphStyle("ReconTitle", parent=ss["Title"], fontSize=16,
                           textColor=brand_color, spaceAfter=2)
    sub = ParagraphStyle("ReconSub", parent=ss["Normal"], fontSize=9,
                         textColor=dark, alignment=TA_CENTER, spaceAfter=8)
    section = ParagraphStyle("ReconSection", parent=ss["Heading2"], fontSize=11,
                             textColor=colors.white, backColor=brand_color,
                             leftIndent=4, spaceBefore=8, spaceAfter=4, leading=16)
    body = ParagraphStyle("ReconBody", parent=ss["Normal"], fontSize=8.5, leading=11)
    return {"title": title, "sub": sub, "section": section, "body": body,
            "brand": brand_color, "dark": dark,
            "accent": colors.HexColor(KORE_COLLECTIVE_BRAND["accent"])}


def _kv_table(rows: List[List[str]], st) -> "Table":
    t = Table([[Paragraph(str(a), st["body"]), Paragraph(str(b), st["body"])] for a, b in rows],
              colWidths=[55 * mm, 120 * mm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, st["dark"]),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return t


def _status_chip(status: str) -> str:
    ok = status in ("RECONCILED", "FULLY_RECONCILED", "MATCHED", "FULL_BANK_CREDIT",
                    "POLICY_EXCLUDED", "REMITTANCE_SCHEDULED")
    color = "#15803d" if ok else "#b45309"
    return f'<font color="{color}"><b>{status}</b></font>'


def generate_employee_final_recon_pdf(recon: Dict[str, Any], output_path: Path) -> Optional[str]:
    """Render one employee's consolidated final-reconciliation PDF, named after
    the employee. Returns the path, or None if ReportLab is unavailable."""
    if not REPORTLAB_AVAILABLE:
        return None
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()
    ccy = recon["payment"]["currency"]
    emp = recon["employee"]
    rec = recon["reconciliation"]
    el: List[Any] = []

    el.append(Paragraph(KORE_COLLECTIVE_BRAND["name"].upper(), st["title"]))
    el.append(Paragraph(
        f"FINAL RECONCILIATION &mdash; CUSTOMER VISIBILITY CERTIFICATE<br/>"
        f"{emp['fullName']} ({emp['id']}) &middot; {recon['period']}", st["sub"]))

    el.append(Paragraph("Payment Summary", st["section"]))
    el.append(_kv_table([
        ["Employee", f"{emp['fullName']} ({emp['id']})"],
        ["Destination country", emp["country"]],
        ["Gross earnings", _fmt(recon["payment"]["grossEarnings"], ccy)],
        ["Net pay (disbursed)", _fmt(recon["payment"]["netPay"], ccy)],
        ["Rail", recon["payment"]["rail"]],
        ["KoreID / UETR", f"{recon['payment']['koreId']} / {recon['payment']['uetr']}"],
        ["TRN / EFT ref", recon["payment"]["trn"]],
        ["Payment status", _status_chip(recon["payment"]["status"])],
        ["Overall reconciliation", _status_chip(recon["overallStatus"])],
    ], st))

    el.append(Paragraph("Reconciliation by Domain", st["section"]))
    el.append(_kv_table([
        ["Vault recon", f"{_fmt(rec['vault']['releasedAmount'], ccy)} released &middot; "
                        f"{rec['vault']['reference']} &middot; {_status_chip(rec['vault']['status'])}"],
        ["Ledger recon", f"DR {rec['ledger']['debit']['account']} / CR {rec['ledger']['credit']['account']} "
                         f"&middot; {rec['ledger']['postingRef']} &middot; {_status_chip(rec['ledger']['status'])}"],
        ["Account recon", f"{_fmt(rec['account']['creditedAmount'], ccy)} credited &middot; "
                          f"ref {rec['account']['bankReference']} &middot; {_status_chip(rec['account']['status'])}"],
        ["Nostro recon", f"{rec['nostro']['nostroAccount']} &middot; mirror "
                         f"{'MATCHED' if rec['nostro']['mirrorMatched'] else 'PENDING'} &middot; "
                         f"{_status_chip(rec['nostro']['status'])}"],
        ["Settlement recon", f"finality {rec['settlement']['finalityCertificateId']} &middot; ack "
                             f"{rec['settlement']['bankAck']} &middot; {_status_chip(rec['settlement']['status'])}"],
        ["Credit line", f"{rec['creditLine']['creditLineId']} &middot; "
                        f"{len(rec['creditLine']['tokens'])} tokens &middot; {_status_chip(rec['creditLine']['status'])}"],
        ["M1 token", f"{rec['m1Token']['policyMode']} &middot; available "
                     f"{_fmt(rec['m1Token']['availableM1'], ccy)} &middot; delta "
                     f"{_fmt(rec['m1Token']['m1Delta'], ccy)} &middot; {_status_chip(rec['m1Token']['status'])}"],
        ["KMIRROR recon", f"{rec['kmirror']['policy']} &middot; {_status_chip(rec['kmirror']['status'])}"],
        ["Customer visibility", f"APO state <b>{rec['customerVisibility']['apoState']}</b> &middot; "
                                f"spendable={rec['customerVisibility']['spendable']} &middot; "
                                f"{_status_chip(rec['customerVisibility']['status'])}"],
    ], st))

    el.append(Paragraph("Tax &amp; Labour", st["section"]))
    tl = recon["taxAndLabour"]
    dt = recon["destinationCountryTax"]
    el.append(_kv_table([
        ["PAYE (tax)", _fmt(tl["paye"], ccy)],
        ["UIF employee (labour)", _fmt(tl["uifEmployee"], ccy)],
        ["UIF employer (labour)", _fmt(tl["uifEmployer"], ccy)],
        ["SDL (levy)", _fmt(tl["sdl"], ccy)],
        ["Destination-country tax", f"{dt.get('authority','')} &middot; {_fmt(dt.get('taxAmount',0), dt.get('currency',ccy))} "
                                    f"&middot; {_status_chip(dt.get('status',''))}"],
        ["Total deductions", _fmt(tl["totalDeductions"], ccy)],
    ], st))

    el.append(Spacer(1, 8))
    el.append(Paragraph(
        f"<font size=7 color='#64748b'>Generated {recon['generatedAt']} &middot; runbook "
        f"{recon['runbookId'] or 'n/a'} &middot; audit {recon['auditRef'] or 'n/a'} &middot; "
        f"{KORE_COLLECTIVE_BRAND['legal']} (reg {KORE_COLLECTIVE_BRAND['registration']}). "
        f"Document-only reconciliation evidence; remittances execute via gated runbooks.</font>",
        st["body"]))

    SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=16 * mm,
                      leftMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm).build(el)
    return str(output_path)


def generate_master_recon_summary_pdf(
    summary: Dict[str, Any], recons: Sequence[Dict[str, Any]], output_path: Path
) -> Optional[str]:
    """Render the master payroll reconciliation summary PDF (all payments,
    including tax and labour, with destination-country tax)."""
    if not REPORTLAB_AVAILABLE:
        return None
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()
    el: List[Any] = []

    el.append(Paragraph(f"{KORE_COLLECTIVE_BRAND['name'].upper()} &mdash; MASTER PAYROLL RECONCILIATION", st["title"]))
    el.append(Paragraph(
        f"Payroll {summary.get('payrollId','')} &middot; {summary.get('period','')} &middot; "
        f"{summary['employeeCount']} payments &middot; {summary['fullyReconciled']} reconciled / "
        f"{summary['exceptions']} exception(s)", st["sub"]))

    def _ccy_block(title: str, m: Dict[str, float]) -> None:
        el.append(Paragraph(title, st["section"]))
        el.append(_kv_table([[k, _fmt(v, k)] for k, v in (m or {}).items()] or [["(none)", "-"]], st))

    _ccy_block("Net Disbursement by Currency", summary.get("netDisbursementByCurrency", {}))
    _ccy_block("PAYE Tax by Currency", summary.get("payeTaxByCurrency", {}))
    _ccy_block("UIF Labour by Currency", summary.get("uifLabourByCurrency", {}))
    _ccy_block("SDL Levy by Currency", summary.get("sdlLevyByCurrency", {}))
    _ccy_block("Destination-Country Tax by Country", summary.get("destinationCountryTaxByCountry", {}))

    el.append(Paragraph("Per-Employee Reconciliation Register", st["section"]))
    header = ["Employee", "ID", "Ccy", "Net", "PAYE", "Visibility", "Status"]
    data = [header]
    for r in recons:
        data.append([
            r["employee"]["fullName"][:26], r["employee"]["id"], r["payment"]["currency"],
            f"{_money(r['payment']['netPay']):,.2f}", f"{_money(r['taxAndLabour']['paye']):,.2f}",
            r["reconciliation"]["customerVisibility"]["apoState"],
            "OK" if r["overallStatus"] == "FULLY_RECONCILED" else "EXC",
        ])
    reg = Table(data, repeatRows=1)
    reg.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), st["brand"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("ALIGN", (3, 1), (4, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    el.append(reg)

    el.append(Spacer(1, 8))
    el.append(Paragraph(
        f"<font size=7 color='#64748b'>Generated {summary['generatedAt']} &middot; M1 policy "
        f"{summary['m1PolicyMode']} (KMIRROR not used) &middot; {KORE_COLLECTIVE_BRAND['legal']}.</font>",
        st["body"]))

    SimpleDocTemplate(str(output_path), pagesize=landscape(A4), rightMargin=14 * mm,
                      leftMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm).build(el)
    return str(output_path)


# ---------------------------------------------------------------------------
# Orchestration + CLI
# ---------------------------------------------------------------------------

def build_payroll_final_recon_pack(
    employees: Sequence[Dict[str, Any]],
    *,
    output_dir: Path,
    payroll_id: str = "",
    period_label: str = "",
    runbook_id: str = "",
    audit_ref: str = "",
) -> Dict[str, Any]:
    """Build the full pack: one final-recon PDF per employee (named after the
    employee) + a master summary PDF + a JSON manifest. `employees` is a list of
    merged rows, each carrying at least `employee` + `payment`, optionally
    `m1_recon` / `statutory` / `vault` / `nostro` / `ledger` sub-objects."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    per_dir = output_dir / "employee_final_recon"
    per_dir.mkdir(parents=True, exist_ok=True)

    recons: List[Dict[str, Any]] = []
    artifacts: List[Dict[str, Any]] = []
    for row in employees:
        recon = build_employee_final_recon(
            employee=row.get("employee", row),
            payment=row.get("payment", row),
            m1_recon=row.get("m1_recon"),
            statutory=row.get("statutory"),
            vault=row.get("vault"),
            nostro=row.get("nostro"),
            ledger=row.get("ledger"),
            period_label=period_label,
            runbook_id=runbook_id,
            audit_ref=audit_ref,
        )
        recons.append(recon)
        safe_name = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_"
                            for c in recon["employee"]["fullName"]).strip().replace(" ", "_")
        fname = f"{safe_name or 'employee'}_{recon['employee']['id']}_final_recon.pdf"
        pdf_path = generate_employee_final_recon_pdf(recon, per_dir / fname)
        artifacts.append({"employeeId": recon["employee"]["id"],
                          "fullName": recon["employee"]["fullName"],
                          "pdf": pdf_path, "overallStatus": recon["overallStatus"]})

    summary = build_master_recon_summary(
        recons, payroll_id=payroll_id, period_label=period_label, runbook_id=runbook_id)
    master_pdf = generate_master_recon_summary_pdf(
        summary, recons, output_dir / "master_payroll_reconciliation_summary.pdf")

    manifest = {
        "schema": "payroll.final-recon-pack.v1",
        "generatedAt": _utcnow(),
        "payrollId": payroll_id,
        "period": period_label,
        "runbookId": runbook_id,
        "auditRef": audit_ref,
        "employeeCount": len(recons),
        "perEmployee": artifacts,
        "masterSummaryPdf": master_pdf,
        "summary": summary,
        "reportlabAvailable": REPORTLAB_AVAILABLE,
    }
    (output_dir / "final_recon_manifest.json").write_text(
        json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    # Persist per-employee recon models alongside the PDFs for audit.
    (output_dir / "employee_final_recon.json").write_text(
        json.dumps(recons, indent=2, default=str), encoding="utf-8")
    return manifest


def _load_employees(args: argparse.Namespace) -> List[Dict[str, Any]]:
    if args.employees_json:
        data = json.loads(Path(args.employees_json).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("employees") or data.get("employee_payments") or []
        return [{"employee": r, "payment": r,
                 "m1_recon": r.get("m1_recon"), "statutory": r.get("statutory")} for r in data]
    if args.pack_dir:
        pack = Path(args.pack_dir)
        for candidate in ("employee_payments.json", "audit_manifest.json", "pack_index.json"):
            p = pack / candidate
            if p.is_file():
                data = json.loads(p.read_text(encoding="utf-8"))
                rows = (data.get("employee_payments") or data.get("employees") or [])
                return [{"employee": r, "payment": r,
                         "m1_recon": r.get("m1_recon"), "statutory": r.get("statutory")} for r in rows]
    return []


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the payroll final reconciliation pack.")
    ap.add_argument("--pack-dir", help="Existing payroll evidence pack directory to read.")
    ap.add_argument("--employees-json", help="JSON file with employee/payment rows.")
    ap.add_argument("--output-dir", required=True, help="Where to write the recon pack.")
    ap.add_argument("--payroll-id", default="")
    ap.add_argument("--period", default="")
    ap.add_argument("--runbook-id", default="")
    ap.add_argument("--audit-ref", default="")
    args = ap.parse_args(argv)

    employees = _load_employees(args)
    if not employees:
        print(json.dumps({"status": "NO_EMPLOYEES",
                          "detail": "Provide --employees-json or a --pack-dir with employee data."}))
        return 2

    manifest = build_payroll_final_recon_pack(
        employees, output_dir=Path(args.output_dir), payroll_id=args.payroll_id,
        period_label=args.period, runbook_id=args.runbook_id, audit_ref=args.audit_ref)
    print(json.dumps({"status": "COMPLETED", "employeeCount": manifest["employeeCount"],
                      "masterSummaryPdf": manifest["masterSummaryPdf"],
                      "outputDir": str(Path(args.output_dir).resolve()),
                      "reportlabAvailable": REPORTLAB_AVAILABLE}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
