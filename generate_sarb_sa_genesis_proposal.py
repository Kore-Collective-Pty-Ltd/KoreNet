#!/usr/bin/env python3
"""Atlas-style sovereign proposal inviting the South African Reserve Bank (SARB)
and the Republic of South Africa to become founding partners anchored in the
KoreNation Genesis Block (Block 07)."""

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
        title="KoreNation Genesis Block \u2014 SARB & South Africa Founding Proposal",
        author="Kore Collective Pty Ltd",
    )
    e: list = []
    genesis_hash = B._seal_hash("KORENATION-GENESIS-BLOCK-07-ZA")[:48].upper()

    # ---- Atlas cover ---------------------------------------------------------
    e.append(Spacer(1, 18))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLD))
    e.append(Spacer(1, 10))
    e.append(Paragraph("KORENATION \u2022 GENESIS BLOCK", styles["subtitle"]))
    e.append(Paragraph("FOUNDING PARTNER PROPOSAL", styles["title_gold"]))
    e.append(Paragraph("South African Reserve Bank &amp; the Republic of "
                       "South Africa", styles["title"]))
    e.append(Paragraph("Genesis Block \u2014 Block 07", styles["subtitle"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVY))
    e.append(Spacer(1, 12))

    banner = Table([[
        Paragraph("<b>GENESIS BLOCK 07</b><br/>"
                  "<font size=9>Immutable Founding Anchor \u2022 KoreChain "
                  "Sovereign Ledger</font>", styles["subtitle"])
    ]], colWidths=[17 * cm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ("BOX", (0, 0), (-1, -1), 2, GOLD),
    ]))
    e.append(banner)
    e.append(Spacer(1, 8))
    e.append(Paragraph(f"<font size=8>Genesis Anchor Hash: {genesis_hash}</font>",
                       styles["subtitle"]))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(PageBreak())

    # ---- Proposal ------------------------------------------------------------
    B._add_branded_header(
        e, "KORENATION", "Sovereign Treasury \u2022 AFRA \u2022 ACB", styles)
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>To: The Governor, South African Reserve Bank (SARB)</b>",
                       styles["body"]))
    e.append(Paragraph("<b>And: The Government of the Republic of South Africa</b>",
                       styles["body"]))
    e.append(Paragraph("Cc: The Minister of Finance; National Treasury "
                       "(Republic of South Africa)", styles["body"]))
    e.append(Spacer(1, 12))
    e.append(Paragraph(
        "<b>RE: Founding Partnership in the KoreNation Genesis Block (Block 07) "
        "of the KoreChain Sovereign Ledger</b>", styles["heading2"]))
    e.append(Spacer(1, 8))

    e.append(Paragraph("Honourable Governor and Excellencies,", styles["body"]))
    e.append(Spacer(1, 4))
    for p in [
        "On behalf of KoreNation, the Sovereign Treasury of the African Finance "
        "Regulatory Authority (AFRA) and the African Central Bank (ACB), operating "
        "through Kore Collective Pty Ltd, we formally invite the <b>South African "
        "Reserve Bank</b> and the <b>Republic of South Africa</b> to become "
        "<b>founding partners</b> inscribed immutably within the <b>KoreNation "
        "Genesis Block \u2014 Block 07</b> of the KoreChain sovereign ledger.",
        "The Genesis Block is the first, immutable block of the KoreChain. Founding "
        "partners anchored in Block 07 are permanently inscribed as co-originators of "
        "the sovereign financial network, with a perpetual founding seat in "
        "governance, an anchor allocation, and immutable cryptographic recognition "
        "carried by every subsequent block.",
        "South Africa's participation as a founding sovereign \u2014 alongside the SARB "
        "as founding monetary authority \u2014 establishes the continental anchor for a "
        "transparent, sovereign-owned settlement fabric operating under AFRA and the "
        "ACB, fully interoperable with SARB's prudential and monetary mandate.",
    ]:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 6))

    e.append(Paragraph("<b>Founding Partner Allocation \u2014 Block 07</b>",
                       styles["heading2"]))
    B._add_table(e, [
        ["Founding Right", "Provision"],
        ["Genesis Inscription", "Permanent record in Block 07 (immutable)"],
        ["Governance", "Perpetual founding seat \u2014 AFRA/ACB sovereign council"],
        ["Monetary Authority", "SARB as founding prudential & monetary partner"],
        ["Sovereign Anchor", "Republic of South Africa \u2014 founding sovereign"],
        ["Recognition", "Cryptographic founding seal carried by every block"],
        ["Status", "OFFERED \u2014 AWAITING ACCEPTANCE"],
    ], col_widths=[180, 320])
    e.append(Spacer(1, 10))

    e.append(Paragraph("<b>What We Ask</b>", styles["heading2"]))
    for t in [
        "Acceptance in principle of founding-partner status anchored in Block 07.",
        "Designation of SARB and National Treasury counterparts for genesis "
        "ceremony and governance onboarding.",
        "Coordination with SARB's prudential framework to ensure full regulatory "
        "alignment of the sovereign settlement fabric.",
    ]:
        e.append(Paragraph(f"\u2022 {t}", styles["body"]))
        e.append(Spacer(1, 3))
    e.append(Spacer(1, 8))
    e.append(Paragraph(
        "Full governance terms, the genesis ceremony protocol and the technical "
        "anchoring specification accompany this proposal and may be activated upon "
        "your acceptance. We would be honoured to convene at the earliest opportunity.",
        styles["body"]))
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

    lick = (B._lick_sig("GENESIS-BLOCK07-SARB-ZA-FOUNDING")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("GENESIS-BLOCK07-SARB-" + B._utcnow()), styles)

    doc.build(e)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "SARB_SA_Genesis_Block07_Founding_Proposal.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(sa_dp, "08_SARB_SA_Genesis_Block07_Founding_Proposal.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
