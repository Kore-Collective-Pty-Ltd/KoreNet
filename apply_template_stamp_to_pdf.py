#!/usr/bin/env python3
"""
Apply Kore Collective Template with Stamp to Every Page of PDFs
================================================================
Takes the generated final pack PDFs and applies the Kore Collective
template with signed dated stamp as a background on every page.
"""

import os
from pathlib import Path
from datetime import datetime, timezone
from io import BytesIO

from PyPDF2 import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.lib.colors import white, Color
from PIL import Image

# Paths
TEMPLATE_IMAGE = Path("/home/ubuntu/repos/KoreNet/templates/kore_stamp.png")
INPUT_DIR = Path("/home/ubuntu/repos/KoreNet/final_pack_template_output")
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/final_pack_stamped_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Timestamp
TIMESTAMP = datetime.now(timezone.utc)
DATE_FORMATTED = TIMESTAMP.strftime("%d %B %Y")
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")


def create_stamp_overlay(width, height, transfer_info=None):
    """Create a PDF page with the stamp overlay"""
    packet = BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height))
    
    # Draw the template image as background (scaled to fit)
    if TEMPLATE_IMAGE.exists():
        # Draw the template image scaled to page size
        c.drawImage(
            str(TEMPLATE_IMAGE),
            0, 0,
            width=width,
            height=height,
            preserveAspectRatio=True,
            anchor='c',
            mask='auto'
        )
    
    # Add signed dated stamp at bottom right
    stamp_x = width - 2.5 * inch
    stamp_y = 0.5 * inch
    
    # Draw stamp box
    c.setStrokeColor(Color(0.1, 0.2, 0.4))  # Dark blue
    c.setFillColor(Color(0.95, 0.95, 0.98, alpha=0.9))  # Light background
    c.roundRect(stamp_x - 10, stamp_y - 10, 2.2 * inch, 1.0 * inch, 5, fill=1, stroke=1)
    
    # Stamp text
    c.setFillColor(Color(0.1, 0.2, 0.4))  # Dark blue text
    c.setFont("Helvetica-Bold", 8)
    c.drawString(stamp_x, stamp_y + 0.65 * inch, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 7)
    c.drawString(stamp_x, stamp_y + 0.50 * inch, "Reg: 2020/118214/07")
    c.drawString(stamp_x, stamp_y + 0.35 * inch, f"Date: {DATE_FORMATTED}")
    c.setFont("Helvetica-Bold", 7)
    c.drawString(stamp_x, stamp_y + 0.15 * inch, "DIGITALLY SIGNED")
    
    # Add signatories
    c.setFont("Helvetica", 6)
    c.drawString(stamp_x, stamp_y, "BW Maiden | General Benjii")
    
    c.save()
    packet.seek(0)
    return PdfReader(packet)


def create_header_footer_overlay(width, height, page_num, total_pages, transfer_info):
    """Create a PDF page with header and footer overlay"""
    packet = BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height))
    
    # Header bar
    c.setFillColor(Color(0.1, 0.15, 0.25))  # Dark navy
    c.rect(0, height - 0.6 * inch, width, 0.6 * inch, fill=1, stroke=0)
    
    # Header text
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(0.5 * inch, height - 0.4 * inch, "KORE COLLECTIVE")
    c.setFont("Helvetica", 8)
    c.drawString(2.5 * inch, height - 0.35 * inch, "Financial Documentation Pack")
    
    # Footer bar
    c.setFillColor(Color(0.1, 0.15, 0.25))  # Dark navy
    c.rect(0, 0, width, 0.5 * inch, fill=1, stroke=0)
    
    # Footer text
    c.setFillColor(white)
    c.setFont("Helvetica", 7)
    if transfer_info:
        c.drawString(0.5 * inch, 0.25 * inch, f"UETR: {transfer_info.get('uetr', 'N/A')}")
        c.drawString(3.5 * inch, 0.25 * inch, f"KoreID: {transfer_info.get('kore_id', 'N/A')}")
    c.drawRightString(width - 0.5 * inch, 0.25 * inch, f"Page {page_num} of {total_pages}")
    
    # Signed dated stamp at bottom right (above footer)
    stamp_x = width - 2.3 * inch
    stamp_y = 0.6 * inch
    
    # Draw stamp box with semi-transparent background
    c.setStrokeColor(Color(0.6, 0.1, 0.3))  # Maroon border
    c.setFillColor(Color(1, 1, 1, alpha=0.95))  # White background
    c.roundRect(stamp_x - 5, stamp_y, 2.0 * inch, 0.85 * inch, 3, fill=1, stroke=1)
    
    # Stamp content
    c.setFillColor(Color(0.1, 0.2, 0.4))  # Dark blue text
    c.setFont("Helvetica-Bold", 7)
    c.drawString(stamp_x, stamp_y + 0.65 * inch, "KORE COLLECTIVE (PTY) LTD")
    c.setFont("Helvetica", 6)
    c.drawString(stamp_x, stamp_y + 0.52 * inch, "Reg: 2020/118214/07")
    c.drawString(stamp_x, stamp_y + 0.40 * inch, f"Signed: {DATE_FORMATTED}")
    c.setFont("Helvetica-Bold", 6)
    c.setFillColor(Color(0.6, 0.1, 0.3))  # Maroon
    c.drawString(stamp_x, stamp_y + 0.25 * inch, "DIGITALLY SIGNED & SEALED")
    c.setFont("Helvetica", 5)
    c.setFillColor(Color(0.3, 0.3, 0.3))
    c.drawString(stamp_x, stamp_y + 0.10 * inch, "BW Maiden Governor | General Benjii")
    
    c.save()
    packet.seek(0)
    return PdfReader(packet)


def apply_stamp_to_pdf(input_pdf_path, output_pdf_path, transfer_info):
    """Apply the stamp overlay to every page of a PDF"""
    print(f"  Processing: {input_pdf_path.name}")
    
    reader = PdfReader(str(input_pdf_path))
    writer = PdfWriter()
    
    total_pages = len(reader.pages)
    
    for page_num, page in enumerate(reader.pages, 1):
        # Get page dimensions
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        
        # Create overlay with header, footer, and stamp
        overlay_reader = create_header_footer_overlay(width, height, page_num, total_pages, transfer_info)
        overlay_page = overlay_reader.pages[0]
        
        # Merge overlay onto original page
        page.merge_page(overlay_page)
        writer.add_page(page)
    
    # Write output
    with open(output_pdf_path, 'wb') as f:
        writer.write(f)
    
    print(f"  Output: {output_pdf_path}")
    return output_pdf_path


# Transfer info for each PDF
# Transfer info with UETRs in format: U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
TRANSFER_INFO = {
    "PHARAOHS_AUTO": {
        "uetr": "Ub2ab9827-b633-4afd-a992-0f64fa6c10adR",
        "kore_id": "KORE-TXN-4995A00A-786C",
        "trn": "PAY-20260121-0F37",
    },
    "KHADIJA_PERFUME": {
        "uetr": "U29e6ba0d-e42d-42d9-a95c-59e546d18583R",
        "kore_id": "KORE-TXN-0C990528-A590",
        "trn": "PAY-20260121-6AFC",
    },
    "MEDIA_LAW_BOFA": {
        "uetr": "U9790153f-8900-4f2d-a316-32d48e153311R",
        "kore_id": "KORE-TXN-2BB6BF0C-C087",
        "trn": "PAY-20260121-0B5F",
    },
    "MEDIA_LAW_WELLS": {
        "uetr": "Uc0ac8fc3-af8d-455f-8ee2-839517a94421R",
        "kore_id": "KORE-TXN-3EE33433-6211",
        "trn": "PAY-20260121-9284",
    },
}


def main():
    print("=" * 80)
    print("APPLYING KORE COLLECTIVE TEMPLATE WITH SIGNED DATED STAMP TO EACH PAGE")
    print("=" * 80)
    print(f"Input: {INPUT_DIR}")
    print(f"Output: {OUTPUT_DIR}")
    print(f"Date: {DATE_FORMATTED}")
    print("=" * 80)
    
    # Find all PDFs in input directory
    pdf_files = list(INPUT_DIR.glob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files")
    
    output_files = []
    for pdf_path in sorted(pdf_files):
        # Determine transfer info based on filename
        transfer_info = None
        for key, info in TRANSFER_INFO.items():
            if key in pdf_path.name:
                transfer_info = info
                break
        
        # Create output filename
        output_name = pdf_path.stem + "_STAMPED.pdf"
        output_path = OUTPUT_DIR / output_name
        
        # Apply stamp
        result = apply_stamp_to_pdf(pdf_path, output_path, transfer_info)
        output_files.append(result)
    
    print("\n" + "=" * 80)
    print("STAMPING COMPLETE")
    print("=" * 80)
    for f in output_files:
        print(f"  {f}")
    print("=" * 80)
    
    return output_files


if __name__ == "__main__":
    main()
