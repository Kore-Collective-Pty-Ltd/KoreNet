#!/usr/bin/env python3
"""
Extract content from PDFs to find vault operation details
"""

import os
import sys


def extract_pdf_text(pdf_path):
    """Try multiple methods to extract PDF text"""
    try:
        import PyPDF2

        with open(pdf_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            text = ""
            for page in reader.pages:
                text += page.extract_text()
            return text
    except ImportError:
        pass
    except Exception as e:
        print(f"PyPDF2 failed: {e}")

    try:
        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
            return text
    except ImportError:
        pass
    except Exception as e:
        print(f"pdfplumber failed: {e}")

    return "Could not extract text - no PDF libraries available"


def main():
    pdf_dir = "/home/ubuntu/repos/KoreNet/payment_confirmations"
    target_pdfs = [
        "KoreNet_Capitec_Payment_R10000_BW_Maiden_20250905_130352.pdf",
        "SWIFT_MT103_Sasfin_Exim_20000USD_20250905_113418.pdf",
        "Capitec_Hidden_Withdrawal_BW_Maiden_15M_ZAR_20250905_163054.pdf",
    ]

    for pdf_name in target_pdfs:
        pdf_path = os.path.join(pdf_dir, pdf_name)
        if os.path.exists(pdf_path):
            print(f"\n=== {pdf_name} ===")
            text = extract_pdf_text(pdf_path)
            print(text[:1000] + "..." if len(text) > 1000 else text)
        else:
            print(f"PDF not found: {pdf_path}")


if __name__ == "__main__":
    main()
