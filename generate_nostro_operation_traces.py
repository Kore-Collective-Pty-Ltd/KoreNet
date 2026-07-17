#!/usr/bin/env python3
"""
Nostro Operations Comprehensive Trace Generator
Generate traces for 10B ZAR verification and 1B USD drawdown operations
"""

import subprocess
import sys
import datetime
from pathlib import Path


def generate_nostro_verification_trace():
    """Generate trace for 10B ZAR nostro verification"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    reference = f"NOSTRO-VERIFY-10B-ZAR-{timestamp}"

    cmd = [
        sys.executable,
        "generate_advanced_traces.py",
        "--reference",
        reference,
        "--amount",
        "10000000000.00",
        "--currency",
        "ZAR",
        "--ordering-institution",
        "IVESZAJJ",
        "--swift",
        "IVESZAJJ",
        "--funds-source",
        "Investec Nostro Account 50023258486",
        "--purpose",
        "10B ZAR BALANCE VERIFICATION - MARJORIE MARY BINGHAM",
        "--mode",
        "hummingbird",
        "--level",
        "4",
        "--outdir",
        "payment_confirmations",
    ]

    print("🔍 Generating 10B ZAR Nostro Verification Trace...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print("✅ Nostro verification trace generated successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error generating verification trace: {e}")
        return False


def generate_usd_drawdown_trace():
    """Generate trace for 1B USD drawdown"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    reference = f"USD-DRAWDOWN-1B-{timestamp}"

    cmd = [
        sys.executable,
        "generate_advanced_traces.py",
        "--reference",
        reference,
        "--amount",
        "1000000000.00",
        "--currency",
        "USD",
        "--ordering-institution",
        "KORE-KCSA-EUR500B",
        "--swift",
        "IVESZAJJ",
        "--funds-source",
        "KORE-KCSA-EUR500B Sovereign Vault",
        "--purpose",
        "1B USD T+0 DRAWDOWN - INVESTEC NOSTRO 50023258486",
        "--mode",
        "combined",
        "--level",
        "4",
        "--deep-ledger",
        "--outdir",
        "payment_confirmations",
    ]

    print("💰 Generating 1B USD Drawdown Trace...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print("✅ USD drawdown trace generated successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error generating drawdown trace: {e}")
        return False


def main():
    print("📋 Nostro Operations Trace Generation")
    print("=" * 50)

    verification_success = generate_nostro_verification_trace()
    drawdown_success = generate_usd_drawdown_trace()

    if verification_success and drawdown_success:
        print("\n🎉 ALL NOSTRO OPERATION TRACES GENERATED!")
        print("📁 Check 'payment_confirmations' directory for trace files")
    else:
        print("\n⚠️ Some trace generation failed. Check error messages above.")


if __name__ == "__main__":
    main()
