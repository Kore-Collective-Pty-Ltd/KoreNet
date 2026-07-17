#!/usr/bin/env python3
"""
Generate GPI Tracker Dashboard Screenshot
Creates visual representation of all tracked transfers
"""

import json
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime


def create_gpi_dashboard_image():
    """Generate dashboard image"""
    with open("gpi_tracker_dashboard_20251019_055948.json", "r") as f:
        gpi_data = json.load(f)

    width = 1920
    height = 2400

    img = Image.new("RGB", (width, height), color="#ffffff")
    draw = ImageDraw.Draw(img)

    try:
        title_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48
        )
        heading_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32
        )
        subheading_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24
        )
        normal_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18
        )
        small_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14
        )
    except:
        title_font = ImageFont.load_default()
        heading_font = ImageFont.load_default()
        subheading_font = ImageFont.load_default()
        normal_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    header_bg = "#1a365d"
    section_bg = "#e2e8f0"
    text_color = "#2d3748"
    accent_color = "#2c5282"
    success_color = "#38a169"
    warning_color = "#d69e2e"

    draw.rectangle([(0, 0), (width, 120)], fill=header_bg)
    draw.text(
        (width // 2, 30),
        "GPI TRACKER DASHBOARD",
        font=title_font,
        fill="#ffffff",
        anchor="mt",
    )
    draw.text(
        (width // 2, 80),
        "Global Payments Innovation - Real-time Transfer Monitoring",
        font=normal_font,
        fill="#cbd5e0",
        anchor="mt",
    )

    y_pos = 150

    draw.rectangle(
        [(40, y_pos), (width - 40, y_pos + 200)],
        fill=section_bg,
        outline=accent_color,
        width=3,
    )
    draw.text(
        (60, y_pos + 20), "TRANSFER SUMMARY", font=heading_font, fill=accent_color
    )

    summary_items = [
        f"Total Transfers: {gpi_data['total_transfers']}",
        f"Total Value: $50M USD + R150K ZAR + 2,500 BTC",
        f"ITT SWIFT: {gpi_data['transfer_breakdown']['itt_swift']} | ITT KoreNow: {gpi_data['transfer_breakdown']['itt_korenow']} | ITT E2E: {gpi_data['transfer_breakdown']['itt_e2e']}",
        f"Bitcoin Mainnet: {gpi_data['transfer_breakdown']['bitcoin_mainnet']} transfers",
        f"Generated: {gpi_data['generated_at']}",
    ]

    for i, item in enumerate(summary_items):
        draw.text((80, y_pos + 70 + i * 25), item, font=normal_font, fill=text_color)

    y_pos += 230

    draw.rectangle([(40, y_pos), (width - 40, y_pos + 50)], fill=accent_color)
    draw.text((60, y_pos + 15), "ITT TRANSFERS (4)", font=heading_font, fill="#ffffff")

    y_pos += 70

    itt_transfers = [t for t in gpi_data["transfers"] if "ITT" in t["transfer_type"]]

    for idx, transfer in enumerate(itt_transfers):
        box_height = 140
        draw.rectangle(
            [(60, y_pos), (width - 60, y_pos + box_height)],
            fill="#f7fafc",
            outline=accent_color,
            width=2,
        )

        draw.text(
            (80, y_pos + 10),
            f"Transfer {idx+1}: {transfer['transfer_id']}",
            font=subheading_font,
            fill=accent_color,
        )

        details = [
            f"Type: {transfer['transfer_type']} | Amount: {transfer['amount']}",
            f"From: {transfer['sender']} → To: {transfer['recipient']}",
            f"Status: {transfer['status']} | Expected: {transfer['expected_completion'][:10]}",
        ]

        for i, detail in enumerate(details):
            draw.text(
                (80, y_pos + 45 + i * 25), detail, font=normal_font, fill=text_color
            )

        status_color = (
            success_color if transfer["status"] == "BROADCAST" else warning_color
        )
        draw.ellipse(
            [(width - 120, y_pos + 50), (width - 90, y_pos + 80)], fill=status_color
        )

        y_pos += box_height + 20

    draw.rectangle([(40, y_pos), (width - 40, y_pos + 50)], fill="#f59e0b")
    draw.text(
        (60, y_pos + 15),
        "BITCOIN MAINNET TRANSFERS (4)",
        font=heading_font,
        fill="#ffffff",
    )

    y_pos += 70

    btc_transfers = [
        t for t in gpi_data["transfers"] if "BITCOIN" in t["transfer_type"]
    ]

    for idx, transfer in enumerate(btc_transfers):
        box_height = 160
        draw.rectangle(
            [(60, y_pos), (width - 60, y_pos + box_height)],
            fill="#fffbeb",
            outline="#f59e0b",
            width=2,
        )

        draw.text(
            (80, y_pos + 10),
            f"BTC Transfer {idx+1}: {transfer['transfer_id']}",
            font=subheading_font,
            fill="#f59e0b",
        )

        details = [
            f"Amount: {transfer['amount']}",
            f"From: {transfer['sender']} → To: {transfer['recipient']}",
            f"TX: {transfer['blockchain_txid'][:32]}...",
            f"Status: {transfer['status']} | Confirmations: {transfer['confirmations']}",
        ]

        for i, detail in enumerate(details):
            draw.text(
                (80, y_pos + 45 + i * 22), detail, font=small_font, fill=text_color
            )

        draw.ellipse(
            [(width - 120, y_pos + 60), (width - 90, y_pos + 90)], fill=success_color
        )

        y_pos += box_height + 20

    draw.rectangle([(0, height - 80), (width, height)], fill=header_bg)
    draw.text(
        (width // 2, height - 55),
        "Kore Collective Pty Ltd | Registration: 2020/118214/07",
        font=normal_font,
        fill="#ffffff",
        anchor="mt",
    )
    draw.text(
        (width // 2, height - 30),
        f"Dashboard ID: {gpi_data['gpi_tracker_id']}",
        font=small_font,
        fill="#cbd5e0",
        anchor="mt",
    )

    filename = "GPI_TRACKER_DASHBOARD_SCREENSHOT.png"
    img.save(filename, "PNG")

    print(f"✅ Screenshot generated: {filename}")
    return filename


if __name__ == "__main__":
    screenshot_file = create_gpi_dashboard_image()
    print(f"📸 Screenshot Location: /home/ubuntu/repos/KoreNet/{screenshot_file}")
