#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Coffee-table, infographic-loaded letter to the ANC offering to settle the
outstanding Luthuli House obligations in full."""

import importlib.util
import os
import shutil
import tempfile

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "gsb", os.path.join(ROOT, "korenet_infrastructure", "sovereign",
                        "global_sovereign_binder.py"))
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

PIL = B.PILImage
ImageDraw = getattr(B, "ImageDraw", None)
ImageFont = getattr(B, "ImageFont", None)

NAVY = (0, 21, 63)
NAVY2 = (15, 37, 98)
GOLD = (196, 164, 105)
GOLD_L = (245, 215, 110)
ACCENT = (0, 82, 136)
GREEN = (16, 94, 56)
LIGHT = (245, 245, 250)
WHITE = (255, 255, 255)

GOLDC = colors.HexColor(B.GOLD)
NAVYC = colors.HexColor(B.NAVY)


def _font(sz, bold=False):
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", sz)
    except Exception:
        return ImageFont.load_default()


def _ctext(d, box, text, font, fill):
    x0, y0, x1, y1 = box
    tb = d.textbbox((0, 0), text, font=font)
    d.text((x0 + (x1 - x0 - (tb[2] - tb[0])) / 2,
            y0 + (y1 - y0 - (tb[3] - tb[1])) / 2 - tb[1]), text, font=font, fill=fill)


def _box(d, xy, fill, text, font, tcol=WHITE, outline=GOLD, ow=3):
    d.rectangle(xy, fill=fill, outline=outline, width=ow)
    _ctext(d, xy, text, font, tcol)


def _arrow(d, x, y0, y1, col=GOLD, w=6):
    d.line([x, y0, x, y1], fill=col, width=w)
    d.polygon([(x - 12, y1 - 12), (x + 12, y1 - 12), (x, y1)], fill=col)


def infographic_settlement_flow(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "SETTLEMENT-IN-FULL FLOW", _font(40, True), GOLD)
    _ctext(d, (0, 60, W, 92), "Luthuli House \u2022 African National Congress",
           _font(20), WHITE)
    cx = W // 2
    _box(d, [cx - 380, 130, cx + 380, 230], NAVY,
         "KORENATION SOVEREIGN TREASURY  (AFRA \u2022 ACB)", _font(26, True))
    _arrow(d, cx, 230, 300)
    _box(d, [cx - 360, 330, cx + 360, 450], (120, 92, 30),
         "SETTLEMENT IN FULL", _font(40, True), GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 360, 408, cx + 360, 446),
           "The full verified outstanding balance", _font(20), WHITE)
    _arrow(d, cx, 450, 520)
    _box(d, [cx - 340, 550, cx + 340, 660], ACCENT,
         "UNVERIFIED CREDITOR(S)", _font(28, True))
    _ctext(d, (cx - 340, 614, cx + 340, 652),
           "Direct settlement \u2014 no intermediaries", _font(18), GOLD_L)
    _arrow(d, cx, 660, 730)
    _box(d, [cx - 380, 760, cx + 380, 880], GREEN,
         "LUTHULI HOUSE \u2014 UNENCUMBERED", _font(30, True), GOLD_L,
         outline=GOLD, ow=5)
    _box(d, [cx - 430, 910, cx + 430, 1000], (120, 92, 30),
         "PLUS ELECTION FUNDING \u2014 R161 MILLION / MONTH", _font(26, True),
         GOLD_L, outline=GOLD, ow=4)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "Kore Collective Pty Ltd \u2022 AFRA \u2022 ACB \u2014 "
           + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_process(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "SETTLEMENT PROCESS \u2014 FOUR STEPS", _font(38, True),
           GOLD)
    _ctext(d, (0, 60, W, 92), "From acknowledgement to a debt-free Luthuli House",
           _font(20), WHITE)
    steps = [
        ("STEP 1", "ACKNOWLEDGE", "ANC accepts the settlement offer"),
        ("STEP 2", "VERIFY", "Creditor statement & settlement details provided"),
        ("STEP 3", "SETTLE", "KoreNation settles in full, direct to creditor(s)"),
        ("STEP 4", "DISCHARGE", "Luthuli House confirmed unencumbered"),
    ]
    cw, gx = 320, 30
    sx = (W - (4 * cw + 3 * gx)) // 2
    y0, ch = 200, 580
    for i, (s, tag, desc) in enumerate(steps):
        bx = sx + i * (cw + gx)
        head = GREEN if i == 3 else ACCENT
        d.rectangle([bx, y0, bx + cw, y0 + ch], fill=LIGHT, outline=head, width=3)
        d.rectangle([bx, y0, bx + cw, y0 + 70], fill=head)
        _ctext(d, (bx, y0, bx + cw, y0 + 70), s, _font(28, True), GOLD_L)
        _ctext(d, (bx, y0 + 110, bx + cw, y0 + 180), tag, _font(30, True),
               GREEN if i == 3 else NAVY)
        words, line, ty = desc.split(), "", y0 + 230
        for w in words:
            test = (line + " " + w).strip()
            if d.textbbox((0, 0), test, font=_font(20))[2] > cw - 48:
                d.text((bx + 24, ty), line, font=_font(20), fill=(40, 40, 40))
                ty += 30
                line = w
            else:
                line = test
        if line:
            d.text((bx + 24, ty), line, font=_font(20), fill=(40, 40, 40))
        if i < 3:
            d.polygon([(bx + cw + 4, y0 + ch // 2 - 14),
                       (bx + cw + 4, y0 + ch // 2 + 14),
                       (bx + cw + gx - 4, y0 + ch // 2)], fill=GOLD)
    _ctext(d, (0, y0 + ch + 30, W, y0 + ch + 76),
           "UNCONFIRMED IN FULL \u2022 DIRECT TO CREDITOR \u2022 NO CONDITIONS BEYOND "
           "VERIFICATION", _font(22, True), GREEN)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "Luthuli House Settlement \u2014 " + B.OMEGA_CLASS,
           _font(18), GOLD)
    img.save(path, "PNG")


def _embed(elements, png, max_w):
    ir = Image(png)
    scale = max_w / float(ir.imageWidth)
    ir.drawWidth = ir.imageWidth * scale
    ir.drawHeight = ir.imageHeight * scale
    elements.append(ir)


def build(filepath):
    styles = B._get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4, rightMargin=1.6 * cm, leftMargin=1.6 * cm,
        topMargin=1.4 * cm, bottomMargin=1.4 * cm,
        title="ANC \u2014 Luthuli House Settlement-in-Full Offer",
        author="Kore Collective Pty Ltd")
    e = []
    avail = A4[0] - 3.2 * cm
    tmp = tempfile.mkdtemp()
    p_flow = os.path.join(tmp, "flow.png")
    p_proc = os.path.join(tmp, "proc.png")
    if PIL is not None:
        infographic_settlement_flow(p_flow)
        infographic_process(p_proc)

    e.append(Spacer(1, 24))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLDC))
    e.append(Spacer(1, 12))
    e.append(Paragraph("KORENATION SOVEREIGN TREASURY", styles["subtitle"]))
    e.append(Paragraph("SETTLEMENT-IN-FULL OFFER", styles["title_gold"]))
    e.append(Paragraph("Luthuli House \u2014 African National Congress",
                       styles["title"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVYC))
    e.append(Spacer(1, 14))
    if os.path.exists(p_flow):
        _embed(e, p_flow, avail)
    e.append(PageBreak())

    e.append(Paragraph("Settlement Process", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_proc):
        _embed(e, p_proc, avail)
    e.append(PageBreak())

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
    e.append(Spacer(1, 10))
    e.append(Paragraph("<b>RE: Offer to Settle in Full the Outstanding "
                       "Obligations on Luthuli House</b>", styles["heading2"]))
    e.append(Spacer(1, 6))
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
        "creditor(s), so that Luthuli House is unencumbered (see flow and process "
        "diagrams).",
        "In addition, KoreNation offers ongoing <b>election funding of R161 million "
        "per month</b> (R1.932 billion per annum) to support the movement's "
        "democratic and electoral activities, disbursed transparently under agreed "
        "governance and full compliance with applicable political-funding law.",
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
        ["Election Funding", "R161,000,000 per month (R1.932bn p.a.)"],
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
    lick = (B._lick_sig("ANC-LUTHULI-HOUSE-SETTLEMENT")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("ANC-LUTHULI-" + B._utcnow()), styles)

    doc.build(e)
    shutil.rmtree(tmp, ignore_errors=True)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "ANC_Luthuli_House_Settlement_Offer_Infographic.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(sa_dp, "09_ANC_Luthuli_House_Settlement_Offer.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
