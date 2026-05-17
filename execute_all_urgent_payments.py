#!/usr/bin/env python3
"""
Execute all urgent payments: Williams Hunt 8.5M ZAR, ABSA 2M ZAR, and generate BPER 250K EUR trace
Comprehensive execution script for urgent financial operations
"""

import json
import os
import subprocess
import sys
from datetime import datetime

import requests


def execute_williams_hunt_payment():
    """Execute urgent Williams Hunt 8.5M ZAR payment"""
    print("🚨 EXECUTING WILLIAMS HUNT 8.5M ZAR URGENT PAYMENT")
    print("=" * 60)

    api_url = "https://api.korenet.cloud/api/transfer/pay-williams-hunt-8500000-zar"
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

    if not token:
        print("❌ KORENET_PROD_TOKEN not found in environment variables")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "urgent-payment/v1.0",
    }

    try:
        response = requests.post(api_url, headers=headers, timeout=30)

        if response.status_code == 200:
            result = response.json()
            print("✅ WILLIAMS HUNT PAYMENT EXECUTED SUCCESSFULLY!")
            print(f"   Transfer ID: {result.get('TransferId', 'N/A')}")
            print(f"   Status: {result.get('Status', 'N/A')}")
            print(
                f"   Amount: {result.get('Currency', 'ZAR')} {result.get('Amount', 0):,.2f}"
            )
            print(f"   MT103 Reference: {result.get('MT103Reference', 'N/A')}")
            return True
        else:
            print(f"❌ WILLIAMS HUNT PAYMENT FAILED: HTTP {response.status_code}")
            print(f"   Error: {response.text}")
            return False

    except Exception as e:
        print(f"❌ WILLIAMS HUNT PAYMENT ERROR: {str(e)}")
        return False


def execute_absa_payment():
    """Execute ABSA 2M ZAR payment"""
    print("\n🏦 EXECUTING ABSA 2M ZAR URGENT PAYMENT")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "execute_urgent_2m_zar_absa_payment.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ ABSA 2M ZAR PAYMENT EXECUTED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ ABSA PAYMENT FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ ABSA PAYMENT ERROR: {str(e)}")
        return False


def generate_bper_trace():
    """Generate BPER 250K EUR deep trace"""
    print("\n🇮🇹 GENERATING BPER 250K EUR DEEP TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "generate_bper_payment_ledger_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ BPER 250K EUR TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ BPER TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ BPER TRACE ERROR: {str(e)}")
        return False


def generate_absa_deep_trace():
    """Generate ABSA 2M ZAR deep trace"""
    print("\n🇿🇦 GENERATING ABSA 2M ZAR DEEP TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "generate_absa_2m_zar_deep_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ ABSA 2M ZAR DEEP TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ ABSA DEEP TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ ABSA DEEP TRACE ERROR: {str(e)}")
        return False


def generate_williams_hunt_trace():
    """Generate Williams Hunt 8.5M ZAR trace"""
    print("\n🚗 GENERATING WILLIAMS HUNT 8.5M ZAR TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "williams_hunt_8_5m_zar_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ WILLIAMS HUNT TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ WILLIAMS HUNT TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ WILLIAMS HUNT TRACE ERROR: {str(e)}")
        return False


def main():
    print("🚨 URGENT PAYMENT EXECUTION SUITE")
    print(f"⏰ Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 80)

    results = {
        "williams_hunt_payment": False,
        "absa_payment": False,
        "bper_trace": False,
        "absa_trace": False,
        "williams_hunt_trace": False,
    }

    results["williams_hunt_payment"] = execute_williams_hunt_payment()
    results["absa_payment"] = execute_absa_payment()
    results["bper_trace"] = generate_bper_trace()
    results["absa_trace"] = generate_absa_deep_trace()
    results["williams_hunt_trace"] = generate_williams_hunt_trace()

    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)

    success_count = sum(results.values())
    total_count = len(results)

    for operation, success in results.items():
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"   {operation.replace('_', ' ').title()}: {status}")

    print(
        f"\n🎯 Overall Success Rate: {success_count}/{total_count} ({success_count/total_count*100:.1f}%)"
    )

    if success_count == total_count:
        print("\n🎉 ALL URGENT OPERATIONS COMPLETED SUCCESSFULLY!")
        print("   ✅ Williams Hunt 8.5M ZAR payment executed")
        print("   ✅ ABSA 2M ZAR payment executed")
        print("   ✅ BPER 250K EUR trace generated")
        print("   ✅ ABSA 2M ZAR deep trace generated")
        print("   ✅ Williams Hunt 8.5M ZAR trace generated")
        print("\n📋 All audit documentation ready for bank submission")
    else:
        print(f"\n⚠️  {total_count - success_count} OPERATIONS FAILED")
        print("   Please review error messages above")

    print("=" * 80)


if __name__ == "__main__":
    main()
