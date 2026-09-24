#!/usr/bin/env python3
"""Per-country topology atlas: coffee-table, infographic-loaded document showing
each country's KoreNation topology — tenant, sovereign vault, accounts
(treasury/operating/reserve), nostro/correspondent, settlement rails and status —
data-driven from the country's Credentials_Pack/credentials.json."""

import argparse
import glob
import hashlib
import importlib.util
import json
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
OUTPUT_DIR = os.path.join(ROOT, "global_sovereign_binder_output")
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


def _ct(d, box, text, font, fill):
    x0, y0, x1, y1 = box
    tb = d.textbbox((0, 0), text, font=font)
    d.text((x0 + (x1 - x0 - (tb[2] - tb[0])) / 2,
            y0 + (y1 - y0 - (tb[3] - tb[1])) / 2 - tb[1]), text, font=font, fill=fill)


def _bx(d, xy, fill, text, font, tc=WHITE, oc=GOLD, ow=3):
    d.rectangle(xy, fill=fill, outline=oc, width=ow)
    _ct(d, xy, text, font, tc)


def _arr(d, x, y0, y1, c=GOLD, w=6):
    d.line([x, y0, x, y1], fill=c, width=w)
    d.polygon([(x - 12, y1 - 12), (x + 12, y1 - 12), (x, y1)], fill=c)


def _nostro_refs(creds):
    vid = creds.get("vault_id", "")
    ccy = creds.get("currency", "USD")
    cb = creds.get("central_bank", "Central Bank")

    def ref(tag):
        return "NOSTRO-" + hashlib.sha256((vid + tag).encode()).hexdigest()[:12].upper()
    return [
        (f"{ccy} (Local)", cb, ref("LOCAL")),
        ("USD", "Correspondent (Euroclear Bank SA/NV)", ref("USD")),
        ("EUR", "Clearstream Banking S.A.", ref("EUR")),
    ]


def infographic_topology(creds, path):
    if PIL is None:
        return False
    W, H = 1500, 1180
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    name = creds.get("country", "Country")
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ct(d, (0, 14, W, 58), f"SOVEREIGN TOPOLOGY \u2014 {name.upper()}",
        _font(38, True), GOLD)
    _ct(d, (0, 58, W, 90), f"{creds.get('central_bank','')} \u2022 "
        f"{creds.get('currency','')} \u2022 Tenant {creds.get('tenant_id','')}",
        _font(19), WHITE)
    cx = W // 2
    _bx(d, [cx - 380, 120, cx + 380, 206], NAVY,
        f"{name.upper()}  \u2022  {creds.get('central_bank','')}", _font(22, True))
    _arr(d, cx, 206, 252)
    _bx(d, [cx - 300, 270, cx + 300, 346], ACCENT,
        f"TENANT  {creds.get('tenant_id','')}", _font(22, True))
    _arr(d, cx, 346, 392)
    _bx(d, [cx - 340, 410, cx + 340, 500], (120, 92, 30),
        f"SOVEREIGN VAULT  {creds.get('vault_id','')}", _font(22, True),
        GOLD_L, oc=GOLD, ow=5)
    _ct(d, (cx - 340, 462, cx + 340, 496),
        "Status: " + (creds.get("status", {}) or {}).get("vault", "FUNDED"),
        _font(16), WHITE)
    # three accounts
    d.line([cx, 500, cx, 545], fill=GOLD, width=6)
    d.line([250, 545, W - 250, 545], fill=GOLD, width=6)
    accts = [("TREASURY", creds.get("treasury_account", "")),
             ("OPERATING", creds.get("operating_account", "")),
             ("RESERVE", creds.get("reserve_account", ""))]
    aw = 420
    axs = [250, cx - aw // 2, W - 250 - aw]
    for (lab, val), ax in zip(accts, axs):
        _arr(d, ax + aw // 2, 545, 600)
        d.rectangle([ax, 600, ax + aw, 700], fill=LIGHT, outline=ACCENT, width=3)
        d.rectangle([ax, 600, ax + aw, 612], fill=GOLD)
        _ct(d, (ax, 616, ax + aw, 654), lab + " ACCOUNT", _font(20, True), NAVY)
        _ct(d, (ax, 654, ax + aw, 694), val, _font(18), ACCENT)
    _arr(d, cx, 700, 756)
    _bx(d, [cx - 380, 770, cx + 380, 858], NAVY2,
        "NOSTRO / CORRESPONDENT NETWORK", _font(22, True))
    _arr(d, cx, 858, 904)
    _bx(d, [cx - 380, 918, cx + 380, 1006], ACCENT,
        "ULL SETTLEMENT  \u2022  S.A.T.O.S.H.I", _font(22, True))
    _arr(d, cx, 1006, 1052)
    _bx(d, [cx - 420, 1066, cx + 420, 1120], GREEN,
        "RAILS: " + " \u2022 ".join((creds.get("rails_connected") or [])[:6]),
        _font(18, True))
    img.save(path, "PNG")
    return True


def infographic_nostro_rails(creds, path):
    if PIL is None:
        return False
    W, H = 1500, 1000
    img = PIL.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    _ct(d, (0, 14, W, 58), "NOSTRO / VOSTRO & SETTLEMENT RAILS", _font(36, True), GOLD)
    _ct(d, (0, 58, W, 90), f"{creds.get('country','')} \u2022 "
        f"{creds.get('currency','')}", _font(19), WHITE)
    # nostro table-ish
    _ct(d, (0, 120, W, 160), "NOSTRO / CORRESPONDENT ACCOUNTS", _font(26, True), NAVY)
    rows = _nostro_refs(creds)
    y = 180
    d.rectangle([100, y, W - 100, y + 50], fill=NAVY)
    _ct(d, (110, y, 360, y + 50), "CURRENCY", _font(20, True), GOLD)
    _ct(d, (360, y, 980, y + 50), "CUSTODIAN / CORRESPONDENT", _font(20, True), GOLD)
    _ct(d, (980, y, W - 110, y + 50), "ACCOUNT REF", _font(20, True), GOLD)
    y += 50
    for i, (ccy, cust, ref) in enumerate(rows):
        bg = LIGHT if i % 2 == 0 else (232, 236, 244)
        d.rectangle([100, y, W - 100, y + 64], fill=bg, outline=ACCENT, width=1)
        d.text((118, y + 18), ccy, font=_font(22, True), fill=NAVY)
        d.text((372, y + 18), cust, font=_font(20), fill=(40, 40, 40))
        d.text((992, y + 18), ref, font=_font(20, True), fill=ACCENT)
        y += 64
    # rails tiles
    _ct(d, (0, y + 30, W, y + 70), "CONNECTED SETTLEMENT RAILS", _font(26, True), NAVY)
    rails = creds.get("rails_connected") or []
    tw, th, gx, gy = 330, 90, 24, 22
    cols = 4
    sx = (W - (cols * tw + (cols - 1) * gx)) // 2
    sy = y + 90
    for i, r in enumerate(rails[:8]):
        rr, cc = divmod(i, cols)
        x = sx + cc * (tw + gx)
        yy = sy + rr * (th + gy)
        d.rectangle([x, yy, x + tw, yy + th], fill=NAVY2, outline=GOLD, width=2)
        _ct(d, (x, yy, x + tw, yy + th), r, _font(22, True), WHITE)
    ins = creds.get("insurance") or {}
    if ins:
        prov = ins.get("provider", "Lloyd's of London")
        iy = sy + 2 * (th + gy) + 10
        d.rectangle([100, iy, W - 100, iy + 70], fill=GREEN, outline=GOLD, width=3)
        _ct(d, (100, iy, W - 100, iy + 70),
            f"INSURED: {prov} \u2014 "
            f"{ins.get('coverage_pct',200)}% coverage "
            f"(${ins.get('coverage_usd',0):,.0f})", _font(22, True), GOLD_L)
    d.rectangle([0, H - 50, W, H], fill=NAVY)
    _ct(d, (0, H - 48, W, H), "KoreNation Sovereign Topology \u2014 " + B.OMEGA_CLASS,
        _font(15), GOLD)
    img.save(path, "PNG")
    return True


def _embed(e, png, w):
    ir = Image(png)
    s = w / float(ir.imageWidth)
    ir.drawWidth = ir.imageWidth * s
    ir.drawHeight = ir.imageHeight * s
    e.append(ir)


def build_atlas(creds, filepath):
    styles = B._get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4, rightMargin=1.6 * cm, leftMargin=1.6 * cm,
        topMargin=1.4 * cm, bottomMargin=1.4 * cm,
        title=f"{creds.get('country','')} \u2014 Sovereign Topology Atlas",
        author="Kore Collective Pty Ltd")
    e = []
    avail = A4[0] - 3.2 * cm
    tmp = tempfile.mkdtemp()
    p_top = os.path.join(tmp, "top.png")
    p_nr = os.path.join(tmp, "nr.png")
    infographic_topology(creds, p_top)
    infographic_nostro_rails(creds, p_nr)
    name = creds.get("country", "Country")

    # Cover + topology
    e.append(Spacer(1, 18))
    e.append(HRFlowable(width="100%", thickness=4, color=GOLDC))
    e.append(Spacer(1, 10))
    e.append(Paragraph("KORENATION SOVEREIGN TOPOLOGY ATLAS", styles["subtitle"]))
    e.append(Paragraph(name.upper(), styles["title_gold"]))
    e.append(Paragraph(B.OMEGA_CLASS, styles["subtitle"]))
    e.append(Spacer(1, 8))
    e.append(HRFlowable(width="100%", thickness=1.5, color=NAVYC))
    e.append(Spacer(1, 12))
    if os.path.exists(p_top):
        _embed(e, p_top, avail)
    e.append(PageBreak())

    # Accounts, vault & identifiers detail
    e.append(Paragraph("Accounts, Vault &amp; Identifiers", styles["heading2"]))
    e.append(Spacer(1, 8))
    st = creds.get("status", {}) or {}
    ins = creds.get("insurance", {}) or {}
    B._add_table(e, [
        ["Field", "Value"],
        ["Country", f"{name} ({creds.get('iso2','')}/{creds.get('iso3','')})"],
        ["Central Bank", creds.get("central_bank", "")],
        ["Currency", creds.get("currency", "")],
        ["Tenant ID", creds.get("tenant_id", "")],
        ["Vault ID", creds.get("vault_id", "")],
        ["Treasury Account", creds.get("treasury_account", "")],
        ["Operating Account", creds.get("operating_account", "")],
        ["Reserve Account", creds.get("reserve_account", "")],
        ["Grant (USD)", f"${creds.get('grant_usd',0):,.0f}"],
        ["Grant (Local)", f"{creds.get('currency','')} "
                          f"{creds.get('grant_local',0):,.0f}"],
        ["mTLS Fingerprint", (creds.get("mtls_certificate_fingerprint", "")[:48]
                              + "...")],
        ["LICK (Vault)", (creds.get("lick_vault_signature", "")[:48] + "...")],
        ["UETR", creds.get("uetr", "")],
    ], col_widths=[150, 350])
    e.append(Spacer(1, 8))
    B._add_table(e, [
        ["Status", "Value"],
        ["Vault", st.get("vault", "FUNDED")],
        ["Onboarding", st.get("onboarding", "COMPLETE")],
        ["Profile", st.get("profile", "ACTIVATED")],
        ["Registration", st.get("registration", "")],
        ["Integration", st.get("integration", "PRODUCTION")],
        ["Insurance", f"{ins.get('provider', 'Lloyds of London')} "
                      f"\u2014 {ins.get('coverage_pct',200)}%"],
    ], col_widths=[150, 350])
    e.append(PageBreak())

    # Nostro & rails infographic
    e.append(Paragraph("Nostro / Vostro &amp; Settlement Rails", styles["heading2"]))
    e.append(Spacer(1, 8))
    if os.path.exists(p_nr):
        _embed(e, p_nr, avail)

    doc.build(e)
    shutil.rmtree(tmp, ignore_errors=True)
    return filepath


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", default="", help="comma-separated country names")
    args = ap.parse_args()
    only = {s.strip().lower() for s in args.only.split(",") if s.strip()}

    n = 0
    regions = ["africa", "europe", "americas", "asia", "oceania"]
    seen = set()
    cj_paths = []
    for r in regions:
        cj_paths += glob.glob(os.path.join(OUTPUT_DIR, r, "*", "Delivery_Pack",
                                           "Credentials_Pack", "credentials.json"))
    for cj in cj_paths:
        rp = os.path.realpath(cj)
        if rp in seen:
            continue
        seen.add(rp)
        try:
            creds = json.load(open(cj, encoding="utf-8"))
        except Exception:
            continue
        country = creds.get("country", "")
        if only and country.lower() not in only and not any(
                o in country.lower() for o in only):
            continue
        dp = os.path.dirname(os.path.dirname(cj))
        out = os.path.join(dp, "10_Sovereign_Topology_Atlas.pdf")
        try:
            build_atlas(creds, out)
            n += 1
            if n % 25 == 0:
                print(f"  [{n}] atlases built...")
        except Exception as ex:
            print(f"  ! {country}: {ex}")
    print(f"Built {n} country topology atlases.")


if __name__ == "__main__":
    main()
