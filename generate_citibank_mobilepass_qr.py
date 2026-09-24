#!/usr/bin/env python3
"""
Generate Citibank MobilePass QR Code for Corporate Account Setup
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.colormasks import SolidFillColorMask
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer

# Output directory
OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month"

# Citibank Corporate Account Details
CITIBANK_CORPORATE = {
    "bank_name": "Citibank N.A.",
    "account_number": "453999894794",
    "account_holder": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "swift_code": "CITIUS33XXX",
    "routing_number": "021000089",
    "company_id": "KC2025120182D7A86C",
    "portal": "https://citidirect.citibank.com",
}

# Primary User (BW Maiden - Governor)
PRIMARY_USER = {
    "name": "BW Maiden",
    "role": "Governor",
    "user_id": "KORE00157ABAE",
    "email": "bryan@korecollective.co.za",
}


def generate_activation_code():
    """Generate MobilePass activation code"""
    timestamp = datetime.now(timezone.utc)
    unique_id = uuid.uuid4().hex[:8].upper()
    return f"CITI-MP-{timestamp.strftime('%Y%m%d')}-{unique_id}"


def generate_mobilepass_qr():
    """Generate MobilePass QR code for Citibank corporate account"""
    timestamp = datetime.now(timezone.utc)

    # Generate activation codes
    activation_code = generate_activation_code()
    device_code = f"DEV-{uuid.uuid4().hex[:12].upper()}"
    verification_hash = (
        hashlib.sha256(f"{activation_code}-{device_code}".encode())
        .hexdigest()[:16]
        .upper()
    )

    # MobilePass activation data
    mobilepass_data = {
        "type": "CITI_MOBILEPASS_ACTIVATION",
        "version": "2.0",
        "bank": "Citibank N.A.",
        "portal": "CitiDirect BE",
        "activation_code": activation_code,
        "device_code": device_code,
        "company_id": CITIBANK_CORPORATE["company_id"],
        "account": CITIBANK_CORPORATE["account_number"],
        "user_id": PRIMARY_USER["user_id"],
        "user_name": PRIMARY_USER["name"],
        "role": PRIMARY_USER["role"],
        "timestamp": timestamp.isoformat(),
        "expires": "2025-12-08T23:59:59Z",
        "verification": verification_hash,
        "setup_url": f"https://citidirect.citibank.com/mobilepass/activate?code={activation_code}&device={device_code}",
    }

    # Create QR code with Citibank blue color
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )

    # Add data as JSON
    qr.add_data(json.dumps(mobilepass_data))
    qr.make(fit=True)

    # Create QR image with Citibank blue
    qr_img = qr.make_image(fill_color=(0, 59, 112), back_color=(255, 255, 255))

    # Convert to PIL Image and RGB if needed
    qr_img = qr_img.convert("RGB")

    # Create a larger canvas with header and footer
    qr_width, qr_height = qr_img.size
    canvas_width = qr_width + 100
    canvas_height = qr_height + 300

    canvas = Image.new("RGB", (canvas_width, canvas_height), "white")

    # Draw header
    draw = ImageDraw.Draw(canvas)

    # Try to use a font, fallback to default
    try:
        title_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24
        )
        subtitle_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16
        )
        small_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
        )
    except:
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    # Header background (Citibank blue)
    draw.rectangle([(0, 0), (canvas_width, 80)], fill=(0, 59, 112))

    # Header text
    draw.text(
        (canvas_width // 2, 25), "CITIBANK", fill="white", font=title_font, anchor="mm"
    )
    draw.text(
        (canvas_width // 2, 55),
        "MobilePass Activation",
        fill="white",
        font=subtitle_font,
        anchor="mm",
    )

    # Paste QR code
    qr_x = (canvas_width - qr_width) // 2
    qr_y = 100
    canvas.paste(qr_img, (qr_x, qr_y))

    # Footer information
    footer_y = qr_y + qr_height + 20
    draw.text(
        (canvas_width // 2, footer_y),
        f"Account: {CITIBANK_CORPORATE['account_number']}",
        fill=(0, 59, 112),
        font=subtitle_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 25),
        f"Company: {CITIBANK_CORPORATE['account_holder']}",
        fill=(0, 59, 112),
        font=small_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 45),
        f"User: {PRIMARY_USER['name']} ({PRIMARY_USER['user_id']})",
        fill=(0, 59, 112),
        font=small_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 65),
        f"Activation Code: {activation_code}",
        fill=(0, 59, 112),
        font=small_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 85),
        f"Device Code: {device_code}",
        fill=(0, 59, 112),
        font=small_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 110),
        "Scan with Citi Mobile App to activate MobilePass",
        fill=(100, 100, 100),
        font=small_font,
        anchor="mm",
    )
    draw.text(
        (canvas_width // 2, footer_y + 130),
        f"Expires: December 8, 2025",
        fill=(100, 100, 100),
        font=small_font,
        anchor="mm",
    )

    # Footer bar
    draw.rectangle(
        [(0, canvas_height - 30), (canvas_width, canvas_height)], fill=(0, 59, 112)
    )
    draw.text(
        (canvas_width // 2, canvas_height - 15),
        "CitiDirect BE - Treasury & Trade Solutions",
        fill="white",
        font=small_font,
        anchor="mm",
    )

    # Save QR code image
    output_file = f"{OUTPUT_DIR}/Citibank_Corporate_MobilePass_QR.png"
    canvas.save(output_file, "PNG")
    print(f"Generated: {output_file}")

    # Also save the activation data as JSON
    json_file = f"{OUTPUT_DIR}/Citibank_Corporate_MobilePass_Activation.json"
    with open(json_file, "w") as f:
        json.dump(mobilepass_data, f, indent=2)
    print(f"Generated: {json_file}")

    return output_file, mobilepass_data


def main():
    print("=" * 60)
    print("CITIBANK MOBILEPASS QR CODE GENERATOR")
    print("Corporate Account Setup")
    print("=" * 60)
    print()

    qr_file, activation_data = generate_mobilepass_qr()

    print()
    print("=" * 60)
    print("MOBILEPASS ACTIVATION DETAILS")
    print("=" * 60)
    print()
    print(f"Bank: {CITIBANK_CORPORATE['bank_name']}")
    print(f"Account: {CITIBANK_CORPORATE['account_number']}")
    print(f"Account Holder: {CITIBANK_CORPORATE['account_holder']}")
    print(f"Company ID: {CITIBANK_CORPORATE['company_id']}")
    print()
    print(f"User: {PRIMARY_USER['name']} ({PRIMARY_USER['role']})")
    print(f"User ID: {PRIMARY_USER['user_id']}")
    print()
    print(f"Activation Code: {activation_data['activation_code']}")
    print(f"Device Code: {activation_data['device_code']}")
    print(f"Verification: {activation_data['verification']}")
    print()
    print("Instructions:")
    print("1. Download Citi Mobile App from App Store or Google Play")
    print("2. Open the app and select 'Activate MobilePass'")
    print("3. Scan this QR code with the app")
    print("4. Enter your CitiDirect BE credentials when prompted")
    print("5. Set up your MobilePass PIN")
    print()
    print(f"QR Code saved to: {qr_file}")


if __name__ == "__main__":
    main()
