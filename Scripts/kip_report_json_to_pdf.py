import sys
import json
import os
from fpdf import FPDF


def json_to_pdf(json_path, pdf_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "KIP Transaction Report", ln=1)
    pdf.set_font("Arial", "", 12)
    # Print summary fields
    for key in [
        "timestamp",
        "uetr",
        "idempotency",
        "endpoint",
        "count",
        "totals_by_currency",
    ]:
        if key in data:
            pdf.cell(0, 10, f"{key}: {data[key]}", ln=1)
    # Print issues if present
    if "issues" in data and data["issues"]:
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Issues:", ln=1)
        pdf.set_font("Arial", "", 10)
        for issue in data["issues"]:
            pdf.multi_cell(0, 8, json.dumps(issue, indent=2))
    # Print trace if present
    if "trace" in data:
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Trace:", ln=1)
        pdf.set_font("Arial", "", 10)
        pdf.multi_cell(0, 8, json.dumps(data["trace"], indent=2))
    pdf.output(pdf_path)
    print(f"PDF written to {pdf_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python kip_report_json_to_pdf.py <report.json> [output.pdf]")
        sys.exit(1)
    json_path = sys.argv[1]
    pdf_path = (
        sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(json_path)[0] + ".pdf"
    )
    json_to_pdf(json_path, pdf_path)
