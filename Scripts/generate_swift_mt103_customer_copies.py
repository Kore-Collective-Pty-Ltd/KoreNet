#!/usr/bin/env python3
"""
SWIFT MT103 Customer Copy Generator
Generates official SWIFT MT103 customer copies in the exact format of the HSBC/East West Bank template.
"""

import hashlib
import json
import os
import random
import string
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from io import BytesIO

import barcode
from barcode.writer import ImageWriter
from PIL import Image
from reportlab.lib.colors import black
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# Register Courier font for monospace output
try:
    pdfmetrics.registerFont(
        TTFont(
            "Courier", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"
        )
    )
    pdfmetrics.registerFont(
        TTFont(
            "Courier-Bold",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        )
    )
    FONT_NAME = "Courier"
    FONT_BOLD = "Courier-Bold"
except:
    FONT_NAME = "Courier"
    FONT_BOLD = "Courier-Bold"

# Bank configurations for sender
SENDER_BANKS = {
    "HSBC": {
        "swift_code": "TUBDDEDDXXX",
        "bank_name": "HSBC CONTINENTAL EUROPE SA GERMANY",
        "bank_address": "HANSAALLEE 3, 40549 DUSSELDORF, GERMANY",
        "account_name": "KING DEVELOPMENT OF NJ LLC",
        "iban": "DE17300308802500012154",
    }
}

# Receiver bank configurations by region
RECEIVER_BANKS = {
    "SA": {
        "swift_code": "FINEDSZAJJXXX",
        "bank_name": "FIRST NATIONAL BANK",
        "bank_address": "4 FIRST PLACE, BANK CITY, JOHANNESBURG, 2001, SOUTH AFRICA",
    },
    "ZA": {
        "swift_code": "FINEDSZAJJXXX",
        "bank_name": "FIRST NATIONAL BANK",
        "bank_address": "4 FIRST PLACE, BANK CITY, JOHANNESBURG, 2001, SOUTH AFRICA",
    },
    "UK": {
        "swift_code": "BARCGB22XXX",
        "bank_name": "BARCLAYS BANK UK PLC",
        "bank_address": "1 CHURCHILL PLACE, LONDON, E14 5HP, UNITED KINGDOM",
    },
    "NL": {
        "swift_code": "ABNANL2AXXX",
        "bank_name": "ABN AMRO BANK N.V.",
        "bank_address": "GUSTAV MAHLERLAAN 10, 1082 PP AMSTERDAM, NETHERLANDS",
    },
}


def generate_tracking_code():
    """Generate a random tracking code like F28JOQ8OBWCFUYM0UX93"""
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=20))


def generate_sender_reference():
    """Generate a sender reference number"""
    return "".join(random.choices(string.digits, k=12))


def generate_chk_hash(data):
    """Generate a CHK hash for the message trailer"""
    hash_val = hashlib.sha256(data.encode()).hexdigest()[:16].upper()
    return f"{hash_val}HSBCDE{hash_val[:8]}"


def generate_barcode_image(code):
    """Generate a Code128 barcode image"""
    try:
        code128 = barcode.get_barcode_class("code128")
        rv = BytesIO()
        writer = ImageWriter()
        writer.set_options(
            {
                "module_width": 0.2,
                "module_height": 8,
                "quiet_zone": 1,
                "font_size": 0,
                "text_distance": 0,
                "write_text": False,
            }
        )
        code128(code, writer=writer).write(rv)
        rv.seek(0)
        return Image.open(rv)
    except Exception as e:
        print(f"Barcode generation error: {e}")
        return None


def format_amount(amount_str):
    """Format amount string to proper currency format"""
    # Parse amount like "ZAR 100000,00" or "EUR 100000,00"
    parts = amount_str.split()
    if len(parts) == 2:
        currency = parts[0]
        amount = parts[1]
        # Convert to proper format with currency symbol
        currency_symbols = {"EUR": "\u20ac", "GBP": "\u00a3", "USD": "$", "ZAR": "R"}
        symbol = currency_symbols.get(currency, currency + " ")
        return f"{symbol}{amount}"
    return amount_str


def get_currency_code(amount_str):
    """Extract currency code from amount string"""
    parts = amount_str.split()
    if len(parts) >= 1:
        return parts[0]
    return "USD"


class SwiftMT103CustomerCopyGenerator:
    def __init__(self, output_dir):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def generate_customer_copy(self, transaction_data):
        """Generate a SWIFT MT103 customer copy PDF for a transaction"""
        entity = transaction_data["entity"]
        account_number = transaction_data["account_number"]
        region = transaction_data["region"]
        uetr = transaction_data["uetr"]
        trn = transaction_data["trn"]
        amount_str = transaction_data["test_payment_amount"]

        # Get bank configurations
        sender = SENDER_BANKS["HSBC"]
        receiver = RECEIVER_BANKS.get(region, RECEIVER_BANKS["SA"])

        # Generate unique identifiers
        tracking_code = generate_tracking_code()
        sender_ref = generate_sender_reference()

        # Current timestamp
        now = datetime.now()
        date_str = now.strftime("%d/%m/%Y")
        time_str = now.strftime("%H:%M:%S")
        timestamp = f"{date_str} {time_str}(CET)"
        end_time = now.strftime("%H:%M:%S") + "(CET)"

        # Currency and amount
        currency = get_currency_code(amount_str)
        formatted_amount = format_amount(amount_str)

        # Generate CHK hash
        chk_data = f"{sender['swift_code']}{sender['iban']}{receiver['swift_code']}{account_number}{uetr}"
        chk_hash = generate_chk_hash(chk_data)

        # Create PDF
        safe_entity = entity.replace(" ", "_").replace("/", "_")
        filename = f"SWIFT_MT103_CustomerCopy_{safe_entity}_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        c = canvas.Canvas(filepath, pagesize=A4)
        width, height = A4

        # Set up font
        c.setFont(FONT_NAME, 8)

        y = height - 20 * mm
        line_height = 3.5 * mm
        left_margin = 15 * mm

        def draw_line(text, bold=False):
            nonlocal y
            if bold:
                c.setFont(FONT_BOLD, 8)
            else:
                c.setFont(FONT_NAME, 8)
            c.drawString(left_margin, y, text)
            y -= line_height

        def draw_separator(title=""):
            nonlocal y
            if title:
                line = f"{'-'*30}{title}{'-'*30}"
            else:
                line = "-" * 80
            draw_line(line)

        # Header
        c.setFont(FONT_NAME, 8)
        c.drawString(left_margin, y, timestamp)
        c.drawRightString(
            width - left_margin,
            y,
            f"INTERNATIONAL SWIFT ACK- {now.strftime('%Y')}-{random.randint(1000,9999)} CUSTOMER COPY",
        )
        y -= line_height

        # Instance Type and Transmission section
        draw_separator("INSTANCE TYPE AND TRANSMISSION")
        draw_line(
            f"SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER VIA BRUSSELS SWIFT SYSTEM"
        )
        draw_line(f"NOTIFICATION(TRANSMISSION)OF ORIGINAL SENT SWIFT (ACK)")
        draw_line(f"NETWORK DELIVERY STATUS: NETWORK ACK")
        draw_line(f"PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY")

        # Message input reference
        msg_ref = f"{date_str.replace('/', ' ')} 2236 {sender['swift_code']}/{sender['iban']}/SWHQBEBBXXX/{receiver['swift_code']}{account_number}/{trn.split('-')[-1]}/302025"
        draw_line(f"MESSAGE INPUT REFERENCE: {msg_ref}")

        # Message Header section
        draw_separator("MESSAGE HEADER")
        draw_line(f"SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER")

        # Generate and draw barcode
        try:
            barcode_img = generate_barcode_image(tracking_code)
            if barcode_img:
                barcode_path = f"/tmp/barcode_{safe_entity}.png"
                barcode_img.save(barcode_path)
                c.drawImage(
                    barcode_path,
                    width - 80 * mm,
                    y - 5 * mm,
                    width=50 * mm,
                    height=10 * mm,
                )
                # Draw tracking code below barcode
                c.setFont(FONT_NAME, 6)
                spaced_code = " ".join(
                    [tracking_code[i : i + 4] for i in range(0, len(tracking_code), 4)]
                )
                c.drawString(width - 75 * mm, y - 8 * mm, spaced_code)
                c.setFont(FONT_NAME, 8)
        except Exception as e:
            print(f"Barcode error: {e}")

        y -= line_height

        # Sender block
        draw_line("")
        draw_line("SENDER")
        draw_line(f"*** SWIFT CODE          : {sender['swift_code']}")
        draw_line(f"*** BANK NAME           : {sender['bank_name']}")
        draw_line(f"*** BANK ADDRESS        : {sender['bank_address']}")
        draw_line(f"*** ACCOUNT NAME        : {sender['account_name']}")
        draw_line(f"*** ACCOUNT NUMBER/IBAN : {sender['iban']}")

        draw_line("")
        draw_line("RECEIVER")
        draw_line(f"*** SWIFT CODE          : {receiver['swift_code']}")
        draw_line(f"*** BANK NAME           : {receiver['bank_name']}")
        draw_line(f"*** BANK ADDRESS        : {receiver['bank_address']}")
        draw_line(f"*** ACCOUNT NAME        : {entity}")
        draw_line(f"*** ACCOUNT NUMBER      : {account_number}")

        draw_line("")
        draw_line(f"UETR: {uetr}")

        # Message Text section
        draw_separator("MESSAGE TEXT")
        draw_line(f"*** F20: SENDER'S REFERENCE: {sender_ref}")
        draw_line(f"*** F23E:OPERATION CODE: CRED")
        draw_line(f"*** F32A:VAL DTE/CURR/INTERBANK SETTLED AMT")
        draw_line(f"        DATE: {date_str}")
        draw_line(f"        CURRENCY: {currency}")
        draw_line(f"        AMOUNT: {formatted_amount}")
        draw_line(f"*** F33B:CURRENCY/INSTRUCTED AMOUNT")
        draw_line(f"        AMOUNT: {formatted_amount}")
        draw_line(f"*** F50A:ORDERING CUSTOMER-NAME & ADDRESS")
        draw_line(f"        IBAN NUMBER: {sender['iban']}")
        draw_line(f"        APPLICANT: {sender['account_name']}")
        draw_line(f"*** F52A:ORDERING INSTITUTION/FI/")
        draw_line(f"        SWIFT CODE: {sender['swift_code']}")
        draw_line(f"        BANK NAME: {sender['bank_name']}")
        draw_line(f"        BANK ADDRESS: {sender['bank_address']}")
        draw_line(f"***F54A: RECEIVER'S CORRESPONDENT BANK DETAILS")
        draw_line(f"        NONE")
        draw_line(f"***F57A: ACCOUNT WITH INSTITUTION (BENEFICIARY'S BANK)")
        draw_line(f"        SWIFT CODE: {receiver['swift_code']}")
        draw_line(f"        BANK NAME: {receiver['bank_name']}")
        draw_line(f"        BANK ADDRESS: {receiver['bank_address']}")
        draw_line(f"*** F59A:BENEFICIARY CUSTOMER NAME & ADDRESS")
        draw_line(f"        ACCOUNT NAME: {entity}")
        draw_line(f"        ACCOUNT NUMBER: {account_number}")
        draw_line(f"*** F70: REMITTANCE INFORMATION")
        draw_line(f"        PURPOSE OF FUNDS: INVESTMENT")
        draw_line(
            f"        KOREID: KORE-TXN-{trn.split('-')[-1][:8].upper()}-{now.strftime('%H%M')}"
        )
        draw_line(f"*** F71A:DETAILS OF CHARGES")
        draw_line(f"        OUR")
        draw_line(f"*** F72: SENDER TO RECEIVER'S INFORMATION")
        draw_line(f"        //PLEASE ADVISE THE BENEFICIARY")
        draw_line(f"        //THIS TRANSFER IS VALID FOR PAYMENT UPON IDENTIFICATION")
        draw_line(
            f"        //THE DAY OF RECEIPT. THIS IRREVOCABLE CASH TRANSFER SWIFT MT103"
        )
        draw_line(f"        //CAN BE RELIED UPON FOR FULL CASH")
        draw_line(f"        //ACK/REQUEST ACKNOWLEDGMENT")
        draw_line(f"*** F77B: REGULATORY REPORTING")
        draw_line(f"        // {formatted_amount}")
        draw_line(f"        // NO MAIL OR SWIFT SERVICE")
        draw_line(f"        // LEVEL IS REQUIRED")

        draw_line("")
        draw_line(
            f"RECORD INFORMATION SWIFT ORDER IS MAC:(PAC)PEG ENC)CHK (INT)PED) (MAC)."
        )
        draw_line(f"DATE RECORDED {now.strftime('%d %B, %Y').upper()}")
        draw_line("")
        draw_line(f"FOR AND ON BEHALF OF:")
        draw_line(f"{sender['bank_name']}")
        draw_line(f"{sender['bank_address']}")

        # Message Trailer section
        draw_separator("MESSAGE TRAILER")
        draw_line(f"{{CHK: {chk_hash}}}")
        draw_line(f"PKI SIGNATURE: MAC-EQUIVALENT")
        draw_line(f"TRACKING CODE: {tracking_code}")

        # Intervention section
        draw_separator("INTERVENTION")
        draw_line(f"CREATION TIME    : {timestamp}")
        draw_line(f"APPLICATION      : SWIFT INTERFACE")
        draw_line(f"OPERATION        : SYSTEM")
        draw_line(f"END TIME         : {end_time}")

        # Text block
        text_block = (
            "TEXT{:F1:1001 : 2236 "
            + sender["swift_code"]
            + "/"
            + sender["iban"]
            + "/SWHQBEBBXXX){2}{"
            + receiver["swift_code"]
            + account_number
            + "/"
            + trn.split("-")[-1]
            + "/3025){5632:258}{103}"
        )
        draw_line(f"TEXT: {text_block[:100]}")

        # Footer section
        draw_separator("")
        draw_line(
            f"CONF DATE: {date_str}++{time_str}(CET)+++ {sender['bank_name']} ++++{random.randint(10000000000, 99999999999)}2025"
        )
        draw_line(
            f"MSG NO 459+++TITLE+++ ISO 20022 MX-103 (PACS.008) CASH TRANSFER +++LOGICAL ANSWERBACK (Y)"
        )
        draw_line(
            f"VALUE DATE/END TIME +++{date_str}+++{end_time}+++MESSAGE HAS BEEN TRANSMITTED (01)"
        )
        draw_line(f"                                    END OF MESSAGE")

        c.save()

        return {
            "entity": entity,
            "filepath": filepath,
            "filename": filename,
            "uetr": uetr,
            "trn": trn,
            "tracking_code": tracking_code,
            "amount": amount_str,
            "status": "SUCCESS",
        }


def main():
    # Load all transactions
    all_results_path = (
        REPO_ROOT
        + "/Comprehensive_Payment_Documentation_20251118_043029/all_results.json"
    )

    with open(all_results_path, "r") as f:
        transactions = json.load(f)

    print(f"Loaded {len(transactions)} transactions")

    # Create output directory
    output_dir = REPO_ROOT + "/SWIFT_MT103_Customer_Copies"
    generator = SwiftMT103CustomerCopyGenerator(output_dir)

    # Generate customer copies in parallel
    results = []
    with ThreadPoolExecutor(max_workers=40) as executor:
        futures = {
            executor.submit(generator.generate_customer_copy, txn): txn
            for txn in transactions
        }

        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
                print(f"Generated: {result['entity']} - {result['filename']}")
            except Exception as e:
                txn = futures[future]
                print(f"Error generating for {txn.get('entity', 'unknown')}: {e}")
                results.append(
                    {
                        "entity": txn.get("entity", "unknown"),
                        "status": "ERROR",
                        "error": str(e),
                    }
                )

    # Save summary
    summary_path = os.path.join(output_dir, "generation_summary.json")
    with open(summary_path, "w") as f:
        json.dump(
            {
                "generated_at": datetime.now().isoformat(),
                "total_transactions": len(transactions),
                "successful": len([r for r in results if r.get("status") == "SUCCESS"]),
                "failed": len([r for r in results if r.get("status") == "ERROR"]),
                "results": results,
            },
            f,
            indent=2,
        )

    print(f"\nGeneration complete!")
    print(f"Total: {len(transactions)}")
    print(f"Successful: {len([r for r in results if r.get('status') == 'SUCCESS'])}")
    print(f"Failed: {len([r for r in results if r.get('status') == 'ERROR'])}")
    print(f"Output directory: {output_dir}")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
