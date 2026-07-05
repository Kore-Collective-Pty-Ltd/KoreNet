#!/usr/bin/env python3
"""
Update ITT Dashboard with All Transfers
Includes JPMorgan Chase, Media Law Group, Wells Fargo, Emirates, and Barclays
"""

import json
import sys
import os
import glob

sys.path.insert(0, "/home/ubuntu/repos/KoreNet")
from itt_dashboard_integration import ITTDashboard


def main():
    """Update ITT dashboard with all transfers"""

    print("\n" + "=" * 80)
    print("📊 UPDATING ITT DASHBOARD WITH ALL TRANSFERS")
    print("=" * 80)
    print()

    dashboard = ITTDashboard()

    transfer_files = []

    for pattern in ["*USD*.json", "*GBP*.json", "*BANK*.json"]:
        files = glob.glob(pattern)
        for f in files:
            if "ITT_REPORTING_PACK" not in f and "gpi_tracker" not in f:
                transfer_files.append(f)

    transfer_files = list(set(transfer_files))

    print(f"📋 Found {len(transfer_files)} transfer files")
    print()

    registered_count = 0

    for transfer_file in sorted(transfer_files):
        try:
            with open(transfer_file, "r") as f:
                transfer_data = json.load(f)

            if "transferExecution" in transfer_data and "ittMetadata" in transfer_data:
                transfer_id = transfer_data.get("transferExecution", {}).get(
                    "transferId", "UNKNOWN"
                )
                amount = transfer_data.get("transferExecution", {}).get("amount", 0)
                currency = transfer_data.get("transferExecution", {}).get(
                    "currency", "USD"
                )

                print(f"   ✅ Registering: {transfer_id} ({amount:,.0f} {currency})")

                dashboard.register_transfer(transfer_data)
                registered_count += 1

        except Exception as e:
            print(f"   ⚠️  Skipping {transfer_file}: {e}")

    print()
    print(f"📊 Registered {registered_count} transfers in dashboard")
    print()

    print("🎨 Generating dashboard HTML...")
    dashboard_html = dashboard.generate_dashboard_html()

    with open("itt_dashboard.html", "w") as f:
        f.write(dashboard_html)

    print("   ✅ Dashboard saved: itt_dashboard.html")
    print()

    metrics = dashboard.get_dashboard_metrics()
    print("=" * 80)
    print("📊 ITT DASHBOARD METRICS")
    print("=" * 80)
    print(f"Total Transfers: {metrics.total_transfers}")
    print(f"Total Volume: ${metrics.total_volume_usd:,.2f} USD")
    print(f"Active Transfers: {metrics.active_transfers}")
    print(f"Validation Success Rate: {metrics.validation_success_rate:.1f}%")
    print(f"Escrow Active: {metrics.escrow_active_count}")
    print(f"Blockchain Confirmations (Avg): {metrics.blockchain_confirmations_avg}")
    print(f"SWIFT Success Rate: {metrics.swift_transmission_success_rate:.1f}%")
    print("=" * 80)
    print()
    print("✅ ITT DASHBOARD UPDATED SUCCESSFULLY!")
    print()


if __name__ == "__main__":
    main()
