import argparse
import json
import os
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors


def flatten_json(y, prefix=""):
    out = {}

    def flatten(x, name=""):
        if type(x) is dict:
            for a in x:
                flatten(x[a], f"{name}{a}_")
        elif type(x) is list:
            for i, a in enumerate(x):
                flatten(a, f"{name}{i}_")
        else:
            out[name[:-1]] = x

    flatten(y, prefix)
    return out


def json_to_pdf(json_path, pdf_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    flat = flatten_json(data)
    doc = SimpleDocTemplate(pdf_path, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"<b>Payment Report</b>", styles["Title"]), Spacer(1, 12)]
    table_data = [["Field", "Value"]] + [[k, str(v)] for k, v in flat.items()]
    table = Table(table_data, colWidths=[180, 350])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)


def main():
    parser = argparse.ArgumentParser(description="Convert payment JSON to PDF report.")
    parser.add_argument("json", nargs="+", help="Input payment JSON file(s)")
    parser.add_argument(
        "--outdir", default="pdf_reports", help="Output directory for PDFs"
    )
    args = parser.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    for json_file in args.json:
        base = os.path.splitext(os.path.basename(json_file))[0]
        pdf_path = os.path.join(args.outdir, f"{base}.pdf")
        json_to_pdf(json_file, pdf_path)
        print(f"Generated {pdf_path}")


if __name__ == "__main__":
    main()
