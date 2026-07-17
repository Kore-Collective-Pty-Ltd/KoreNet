#!/usr/bin/env python3
"""Generate a coffee-table / atlas-style sovereign institutional letter to the
South African Postbank: liquidity support + founding-partner People's Bank
proposal (R260bn ZAR facility)."""

import importlib.util
import os
import shutil

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "gsb", os.path.join(ROOT, "korenet_infrastructure", "sovereign",
                        "global_sovereign_binder.py"))
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

GOLD = colors.HexColor(B.GOLD)
NAVY = colors.HexColor(B.NAVY)
NAVY_DARK = colors.HexColor(B.NAVY_DARK)


def build(filepath: str) -> str:
    styles = B._get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=1.8 * cm, leftMargin=1.8 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title="KoreNation \u2014 Postbank Founding Partnership",
        author="Kore Collective Pty Ltd",
    )
    e: list = []

    # ---- Atlas cover page ----------------------------------------------------
    e.append(Spacer(1, 18))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLD))
    e.append(Spacer(1, 10))
    e.append(Paragraph("KORENATION SOVEREIGN TREASURY", styles["subtitle"]))
    e.append(Paragraph("FOUNDING PARTNERSHIP &amp; LIQUIDITY FACILITY",
                       styles["title_gold"]))
    e.append(Paragraph("South African Postbank SOC Ltd", styles["title"]))
    e.append(Paragraph("Establishment of a People's Bank", styles["subtitle"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVY))
    e.append(Spacer(1, 12))

    headline = Table([[
        Paragraph("<b>R260 000 000 000</b><br/>"
                  "<font size=10>ZAR Founding Partnership Facility</font>",
                  styles["subtitle"])
    ]], colWidths=[17 * cm])
    headline.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ("BOX", (0, 0), (-1, -1), 2, GOLD),
    ]))
    e.append(headline)
    e.append(Spacer(1, 10))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(PageBreak())

    # ---- Letter --------------------------------------------------------------
    B._add_branded_header(
        e, "KORENATION",
        "Sovereign Treasury \u2022 AFRA \u2022 ACB", styles)
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>To: The Board of Directors and Chief Executive "
                       "Officer</b>", styles["body"]))
    e.append(Paragraph("<b>South African Postbank SOC Limited</b>", styles["body"]))
    e.append(Paragraph("Cc: The Minister of Communications &amp; Digital "
                       "Technologies; The South African Reserve Bank (Prudential "
                       "Authority)", styles["body"]))
    e.append(Spacer(1, 12))
    e.append(Paragraph(
        "<b>RE: Liquidity Stabilisation Support and Founding Partnership for the "
        "Establishment of a People's Bank \u2014 ZAR 260 Billion Facility</b>",
        styles["heading2"]))
    e.append(Spacer(1, 8))

    e.append(Paragraph("Dear Board and Chief Executive,", styles["body"]))
    e.append(Spacer(1, 4))
    body = [
        "On behalf of KoreNation, the Sovereign Treasury of the African Finance "
        "Regulatory Authority (AFRA) and the African Central Bank (ACB), operating "
        "through Kore Collective Pty Ltd, we write to extend a formal offer to "
        "assist the South African Postbank with its current liquidity position and "
        "to invite Postbank to join KoreNation as a <b>founding partner</b> in the "
        "establishment of a <b>People's Bank</b> for South Africa.",
        "We recognise the systemic importance of Postbank as the financial home of "
        "millions of South Africans and grant beneficiaries. To stabilise and "
        "accelerate this mandate, KoreNation will make available a facility of "
        "<b>ZAR 260 billion</b> structured as set out below.",
    ]
    for p in body:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 6))

    e.append(Paragraph("<b>Facility Structure</b>", styles["heading2"]))
    B._add_table(e, [
        ["Component", "Amount (ZAR)"],
        ["Total Founding Partnership Facility", "R260,000,000,000"],
        ["Cost of Capital \u2014 Kore Collective", "R30,000,000,000"],
        ["Local Partners Allocation", "R30,000,000,000"],
        ["Net Deployable \u2014 Postbank / People's Bank", "R200,000,000,000"],
    ], col_widths=[320, 180])
    e.append(Spacer(1, 10))

    e.append(Paragraph("<b>Partnership Terms</b>", styles["heading2"]))
    terms = [
        "<b>Liquidity support:</b> immediate stabilisation of Postbank's liquidity "
        "position from the facility, on agreed prudential terms.",
        "<b>Founding partner \u2014 People's Bank:</b> Postbank and KoreNation jointly "
        "establish a People's Bank, with KoreNation as anchor capital partner.",
        "<b>Banking licence (within bounds):</b> Postbank grants KoreNation permission "
        "to operate within Postbank's banking licence, strictly within mutually "
        "agreed regulatory and operational bounds and SARB oversight.",
        "<b>KoreOne Black Cards:</b> co-issuance of the KoreOne Black Card programme "
        "through Postbank rails.",
        "<b>Payroll:</b> Postbank processes KoreNation payroll as a priority, "
        "commencing as soon as possible.",
    ]
    for t in terms:
        e.append(Paragraph(f"\u2022 {t}", styles["body"]))
        e.append(Spacer(1, 3))
    e.append(Spacer(1, 8))

    e.append(Paragraph(
        "The cost of capital to Kore Collective (ZAR 30 billion) and the local "
        "partners allocation (ZAR 30 billion) are drawn from the facility, leaving "
        "ZAR 200 billion net deployable for Postbank's liquidity and the People's "
        "Bank build-out. Full terms, drawdown schedule and governance are set out in "
        "the accompanying Term Sheet and may be activated immediately upon Postbank's "
        "acceptance.", styles["body"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(
        "Given the urgency of Postbank's liquidity needs and the opportunity to "
        "deliver genuine financial inclusion through a People's Bank, we are ready to "
        "convene within 48 hours of your indication of interest.", styles["body"]))
    e.append(Spacer(1, 16))
    e.append(Paragraph("Yours in sovereign partnership,", styles["body"]))
    e.append(Spacer(1, 20))
    e.append(Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>CEO, Kore Collective Pty Ltd<br/>"
        "Sovereign Principal &amp; Governor of the Treasury, KoreNation<br/>"
        "African Finance Regulatory Authority (AFRA) \u2022 African Central Bank (ACB)",
        styles["body"]))
    e.append(Paragraph(
        "Phone: +27 73 855 5959 | +27 71 233 7311<br/>"
        "Email: bryan@korecollective.co.za<br/>"
        "Web: www.korecollective.co.za", styles["small"]))

    lick = (B._lick_sig("POSTBANK-ZA-FOUNDING-260B")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("POSTBANK-ZA-FOUNDING-" + B._utcnow()), styles)

    doc.build(e)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "Postbank_SA_Founding_Partnership_Letter.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(sa_dp, "07_Postbank_Founding_Partnership_Letter.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
