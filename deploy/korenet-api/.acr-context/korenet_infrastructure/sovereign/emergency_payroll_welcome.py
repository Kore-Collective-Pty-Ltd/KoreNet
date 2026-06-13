# -*- coding: utf-8 -*-
"""Welcome letter artifacts for emergency payroll PayPacks (physical + virtual cards)."""

from __future__ import annotations

import html
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.sovereign.payroll_letter_fx import (
    fmt_benefit_amount_display,
    fx_disclosure_for_currency,
)
from korenet_infrastructure.sovereign.koreone_card import (
    CARD_FORM_PHYSICAL,
    CARD_FORM_VIRTUAL,
    KOREONE_BLACK_DEFAULT_CREDIT_USD,
    KoreOneCard,
    build_koreone_card_pair,
    format_pan,
    resolve_employee_cards,
)

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollWelcome")

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


def _employee_payroll_currency(profile: dict) -> str:
    emp = profile.get("employee") or {}
    return str(emp.get("currency") or "USD").upper()


def _format_benefit_value(b: dict, payroll_ccy: str) -> str:
    vtype = b.get("value_type") or ""
    if vtype == "SERVICE":
        return "Included"
    if vtype == "TOKEN_GRANT":
        return f"{float(b.get('token_amount') or 0):,.0f} KORE / year"
    if vtype == "PCT_SALARY":
        return f"{b.get('pct_salary')}% salary"
    period = "year" if vtype == "ANNUAL_LUMP" else "month"
    return fmt_benefit_amount_display(
        float(b.get("effective_value_usd") or 0),
        payroll_ccy,
        period=period,
    )


def _fmt_usd(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _card_block_lines(card: KoreOneCard, *, title: str) -> list[str]:
    return [
        title,
        f"  Card Number:    {format_pan(card['card_number'])}",
        f"  CVV:            {card['card_cvv']}",
        f"  Expiry:         {card['card_expiry_display']} (MM/YY)",
        f"  Scheme:         {card['card_scheme']}",
        f"  Credit Line:    {_fmt_usd(card['amount_usd'])} USD",
        "",
    ]


def _card_block_html(card: KoreOneCard, *, title: str, accent: str = "#c9a96e") -> str:
    return f"""
  <div style='background:#111827;border-radius:10px;padding:18px;border:1px solid {accent};margin:16px 0'>
    <div style='font-size:11px;font-weight:700;color:{accent};letter-spacing:2px;margin-bottom:10px'>{html.escape(title)}</div>
    <div style='font-family:monospace;font-size:20px;color:#f59e0b;letter-spacing:2px'>{html.escape(format_pan(card['card_number']))}</div>
    <table width='100%' style='margin-top:12px;font-size:13px'>
      <tr><td style='color:#64748b;padding:4px 0;width:38%'>CVV</td><td style='font-family:monospace;font-weight:700'>{html.escape(card['card_cvv'])}</td></tr>
      <tr><td style='color:#64748b;padding:4px 0'>Expiry (MM/YY)</td><td style='font-family:monospace;font-weight:700'>{html.escape(card['card_expiry_display'])}</td></tr>
      <tr><td style='color:#64748b;padding:4px 0'>Scheme</td><td>{html.escape(card['card_scheme'])}</td></tr>
      <tr><td style='color:#64748b;padding:4px 0'>Credit Allocation</td><td style='color:#10b981;font-weight:600'>{_fmt_usd(card['amount_usd'])} USD</td></tr>
    </table>
  </div>"""


def build_welcome_letter_text(
    profile: dict,
    *,
    employee_id: str = "",
    swift_refs: Optional[Dict[str, str]] = None,
) -> str:
    emp = profile.get("employee") or {}
    bid = employee_id or str(emp.get("employee_id") or "")
    name = str(emp.get("full_name") or emp.get("destinationAccountHolder") or bid)
    cards = resolve_employee_cards(profile, bid)
    physical = cards["physical"]
    virtual = cards["virtual"]

    lines = [
        "KORE COLLECTIVE (PTY) LTD - KORENET",
        "EMPLOYEE WELCOME LETTER",
        "=" * 60,
        "",
        f"Dear {name},",
        "",
        "Welcome to KoreNet. This letter confirms your onboarding access,",
        "employee benefits, and your KoreOne Black sovereign card pair",
        "(physical black titanium + virtual card linked to the same credit line).",
        "",
        "EMPLOYMENT",
        f"  Employee ID:    {bid}",
        f"  Role:           {emp.get('position') or 'KoreNet Team Member'}",
        f"  Department:     {emp.get('department') or 'KoreNet'}",
        f"  Start Date:     {emp.get('start_date') or 'Immediate'}",
        f"  KoreNet Email:  {emp.get('email') or '-'}",
        f"  Recovery Email: {emp.get('recovery_email') or emp.get('email') or '-'}",
        "",
        *_card_block_lines(physical, title="KOREONE BLACK - PHYSICAL CARD (FULL PAN)"),
        *_card_block_lines(
            virtual,
            title="KOREONE BLACK - VIRTUAL CARD (linked to physical card above)",
        ),
        "The virtual card is available immediately in banking.korenet.cloud.",
        "Physical black titanium card ships within 7-10 business days.",
        "",
    ]

    benefits = profile.get("benefits") or []
    payroll_ccy = _employee_payroll_currency(profile)
    if benefits:
        lines.extend(["BENEFITS ENROLLED", "-" * 40])
        for b in benefits[:12]:
            scheme = b.get("scheme_code") or ""
            nm = b.get("name") or scheme
            cat = b.get("category") or ""
            val = _format_benefit_value(b, payroll_ccy)
            lines.append(f"  - {nm} [{cat}] - {val}")
        fx_note = fx_disclosure_for_currency(payroll_ccy)
        if fx_note:
            lines.extend(["", fx_note])
        lines.append("")

    iban = (emp.get("iban") or "").strip()
    acct = (emp.get("account_number") or emp.get("destinationAccountNumber") or "").strip()
    if iban or acct:
        lines.extend(
            [
                "PAYROLL BANKING",
                f"  IBAN:           {iban or '-'}",
                f"  Account:        {acct or '-'}",
                f"  Bank:           {emp.get('bank_name') or emp.get('destinationBankName') or '-'}",
                "",
            ]
        )

    # SWIFT settlement document references (MT910 + MT950)
    if swift_refs:
        mt910_ref = swift_refs.get("mt910Ref") or swift_refs.get("mt910DocumentId") or "-"
        mt950_ref = swift_refs.get("mt950Ref") or swift_refs.get("mt950DocumentId") or "-"
        lines.extend(
            [
                "SOVEREIGN SWIFT SETTLEMENT DOCUMENTS",
                "-" * 40,
                "Your payroll payment is supported by the following SWIFT",
                "documents retrieved from the receiving bank — stamped and sealed",
                "under the KoreNet Sovereign Stack (full T+0 settlement):",
                "",
                f"  MT910 Credit Confirmation (Receiving Bank):",
                f"    Document ID:  {mt910_ref}",
                f"    Purpose:      CREDIT_CONFIRMED_PAYROLL — T+0 Sovereign Settlement",
                f"    File:         MT910_Payroll_Credit_Confirmation_STAMPED_SEALED.pdf",
                "",
                f"  MT950 Statement Message (Receiving Bank):",
                f"    Document ID:  {mt950_ref}",
                f"    Purpose:      STATEMENT_ISSUED_PAYROLL — T+0 Balance Confirmation",
                f"    File:         MT950_Payroll_Statement_STAMPED_SEALED.pdf",
                f"    SWIFT FIN:    MT950_Payroll_Statement_FIN.txt",
                "",
                "These documents are included in your PayPack folder and are",
                "immutably anchored to the KoreNet sovereign evidence chain.",
                "",
            ]
        )

    lines.extend(
        [
            "SIGN-IN PORTALS",
            "  - Microsoft 365 / Teams: https://office.com",
            "  - CRM Portal:            https://crm.korenet.cloud",
            "  - Banking / Virtual Card: https://banking.korenet.cloud",
            "",
            "SUPPORT",
            "  IT:  it@korenet.cloud",
            "  HR:  hr@korenet.cloud",
            "  KoreOne Concierge: concierge@korenet.cloud | +1 800 KORENET",
            "",
            "This welcome letter is part of your sovereign payroll evidence pack.",
            "Store card numbers, CVV, and expiry securely. Do not share by email.",
            "",
            "- Kore Collective (Pty) Ltd | KoreNation",
        ]
    )
    return "\n".join(lines)


def build_welcome_letter_html(
    profile: dict,
    *,
    employee_id: str = "",
    swift_refs: Optional[Dict[str, str]] = None,
) -> str:
    emp = profile.get("employee") or {}
    bid = employee_id or str(emp.get("employee_id") or "")
    name = str(emp.get("full_name") or "")
    first = name.split()[0] if name else "Colleague"
    cards = resolve_employee_cards(profile, bid)

    payroll_ccy = _employee_payroll_currency(profile)
    ben_rows = ""
    for b in (profile.get("benefits") or [])[:12]:
        nm = html.escape(str(b.get("name") or ""))
        cat = html.escape(str(b.get("category") or ""))
        val = html.escape(_format_benefit_value(b, payroll_ccy))
        ben_rows += (
            f"<tr><td style='padding:8px;border-bottom:1px solid #1e2d45'>{nm}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;color:#64748b'>{cat}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #1e2d45;color:#10b981'>{val}</td></tr>"
        )
    fx_note = fx_disclosure_for_currency(payroll_ccy)
    fx_html = (
        f"<p style='margin-top:12px;font-size:11px;color:#64748b;line-height:1.6'>{html.escape(fx_note)}</p>"
        if fx_note
        else ""
    )

    swift_html = ""
    if swift_refs:
        mt910_ref = html.escape(swift_refs.get("mt910Ref") or swift_refs.get("mt910DocumentId") or "-")
        mt950_ref = html.escape(swift_refs.get("mt950Ref") or swift_refs.get("mt950DocumentId") or "-")
        swift_html = f"""
  <div style='margin-top:28px;background:#0f2137;border-radius:8px;padding:20px;border:1px solid #1e3a5f'>
    <div style='font-size:11px;font-weight:700;color:#38bdf8;letter-spacing:2px;margin-bottom:12px'>
      SOVEREIGN SWIFT SETTLEMENT DOCUMENTS
    </div>
    <p style='font-size:12px;color:#94a3b8;margin:0 0 12px'>
      Your payroll payment is backed by the following SWIFT documents retrieved from the
      receiving bank — <strong style='color:#10b981'>stamped and sealed</strong> under the
      KoreNet Sovereign Stack (T+0 settlement).
    </p>
    <table width='100%' cellpadding='0' cellspacing='0' style='font-size:12px'>
      <tr>
        <td style='padding:8px 0;color:#64748b;width:40%'>MT910 Credit Confirmation</td>
        <td style='padding:8px 0;font-family:monospace;color:#e2e8f0'>{mt910_ref}</td>
      </tr>
      <tr>
        <td style='padding:2px 0;color:#64748b'>Purpose</td>
        <td style='padding:2px 0;color:#10b981'>CREDIT_CONFIRMED_PAYROLL — T+0 Sovereign</td>
      </tr>
      <tr><td colspan='2' style='padding-top:10px'></td></tr>
      <tr>
        <td style='padding:8px 0;color:#64748b'>MT950 Statement Message</td>
        <td style='padding:8px 0;font-family:monospace;color:#e2e8f0'>{mt950_ref}</td>
      </tr>
      <tr>
        <td style='padding:2px 0;color:#64748b'>Purpose</td>
        <td style='padding:2px 0;color:#10b981'>STATEMENT_ISSUED_PAYROLL — Balance Confirmed</td>
      </tr>
    </table>
    <p style='font-size:11px;color:#475569;margin-top:12px;margin-bottom:0'>
      Documents are included in your PayPack folder and anchored to the KoreNet sovereign evidence chain.
    </p>
  </div>"""

    return f"""<!DOCTYPE html>
<html><head><meta charset='utf-8'/><title>Welcome - {html.escape(name)}</title></head>
<body style='background:#0b0f1a;color:#e2e8f0;font-family:Segoe UI,Arial,sans-serif;margin:0;padding:24px'>
<table width='640' align='center' cellpadding='0' cellspacing='0' style='background:#151d2e;border-radius:12px;border:1px solid #1e2d45'>
<tr><td style='padding:32px 36px;background:linear-gradient(135deg,#1a1a2e,#0f3460);text-align:center'>
  <div style='font-size:10px;color:#64748b;letter-spacing:3px'>KORE COLLECTIVE (PTY) LTD</div>
  <div style='font-size:22px;font-weight:800;color:#c9a96e;letter-spacing:4px'>KORENET</div>
  <div style='margin-top:20px;font-size:20px;font-weight:700'>Welcome, {html.escape(first)}</div>
</td></tr>
<tr><td style='padding:28px 36px'>
  <p style='line-height:1.7;font-size:14px'>Your welcome pack includes your <strong style='color:#c9a96e'>KoreOne Black</strong>
  physical card and linked virtual card with full PAN, CVV, and expiry.</p>
  {_card_block_html(cards['physical'], title='PHYSICAL CARD - KOREONE BLACK')}
  {_card_block_html(cards['virtual'], title='VIRTUAL CARD - linked to physical card', accent='#3b82f6')}
  <div style='font-size:13px;line-height:2'>
    <strong>Employee ID:</strong> {html.escape(bid)}<br/>
    <strong>Role:</strong> {html.escape(str(emp.get('position') or '-'))}<br/>
    <strong>Department:</strong> {html.escape(str(emp.get('department') or 'KoreNet'))}<br/>
    <strong>Email:</strong> {html.escape(str(emp.get('email') or '-'))}
  </div>
  {"<div style='margin-top:24px'><div style='font-size:11px;font-weight:700;color:#3b82f6;letter-spacing:2px;margin-bottom:10px'>BENEFITS</div><table width='100%' cellpadding='0' cellspacing='0'>" + ben_rows + "</table>" + fx_html + "</div>" if ben_rows else ""}
  {swift_html}
  <div style='margin-top:24px;font-size:12px;color:#94a3b8;line-height:1.8'>
    <a href='https://banking.korenet.cloud' style='color:#3b82f6'>banking.korenet.cloud</a> for virtual card activation
  </div>
</td></tr>
<tr><td style='padding:20px 36px;text-align:center;border-top:1px solid #1e2d45;font-size:11px;color:#64748b'>
  Kore Collective (Pty) Ltd | KoreNation | Sovereign Payroll Evidence Pack
</td></tr>
</table>
</body></html>"""


def generate_welcome_letter_pdf(output_path: Path, profile: dict, *, employee_id: str = "") -> Optional[str]:
    if not REPORTLAB_AVAILABLE:
        return None

    emp = profile.get("employee") or {}
    bid = employee_id or str(emp.get("employee_id") or "")
    name = str(emp.get("full_name") or bid)
    cards = resolve_employee_cards(profile, bid)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    gold = colors.HexColor("#c9a96e")
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=10, leading=14)
    title = ParagraphStyle("title", parent=styles["Heading1"], fontSize=16, textColor=gold)
    mono = ParagraphStyle("mono", parent=styles["Normal"], fontName="Courier", fontSize=12, textColor=gold)

    story = [
        Paragraph("KORENET - EMPLOYEE WELCOME LETTER", title),
        Spacer(1, 8),
        Paragraph(f"Dear {html.escape(name)},", body),
        Spacer(1, 6),
        Paragraph(
            "Your KoreOne Black physical and virtual cards are linked to the same "
            f"{_fmt_usd(cards['physical']['amount_usd'])} sovereign credit line.",
            body,
        ),
        Spacer(1, 12),
    ]

    for label, card in (("Physical Card", cards["physical"]), ("Virtual Card", cards["virtual"])):
        story.extend(
            [
                Paragraph(f"<b>{label}</b>", body),
                Paragraph(format_pan(card["card_number"]), mono),
                Paragraph(f"CVV: {card['card_cvv']} | Expiry: {card['card_expiry_display']}", body),
                Spacer(1, 8),
            ]
        )

    card_table = Table(
        [
            ["Employee ID", bid],
            ["Role", str(emp.get("position") or "-")],
            ["Department", str(emp.get("department") or "KoreNet")],
            ["Email", str(emp.get("email") or "-")],
        ],
        colWidths=[4 * cm, 12 * cm],
    )
    card_table.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([card_table, Spacer(1, 8)])
    doc.build(story)
    return str(output_path)


def write_card_details_json(folder: Path, profile: dict, *, employee_id: str = "") -> str:
    bid = employee_id or str((profile.get("employee") or {}).get("employee_id") or "")
    cards = resolve_employee_cards(profile, bid)
    path = folder / "KoreOne_Card_Details.json"
    payload = {
        "employeeId": bid,
        "physicalCard": cards["physical"],
        "virtualCard": cards["virtual"],
        "linkedCreditLineUsd": cards["physical"]["amount_usd"],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path.name


def write_welcome_letter_artifacts(
    folder: Path,
    profile: dict,
    *,
    employee_id: str = "",
    swift_refs: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    bid = employee_id or str((profile.get("employee") or {}).get("employee_id") or "")
    if not bid and not profile.get("employee"):
        logger.warning("Skipping welcome letter - no employee profile")
        return {}

    txt_path = folder / "Welcome_Letter.txt"
    html_path = folder / "Welcome_Letter.html"
    pdf_path = folder / "Welcome_Letter.pdf"

    txt_path.write_text(
        build_welcome_letter_text(profile, employee_id=bid, swift_refs=swift_refs),
        encoding="utf-8",
    )
    html_path.write_text(
        build_welcome_letter_html(profile, employee_id=bid, swift_refs=swift_refs),
        encoding="utf-8",
    )

    out: Dict[str, str] = {
        "welcomeLetterTxt": txt_path.name,
        "welcomeLetterHtml": html_path.name,
        "cardDetailsJson": write_card_details_json(folder, profile, employee_id=bid),
    }
    if generate_welcome_letter_pdf(pdf_path, profile, employee_id=bid):
        out["welcomeLetterPdf"] = pdf_path.name
    return out


def profile_from_roster_emp(emp: dict) -> dict:
    bid = str(emp.get("beneficiaryId") or emp.get("employee_id") or "")
    return {
        "employee": {
            "employee_id": bid,
            "full_name": emp.get("destinationAccountHolder") or emp.get("full_name"),
            "email": emp.get("email"),
            "recovery_email": emp.get("recovery_email"),
            "position": emp.get("position"),
            "department": emp.get("department"),
            "start_date": emp.get("start_date"),
            "iban": emp.get("iban"),
            "account_number": emp.get("destinationAccountNumber"),
            "bank_name": emp.get("destinationBankName"),
            "currency": emp.get("currency") or "USD",
        },
        "benefits": [],
        "card_loads": [],
    }


def enrich_profile_with_cards(profile: dict, employee_id: str) -> dict:
    """Ensure card_loads includes physical + virtual PAN, CVV, and expiry."""
    pair = build_koreone_card_pair(employee_id)
    loads = list(profile.get("card_loads") or [])

    def _has_form(form: str) -> bool:
        return any(str(r.get("card_form") or "").upper() == form for r in loads)

    if not _has_form(CARD_FORM_PHYSICAL):
        p = pair["physical"]
        loads.insert(
            0,
            {
                "employee_id": employee_id,
                "load_ref": p["load_ref"],
                "card_scheme": p["card_scheme"],
                "card_form": CARD_FORM_PHYSICAL,
                "card_number": p["card_number"],
                "card_cvv": p["card_cvv"],
                "card_expiry_mmyy": p["card_expiry_mmyy"],
                "amount_usd": p["amount_usd"],
            },
        )
    if not _has_form(CARD_FORM_VIRTUAL):
        v = pair["virtual"]
        loads.insert(
            1,
            {
                "employee_id": employee_id,
                "load_ref": v["load_ref"],
                "parent_load_ref": v["parent_load_ref"],
                "card_scheme": v["card_scheme"],
                "card_form": CARD_FORM_VIRTUAL,
                "card_number": v["card_number"],
                "card_cvv": v["card_cvv"],
                "card_expiry_mmyy": v["card_expiry_mmyy"],
                "amount_usd": v["amount_usd"],
            },
        )

    profile = dict(profile)
    profile["card_loads"] = loads
    profile["koreone_cards"] = resolve_employee_cards(profile, employee_id)
    return profile


# Backward-compatible alias
enrich_profile_with_pan = enrich_profile_with_cards
