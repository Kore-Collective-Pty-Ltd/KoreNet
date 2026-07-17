#!/usr/bin/env python3
"""
🚀 KoreNet Production Setup and Safety Check
======================================================================
This script helps you set up and verify your production environment
for real cryptocurrency transactions. 
======================================================================
"""

import os
import sys
import json
from datetime import datetime


def print_banner():
    """Print setup banner"""
    print("🚀 KoreNet Production Setup")
    print("======================================================================")
    print("Setting up REAL cryptocurrency transaction environment")
    print("⚠️  This will handle REAL money - please be careful!")
    print("======================================================================\n")


def check_dependencies():
    """Check if required dependencies are installed"""
    print("🔍 Checking Dependencies...")
    print("======================================================================")

    required_packages = [
        "tronpy",
        "requests",
        "cryptography",
        "python-dotenv",
        "pydantic",
        "aiohttp",
    ]

    missing_packages = []

    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package} - installed")
        except ImportError:
            print(f"❌ {package} - MISSING")
            missing_packages.append(package)

    if missing_packages:
        print(f"\n❌ Missing packages: {', '.join(missing_packages)}")
        print("Install with: pip install -r production_requirements.txt")
        return False

    print("✅ All dependencies satisfied")
    return True


def setup_credentials():
    """Guide user through credential setup"""
    print("\n🔐 Credential Setup")
    print("======================================================================")

    print("You need to configure these REAL production credentials:")
    print()

    credentials_needed = [
        ("TRON_PRIVATE_KEY", "Your Vale wallet private key (64 hex characters)"),
        ("VALE_WALLET_ADDRESS", "Vale wallet address (starts with 'T', 34 characters)"),
        ("OKX_USDT_TRC20_ADDRESS", "Your OKX USDT TRC20 deposit address"),
        ("KORENET_API_KEY", "Your KoreNet API authentication key"),
        ("BRYAN_SIGNATURE_KEY", "Bryan Maiden's authorization key"),
        ("BENJII_SIGNATURE_KEY", "General Benjii's authorization key"),
    ]

    for env_var, description in credentials_needed:
        current_value = os.getenv(env_var)
        if current_value:
            print(f"✅ {env_var} - configured")
        else:
            print(f"❌ {env_var} - NOT SET")
            print(f"   Description: {description}")

    print("\n📋 To configure credentials:")
    print(
        "1. Copy 'production_credentials_template.env' to 'production_credentials.env'"
    )
    print("2. Fill in your REAL credentials")
    print("3. Load with: source production_credentials.env")

    return all(os.getenv(var) for var, _ in credentials_needed)


def validate_addresses():
    """Validate wallet addresses"""
    print("\n🔍 Validating Addresses...")
    print("======================================================================")

    vale_address = os.getenv("VALE_WALLET_ADDRESS")
    okx_address = os.getenv("OKX_USDT_TRC20_ADDRESS")

    valid = True

    if vale_address:
        if vale_address.startswith("T") and len(vale_address) == 34:
            print(f"✅ Vale address format valid: {vale_address}")
        else:
            print(f"❌ Vale address invalid format: {vale_address}")
            valid = False
    else:
        print("❌ Vale address not configured")
        valid = False

    if okx_address:
        if okx_address.startswith("T") and len(okx_address) == 34:
            print(f"✅ OKX address format valid: {okx_address}")
        else:
            print(f"❌ OKX address invalid format: {okx_address}")
            valid = False
    else:
        print("❌ OKX address not configured")
        valid = False

    return valid


def safety_checklist():
    """Display safety checklist"""
    print("\n⚠️ PRODUCTION SAFETY CHECKLIST")
    print("======================================================================")

    checklist = [
        "✅ I have backed up all private keys securely",
        "✅ I have verified all wallet addresses are correct",
        "✅ I have tested with small amounts first",
        "✅ I have enabled 2FA on all exchange accounts",
        "✅ I understand transactions are IRREVERSIBLE",
        "✅ I have sufficient funds for network fees",
        "✅ I have double-checked the destination address",
        "✅ I am authorized to move these funds",
    ]

    print("Before executing REAL transactions, confirm:")
    print()
    for item in checklist:
        print(f"   {item}")

    print("\n❌ If ANY item above is not checked, DO NOT proceed!")


def create_test_transaction():
    """Create a test transaction template"""
    print("\n🧪 Creating Test Transaction Template...")
    print("======================================================================")

    test_transaction = {
        "transaction_type": "TEST_SMALL_AMOUNT",
        "amount": 1.0,  # Start with 1 USDT for testing
        "currency": "USDT",
        "network": "TRC20",
        "from_wallet": "VALE_WALLET",
        "to_exchange": "OKX",
        "purpose": "TESTING_PRODUCTION_SYSTEM",
        "safety_note": "ALWAYS test with small amounts first!",
        "created": datetime.now().isoformat(),
    }

    with open("test_transaction_template.json", "w") as f:
        json.dump(test_transaction, f, indent=2)

    print("✅ Test transaction template created: test_transaction_template.json")
    print("💡 Recommendation: Test with 1 USDT first!")


def main():
    """Run production setup"""
    print_banner()

    # Check dependencies
    if not check_dependencies():
        print("\n❌ Setup failed - missing dependencies")
        return False

    # Setup credentials
    credentials_ok = setup_credentials()

    # Validate addresses
    addresses_ok = validate_addresses() if credentials_ok else False

    # Show safety checklist
    safety_checklist()

    # Create test template
    create_test_transaction()

    # Final status
    print("\n🎯 SETUP STATUS")
    print("======================================================================")

    if credentials_ok and addresses_ok:
        print("✅ Production environment ready")
        print("✅ Credentials configured")
        print("✅ Addresses validated")
        print("\n🚀 You can now run: python production_real_transactions.py")
        print("\n⚠️  REMEMBER: Test with small amounts first!")
    else:
        print("❌ Production environment NOT ready")
        print("❌ Please fix configuration issues above")
        print("\n🔧 Complete setup before running real transactions")

    return credentials_ok and addresses_ok


if __name__ == "__main__":
    main()
