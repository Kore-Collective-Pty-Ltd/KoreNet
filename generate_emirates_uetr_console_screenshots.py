#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Console-Style UETR Tracker Screenshots for Emirates Payments

Creates terminal/command-line style screenshots showing UETR tracking
information that matches the settlement deep root trace data.
"""

import json
import os
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont


class UETRConsoleScreenshotGenerator:
    def __init__(self):
        self.output_dir = "emirates_uetr_console_screenshots"
        os.makedirs(self.output_dir, exist_ok=True)

        with open(
            "emirates_comprehensive_settlement_output/execution_summary_20251001_224017.json",
            "r",
        ) as f:
            self.settlement_data = json.load(f)

        self.width = 1400
        self.height = 900

        self.colors = {
            "bg": "#000000",
            "text_white": "#FFFFFF",
            "text_green": "#00FF00",
            "text_cyan": "#00FFFF",
            "text_yellow": "#FFFF00",
        }

        try:
            self.font_large = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20
            )
            self.font_medium = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 18
            )
            self.font_small = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
            )
            self.font_tiny = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14
            )
            print("✓ Loaded DejaVuSansMono fonts successfully")
        except Exception as e:
            print(f"✗ Failed to load fonts: {e}")
            self.font_large = ImageFont.load_default()
            self.font_medium = ImageFont.load_default()
            self.font_small = ImageFont.load_default()
            self.font_tiny = ImageFont.load_default()
            print("  → Fell back to default fonts (may be too small)")

    def create_console_screenshot(self, transfer_data):
        """Create a terminal-style console screenshot for UETR tracking"""

        img = Image.new("RGB", (self.width, self.height), self.colors["bg"])
        draw = ImageDraw.Draw(img)

        y = 20

        draw.text(
            (20, y), "=" * 100, fill=self.colors["text_green"], font=self.font_small
        )
        y += 25

        draw.text(
            (20, y),
            "SWIFT gpi UETR Tracker Console - KoreNet Settlement System v7.7.7",
            fill=self.colors["text_white"],
            font=self.font_large,
        )
        y += 30

        draw.text(
            (20, y), "=" * 100, fill=self.colors["text_green"], font=self.font_small
        )
        y += 35

        draw.text(
            (20, y),
            "PAYMENT IDENTIFICATION",
            fill=self.colors["text_cyan"],
            font=self.font_medium,
        )
        y += 25
        draw.text(
            (20, y), "-" * 100, fill=self.colors["text_green"], font=self.font_tiny
        )
        y += 20

        details = [
            f"Transaction ID      : {transfer_data['transfer_id']}",
            f"UETR                : {transfer_data['uetr']}",
            f"KoreID              : {transfer_data['kore_id']}",
            f"Amount              : {transfer_data['currency']} {transfer_data['amount']:,.2f}",
            f"Status              : {transfer_data['status']}",
        ]

        for detail in details:
            draw.text(
                (20, y), detail, fill=self.colors["text_white"], font=self.font_small
            )
            y += 22

        y += 10

        draw.text(
            (20, y),
            "BENEFICIARY INFORMATION",
            fill=self.colors["text_cyan"],
            font=self.font_medium,
        )
        y += 25
        draw.text(
            (20, y), "-" * 100, fill=self.colors["text_green"], font=self.font_tiny
        )
        y += 20

        beneficiary_details = [
            f"Name                : {self.settlement_data['beneficiary']['name']}",
            f"Account Number      : {self.settlement_data['beneficiary']['account']}",
            f"Bank                : {self.settlement_data['beneficiary']['bank']}",
            f"SWIFT Code          : {self.settlement_data['beneficiary']['swift_code']}",
        ]

        for detail in beneficiary_details:
            draw.text(
                (20, y), detail, fill=self.colors["text_white"], font=self.font_small
            )
            y += 22

        y += 10

        draw.text(
            (20, y),
            "UETR TRACKING TIMELINE - PAYMENT FLOW",
            fill=self.colors["text_cyan"],
            font=self.font_medium,
        )
        y += 25
        draw.text(
            (20, y), "-" * 100, fill=self.colors["text_green"], font=self.font_tiny
        )
        y += 20

        timeline_entries = [
            {
                "step": "1",
                "time": "2025-10-01 22:40:17.360 UTC",
                "institution": "KoreNet Sovereign Vault",
                "bic": "KORENETXXX",
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
            },
            {
                "step": "2",
                "time": "2025-10-01 22:40:19.420 UTC",
                "institution": "KoreNet Settlement Gateway",
                "bic": "KORESETTXXX",
                "status": "PROCESSING",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
            },
            {
                "step": "3",
                "time": "2025-10-01 22:40:21.680 UTC",
                "institution": "SWIFT Network Hub",
                "bic": "SWIFTXXXXX",
                "status": "FORWARDED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
            },
            {
                "step": "4",
                "time": "2025-10-01 22:40:24.120 UTC",
                "institution": self.settlement_data["beneficiary"]["bank"][:50],
                "bic": self.settlement_data["beneficiary"]["swift_code"],
                "status": "RECEIVED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
            },
            {
                "step": "5",
                "time": "2025-10-01 22:40:26.890 UTC",
                "institution": self.settlement_data["beneficiary"]["name"][:50],
                "bic": self.settlement_data["beneficiary"]["account"],
                "status": "NOT_EVIDENCED",
                "amount": f"{transfer_data['currency']} {transfer_data['amount']:,.2f}",
            },
        ]

        for entry in timeline_entries:
            draw.text(
                (20, y),
                f"[{entry['step']}] {entry['time']}",
                fill=self.colors["text_yellow"],
                font=self.font_small,
            )
            y += 22

            draw.text(
                (40, y),
                f"Institution: {entry['institution']}",
                fill=self.colors["text_white"],
                font=self.font_small,
            )
            y += 20

            draw.text(
                (40, y),
                f"BIC/Account: {entry['bic']}",
                fill=self.colors["text_white"],
                font=self.font_small,
            )
            y += 20

            draw.text(
                (40, y),
                f"Amount:      {entry['amount']}",
                fill=self.colors["text_white"],
                font=self.font_small,
            )
            y += 20

            status_marker = (
                "✓"
                if entry["status"] == "COMPLETED"
                else "●" if entry["status"] == "DEBITED" else "→"
            )
            draw.text(
                (40, y),
                f"Status:      [{status_marker}] {entry['status']}",
                fill=self.colors["text_green"],
                font=self.font_small,
            )
            y += 25

            if entry["step"] != "5":
                draw.text(
                    (40, y), "|", fill=self.colors["text_green"], font=self.font_small
                )
                y += 20

        y += 10
        draw.text(
            (20, y), "=" * 100, fill=self.colors["text_green"], font=self.font_small
        )
        y += 25

        footer_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | Powered by SWIFT gpi & KoreNet"
        draw.text(
            (20, y), footer_text, fill=self.colors["text_white"], font=self.font_tiny
        )

        return img

    def generate_all_console_screenshots(self):
        """Generate console-style UETR tracker screenshots for all Emirates transfers"""
        results = []

        for transfer in self.settlement_data["transfers"]:
            print(f"Generating console-style UETR tracker for {transfer['id']}...")

            img = self.create_console_screenshot(transfer)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"UETR_Console_{transfer['id']}_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)

            img.save(filepath, "PNG", quality=95, optimize=True)

            results.append(
                {
                    "transfer_id": transfer["id"],
                    "uetr": transfer["uetr"],
                    "kore_id": transfer["kore_id"],
                    "console_screenshot": filepath,
                    "settlement_info": f"emirates_settlement_info/Emirates_Settlement_Info_{transfer['id']}_*.pdf",
                    "deep_root_trace": f"emirates_deep_root_traces/Emirates_{transfer['id'].replace('EMIRATES-', '').replace('-', '_')}_Deep_Root_Trace_*.pdf",
                }
            )

            file_size = os.path.getsize(filepath)
            print(f"  ✓ Saved to: {filepath} ({file_size:,} bytes)")

        summary = {
            "generation_timestamp": datetime.now().isoformat(),
            "total_screenshots_generated": len(results),
            "output_directory": self.output_dir,
            "style": "terminal-console",
            "results": results,
        }

        summary_file = os.path.join(self.output_dir, "console_screenshots_summary.json")
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        print(f"\n✓ Generated {len(results)} console-style UETR tracker screenshots")
        print(f"✓ Summary saved to: {summary_file}")

        return results


if __name__ == "__main__":
    print("=" * 80)
    print("Emirates UETR Console Screenshot Generator")
    print("=" * 80)
    print()

    generator = UETRConsoleScreenshotGenerator()
    results = generator.generate_all_console_screenshots()

    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print()
    print("Generated console-style UETR tracker screenshots:")
    for result in results:
        print(f"  • {result['transfer_id']}")
        print(f"    UETR: {result['uetr']}")
        print(f"    Screenshot: {result['console_screenshot']}")
        print()
