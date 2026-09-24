#!/usr/bin/env python3
"""Coffee-table, infographic-loaded founding-partnership proposal for the
Republic of Uganda, including a KoreNation Sovereign Data Centre."""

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

COUNTRY = "Republic of Uganda"
CBANK = "Bank of Uganda"
CAPITAL = "Kampala"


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
    _ctext(d, (0, 60, W, 92), f"{COUNTRY} \u2022 {CBANK} \u2022 KoreNation Sovereign "
           "Stack", _font(20), WHITE)
    cx = W // 2
    _box(d, [cx - 360, 130, cx + 360, 222], NAVY,
         "KORENATION SOVEREIGN TREASURY  (AFRA \u2022 ACB)", _font(26, True))
    _arrow(d, cx, 222, 270)
    _box(d, [180, 300, 720, 408], ACCENT, "REPUBLIC OF UGANDA", _font(26, True))
    _ctext(d, (180, 360, 720, 398), "Founding Sovereign", _font(18), GOLD_L)
    _box(d, [780, 300, 1320, 408], ACCENT, "BANK OF UGANDA", _font(26, True))
    _ctext(d, (780, 360, 1320, 398), "Founding Monetary Authority", _font(18), GOLD_L)
    d.line([450, 408, 450, 470], fill=GOLD, width=6)
    d.line([1050, 408, 1050, 470], fill=GOLD, width=6)
    d.line([450, 470, 1050, 470], fill=GOLD, width=6)
    _arrow(d, cx, 470, 540)
    _box(d, [cx - 430, 560, cx + 430, 690], GREEN,
         "KORENATION SOVEREIGN DATA CENTRE \u2014 UGANDA", _font(28, True),
         GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 430, 648, cx + 430, 686),
           "Digital Sovereignty \u2022 Regional Hub", _font(20), WHITE)
    _arrow(d, cx, 690, 760)
    _box(d, [cx - 360, 780, cx + 360, 880], NAVY2,
         "KORECHAIN \u2022 ULL SETTLEMENT \u2022 SOVEREIGN RAILS", _font(24, True))
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "AFRA \u2022 ACB \u2022 KoreNation \u2014 "
           + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_data_centre(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=GREEN)
    _ctext(d, (0, 14, W, 60), "KORENATION SOVEREIGN DATA CENTRE \u2014 UGANDA",
           _font(38, True), GOLD_L)
    _ctext(d, (0, 60, W, 92), f"{CAPITAL} \u2022 Tier-III+ \u2022 Sovereign-Owned "
           "Digital Infrastructure", _font(20), WHITE)

    # Central facility
    cx = W // 2
    _box(d, [cx - 300, 150, cx + 300, 300], NAVY,
         "SOVEREIGN DATA HALL", _font(30, True), GOLD_L, outline=GOLD, ow=5)
    _ctext(d, (cx - 300, 250, cx + 300, 292),
           "Compute \u2022 Storage \u2022 Network Core", _font(20), WHITE)

    tiles = [
        ("GPU / AI COMPUTE FABRIC", "Sovereign AI + settlement compute"),
        ("SOVEREIGN STORAGE", "Encrypted, in-country data residency"),
        ("ULL SETTLEMENT RAILS", "T+0 flash settlement, ledger anchoring"),
        ("mTLS SECURITY GATEWAY", "Zero-trust, LICK-signed access"),
        ("REDUNDANT POWER & COOLING", "N+1 power, green cooling, 99.99% SLA"),
        ("REGIONAL INTERCONNECT", "East Africa hub \u2022 cross-border rails"),
    ]
    cols, cw, ch, gx, gy = 3, 440, 200, 36, 34
    sx = (W - (cols * cw + (cols - 1) * gx)) // 2
    sy = 360
    for i, (t, s) in enumerate(tiles):
        r, c = divmod(i, cols)
        bx = sx + c * (cw + gx)
        by = sy + r * (ch + gy)
        d.rectangle([bx, by, bx + cw, by + ch], fill=LIGHT, outline=ACCENT, width=3)
        d.rectangle([bx, by, bx + cw, by + 14], fill=GOLD)
        d.text((bx + 24, by + 36), t, font=_font(24, True), fill=NAVY)
        d.text((bx + 24, by + 86), s, font=_font(19), fill=(40, 40, 40))
        d.text((bx + 24, by + 130), "\u25cf ONLINE", font=_font(18, True), fill=GREEN)

    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "DIGITAL SOVEREIGNTY \u2022 JOBS \u2022 REGIONAL "
           "HUB \u2014 KoreNation Sovereign Data Centre", _font(18), GOLD)
    img.save(path, "PNG")


def infographic_build_phases(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "PHASED BUILD \u2014 CAPACITY, INVESTMENT & JOBS",
           _font(36, True), GOLD)
    _ctext(d, (0, 60, W, 92), "KoreNation Sovereign Data Centre \u2014 Uganda "
           "\u2022 USD 1.2bn \u2022 50 MW \u2022 1,800+ jobs", _font(20), WHITE)

    phases = [
        ("PHASE 1", "Months 0\u20136", "5 MW \u2022 500 racks", "USD 300M", "400 jobs",
         "Foundation, power, core network"),
        ("PHASE 2", "Months 6\u201312", "+10 MW \u2022 GPU/AI", "USD 350M", "800 jobs",
         "GPU/AI compute fabric, storage"),
        ("PHASE 3", "Months 12\u201324", "+15 MW \u2022 Interconnect", "USD 350M",
         "1,200 jobs", "Regional interconnect, ULL rails"),
        ("PHASE 4", "Months 24\u201336", "+20 MW \u2022 Tier-III+", "USD 200M",
         "1,800 jobs", "Full N+1 redundancy, expansion"),
    ]
    cw, gx = 320, 30
    sx = (W - (4 * cw + 3 * gx)) // 2
    y0 = 170
    ch = 620
    for i, (ph, when, cap, inv, jobs, desc) in enumerate(phases):
        bx = sx + i * (cw + gx)
        head = (120, 92, 30) if i == 3 else ACCENT
        d.rectangle([bx, y0, bx + cw, y0 + ch], fill=LIGHT, outline=head, width=3)
        d.rectangle([bx, y0, bx + cw, y0 + 70], fill=head)
        _ctext(d, (bx, y0, bx + cw, y0 + 70), ph, _font(30, True), GOLD_L)
        _ctext(d, (bx, y0 + 86, bx + cw, y0 + 126), when, _font(22, True), NAVY)
        rows = [("CAPACITY", cap), ("INVESTMENT", inv), ("JOBS", jobs)]
        ry = y0 + 160
        for lab, val in rows:
            d.text((bx + 24, ry), lab, font=_font(17, True), fill=ACCENT)
            d.text((bx + 24, ry + 26), val, font=_font(24, True), fill=NAVY)
            ry += 92
        d.line([bx + 20, ry, bx + cw - 20, ry], fill=GOLD, width=2)
        # wrap desc
        words = desc.split()
        line, ty = "", ry + 16
        for w in words:
            test = (line + " " + w).strip()
            if d.textbbox((0, 0), test, font=_font(18))[2] > cw - 48:
                d.text((bx + 24, ty), line, font=_font(18), fill=(40, 40, 40))
                ty += 26
                line = w
            else:
                line = test
        if line:
            d.text((bx + 24, ty), line, font=_font(18), fill=(40, 40, 40))
        if i < 3:
            d.polygon([(bx + cw + 4, y0 + ch // 2 - 14),
                       (bx + cw + 4, y0 + ch // 2 + 14),
                       (bx + cw + gx - 4, y0 + ch // 2)], fill=GOLD)

    _ctext(d, (0, y0 + ch + 24, W, y0 + ch + 70),
           "CUMULATIVE: 50 MW \u2022 USD 1.2 BILLION \u2022 1,800+ DIRECT JOBS "
           "\u2022 36 MONTHS", _font(26, True), GREEN)
    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "KoreNation Sovereign Data Centre \u2014 Uganda "
           "\u2022 " + B.OMEGA_CLASS, _font(18), GOLD)
    img.save(path, "PNG")


def infographic_floor_plan(path):
    W, H = 1500, 1080
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ctext(d, (0, 14, W, 60), "SITE FLOOR PLAN & CAPACITY DASHBOARD",
           _font(38, True), GOLD)
    _ctext(d, (0, 60, W, 92), "KoreNation Sovereign Data Centre \u2014 Uganda "
           "\u2022 Kampala", _font(20), WHITE)

    # ---- Floor plan (top half) ----
    fp = [60, 130, 940, 600]
    d.rectangle(fp, fill=(250, 250, 252), outline=NAVY, width=4)
    _ctext(d, (fp[0], fp[1] + 6, fp[2], fp[1] + 38),
           "DATA HALL \u2014 TOP VIEW", _font(22, True), NAVY)
    # rack rows
    hall_labels = [("COMPUTE", ACCENT), ("GPU / AI", (120, 92, 30)),
                   ("STORAGE", GREEN)]
    ry = fp[1] + 60
    for lab, col in hall_labels:
        d.text((fp[0] + 16, ry + 18), lab, font=_font(16, True), fill=col)
        rx = fp[0] + 170
        for _ in range(16):
            d.rectangle([rx, ry, rx + 36, ry + 64], fill=col, outline=WHITE, width=2)
            rx += 44
        ry += 96
    # facility rooms (right column)
    rooms = [("POWER N+1", (150, 60, 40)), ("COOLING / CRAC", ACCENT),
             ("NOC", NAVY2), ("SECURITY / MANTRAP", (60, 60, 60))]
    rx0 = fp[2] + 0
    # rooms along bottom strip
    sy = fp[3] - 0
    bx = fp[0] + 16
    bw = (fp[2] - fp[0] - 32 - 3 * 12) // 4
    for i, (lab, col) in enumerate(rooms):
        x = fp[0] + 16 + i * (bw + 12)
        d.rectangle([x, fp[3] - 70, x + bw, fp[3] - 12], fill=col,
                    outline=GOLD, width=2)
        _ctext(d, (x, fp[3] - 70, x + bw, fp[3] - 12), lab, _font(15, True), WHITE)

    # ---- legend / key facts (right) ----
    kx = 980
    d.rectangle([kx, 130, W - 40, 600], fill=LIGHT, outline=ACCENT, width=3)
    d.rectangle([kx, 130, W - 40, 180], fill=NAVY)
    _ctext(d, (kx, 130, W - 40, 180), "SITE KEY FACTS", _font(24, True), GOLD)
    facts = [("Tier", "III+"), ("Power", "50 MW (N+1)"),
             ("Footprint", "~12,000 m\u00b2"), ("Racks", "2,000+"),
             ("Cooling", "Green / free-cooling"), ("Security", "Zero-trust mantrap"),
             ("Connectivity", "Diverse regional fibre")]
    fy = 200
    for lab, val in facts:
        d.text((kx + 24, fy), lab, font=_font(18, True), fill=ACCENT)
        d.text((kx + 24, fy + 26), val, font=_font(22, True), fill=NAVY)
        fy += 56

    # ---- capacity dashboard (bottom) ----
    _ctext(d, (0, 630, W, 672), "CAPACITY DASHBOARD", _font(28, True), NAVY)
    bars = [("POWER", 0.86, "43 / 50 MW"),
            ("COMPUTE (AI)", 0.72, "720 PFLOPS"),
            ("STORAGE", 0.64, "128 PB usable"),
            ("NETWORK", 0.78, "12.8 Tbps"),
            ("UTILISATION", 0.69, "69% live")]
    bx0, bw2 = 320, 980
    by = 700
    for lab, frac, val in bars:
        d.text((60, by - 2), lab, font=_font(20, True), fill=NAVY)
        d.rectangle([bx0, by, bx0 + bw2, by + 34], fill=(225, 228, 235),
                    outline=ACCENT, width=2)
        d.rectangle([bx0, by, bx0 + int(bw2 * frac), by + 34], fill=GREEN)
        d.text((bx0 + bw2 + 16, by + 4), val, font=_font(20, True), fill=NAVY)
        by += 58

    d.rectangle([0, H - 56, W, H], fill=NAVY)
    _ctext(d, (0, H - 54, W, H), "KoreNation Sovereign Data Centre \u2014 Uganda "
           "\u2022 " + B.OMEGA_CLASS, _font(18), GOLD)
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
        title="Uganda \u2014 Founding Partnership & Sovereign Data Centre Proposal",
        author="Kore Collective Pty Ltd")
    e = []
    avail = A4[0] - 3.2 * cm
    tmp = tempfile.mkdtemp()
    p_arch = os.path.join(tmp, "arch.png")
    p_dc = os.path.join(tmp, "dc.png")
    p_ph = os.path.join(tmp, "ph.png")
    p_fp = os.path.join(tmp, "fp.png")
    if PIL is not None:
        infographic_architecture(p_arch)
        infographic_data_centre(p_dc)
        infographic_build_phases(p_ph)
        infographic_floor_plan(p_fp)

    # Cover
    e.append(Spacer(1, 24))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLDC))
    e.append(Spacer(1, 12))
    e.append(Paragraph("KORENATION \u2022 FOUNDING PARTNERSHIP", styles["subtitle"]))
    e.append(Paragraph("REPUBLIC OF UGANDA", styles["title_gold"]))
    e.append(Paragraph("Founding Partner &amp; Sovereign Data Centre", styles["title"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 10))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVYC))
    e.append(Spacer(1, 14))
    if os.path.exists(p_arch):
        _embed(e, p_arch, avail)
    e.append(PageBreak())

    # Data centre page
    e.append(Paragraph("Sovereign Data Centre \u2014 Uganda", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_dc):
        _embed(e, p_dc, avail)
    e.append(PageBreak())

    # Phased build page
    e.append(Paragraph("Phased Build \u2014 Capacity, Investment &amp; Jobs",
                       styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_ph):
        _embed(e, p_ph, avail)
    e.append(PageBreak())

    # Floor plan + capacity dashboard page
    e.append(Paragraph("Site Floor Plan &amp; Capacity Dashboard", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_fp):
        _embed(e, p_fp, avail)
    e.append(PageBreak())

    # Proposal letter
    B._add_branded_header(e, "KORENATION",
                          "Sovereign Treasury \u2022 AFRA \u2022 ACB", styles)
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(Paragraph(B._utcnow_fmt(), styles["right"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("<b>To: His Excellency the President and the Government of "
                       "the Republic of Uganda</b>", styles["body"]))
    e.append(Paragraph("<b>And: The Governor, Bank of Uganda</b>", styles["body"]))
    e.append(Paragraph("Cc: The Minister of Finance, Planning &amp; Economic "
                       "Development; The Minister of ICT &amp; National Guidance",
                       styles["body"]))
    e.append(Spacer(1, 10))
    e.append(Paragraph("<b>RE: Founding Partnership in KoreNation &amp; "
                       "Establishment of a Sovereign Data Centre in Uganda</b>",
                       styles["heading2"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph("Your Excellency and Honourable Governor,", styles["body"]))
    e.append(Spacer(1, 4))
    for p in [
        "On behalf of KoreNation, the Sovereign Treasury of the African Finance "
        "Regulatory Authority (AFRA) and the African Central Bank (ACB), operating "
        "through Kore Collective Pty Ltd, we are honoured to invite the <b>Republic "
        "of Uganda</b> to become a <b>founding partner</b> of KoreNation, with the "
        "Bank of Uganda as founding monetary authority.",
        "As the cornerstone of this partnership, KoreNation will establish a "
        "<b>Sovereign Data Centre</b> in Uganda \u2014 a Tier-III+, sovereign-owned "
        "facility hosting compute and AI fabric, encrypted in-country data storage, "
        "the ULL settlement rails and zero-trust mTLS security \u2014 anchoring "
        "Uganda's digital sovereignty and serving as the East Africa regional hub.",
        "This facility delivers data residency, high-value skilled employment, "
        "regional interconnect and a permanent, transparent settlement backbone "
        "operating in full alignment with the Bank of Uganda's prudential mandate.",
    ]:
        e.append(Paragraph(p, styles["body"]))
        e.append(Spacer(1, 4))
    e.append(Spacer(1, 6))

    e.append(Paragraph("<b>Founding Partnership &amp; Data Centre Commitments</b>",
                       styles["heading2"]))
    B._add_table(e, [
        ["Commitment", "Provision"],
        ["Founding Partner", "Republic of Uganda \u2014 founding sovereign"],
        ["Monetary Authority", "Bank of Uganda \u2014 founding partner"],
        ["Sovereign Data Centre", "Tier-III+ facility, Kampala (sovereign-owned)"],
        ["Capabilities", "GPU/AI compute, storage, ULL rails, mTLS gateway"],
        ["Investment", "USD 1.2 billion, phased over 36 months"],
        ["Capacity", "50 MW build-out across four phases"],
        ["Employment", "1,800+ direct jobs (plus indirect)"],
        ["Data Residency", "In-country, encrypted, Uganda-controlled"],
        ["Regional Role", "East Africa hub \u2022 cross-border settlement"],
        ["Status", "OFFERED \u2014 AWAITING ACCEPTANCE"],
    ], col_widths=[170, 330])
    e.append(Spacer(1, 10))
    e.append(Paragraph(
        "Full terms, the data-centre build specification, governance and the genesis "
        "ceremony protocol accompany this proposal and may be activated upon your "
        "acceptance. We would be honoured to convene at the earliest opportunity.",
        styles["body"]))
    e.append(Spacer(1, 16))
    e.append(Paragraph("Yours in sovereign partnership,", styles["body"]))
    e.append(Spacer(1, 20))
    e.append(Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>CEO, Kore Collective Pty Ltd<br/>"
        "Sovereign Principal &amp; Governor of the Treasury, KoreNation<br/>"
        "African Finance Regulatory Authority (AFRA) \u2022 African Central Bank (ACB)",
        styles["body"]))
    lick = (B._lick_sig("UGANDA-FOUNDING-DATACENTRE")
            if os.environ.get("KORE_LICK_HMAC_KEY") else "")
    if lick:
        e.append(Spacer(1, 6))
        e.append(Paragraph(f"<font size=7>LICK: {lick}</font>", styles["small"]))
    B._add_seal(e, B._seal_hash("UGANDA-FOUNDING-DC-" + B._utcnow()), styles)

    doc.build(e)
    shutil.rmtree(tmp, ignore_errors=True)
    return filepath


if __name__ == "__main__":
    out_dir = os.path.join(ROOT, "global_sovereign_binder_output", "_special_letters")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "Uganda_Founding_Partnership_DataCentre_Proposal.pdf")
    build(out)
    print("BUILT:", out, os.path.getsize(out), "bytes")
    ug_dp = os.path.join(ROOT, "global_sovereign_binder_output", "africa",
                         "uganda", "Delivery_Pack")
    if os.path.isdir(ug_dp):
        dst = os.path.join(
            ug_dp, "07_Uganda_Founding_Partnership_DataCentre_Proposal.pdf")
        try:
            shutil.copy2(out, dst)
            print("COPIED ->", dst)
        except OSError as ex:
            print("COPY SKIPPED (locked?):", ex)
