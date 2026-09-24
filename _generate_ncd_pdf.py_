#!/usr/bin/env python3
"""Generate a PDF summary of the completed NCD POR Annex."""
import json, sys
import os
from datetime import datetime, timezone
from pathlib import Path

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

INPUT = r"C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911_completed.json"
OUTPUT = r"C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911_completed.pdf"

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import inch, mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    HAS_RL = True
except ImportError:
    HAS_RL = False

def fmt_num(n):
    try:
        return f"{float(n):>16,.2f}"
    except Exception:
        return str(n)

def run():
    with open(INPUT, encoding="utf-8") as f:
        d = json.load(f)

    if not HAS_RL:
        print("reportlab not available — skipping PDF"); return

    # Fail-closed: this annex asserts Clearstream custody per instrument; refuse
    # to render for any instrument claiming Clearstream without a verifiable
    # EXTERNAL confirmation (KORE_CUSTODY_CONFIRMATIONS).
    for _inst in d.get("instruments", []):
        if _inst.get("clearstream"):
            require_verified_custody_registration("CLEARSTREAM", _inst.get("isin"))

    doc = SimpleDocTemplate(OUTPUT, pagesize=A4, topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    DARK = colors.HexColor("#0a1628")
    GOLD = colors.HexColor("#c9a84c")
    MID  = colors.HexColor("#1a2a4a")
    LITE = colors.HexColor("#e8f0fe")
    WHT  = colors.white

    T = lambda s, **kw: ParagraphStyle(s, **kw)
    title_s  = T("title",  fontSize=16, textColor=WHT,  alignment=TA_CENTER, spaceAfter=2)
    sub_s    = T("sub",    fontSize=9,  textColor=GOLD,  alignment=TA_CENTER, spaceAfter=6)
    hdr_s    = T("hdr",    fontSize=10, textColor=GOLD,  spaceBefore=8, spaceAfter=4, fontName="Helvetica-Bold")
    cell_s   = T("cell",   fontSize=6.5, textColor=DARK, leading=8)
    cell_r   = T("cellr",  fontSize=6.5, textColor=DARK, leading=8, alignment=TA_RIGHT)
    small_s  = T("small",  fontSize=7, textColor=MID)

    def hdr_row(*texts):
        return [Paragraph(t, T("ch", fontSize=7, textColor=WHT, fontName="Helvetica-Bold", alignment=TA_CENTER)) for t in texts]

    story = []

    # ── Cover banner
    cover = Table(
        [[Paragraph("KORE COLLECTIVE (PTY) LTD", title_s)],
         [Paragraph("Corporate NCD Proof of Reserves — Annex", sub_s)],
         [Paragraph(f"Document: {d['document_id']}  |  "
                    f"Generated: {d['generated_at'][:10]}  |  "
                    f"Completed: {d.get('completed_at','')[:10]}", sub_s)],
         [Paragraph(f"Total Instruments: {d['total_instruments']}  |  "
                    f"Total USD Equivalent: ${d['total_usd_equivalent']:,.2f}", sub_s)]],
        colWidths=[A4[0] - 24*mm])
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("LEFTPADDING",  (0, 0), (-1, -1), 12),
        ("BOX", (0, 0), (-1, -1), 1, GOLD),
    ]))
    story += [cover, Spacer(1, 6*mm)]

    # ── Currency totals
    story.append(Paragraph("Currency Totals", hdr_s))
    ccy_data = [hdr_row("Currency", "Amount")] + [
        [Paragraph(ccy, cell_s), Paragraph(fmt_num(amt), cell_r)]
        for ccy, amt in d["total_by_currency"].items()
    ]
    ccy_tbl = Table(ccy_data, colWidths=[40*mm, 60*mm])
    ccy_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MID),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHT, LITE]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d0d8e8")),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [ccy_tbl, Spacer(1, 6*mm)]

    # ── Instrument table (split by type)
    for itype in ("NCD", "VAULT", "SOVEREIGN_SURETY_BOND"):
        insts = [i for i in d["instruments"] if i.get("instrument_type") == itype]
        if not insts:
            continue
        story.append(Paragraph(f"{itype.replace('_',' ')} Instruments ({len(insts)})", hdr_s))
        rows = [hdr_row("ISIN", "Holder", "CCY", "Principal", "NCD ID", "Clearstream", "Maturity", "Rate")]
        for i in insts:
            rows.append([
                Paragraph(i.get("isin", ""), cell_s),
                Paragraph(i.get("holder", "")[:30], cell_s),
                Paragraph(i.get("currency", ""), cell_s),
                Paragraph(fmt_num(i.get("principal", 0)).strip(), cell_r),
                Paragraph((i.get("ncd_id") or "")[:28], cell_s),
                Paragraph((i.get("clearstream") or "")[:28], cell_s),
                Paragraph(i.get("maturity_date") or "", cell_s),
                Paragraph(str(i.get("interest_rate") or ""), cell_s),
            ])
        w = A4[0] - 24*mm
        tbl = Table(rows, colWidths=[w*r for r in [0.11, 0.16, 0.05, 0.11, 0.20, 0.18, 0.10, 0.09]])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), MID),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHT, LITE]),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d0d8e8")),
            ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("FONTSIZE", (0, 0), (-1, 0), 7),
        ]))
        story += [tbl, Spacer(1, 4*mm)]

    # ── Footer
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph(
        f"Kore Collective (Pty) Ltd | Reg: 2020/118214/07 | "
        f"Doc: {d['document_id']} | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        T("ft", fontSize=6, textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(story)
    print(f"PDF generated: {OUTPUT}")

if __name__ == "__main__":
    run()
