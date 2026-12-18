#!/usr/bin/env python3
"""
KoreID Display Format Integration Demonstration
Complete demonstration of standardized KoreID usage across all SYMBOLIC components

Creator: Livinci Codex & General Benjii
Purpose: Show KoreID Display Format integration across vault, transaction, message, certificate, and SA regulatory components
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
import sys
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("KOREID_INTEGRATION_DEMO")


async def demonstrate_koreid_integration():
    """Complete demonstration of KoreID Display Format integration"""

    print("\n" + "=" * 80)
    print("🆔  KOREID DISPLAY FORMAT INTEGRATION DEMONSTRATION")
    print("   Standardized KoreID usage across all SYMBOLIC components")
    print("=" * 80)

    try:
        # Import services
        from symbolic.core.koreid_display_service import (
            get_kore_id_display_service,
            generate_vault_kore_id,
            generate_transaction_kore_id,
            generate_message_kore_id,
            generate_certificate_kore_id,
            generate_sa_regulatory_kore_id,
            validate_kore_id,
        )
        from symbolic.symbolic_global_system import SymbolicGlobalSystem

        print("\n🚀 Initializing KoreID Display Format Service...")
        kore_id_service = await get_kore_id_display_service()

        # Demonstrate different KoreID types
        print("\n" + "-" * 60)
        print("🆔 KOREID GENERATION BY TYPE")
        print("-" * 60)

        # Generate various KoreIDs
        vault_id = await generate_vault_kore_id("institutional_vault")
        transaction_id = await generate_transaction_kore_id("large_value_transfer")
        message_id = await generate_message_kore_id("regulatory_notification")
        certificate_id = await generate_certificate_kore_id("sa_compliance_cert")
        sa_regulatory_id = await generate_sa_regulatory_kore_id("sarb_approval")

        print(f"🔐 Vault KoreID:         {vault_id}")
        print(f"💳 Transaction KoreID:   {transaction_id}")
        print(f"💌 Message KoreID:       {message_id}")
        print(f"📜 Certificate KoreID:   {certificate_id}")
        print(f"🏛️ SA Regulatory KoreID: {sa_regulatory_id}")

        # Validate all KoreIDs
        print(f"\n✅ KOREID VALIDATION:")
        print(f"   Vault ID Valid:         {await validate_kore_id(vault_id)}")
        print(f"   Transaction ID Valid:   {await validate_kore_id(transaction_id)}")
        print(f"   Message ID Valid:       {await validate_kore_id(message_id)}")
        print(f"   Certificate ID Valid:   {await validate_kore_id(certificate_id)}")
        print(f"   SA Regulatory Valid:    {await validate_kore_id(sa_regulatory_id)}")
        print(f"   Invalid ID Test:        {await validate_kore_id('INVALID_KOREID')}")

        # Initialize SYMBOLIC system
        print("\n" + "-" * 60)
        print("🚀 INITIALIZING SYMBOLIC SYSTEM WITH KOREID INTEGRATION")
        print("-" * 60)

        symbolic_system = SymbolicGlobalSystem()
        initialization_success = await symbolic_system.initialize_system()

        if not initialization_success:
            print("❌ Failed to initialize SYMBOLIC system")
            return

        print("✅ SYMBOLIC system initialized with KoreID Display Format support")

        # Demonstrate SA-certified vault creation with KoreIDs
        print("\n" + "-" * 60)
        print("🔐 SA-CERTIFIED VAULT WITH KOREID DISPLAY FORMAT")
        print("-" * 60)

        vault_data = {
            "account_type": "institutional_settlement",
            "currency": "ZAR",
            "amount": 749000000.00,  # 749M ZAR
            "client_id": "ABSA_INSTITUTIONAL_TRUST",
            "purpose": "large_value_settlement",
        }

        sa_certified_vault = await symbolic_system.create_sa_certified_vault_id(
            vault_data
        )

        print(f"🆔 Primary Vault KoreID: {sa_certified_vault['vault_kore_id']}")
        print(f"🔐 Legacy Vault ID:      {sa_certified_vault['vault_id']}")
        print(
            f"🏛️ SARB Cert KoreID:     {sa_certified_vault['sa_regulatory_certification']['sarb_certificate']['kore_id']}"
        )
        print(
            f"🏛️ FIC Cert KoreID:      {sa_certified_vault['sa_regulatory_certification']['fic_certificate']['kore_id']}"
        )
        print(
            f"🏛️ Treasury KoreID:      {sa_certified_vault['sa_regulatory_certification']['treasury_certificate']['kore_id']}"
        )
        print(
            f"✅ Compliance Status:    {sa_certified_vault['sa_regulatory_certification']['regulatory_compliance_status']}"
        )

        # Demonstrate SA-certified transaction message with KoreIDs
        print("\n" + "-" * 60)
        print("💳 SA-CERTIFIED TRANSACTION WITH KOREID DISPLAY FORMAT")
        print("-" * 60)

        transaction_data = {
            "transaction_type": "large_value_transfer",
            "amount": 2000000.00,  # 2M ZAR
            "currency": "ZAR",
            "sender": "ABSA Trust Account",
            "receiver": "L Strydom Settlement Account",
            "purpose": "institutional_settlement",
            "swift_code": "ABSA ZA JJ",
            "reference": "ABSA_2M_ZAR_20250924",
        }

        sa_certified_transaction = (
            await symbolic_system.create_sa_certified_transaction_message(
                transaction_data
            )
        )

        print(
            f"🆔 Transaction KoreID:   {sa_certified_transaction['transaction_kore_id']}"
        )
        print(f"🆔 Message KoreID:       {sa_certified_transaction['message_kore_id']}")
        print(f"💌 Legacy Message ID:    {sa_certified_transaction['message_id']}")
        print(
            f"🏦 SARB Cert KoreID:     {sa_certified_transaction['sa_regulatory_certification']['sarb_compliance']['kore_id']}"
        )
        print(
            f"🔍 FIC Cert KoreID:      {sa_certified_transaction['sa_regulatory_certification']['fic_compliance']['kore_id']}"
        )
        print(
            f"💰 Treasury KoreID:      {sa_certified_transaction['sa_regulatory_certification']['treasury_compliance']['kore_id']}"
        )
        print(
            f"✅ Compliance Level:     {sa_certified_transaction['sa_regulatory_certification']['compliance_level']}"
        )

        # Show KoreID format analysis
        print("\n" + "-" * 60)
        print("🔍 KOREID FORMAT ANALYSIS")
        print("-" * 60)

        # Analyze vault KoreID
        vault_kore_id = sa_certified_vault["vault_kore_id"]
        type_code = await kore_id_service.extract_type_code(vault_kore_id)
        date_info = await kore_id_service.extract_date_info(vault_kore_id)

        print(f"📋 Vault KoreID Analysis:")
        print(f"   KoreID: {vault_kore_id}")
        print(f"   Type Code: {type_code} (vault)")
        print(f"   Date: {date_info['date_string'] if date_info else 'N/A'}")
        print(
            f"   Format Valid: {await kore_id_service.validate_kore_id_format(vault_kore_id)}"
        )

        # Analyze transaction KoreID
        tx_kore_id = sa_certified_transaction["transaction_kore_id"]
        tx_type_code = await kore_id_service.extract_type_code(tx_kore_id)
        tx_date_info = await kore_id_service.extract_date_info(tx_kore_id)

        print(f"\n📋 Transaction KoreID Analysis:")
        print(f"   KoreID: {tx_kore_id}")
        print(f"   Type Code: {tx_type_code} (transaction)")
        print(f"   Date: {tx_date_info['date_string'] if tx_date_info else 'N/A'}")
        print(
            f"   Format Valid: {await kore_id_service.validate_kore_id_format(tx_kore_id)}"
        )

        # Show service status
        print("\n" + "-" * 60)
        print("📊 KOREID SERVICE STATUS")
        print("-" * 60)

        service_status = await kore_id_service.get_service_status()

        print(f"🆔 Service: {service_status['service']}")
        print(f"📊 Status: {service_status['status']}")
        print(f"🔢 Version: {service_status['version']}")
        print(f"📈 Total Generated: {service_status['total_generated']}")
        print(f"✅ Total Validated: {service_status['total_validated']}")
        print(f"✅ Successful Validations: {service_status['successful_validations']}")
        print(f"🔧 Supported Types: {len(service_status['supported_type_codes'])}")

        # Save comprehensive results
        results = {
            "demonstration_timestamp": datetime.now(timezone.utc).isoformat(),
            "koreid_service_status": service_status,
            "generated_kore_ids": {
                "vault_kore_id": vault_id,
                "transaction_kore_id": transaction_id,
                "message_kore_id": message_id,
                "certificate_kore_id": certificate_id,
                "sa_regulatory_kore_id": sa_regulatory_id,
            },
            "sa_certified_vault": sa_certified_vault,
            "sa_certified_transaction": sa_certified_transaction,
            "koreid_analysis": {
                "vault_analysis": {
                    "koreid": vault_kore_id,
                    "type_code": type_code,
                    "date_info": date_info,
                    "valid": await kore_id_service.validate_kore_id_format(
                        vault_kore_id
                    ),
                },
                "transaction_analysis": {
                    "koreid": tx_kore_id,
                    "type_code": tx_type_code,
                    "date_info": tx_date_info,
                    "valid": await kore_id_service.validate_kore_id_format(tx_kore_id),
                },
            },
        }

        # Save to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"koreid_integration_demonstration_{timestamp}.json"

        with open(results_file, "w") as f:
            json.dump(results, f, indent=2, default=str)

        print(f"\n💾 Results saved to: {results_file}")

        print("\n" + "=" * 80)
        print("✅ KOREID DISPLAY FORMAT INTEGRATION COMPLETED")
        print("   ALL components now use standardized KoreID Display Format:")
        print("   Format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX")
        print("   🔐 Vaults, 💳 Transactions, 💌 Messages, 📜 Certificates")
        print("   🏛️ SA Regulatory Compliance - ALL with KoreID integration!")
        print("=" * 80)

        return results

    except Exception as e:
        logger.error(f"KoreID integration demonstration failed: {str(e)}")
        print(f"\n❌ Demonstration failed: {str(e)}")
        import traceback

        traceback.print_exc()
        raise


async def main():
    """Main demonstration runner"""
    try:
        results = await demonstrate_koreid_integration()
        print(f"\n🎉 KoreID Display Format Integration Successfully Demonstrated!")
        print(f"🆔 All SYMBOLIC components now use standardized KoreID Display Format")
        return 0

    except Exception as e:
        print(f"\n💥 Demonstration error: {str(e)}")
        return 1


if __name__ == "__main__":
    import sys

    sys.exit(asyncio.run(main()))
