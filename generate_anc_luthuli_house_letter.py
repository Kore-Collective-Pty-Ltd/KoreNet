#!/usr/bin/env python3
"""Atlas-style sovereign letter to the African National Congress (ANC) offering
to settle, in full, the outstanding obligations on Luthuli House."""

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


def build(filepath: str) -> str:
    styles = B._get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=1.8 * cm, leftMargin=1.8 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title="KoreNation \u2014 Luthuli House Settlement Offer",
        author="Kore Collective Pty Ltd")
    e: list = []

    # ---- Atlas cover --------------------------------------------------------
    e.append(Spacer(1, 18))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLD))
    e.append(Spacer(1, 10))
    e.append(Paragraph("KORENATION SOVEREIGN TREASURY", styles["subtitle"]))
    e.append(Paragraph("SETTLEMENT-IN-FULL OFFER", styles["title_gold"]))
    e.append(Paragraph("Luthuli House \u2014 African National Congress",
                       styles["title"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVY))
    e.append(Spacer(1, 12))
    banner = Table([[
        Paragraph("<b>SETTLEMENT IN FULL</b><br/>"
                  "<font size=10>Outstanding Obligations on Luthuli House</font>",
                  styles["subtitle"])]], colWidths=[17 * cm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ("BOX", (0, 0), (-1, -1), 2, GOLD)]))
    e.append(banner)
    e.append(Spacer(1, 10))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(PageBreak())

    # ---- Letter -------------------------------------------------------------
    B._add_branded_header(e, "KORENATION",
                          "Sovereign Treasury \u2022 AFRA \u2022 ACB", styles)
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>To: The Secretary-General and the Treasurer-General</b>",
                       styles["body"]))
    e.append(Paragraph("<b>The African National Congress (ANC)</b>", styles["body"]))
    e.append(Paragraph("Luthuli House, 54 Pixley ka Isaka Seme Street, "
                       "Johannesburg, South Africa", styles["body"]))
    e.append(Spacer(1, 12))
    e.append(Paragraph("<b>RE: Offer to Settle in Full the Outstanding "
                       "Obligations on Luthuli House</b>", styles["heading2"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph("Dear Secretary-General and Treasurer-General,", styles["body"]))
    e.append(Spacer(1, 4))
    for p in [
        "On behalf of KoreNation, the Sovereign Treasury of the African Finance "
        "Regulatory Authority (AFRA) and the African Central Bank (ACB), operating "
        "through Kore Collective Pty Ltd, we write to formally offer to <b>settle in "
        "full</b> the outstanding financial obligations associated with <b>Luthuli "
        "House</b>, the headquarters of the African National Congress.",
        "In recognition of the historic role of the movement in the liberation and "
        "building of a democratic South Africa, KoreNation offers to discharge the "
        "verified outstanding balance \u2014 in full \u2014 directly to the relevant "
        "creditor(s), so that Luthuli House is unencumbered.",
    ]:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 6))

    e.append(Paragraph("<b>Settlement Terms</b>", styles["heading2"]))
    B._add_table(e, [
        ["Item", "Provision"],
        ["Beneficiary", "African National Congress \u2014 Luthuli House"],
        ["Settlement", "Outstanding obligations settled IN FULL"],
        ["Method", "Direct settlement to the verified creditor(s)"],
        ["Amount", "The full verified outstanding balance"],
        ["Conditions", "Acknowledgement and creditor settlement details"],
        ["Status", "OFFERED \u2014 AWAITING ACCEPTANCE"],
    ], col_widths=[160, 340])
    e.append(Spacer(1, 10))
    e.append(Paragraph(
        "Upon your acknowledgement and provision of the verified creditor statement "
        "and settlement details, we will proceed to settle the full balance without "
        "delay. We extend this offer in a spirit of partnership and national service.",
        styles["body"]))
    e.append(Spacer(1, 16))
    e.append(Paragraph("Yours in service of the nation,", styles["body"]))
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

    lick = (B._lick_sig("ANC-LUTHULI-HOUSE-SETTLEMENT")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("ANC-LUTHULI-" + B._utcnow()), styles)

    doc.build(e)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "ANC_Luthuli_House_Settlement_Offer.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(sa_dp, "09_ANC_Luthuli_House_Settlement_Offer.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
