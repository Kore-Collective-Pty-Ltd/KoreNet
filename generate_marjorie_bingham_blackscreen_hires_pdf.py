#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate High-Resolution 600 DPI Black Screen PDFs for Marjorie Bingham Nostro Account
- One version WITH system ledger
- One version WITHOUT system ledger
"""

import os
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.lib import colors
import io

# Import data from the main blackscreen generator
from generate_marjorie_bingham_nostro_blackscreen import (
    INVESTEC_NOSTRO_CONFIG,
    SASFIN_TO_INVESTEC_PAYMENTS,
    HSBC_HK_PAYMENTS,
    MT199_MESSAGES,
    MT199_REDIRECTS_LINGLAN,
    HSBC_HK_TO_BOFA_REDIRECTIONS,
    VALE_SETTLEMENT_MOVEMENTS,
    ESCROW_SUBLEDGER_MOVEMENTS,
    DISSOLUTIONS_ROLLBACKS,
    TRANSFERS_REDIRECTS,
    SETTLEMENT_WORKFLOW,
)

# High-resolution settings for 600 DPI
DPI = 600
# A4 at 600 DPI = 4960 x 7016 pixels (portrait)
# For landscape: 7016 x 4960 pixels
PAGE_WIDTH_PIXELS = int(11.69 * DPI)  # A4 landscape width in pixels
PAGE_HEIGHT_PIXELS = int(8.27 * DPI)  # A4 landscape height in pixels

# Font sizes scaled for 600 DPI
FONT_SIZE_TITLE = 48
FONT_SIZE_HEADER = 36
FONT_SIZE_SUBHEADER = 28
FONT_SIZE_NORMAL = 20
FONT_SIZE_SMALL = 16

# Colors
BLACK = (0, 0, 0)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
WHITE = (255, 255, 255)
CYAN = (0, 255, 255)
RED = (255, 100, 100)


def get_font(size):
    """Get monospace font at specified size"""
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", size)
    except:
        try:
            return ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", size)
        except:
            return ImageFont.load_default()


def draw_section_header(draw, y, text, font, color=CYAN):
    """Draw a section header with separator lines"""
    draw.text((100, y), "=" * 120, fill=color, font=font)
    y += FONT_SIZE_HEADER + 10
    draw.text((100, y), text, fill=color, font=font)
    y += FONT_SIZE_HEADER + 10
    draw.text((100, y), "=" * 120, fill=color, font=font)
    return y + FONT_SIZE_HEADER + 30


def generate_blackscreen_image(include_ledger=True):
    """Generate high-resolution black screen image"""
    
    # Calculate required height based on content
    if include_ledger:
        height = 18000  # Taller for ledger version
    else:
        height = 12000  # Shorter without ledger
    
    # Create high-resolution image
    img = Image.new('RGB', (PAGE_WIDTH_PIXELS, height), BLACK)
    draw = ImageDraw.Draw(img)
    
    # Load fonts
    font_title = get_font(FONT_SIZE_TITLE)
    font_header = get_font(FONT_SIZE_HEADER)
    font_subheader = get_font(FONT_SIZE_SUBHEADER)
    font_normal = get_font(FONT_SIZE_NORMAL)
    font_small = get_font(FONT_SIZE_SMALL)
    
    y = 100
    
    # Title
    draw.text((100, y), "INVESTEC BANK LIMITED - NOSTRO ACCOUNT TERMINAL", fill=GREEN, font=font_title)
    y += FONT_SIZE_TITLE + 20
    draw.text((100, y), f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", fill=WHITE, font=font_normal)
    y += FONT_SIZE_NORMAL + 10
    draw.text((100, y), "Classification: CONFIDENTIAL - BANKING", fill=YELLOW, font=font_normal)
    y += FONT_SIZE_NORMAL + 40
    
    # Account Information
    y = draw_section_header(draw, y, "ACCOUNT INFORMATION", font_header)
    
    account_info = [
        f"Account Holder: {INVESTEC_NOSTRO_CONFIG['account_holder']}",
        f"Account Number: {INVESTEC_NOSTRO_CONFIG['account_number']}",
        f"Electronic Account: {INVESTEC_NOSTRO_CONFIG['electronic_account_number']}",
        f"SWIFT Code: {INVESTEC_NOSTRO_CONFIG['swift_code']}",
        f"Branch Code: {INVESTEC_NOSTRO_CONFIG['branch_code']}",
        f"Bank: {INVESTEC_NOSTRO_CONFIG['bank_name']}",
        f"Address: {INVESTEC_NOSTRO_CONFIG['bank_address']}",
        f"Account Type: {INVESTEC_NOSTRO_CONFIG['account_type']}",
        f"Current Balance: {INVESTEC_NOSTRO_CONFIG['current_balance']}",
        f"Bank Officer: {INVESTEC_NOSTRO_CONFIG['bank_officer']} ({INVESTEC_NOSTRO_CONFIG['bank_officer_phone']})",
    ]
    
    for line in account_info:
        draw.text((100, y), line, fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 8
    
    y += 40
    
    # Sasfin to Investec Payments
    y = draw_section_header(draw, y, "SASFIN TO INVESTEC PAYMENTS (MT103 ESCROW DEPOSITS)", font_header)
    
    for i, payment in enumerate(SASFIN_TO_INVESTEC_PAYMENTS, 1):
        draw.text((100, y), f"Payment {i}: {payment['payment_id']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"Amount: {payment['amount']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Date: {payment['settlement_date']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Source: {payment['source_bank']} ({payment['source_swift']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Beneficiary: {payment['beneficiary']} - {payment['beneficiary_account']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Type: {payment['type']} | Status: {payment['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # HSBC HK Payments
    y = draw_section_header(draw, y, "HSBC HONG KONG PAYMENTS (4 PAYMENTS)", font_header)
    
    for i, payment in enumerate(HSBC_HK_PAYMENTS, 1):
        draw.text((100, y), f"Payment {i}: {payment['payment_id']} - {payment.get('tranche', 'N/A')}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"Amount: {payment['amount']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"UETR: {payment['uetr']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Beneficiary: {payment['beneficiary_name']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Account: {payment['beneficiary_account']} | Bank: {payment['beneficiary_swift']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Status: {payment['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # MT199 Messages
    y = draw_section_header(draw, y, "MT199 SETTLEMENT NUDGE MESSAGES TO HSBC HK", font_header)
    
    for msg in MT199_MESSAGES:
        draw.text((100, y), f"{msg['mt199_id']}: {msg['amount']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"Related UETR: {msg['related_uetr']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Destination: {msg['destination']} ({msg['destination_swift']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Type: {msg['message_type']} | Status: {msg['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # MT199 Redirects to LINGLAN GROUP
    y = draw_section_header(draw, y, "MT199 REDIRECT MESSAGES TO LINGLAN GROUP (4 PAYMENTS)", font_header)
    
    for redirect in MT199_REDIRECTS_LINGLAN:
        draw.text((100, y), f"{redirect['mt199_id']}: {redirect['amount']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"UETR: {redirect['related_uetr']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Original: {redirect['original_beneficiary']} ({redirect['original_account']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Redirected To: {redirect['new_beneficiary']} ({redirect['new_account']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Status: {redirect['status']} | KIP: {redirect['kip_report']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # HSBC HK to Bank of America Redirections
    y = draw_section_header(draw, y, "HSBC HK TO BANK OF AMERICA REDIRECTIONS (4 PAYMENTS)", font_header)
    
    for redirect in HSBC_HK_TO_BOFA_REDIRECTIONS:
        draw.text((100, y), f"{redirect['redirect_id']}: {redirect['amount']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"UETR: {redirect['original_uetr']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"From: {redirect['source_name']} ({redirect['source_account']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"To: {redirect['destination_name']} ({redirect['destination_account']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Bank: {redirect['destination_bank']} ({redirect['destination_swift']})", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Status: {redirect['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # Vale Settlement Movements
    y = draw_section_header(draw, y, "VALE SETTLEMENT MOVEMENTS (VALE LIQUIDITY BRIDGE)", font_header)
    
    for movement in VALE_SETTLEMENT_MOVEMENTS:
        draw.text((100, y), f"{movement['movement_id']}: {movement['amount']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"Bridge: {movement['bridge_id']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Partners: {movement['bridge_partners']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Payout Bank: {movement['payout_bank']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Type: {movement['movement_type']} | Status: {movement['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # Dissolutions and Rollbacks
    y = draw_section_header(draw, y, "DISSOLUTIONS AND ROLLBACKS", font_header)
    
    for item in DISSOLUTIONS_ROLLBACKS:
        draw.text((100, y), f"{item['operation_id']}: {item['operation_type']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"Description: {item['description']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Status: {item['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # Transfers and Redirects
    y = draw_section_header(draw, y, "TRANSFERS AND REDIRECTS", font_header)
    
    for transfer in TRANSFERS_REDIRECTS:
        draw.text((100, y), f"{transfer['redirect_id']}: {transfer['amount']}", fill=YELLOW, font=font_subheader)
        y += FONT_SIZE_SUBHEADER + 10
        draw.text((120, y), f"UETR: {transfer['uetr']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"KoreID: {transfer['kore_id']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Original: {transfer['original_destination']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"New: {transfer['new_destination']}", fill=GREEN, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Reason: {transfer['redirect_reason']} | Status: {transfer['status']}", fill=CYAN, font=font_normal)
        y += FONT_SIZE_NORMAL + 20
    
    y += 20
    
    # Settlement Workflow
    y = draw_section_header(draw, y, "ENTRY-TO-ENTRY SETTLEMENT WORKFLOW", font_header)
    
    for step in SETTLEMENT_WORKFLOW:
        status_color = GREEN if step['status'] == 'COMPLETED' else YELLOW
        draw.text((100, y), f"Step {step['step']}: {step['description']}", fill=status_color, font=font_normal)
        y += FONT_SIZE_NORMAL + 5
        draw.text((120, y), f"Status: {step['status']}", fill=CYAN, font=font_small)
        y += FONT_SIZE_SMALL + 10
    
    y += 40
    
    # Escrow Sub-Ledger Movements (only if include_ledger is True)
    if include_ledger:
        y = draw_section_header(draw, y, "ESCROW SUB-LEDGER MOVEMENTS", font_header)
        
        for movement in ESCROW_SUBLEDGER_MOVEMENTS:
            color = GREEN if 'CREDIT' in movement['movement_type'] else RED
            draw.text((100, y), f"{movement['movement_type']}: {movement['amount']}", fill=color, font=font_subheader)
            y += FONT_SIZE_SUBHEADER + 10
            draw.text((120, y), f"Escrow ID: {movement['escrow_id']}", fill=GREEN, font=font_normal)
            y += FONT_SIZE_NORMAL + 5
            draw.text((120, y), f"Account: {movement['account']} | Bank: {movement['bank']}", fill=GREEN, font=font_normal)
            y += FONT_SIZE_NORMAL + 5
            draw.text((120, y), f"Description: {movement['description']}", fill=GREEN, font=font_normal)
            y += FONT_SIZE_NORMAL + 5
            if 'balance_before' in movement:
                draw.text((120, y), f"Balance Before: {movement['balance_before']} -> After: {movement['balance_after']}", fill=CYAN, font=font_normal)
                y += FONT_SIZE_NORMAL + 5
            date_str = movement.get('date', 'N/A')
            draw.text((120, y), f"Date: {date_str} | Status: {movement['status']}", fill=CYAN, font=font_normal)
            y += FONT_SIZE_NORMAL + 25
        
        y += 40
        
        # System Ledger Summary
        y = draw_section_header(draw, y, "SYSTEM LEDGER SUMMARY", font_header)
        
        # Calculate totals
        total_sasfin = sum(p['amount_numeric'] for p in SASFIN_TO_INVESTEC_PAYMENTS)
        total_hsbc = sum(p['amount_numeric'] for p in HSBC_HK_PAYMENTS)
        total_bofa = sum(float(r['amount'].replace('USD ', '').replace(',', '')) for r in HSBC_HK_TO_BOFA_REDIRECTIONS)
        
        ledger_summary = [
            f"Total Sasfin Deposits: USD {total_sasfin:,.2f}",
            f"Total HSBC HK Payments: USD {total_hsbc:,.2f}",
            f"Total BofA Redirections: USD {total_bofa:,.2f}",
            f"Current Escrow Balance: {INVESTEC_NOSTRO_CONFIG['current_balance']}",
            f"MT199 Messages Sent: {len(MT199_MESSAGES)}",
            f"MT199 Redirects: {len(MT199_REDIRECTS_LINGLAN)}",
            f"Vale Settlements: {len(VALE_SETTLEMENT_MOVEMENTS)}",
            f"Settlement Steps Completed: {len([s for s in SETTLEMENT_WORKFLOW if s['status'] == 'COMPLETED'])}",
        ]
        
        for line in ledger_summary:
            draw.text((100, y), line, fill=GREEN, font=font_normal)
            y += FONT_SIZE_NORMAL + 10
    
    y += 40
    
    # Footer
    draw.text((100, y), "=" * 120, fill=CYAN, font=font_header)
    y += FONT_SIZE_HEADER + 10
    draw.text((100, y), "END OF TERMINAL OUTPUT", fill=GREEN, font=font_header)
    y += FONT_SIZE_HEADER + 10
    draw.text((100, y), f"Kore Collective Pty Ltd - Registration: 2020/118214/07", fill=WHITE, font=font_normal)
    
    # Crop to actual content height
    img = img.crop((0, 0, PAGE_WIDTH_PIXELS, y + 100))
    
    return img


def save_as_hires_pdf(img, filename, dpi=600):
    """Save PIL image as high-resolution PDF"""
    # Save image to bytes
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='PNG', dpi=(dpi, dpi))
    img_bytes.seek(0)
    
    # Save as high-res PNG first
    png_filename = filename.replace('.pdf', '.png')
    img.save(png_filename, format='PNG', dpi=(dpi, dpi))
    print(f"High-res PNG saved: {png_filename}")
    
    # Create PDF with the image
    # Calculate page size based on image dimensions at 600 DPI
    page_width = img.width / dpi * 72  # Convert to points (72 points per inch)
    page_height = img.height / dpi * 72
    
    c = canvas.Canvas(filename, pagesize=(page_width, page_height))
    
    # Draw the image at full resolution
    c.drawImage(png_filename, 0, 0, width=page_width, height=page_height)
    
    c.save()
    print(f"High-res PDF saved: {filename}")
    
    return filename, png_filename


def main():
    """Generate both versions of the black screen"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Version 1: WITH ledger
    print("Generating black screen WITH ledger...")
    img_with_ledger = generate_blackscreen_image(include_ledger=True)
    pdf_with_ledger = f"Marjorie_Bingham_Blackscreen_WITH_Ledger_600DPI_{timestamp}.pdf"
    save_as_hires_pdf(img_with_ledger, pdf_with_ledger)
    
    # Version 2: WITHOUT ledger
    print("\nGenerating black screen WITHOUT ledger...")
    img_without_ledger = generate_blackscreen_image(include_ledger=False)
    pdf_without_ledger = f"Marjorie_Bingham_Blackscreen_WITHOUT_Ledger_600DPI_{timestamp}.pdf"
    save_as_hires_pdf(img_without_ledger, pdf_without_ledger)
    
    print(f"\nGeneration complete!")
    print(f"1. WITH Ledger: {pdf_with_ledger}")
    print(f"2. WITHOUT Ledger: {pdf_without_ledger}")
    
    return pdf_with_ledger, pdf_without_ledger


if __name__ == "__main__":
    main()
