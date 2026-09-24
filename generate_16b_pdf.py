#!/usr/bin/env python3
"""
Generate comprehensive PDF for 16B USD transfer
"""

import json
from generate_99m_pacs008_comprehensive_pdf import ComprehensivePACS008PDFGenerator
from datetime import datetime


def main():
    with open("marjorie_investec_16b_pacs008_transfer_20250910_142626.json", "r") as f:
        transfer_data = json.load(f)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_filename = f"comprehensive_16b_pacs008_transfer_documentation_{timestamp}.pdf"

    generator = ComprehensivePACS008PDFGenerator(transfer_data)
    generator.generate_comprehensive_pdf(pdf_filename)
    print(f"Generated: {pdf_filename}")


if __name__ == "__main__":
    main()
