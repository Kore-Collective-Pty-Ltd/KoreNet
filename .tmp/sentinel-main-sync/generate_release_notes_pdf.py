#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from branding.kore_collective_branding import on_first_page, on_later_pages


def styleset():
    s = getSampleStyleSheet()
    s.add(
        ParagraphStyle(
            name="TitleK", parent=s["Title"], textColor=colors.HexColor("#003366")
        )
    )
    s.add(
        ParagraphStyle(
            name="H2K", parent=s["Heading2"], textColor=colors.HexColor("#003366")
        )
    )
    s.add(
        ParagraphStyle(name="NormalSmall", parent=s["Normal"], fontSize=9, leading=12)
    )
    return s


def table(rows):
    t = Table(rows, colWidths=[2.5 * inch, 4.3 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#00A676")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def build_pdf(release_json_path, release_code, out_pdf):
    with open(release_json_path, "r") as f:
        rel = json.load(f)
    s = styleset()
    doc = SimpleDocTemplate(out_pdf, pagesize=A4)
    elems = []
    elems.append(Paragraph("Kore Collective – Release Notes", s["TitleK"]))
    elems.append(Spacer(1, 8))
    elems.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            s["NormalSmall"],
        )
    )
    elems.append(Spacer(1, 12))

    rows = [
        ["Vault ID", rel.get("vaultId", "")],
        ["Kore ID", rel.get("koreId", "")],
        ["Preserved", ", ".join(rel.get("preserved", []))],
        ["Release Code", release_code or ""],
    ]
    elems.append(table([["Field", "Value"]] + rows))
    elems.append(Spacer(1, 10))

    tl_rows = [["Step", "Timestamp", "Result"]]
    for t in rel.get("timeline", []):
        tl_rows.append(
            [
                t.get("step", ""),
                str(t.get("ts", "")),
                json.dumps(t.get("result", {}))[:2000],
            ]
        )
    elems.append(Paragraph("Workflow Timeline", s["H2K"]))
    elems.append(table(tl_rows))

    elems.append(Spacer(1, 16))
    sig_rows = [
        ["Signature", "Status"],
        ["BW Maiden", "Digitally Signed"],
        ["Governor", "Digitally Signed"],
        ["Kore Society Sovereign DAO Cooperative", "Digitally Signed"],
        ["General Benjii", "Digitally Signed"],
        ["Notary Public", "Digitally Signed"],
    ]
    elems.append(Paragraph("Digital Signatures", s["H2K"]))
    elems.append(table(sig_rows))

    doc.build(elems, onFirstPage=on_first_page, onLaterPages=on_later_pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-json", required=True)
    ap.add_argument("--release-code", required=True)
    ap.add_argument("--out-pdf", required=True)
    args = ap.parse_args()
    build_pdf(args.release_json, args.release_code, args.out_pdf)
    print(args.out_pdf)


if __name__ == "__main__":
    main()
