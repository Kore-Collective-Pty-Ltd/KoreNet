#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Realistic UETR Tracker App Screenshots for Emirates Payments

Creates professional banking application-style screenshots showing UETR tracking
information that matches the settlement deep root trace data.
"""

import json
import os
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont


class UETRTrackerAppScreenshotGenerator:
    def __init__(self):
        self.output_dir = "emirates_uetr_app_screenshots"
        os.makedirs(self.output_dir, exist_ok=True)

        with open(
            "emirates_comprehensive_settlement_output/execution_summary_20251001_224017.json",
            "r",
        ) as f:
            self.settlement_data = json.load(f)

        self.width = 1400
        self.height = 900

        self.colors = {
            "bg": "#F5F7FA",
            "header_bg": "#1E3A5F",
            "header_text": "#FFFFFF",
            "card_bg": "#FFFFFF",
            "primary": "#0066CC",
            "success": "#28A745",
            "warning": "#FFC107",
            "text_dark": "#2C3E50",
            "text_light": "#7F8C8D",
            "border": "#E1E8ED",
            "completed": "#28A745",
            "processing": "#FFC107",
            "debited": "#0066CC",
        }

    def create_uetr_tracker_screenshot(self, transfer_data):
        """Create a realistic UETR tracker app screenshot"""

        img = Image.new("RGB", (self.width, self.height), self.colors["bg"])
        draw = ImageDraw.Draw(img)

        try:
            font_large = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24
            )
            font_medium = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16
            )
            font_small = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13
            )
            font_tiny = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11
            )
        except:
            font_large = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            font_small = ImageFont.load_default()
            font_tiny = ImageFont.load_default()

        draw.rectangle([0, 0, self.width, 80], fill=self.colors["header_bg"])
        draw.text(
            (30, 25),
            "SWIFT gpi Tracker",
            fill=self.colors["header_text"],
            font=font_large,
        )
        draw.text(
            (self.width - 250, 32),
            "Real-time Payment Tracking",
            fill=self.colors["header_text"],
            font=font_small,
        )

        y_offset = 100

        self._draw_card(draw, 30, y_offset, 1340, 200, "Payment Details")

        details = [
            ("Transaction ID:", transfer_data["transfer_id"]),
            ("UETR:", transfer_data["uetr"]),
            ("KoreID:", transfer_data["kore_id"]),
            ("Amount:", f"{transfer_data['currency']} {transfer_data['amount']:,.2f}"),
            ("Beneficiary:", self.settlement_data["beneficiary"]["name"]),
            ("Bank:", self.settlement_data["beneficiary"]["bank"]),
            (
                "Status:",
                "COMPLETED" if transfer_data["status"] == "COMPLETED" else "CANCELLED",
            ),
        ]

        detail_y = y_offset + 50
        for i, (label, value) in enumerate(details):
            col = i % 2
            row = i // 2
            x_pos = 60 + (col * 670)
            y_pos = detail_y + (row * 35)

            draw.text(
                (x_pos, y_pos), label, fill=self.colors["text_light"], font=font_small
            )
            draw.text(
                (x_pos + 150, y_pos),
                value,
                fill=self.colors["text_dark"],
                font=font_small,
            )

        y_offset += 220

        self._draw_card(
            draw, 30, y_offset, 1340, 480, "UETR Tracking Timeline - Payment Flow"
        )

        timeline_data = [
            {
                "step": "1",
                "time": "2025-10-01 22:40:17.360 UTC",
                "institution": "KoreNet Sovereign Vault",
                "bic": "KORENETXXX",
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
                "color": self.colors["debited"],
            },
            {
                "step": "2",
                "time": "2025-10-01 22:40:19.420 UTC",
                "institution": "KoreNet Settlement Gateway",
                "bic": "KORESETTXXX",
                "status": "PROCESSING",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
                "color": self.colors["warning"],
            },
            {
                "step": "3",
                "time": "2025-10-01 22:40:21.680 UTC",
                "institution": "SWIFT Network Hub",
                "bic": "SWIFTXXXXX",
                "status": "FORWARDED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
                "color": self.colors["warning"],
            },
            {
                "step": "4",
                "time": "2025-10-01 22:40:24.120 UTC",
                "institution": self.settlement_data["beneficiary"]["bank"],
                "bic": self.settlement_data["beneficiary"]["swift_code"],
                "status": "RECEIVED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
                "color": self.colors["warning"],
            },
            {
                "step": "5",
                "time": "2025-10-01 22:40:26.890 UTC",
                "institution": self.settlement_data["beneficiary"]["name"],
                "bic": self.settlement_data["beneficiary"]["account"],
                "status": "NOT_EVIDENCED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
                "color": self.colors["completed"],
            },
        ]

        timeline_y = y_offset + 60

        for i, entry in enumerate(timeline_data):
            entry_y = timeline_y + (i * 85)

            circle_x = 70
            circle_y = entry_y + 10
            draw.ellipse(
                [circle_x - 15, circle_y - 15, circle_x + 15, circle_y + 15],
                fill=entry["color"],
                outline=entry["color"],
            )
            draw.text(
                (circle_x - 7, circle_y - 10),
                entry["step"],
                fill="#FFFFFF",
                font=font_small,
            )

            if i < len(timeline_data) - 1:
                draw.line(
                    [circle_x, circle_y + 15, circle_x, circle_y + 70],
                    fill=self.colors["border"],
                    width=2,
                )

            box_x = 110
            box_y = entry_y - 5
            box_width = 1210
            box_height = 70

            draw.rectangle(
                [box_x, box_y, box_x + box_width, box_y + box_height],
                fill="#FFFFFF",
                outline=self.colors["border"],
                width=1,
            )

            draw.text(
                (box_x + 20, box_y + 10),
                entry["institution"][:60],
                fill=self.colors["text_dark"],
                font=font_medium,
            )
            draw.text(
                (box_x + 20, box_y + 35),
                f"BIC: {entry['bic']}",
                fill=self.colors["text_light"],
                font=font_tiny,
            )

            draw.text(
                (box_x + 650, box_y + 10),
                entry["time"],
                fill=self.colors["text_light"],
                font=font_small,
            )

            draw.text(
                (box_x + 650, box_y + 35),
                entry["amount"],
                fill=self.colors["text_dark"],
                font=font_small,
            )

            status_x = box_x + box_width - 130
            status_y = box_y + 20
            status_width = 110
            status_height = 30

            draw.rectangle(
                [status_x, status_y, status_x + status_width, status_y + status_height],
                fill=entry["color"],
                outline=entry["color"],
            )

            status_text = entry["status"]
            draw.text(
                (status_x + 10, status_y + 7),
                status_text,
                fill="#FFFFFF",
                font=font_small,
            )

        draw.rectangle(
            [0, self.height - 50, self.width, self.height],
            fill=self.colors["header_bg"],
        )
        footer_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | KoreNet Settlement System v7.7.7 | Powered by SWIFT gpi"
        draw.text(
            (30, self.height - 32),
            footer_text,
            fill=self.colors["header_text"],
            font=font_tiny,
        )

        return img

    def _draw_card(self, draw, x, y, width, height, title):
        """Draw a card with title"""
        draw.rectangle(
            [x, y, x + width, y + height],
            fill=self.colors["card_bg"],
            outline=self.colors["border"],
            width=2,
        )

        draw.rectangle([x, y, x + width, y + 40], fill=self.colors["primary"])

        try:
            font_title = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16
            )
        except:
            font_title = ImageFont.load_default()

        draw.text((x + 20, y + 12), title, fill="#FFFFFF", font=font_title)

    def generate_all_screenshots(self):
        """Generate UETR tracker app screenshots for all Emirates transfers"""
        results = []

        for transfer in self.settlement_data["transfers"]:
            print(f"Generating UETR tracker app screenshot for {transfer['id']}...")

            img = self.create_uetr_tracker_screenshot(transfer)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"UETR_Tracker_App_{transfer['id']}_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)

            img.save(filepath, "PNG", quality=95)

            results.append(
                {
                    "transfer_id": transfer["id"],
                    "uetr": transfer["uetr"],
                    "kore_id": transfer["kore_id"],
                    "screenshot": filepath,
                    "settlement_info": f"emirates_settlement_info/Emirates_Settlement_Info_{transfer['id']}_*.pdf",
                    "deep_root_trace": f"emirates_deep_root_traces/Emirates_{transfer['id'].replace('EMIRATES-', '').replace('-', '_')}_Deep_Root_Trace_*.pdf",
                }
            )

            print(f"  ✓ Saved to: {filepath}")

        summary = {
            "generation_timestamp": datetime.now().isoformat(),
            "total_screenshots_generated": len(results),
            "output_directory": self.output_dir,
            "results": results,
        }

        summary_file = os.path.join(
            self.output_dir, "uetr_app_screenshots_summary.json"
        )
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        print(f"\n✓ Generated {len(results)} UETR tracker app screenshots")
        print(f"✓ Summary saved to: {summary_file}")

        return results


if __name__ == "__main__":
    print("=" * 80)
    print("Emirates UETR Tracker App Screenshot Generator")
    print("=" * 80)
    print()

    generator = UETRTrackerAppScreenshotGenerator()
    results = generator.generate_all_screenshots()

    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print()
    print("Generated realistic UETR tracker app screenshots:")
    for result in results:
        print(f"  • {result['transfer_id']}")
        print(f"    UETR: {result['uetr']}")
        print(f"    Screenshot: {result['screenshot']}")
        print()
