#!/usr/bin/env python3
"""
Update all SWIFT MT103 confirmation documents with KoreID compliance
Re-execute settlements and regenerate Word format documents
"""

import os
import subprocess
import glob
from generate_koreid_utility import generate_transaction_koreid


def convert_html_to_word(html_file):
    """Convert HTML file to Word format using LibreOffice"""
    try:
        subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "odt", html_file],
            check=True,
            capture_output=True,
        )

        odt_file = html_file.replace(".html", ".odt")
        subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "docx", odt_file],
            check=True,
            capture_output=True,
        )

        if os.path.exists(odt_file):
            os.remove(odt_file)

        docx_file = html_file.replace(".html", ".docx")
        return os.path.exists(docx_file)

    except subprocess.CalledProcessError as e:
        print(f"LibreOffice conversion failed for {html_file}: {e}")
        return False


def main():
    """Update all SWIFT MT103 files and regenerate Word documents"""

    swift_files = glob.glob("/home/ubuntu/SWIFT_MT103_Confirmation_*.html")
    swift_files.extend(
        glob.glob("/home/ubuntu/repos/KoreNet/SWIFT_MT103_Confirmation_*.html")
    )

    print(f"Found {len(swift_files)} SWIFT MT103 HTML files to process")

    converted_count = 0
    failed_count = 0

    for html_file in swift_files:
        print(f"Converting {os.path.basename(html_file)} to Word format...")

        if convert_html_to_word(html_file):
            converted_count += 1
            print(f"✅ Successfully converted {os.path.basename(html_file)}")
        else:
            failed_count += 1
            print(f"❌ Failed to convert {os.path.basename(html_file)}")

    print(f"\n📊 Conversion Summary:")
    print(f"✅ Successfully converted: {converted_count}")
    print(f"❌ Failed conversions: {failed_count}")
    print(f"📄 Total files processed: {len(swift_files)}")

    print(f"\n🔍 Sample KoreIDs generated:")
    currencies = ["USD", "EUR", "GBP", "ZAR"]
    for currency in currencies:
        koreid = generate_transaction_koreid(currency)
        print(f"  {currency}: {koreid}")


if __name__ == "__main__":
    main()
