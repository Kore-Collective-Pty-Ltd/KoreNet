#!/usr/bin/env python3
"""Coffee-table, infographic-loaded letter to the South African Postbank:
liquidity support + founding-partner People's Bank (R260bn ZAR facility)."""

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


def infographic_capital_flow(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "FOUNDING PARTNERSHIP FACILITY \u2014 CAPITAL FLOW",
           _font(38, True), GOLD)
    _ctext(d, (0, 60, W, 92), "South African Postbank \u2022 People's Bank \u2022 ZAR",
           _font(20), WHITE)

    cx = W // 2
    _box(d, [cx - 360, 140, cx + 360, 300], NAVY,
         "R260 000 000 000", _font(56, True), GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 360, 252, cx + 360, 296),
           "Total ZAR Founding Partnership Facility", _font(22), WHITE)

    cols = [
        (220, "R30 000 000 000", "Cost of Capital \u2014 Kore Collective", ACCENT),
        (cx - 270, "R30 000 000 000", "Local Partners Allocation", ACCENT),
        (W - 760, "R200 000 000 000", "Net \u2014 Postbank / People's Bank", GREEN),
    ]
    y0, y1 = 460, 640
    for x, amt, label, col in cols:
        d.line([cx, 300, cx, 400], fill=GOLD, width=6)
        d.line([x + 270, 400, x + 270, y0] if False else [0, 0, 0, 0], fill=GOLD)
    # connectors
    d.line([cx, 300, cx, 400], fill=GOLD, width=6)
    d.line([490, 400, W - 490, 400], fill=GOLD, width=6)
    for x, amt, label, col in cols:
        bx0 = x
        _arrow(d, bx0 + 270, 400, y0)
        d.rectangle([bx0, y0, bx0 + 540, y1], fill=col, outline=GOLD, width=3)
        _ctext(d, (bx0, y0 + 26, bx0 + 540, y0 + 96), amt, _font(36, True), WHITE)
        _ctext(d, (bx0, y0 + 110, bx0 + 540, y1 - 16), label, _font(22), GOLD_L)

    _ctext(d, (0, 720, W, 765),
           "R200bn deployable \u2014 liquidity stabilisation + People's Bank build-out",
           _font(26, True), NAVY)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "AFRA \u2022 ACB \u2022 Kore Collective \u2014 "
           + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_peoples_bank(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=GREEN)
    _ctext(d, (0, 14, W, 60), "THE PEOPLE'S BANK \u2014 FOUNDING STRUCTURE",
           _font(38, True), GOLD_L)
    _ctext(d, (0, 60, W, 92), "South African Postbank + KoreNation \u2014 Founding "
           "Partners", _font(20), WHITE)

    cx = W // 2
    _box(d, [180, 150, 720, 258], ACCENT, "SOUTH AFRICAN POSTBANK", _font(26, True))
    _ctext(d, (180, 212, 720, 250), "Licence \u2022 Reach \u2022 Trust", _font(18),
           GOLD_L)
    _box(d, [780, 150, 1320, 258], NAVY, "KORENATION", _font(26, True))
    _ctext(d, (780, 212, 1320, 250), "Capital \u2022 Rails \u2022 Technology",
           _font(18), GOLD_L)
    d.line([450, 258, 450, 320], fill=GOLD, width=6)
    d.line([1050, 258, 1050, 320], fill=GOLD, width=6)
    d.line([450, 320, 1050, 320], fill=GOLD, width=6)
    _arrow(d, cx, 320, 390)
    _box(d, [cx - 380, 410, cx + 380, 530], (120, 92, 30),
         "THE PEOPLE'S BANK", _font(38, True), GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 380, 492, cx + 380, 526),
           "Financial Inclusion for all South Africans", _font(20), WHITE)

    tiles = [
        ("KOREONE BLACK CARDS", "Co-issued through Postbank rails"),
        ("PAYROLL PROCESSING", "KoreNation payroll \u2014 priority, ASAP"),
        ("LICENCE (WITHIN BOUNDS)", "Operated under SARB oversight"),
        ("LIQUIDITY STABILISATION", "Immediate support from the facility"),
        ("FINANCIAL INCLUSION", "Grant beneficiaries & the unbanked"),
        ("DIGITAL + BRANCH NETWORK", "National reach, digital-first"),
    ]
    cols, cw, ch, gx, gy = 3, 440, 160, 36, 28
    sx = (W - (cols * cw + (cols - 1) * gx)) // 2
    sy = 580
    for i, (t, s) in enumerate(tiles):
        r, c = divmod(i, cols)
        bx = sx + c * (cw + gx)
        by = sy + r * (ch + gy)
        d.rectangle([bx, by, bx + cw, by + ch], fill=LIGHT, outline=ACCENT, width=3)
        d.rectangle([bx, by, bx + cw, by + 12], fill=GOLD)
        d.text((bx + 22, by + 30), t, font=_font(22, True), fill=NAVY)
        d.text((bx + 22, by + 74), s, font=_font(18), fill=(40, 40, 40))

    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "A PEOPLE'S BANK FOR SOUTH AFRICA \u2014 KoreNation "
           "Founding Partnership", _font(18), GOLD)
    img.save(path, "PNG")


def infographic_rollout(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "PEOPLE'S BANK \u2014 PHASED ROLLOUT", _font(38, True),
           GOLD)
    _ctext(d, (0, 60, W, 92), "From liquidity stabilisation to national-scale "
           "financial inclusion", _font(20), WHITE)
    phases = [
        ("PHASE 1", "Months 0\u20133", "STABILISE", "ACCENT",
         "Facility activation, liquidity stabilisation, partnership agreement"),
        ("PHASE 2", "Months 3\u20139", "INTEGRATE", "ACCENT",
         "Licence integration, KoreOne Black card issuance, payroll go-live"),
        ("PHASE 3", "Months 9\u201318", "EXPAND", "ACCENT",
         "Digital + branch network, financial-inclusion onboarding at scale"),
        ("PHASE 4", "Months 18\u201336", "OPERATE", "GREEN",
         "Full People's Bank operation, national reach, sustained inclusion"),
    ]
    cw, gx = 320, 30
    sx = (W - (4 * cw + 3 * gx)) // 2
    y0, ch = 180, 640
    for i, (ph, when, tag, _c, desc) in enumerate(phases):
        bx = sx + i * (cw + gx)
        head = (120, 92, 30) if i == 3 else ACCENT
        d.rectangle([bx, y0, bx + cw, y0 + ch], fill=LIGHT, outline=head, width=3)
        d.rectangle([bx, y0, bx + cw, y0 + 70], fill=head)
        _ctext(d, (bx, y0, bx + cw, y0 + 70), ph, _font(30, True), GOLD_L)
        _ctext(d, (bx, y0 + 86, bx + cw, y0 + 126), when, _font(22, True), NAVY)
        _ctext(d, (bx, y0 + 150, bx + cw, y0 + 210), tag, _font(30, True),
               GREEN if i == 3 else ACCENT)
        words, line, ty = desc.split(), "", y0 + 250
        for w in words:
            test = (line + " " + w).strip()
            if d.textbbox((0, 0), test, font=_font(19))[2] > cw - 48:
                d.text((bx + 24, ty), line, font=_font(19), fill=(40, 40, 40))
                ty += 28
                line = w
            else:
                line = test
        if line:
            d.text((bx + 24, ty), line, font=_font(19), fill=(40, 40, 40))
        if i < 3:
            d.polygon([(bx + cw + 4, y0 + ch // 2 - 14),
                       (bx + cw + 4, y0 + ch // 2 + 14),
                       (bx + cw + gx - 4, y0 + ch // 2)], fill=GOLD)
    _ctext(d, (0, y0 + ch + 24, W, y0 + ch + 70),
           "R260bn FACILITY \u2022 36-MONTH ROLLOUT \u2022 NATIONAL FINANCIAL "
           "INCLUSION", _font(24, True), GREEN)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "People's Bank Rollout \u2014 " + B.OMEGA_CLASS,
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
        title="Postbank SA \u2014 Founding Partnership & People's Bank",
        author="Kore Collective Pty Ltd")
    e = []
    avail = A4[0] - 3.2 * cm
    tmp = tempfile.mkdtemp()
    p_cap = os.path.join(tmp, "cap.png")
    p_pb = os.path.join(tmp, "pb.png")
    p_ro = os.path.join(tmp, "ro.png")
    if PIL is not None:
        infographic_capital_flow(p_cap)
        infographic_peoples_bank(p_pb)
        infographic_rollout(p_ro)

    e.append(Spacer(1, 24))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLDC))
    e.append(Spacer(1, 12))
    e.append(Paragraph("KORENATION SOVEREIGN TREASURY", styles["subtitle"]))
    e.append(Paragraph("FOUNDING PARTNERSHIP &amp; LIQUIDITY FACILITY",
                       styles["title_gold"]))
    e.append(Paragraph("South African Postbank SOC Ltd \u2014 People's Bank",
                       styles["title"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVYC))
    e.append(Spacer(1, 14))
    if os.path.exists(p_cap):
        _embed(e, p_cap, avail)
    e.append(PageBreak())

    e.append(Paragraph("The People's Bank \u2014 Founding Structure", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_pb):
        _embed(e, p_pb, avail)
    e.append(PageBreak())

    e.append(Paragraph("People's Bank \u2014 Phased Rollout", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_ro):
        _embed(e, p_ro, avail)
    e.append(PageBreak())

    B._add_branded_header(e, "KORENATION",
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
    e.append(Spacer(1, 10))
    e.append(Paragraph("<b>RE: Liquidity Stabilisation Support and Founding "
                       "Partnership for a People's Bank \u2014 ZAR 260 Billion "
                       "Facility</b>", styles["heading2"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("Dear Board and Chief Executive,", styles["body"]))
    e.append(Spacer(1, 4))
    for p in [
        "On behalf of KoreNation, the Sovereign Treasury of the African Finance "
        "Regulatory Authority (AFRA) and the African Central Bank (ACB), operating "
        "through Kore Collective Pty Ltd, we write to extend a formal offer to assist "
        "the South African Postbank with its current liquidity position and to invite "
        "Postbank to join KoreNation as a <b>founding partner</b> in the establishment "
        "of a <b>People's Bank</b> for South Africa.",
        "KoreNation will make available a facility of <b>ZAR 260 billion</b>: "
        "ZAR 30 billion as cost of capital to Kore Collective, ZAR 30 billion to local "
        "partners, and <b>ZAR 200 billion net deployable</b> for Postbank's liquidity "
        "and the People's Bank build-out (see capital-flow chart).",
    ]:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>Partnership Terms</b>", styles["heading2"]))
    for t in [
        "<b>Liquidity support:</b> immediate stabilisation from the facility on "
        "agreed prudential terms.",
        "<b>Founding partner \u2014 People's Bank:</b> Postbank and KoreNation jointly "
        "establish a People's Bank, with KoreNation as anchor capital partner.",
        "<b>Banking licence (within bounds):</b> Postbank grants KoreNation permission "
        "to operate within Postbank's banking licence, strictly within agreed bounds "
        "and SARB oversight.",
        "<b>KoreOne Black Cards:</b> co-issuance through Postbank rails.",
        "<b>Payroll:</b> Postbank processes KoreNation payroll as a priority, ASAP.",
    ]:
        e.append(Paragraph(f"\u2022 {t}", styles["body"]))
        e.append(Spacer(1, 3))
    e.append(Spacer(1, 8))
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
    lick = (B._lick_sig("POSTBANK-ZA-FOUNDING-260B")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("POSTBANK-ZA-FOUNDING-" + B._utcnow()), styles)

    doc.build(e)
    shutil.rmtree(tmp, ignore_errors=True)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir,
                       "Postbank_SA_Founding_Partnership_Letter_Infographic.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(sa_dp, "07_Postbank_Founding_Partnership_Letter.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
