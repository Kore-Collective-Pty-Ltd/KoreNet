#!/usr/bin/env python3
"""Coffee-table, infographic-loaded sovereign proposal: South African Reserve
Bank (SARB) and the Republic of South Africa as founding partners inscribed in
the KoreNation Genesis Block (Block 07)."""

import importlib.util
import os
import shutil
import tempfile

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
    TableStyle,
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


def infographic_architecture(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "FOUNDING PARTNER ARCHITECTURE", _font(40, True), GOLD)
    _ctext(d, (0, 60, W, 92), "SARB \u2022 Republic of South Africa \u2022 KoreNation "
           "Genesis Block 07", _font(20), WHITE)

    cx = W // 2
    _box(d, [cx - 360, 130, cx + 360, 222], NAVY,
         "KORENATION SOVEREIGN TREASURY  (AFRA \u2022 ACB)", _font(26, True))
    _arrow(d, cx, 222, 270)

    _box(d, [180, 300, 720, 408], ACCENT,
         "SOUTH AFRICAN RESERVE BANK", _font(26, True))
    _ctext(d, (180, 360, 720, 398), "Founding Monetary Authority", _font(18), GOLD_L)
    _box(d, [780, 300, 1320, 408], ACCENT,
         "REPUBLIC OF SOUTH AFRICA", _font(26, True))
    _ctext(d, (780, 360, 1320, 398), "Founding Sovereign", _font(18), GOLD_L)
    d.line([450, 408, 450, 470], fill=GOLD, width=6)
    d.line([1050, 408, 1050, 470], fill=GOLD, width=6)
    d.line([450, 470, 1050, 470], fill=GOLD, width=6)
    _arrow(d, cx, 470, 540)

    _box(d, [cx - 420, 560, cx + 420, 690], (120, 92, 30),
         "GENESIS BLOCK 07", _font(40, True), GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 420, 648, cx + 420, 686),
           "Immutable Founding Anchor", _font(20), WHITE)
    _arrow(d, cx, 690, 760)

    _box(d, [cx - 360, 780, cx + 360, 880], NAVY2,
         "KORECHAIN SOVEREIGN LEDGER", _font(26, True))

    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "AFRA \u2022 ACB \u2022 KoreNation Sovereign Treasury "
           "\u2014 " + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_genesis_chain(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 24, W, 72), "THE GENESIS BLOCK \u2014 BLOCK 07", _font(40, True), GOLD)

    labels = ["GENESIS", "01", "02", "03", "04", "05", "06", "07"]
    n = len(labels)
    bw, gap = 150, 16
    total = n * bw + (n - 1) * gap
    x0 = (W - total) // 2
    y0, y1 = 200, 360
    for i, lab in enumerate(labels):
        bx0 = x0 + i * (bw + gap)
        founding = (lab == "07")
        fill = (120, 92, 30) if founding else NAVY2
        oc = GOLD if founding else ACCENT
        d.rectangle([bx0, y0, bx0 + bw, y1], fill=fill, outline=oc, width=4)
        _ctext(d, (bx0, y0, bx0 + bw, y1), lab,
               _font(34, True), GOLD_L if founding else WHITE)
        if i < n - 1:
            d.line([bx0 + bw, (y0 + y1) // 2, bx0 + bw + gap, (y0 + y1) // 2],
                   fill=GOLD, width=5)
    _ctext(d, (x0 + (n - 1) * (bw + gap), 370, x0 + n * bw + (n - 1) * gap, 405),
           "FOUNDING ANCHOR", _font(18, True), (120, 92, 30))

    _ctext(d, (0, 450, W, 495), "FOUNDING PARTNER RIGHTS \u2014 INSCRIBED IN BLOCK 07",
           _font(30, True), NAVY)
    rights = [
        ("PERPETUAL INSCRIPTION", "Permanent, immutable record of SARB & RSA"),
        ("GOVERNANCE SEAT", "Founding seat on the AFRA/ACB sovereign council"),
        ("MONETARY PARTNERSHIP", "SARB as founding prudential & monetary authority"),
        ("SOVEREIGN ANCHOR", "Republic of South Africa as founding sovereign"),
    ]
    cols = 2
    cw, ch = 640, 150
    gx, gy = 40, 30
    sx = (W - (cols * cw + (cols - 1) * gx)) // 2
    for i, (t, s) in enumerate(rights):
        r, c = divmod(i, cols)
        bx = sx + c * (cw + gx)
        by = 540 + r * (ch + gy)
        d.rectangle([bx, by, bx + cw, by + ch], fill=LIGHT, outline=ACCENT, width=3)
        d.rectangle([bx, by, bx + 14, by + ch], fill=GOLD)
        d.text((bx + 36, by + 28), t, font=_font(26, True), fill=NAVY)
        d.text((bx + 36, by + 78), s, font=_font(20), fill=(40, 40, 40))

    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "KORENATION \u2022 GENESIS BLOCK 07 \u2022 "
           + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_genesis_phases(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "GENESIS ACTIVATION \u2014 PHASED ONBOARDING",
           _font(38, True), GOLD)
    _ctext(d, (0, 60, W, 92), "From acceptance to full sovereign integration",
           _font(20), WHITE)
    phases = [
        ("PHASE 1", "Acceptance", "ACCEPT",
         "Acceptance in principle by SARB & the Republic of South Africa"),
        ("PHASE 2", "Genesis Ceremony", "INSCRIBE",
         "Immutable inscription of SARB & RSA in Genesis Block 07"),
        ("PHASE 3", "Governance", "ONBOARD",
         "Founding council seats, governance & prudential alignment"),
        ("PHASE 4", "Integration", "ACTIVATE",
         "Sovereign settlement rails live, full regulatory interoperability"),
    ]
    cw, gx = 320, 30
    sx = (W - (4 * cw + 3 * gx)) // 2
    y0, ch = 180, 640
    for i, (ph, when, tag, desc) in enumerate(phases):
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
           "FOUNDING PARTNERS \u2022 IMMUTABLE \u2022 PERPETUAL \u2014 GENESIS BLOCK 07",
           _font(24, True), GREEN)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "Genesis Activation \u2014 " + B.OMEGA_CLASS,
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
        filepath, pagesize=A4,
        rightMargin=1.6 * cm, leftMargin=1.6 * cm,
        topMargin=1.4 * cm, bottomMargin=1.4 * cm,
        title="SARB & South Africa \u2014 Genesis Block 07 Founding Proposal",
        author="Kore Collective Pty Ltd")
    e = []
    avail = A4[0] - 3.2 * cm
    tmp = tempfile.mkdtemp()
    p_arch = os.path.join(tmp, "arch.png")
    p_chain = os.path.join(tmp, "chain.png")
    p_ph = os.path.join(tmp, "ph.png")
    if PIL is not None:
        infographic_architecture(p_arch)
        infographic_genesis_chain(p_chain)
        infographic_genesis_phases(p_ph)
    genesis_hash = B._seal_hash("KORENATION-GENESIS-BLOCK-07-ZA")[:48].upper()

    # Cover
    e.append(Spacer(1, 24))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLDC))
    e.append(Spacer(1, 12))
    e.append(Paragraph("KORENATION \u2022 GENESIS BLOCK", styles["subtitle"]))
    e.append(Paragraph("FOUNDING PARTNER PROPOSAL", styles["title_gold"]))
    e.append(Paragraph("South African Reserve Bank &amp; the Republic of "
                       "South Africa", styles["title"]))
    e.append(Paragraph("Genesis Block \u2014 Block 07", styles["subtitle"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVYC))
    e.append(Spacer(1, 14))
    if os.path.exists(p_arch):
        _embed(e, p_arch, avail)
    e.append(Spacer(1, 8))
    e.append(Paragraph(f"<font size=8>Genesis Anchor Hash: {genesis_hash}</font>",
                       styles["subtitle"]))
    e.append(PageBreak())

    # Genesis chain infographic page
    e.append(Paragraph("The Genesis Block &amp; Founding Rights", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_chain):
        _embed(e, p_chain, avail)
    e.append(PageBreak())

    # Genesis activation phases page
    e.append(Paragraph("Genesis Activation \u2014 Phased Onboarding",
                       styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_ph):
        _embed(e, p_ph, avail)
    e.append(PageBreak())

    # Proposal letter
    B._add_branded_header(e, "KORENATION",
                          "Sovereign Treasury \u2022 AFRA \u2022 ACB", styles)
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>To: The Governor, South African Reserve Bank (SARB)</b>",
                       styles["body"]))
    e.append(Paragraph("<b>And: The Government of the Republic of South Africa</b>",
                       styles["body"]))
    e.append(Paragraph("Cc: The Minister of Finance; National Treasury",
                       styles["body"]))
    e.append(Spacer(1, 10))
    e.append(Paragraph("<b>RE: Founding Partnership in the KoreNation Genesis Block "
                       "(Block 07)</b>", styles["heading2"]))
    e.append(Spacer(1, 6))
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
        "governance, an anchor allocation and immutable cryptographic recognition "
        "carried by every subsequent block.",
        "South Africa's participation as a founding sovereign \u2014 alongside the SARB "
        "as founding monetary authority \u2014 establishes the continental anchor for a "
        "transparent, sovereign-owned settlement fabric operating under AFRA and the "
        "ACB, fully interoperable with SARB's prudential and monetary mandate.",
    ]:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 8))
    e.append(Paragraph("<b>What We Ask</b>", styles["heading2"]))
    for t in [
        "Acceptance in principle of founding-partner status anchored in Block 07.",
        "Designation of SARB and National Treasury counterparts for the genesis "
        "ceremony and governance onboarding.",
        "Coordination with SARB's prudential framework for full regulatory alignment.",
    ]:
        e.append(Paragraph(f"\u2022 {t}", styles["body"]))
        e.append(Spacer(1, 3))
    e.append(Spacer(1, 16))
    e.append(Paragraph("Yours in sovereign partnership,", styles["body"]))
    e.append(Spacer(1, 20))
    e.append(Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>CEO, Kore Collective Pty Ltd<br/>"
        "Sovereign Principal &amp; Governor of the Treasury, KoreNation<br/>"
        "African Finance Regulatory Authority (AFRA) \u2022 African Central Bank (ACB)",
        styles["body"]))
    lick = (B._lick_sig("GENESIS-BLOCK07-SARB-ZA-FOUNDING")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("GENESIS-BLOCK07-SARB-" + B._utcnow()), styles)

    doc.build(e)
    shutil.rmtree(tmp, ignore_errors=True)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir,
                       "SARB_SA_Genesis_Block07_Founding_Proposal_Infographic.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    sa_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "south_africa", "Delivery_Pack")
    if os.path.isdir(sa_dp):
        dst = os.path.join(
            sa_dp, "08_SARB_SA_Genesis_Block07_Founding_Proposal.pdf")
        shutil.copy2(out, dst)
        print("COPIED ->", dst)
