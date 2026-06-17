#!/usr/bin/env python3
"""
SYMBOLIC Certificate Demonstration
Focus on SA Financial Authority compliance and certificate management

Creator: Livinci Codex & General Benjii
Purpose: Demonstrate certificate management and SA compliance features
"""

import asyncio
import logging
import sys
from datetime import datetime, timezone

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")


async def demonstrate_certificate_management():
    """
    Demonstrate the certificate management and SA compliance features
    """
    print("=" * 80)
    print("🔐 SYMBOLIC CERTIFICATE MANAGEMENT DEMONSTRATION")
    print("🇿🇦 SA Financial Authority Compliance System")
    print("=" * 80)

    try:
        # Import certificate manager
        from symbolic.core.certificate_manager import get_certificate_manager

        print("\n🚀 Initializing Certificate Manager...")
        cert_manager = await get_certificate_manager()

        if cert_manager:
            print("✅ Certificate Manager initialized successfully!")

            # Get system status
            print("\n📊 Certificate System Status:")
            status = await cert_manager.get_system_status()

            print(f"   📜 Certificates loaded: {status['certificates_loaded']}")
            print(f"   🔑 Private keys loaded: {status['private_keys_loaded']}")
            print(f"   🔒 SSL contexts created: {status['ssl_contexts_created']}")

            # SA Financial Authority Compliance Status
            print("\n🇿🇦 SA Financial Authority Compliance Status:")
            sa_compliance = status.get("sa_financial_compliance", {})

            for authority, details in sa_compliance.items():
                status_icon = "✅" if details["loaded"] else "⚠️"
                print(f"\n   {status_icon} {details['authority']}")
                print(f"      Purpose: {details['purpose']}")
                print(
                    f"      Status: {'LOADED' if details['loaded'] else 'NOT LOADED'}"
                )

                if details["loaded"] and details["days_until_expiry"]:
                    print(f"      Expires in: {details['days_until_expiry']} days")

                print(f"      Compliance domains:")
                for domain in details["compliance_domains"]:
                    print(f"        • {domain}")

            # Test SA transaction validation
            print("\n🧪 Testing SA Financial Compliance Validation:")

            # Test transaction - small amount (should pass)
            test_transaction_1 = {
                "transaction_id": "TX_SA_001",
                "amount": 15000.0,  # R15,000 - below major thresholds
                "currency": "ZAR",
                "customer_due_diligence": True,
                "cross_border": False,
                "banking_transaction": True,
                "banking_license_verified": True,
            }

            validation_result = await cert_manager.validate_sa_transaction(
                test_transaction_1
            )
            print(f"\n   📝 Transaction TX_SA_001 (R15,000):")
            print(
                f"      Compliant: {'✅ YES' if validation_result['compliant'] else '❌ NO'}"
            )
            if validation_result["violations"]:
                print(f"      Violations:")
                for violation in validation_result["violations"]:
                    print(f"        • {violation}")
            if validation_result["warnings"]:
                print(f"      Warnings:")
                for warning in validation_result["warnings"]:
                    print(f"        • {warning}")

            # Test transaction - large amount (should trigger warnings)
            test_transaction_2 = {
                "transaction_id": "TX_SA_002",
                "amount": 75000.0,  # R75,000 - above thresholds
                "currency": "ZAR",
                "cash_transaction": True,
                "customer_due_diligence": False,  # Missing CDD
                "cross_border": True,
                "exchange_control_approval": False,  # Missing approval
                "banking_transaction": True,
                "banking_license_verified": True,
            }

            validation_result_2 = await cert_manager.validate_sa_transaction(
                test_transaction_2
            )
            print(f"\n   📝 Transaction TX_SA_002 (R75,000):")
            print(
                f"      Compliant: {'✅ YES' if validation_result_2['compliant'] else '❌ NO'}"
            )
            if validation_result_2["violations"]:
                print(f"      Violations:")
                for violation in validation_result_2["violations"]:
                    print(f"        • {violation}")
            if validation_result_2["warnings"]:
                print(f"      Warnings:")
                for warning in validation_result_2["warnings"]:
                    print(f"        • {warning}")

            # Show regulatory checks performed
            print(f"\n   🔍 Regulatory Checks Performed:")
            for check_type, check_result in validation_result_2[
                "regulatory_checks"
            ].items():
                print(f"      {check_type.replace('_', ' ').title()}:")
                for check in check_result.get("checks_performed", []):
                    print(f"        • {check.replace('_', ' ').title()}")

            # Test certificate signing
            print(f"\n🔏 Testing Certificate-based Signing:")
            test_data = "SYMBOLIC TRANSACTION DATA FOR SA COMPLIANCE".encode()

            signature = await cert_manager.sign_data(test_data)
            if signature:
                print("   ✅ Data signed successfully with KoreNet certificate")

                # Verify the signature
                verification_result = await cert_manager.verify_signature(
                    test_data, signature
                )
                if verification_result:
                    print("   ✅ Signature verification successful")
                else:
                    print("   ❌ Signature verification failed")
            else:
                print("   ❌ Data signing failed")

            # SSL Context demonstration
            print(f"\n🔐 SSL Context Configuration:")
            ssl_config = cert_manager.get_ssl_config("high_security")
            print(f"   Certificate file: {ssl_config.cert_file}")
            print(f"   Private key file: {ssl_config.key_file}")
            print(f"   Verification mode: {ssl_config.verify_mode}")
            print(f"   Cipher suite: {ssl_config.ciphers}")

        else:
            print("❌ Failed to initialize certificate manager")
            return

        print("\n" + "=" * 80)
        print("✅ CERTIFICATE MANAGEMENT DEMONSTRATION COMPLETED")
        print("🇿🇦 SA Financial Authority compliance system is operational")
        print("🔐 All certificate management features validated")
        print("=" * 80)

    except Exception as e:
        print(f"❌ Demonstration failed: {str(e)}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(demonstrate_certificate_management())
