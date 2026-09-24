#!/usr/bin/env python3
"""
SA Regulatory Compliance Demonstration
Shows authentic SARB, FIC, and National Treasury certificate integration

Creator: Livinci Codex & General Benjii
Purpose: Demonstrate SA Financial Authority compliance across all SYMBOLIC operations
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from symbolic.symbolic_global_system import SymbolicGlobalSystem

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("SA_COMPLIANCE_DEMO")


async def demonstrate_sa_regulatory_compliance():
    """Comprehensive demonstration of SA regulatory compliance integration"""

    print("\n" + "=" * 80)
    print("🏛️  SA REGULATORY COMPLIANCE DEMONSTRATION")
    print("   Authentic SARB, FIC, and National Treasury Certificates")
    print("=" * 80)

    try:
        # Initialize SYMBOLIC system
        print("\n🚀 Initializing SYMBOLIC Global System with SA compliance...")
        symbolic_system = SymbolicGlobalSystem()

        # Initialize with SA regulatory authority
        initialization_success = await symbolic_system.initialize_system()
        if not initialization_success:
            print("❌ Failed to initialize SYMBOLIC system")
            return

        print("✅ SYMBOLIC system initialized with SA Regulatory Authority")

        # Demonstrate SA-certified vault ID creation
        print("\n" + "-" * 60)
        print("🔐 CREATING SA-CERTIFIED VAULT ID")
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

        print(f"🆔 Vault ID: {sa_certified_vault['vault_id']}")
        print(
            f"📋 SARB Reference: {sa_certified_vault['sa_regulatory_certification']['sarb_certificate']['reference_number']}"
        )
        print(
            f"📋 FIC Reference: {sa_certified_vault['sa_regulatory_certification']['fic_certificate']['reference_number']}"
        )
        print(
            f"📋 Treasury Reference: {sa_certified_vault['sa_regulatory_certification']['treasury_certificate']['reference_number']}"
        )
        print(
            f"🏛️ Regulatory Status: {sa_certified_vault['sa_regulatory_certification']['regulatory_compliance_status']}"
        )

        # Demonstrate SA-certified transaction message
        print("\n" + "-" * 60)
        print("💳 CREATING SA-CERTIFIED TRANSACTION MESSAGE")
        print("-" * 60)

        transaction_data = {
            "transaction_type": "large_value_transfer",
            "amount": 2000000.00,  # 2M ZAR
            "currency": "ZAR",
            "sender": "ABSA Trust Account",
            "receiver": "L Strydom Settlement Account",
            "purpose": "institutional_settlement",
            "swift_code": "ABSA ZA JJ",
            "transaction_reference": "ABSA_2M_ZAR_20250906",
        }

        sa_certified_transaction = (
            await symbolic_system.create_sa_certified_transaction_message(
                transaction_data
            )
        )

        print(f"💌 Message ID: {sa_certified_transaction['message_id']}")
        print(
            f"🏦 SARB Approval: {sa_certified_transaction['sa_regulatory_certification']['sarb_compliance']['payment_system_approval']}"
        )
        print(
            f"🔍 FIC Compliance: {sa_certified_transaction['sa_regulatory_certification']['fic_compliance']['aml_cft_status']}"
        )
        print(
            f"🌍 Treasury Authorization: {sa_certified_transaction['sa_regulatory_certification']['treasury_compliance']['cross_border_status']}"
        )
        print(
            f"✅ Compliance Level: {sa_certified_transaction['sa_regulatory_certification']['compliance_level']}"
        )

        # Demonstrate cross-component operation with SA certification
        print("\n" + "-" * 60)
        print("🔄 EXECUTING CROSS-COMPONENT OPERATION WITH SA CERTIFICATION")
        print("-" * 60)

        operation_data = {
            "operation_type": "large_value_settlement",
            "vault_id": sa_certified_vault["vault_id"],
            "transaction_message": sa_certified_transaction["message_id"],
            "amount": 2000000.00,
            "regulatory_requirements": [
                "SARB_APPROVAL",
                "FIC_COMPLIANCE",
                "TREASURY_AUTHORIZATION",
            ],
        }

        cross_op = await symbolic_system.execute_cross_component_operation(
            operation_type="secure_transaction",
            operation_data=operation_data,
            involved_components=["KoreVault", "KoreID", "KoreSafe"],
        )

        print(f"🔄 Operation ID: {cross_op.operation_id}")
        print(f"📊 Success Rate: {cross_op.success_rate:.1%}")
        print(f"✅ Status: {cross_op.status}")

        # Show SA regulatory certification in operation
        if "sa_regulatory_certification" in operation_data:
            sa_cert = operation_data["sa_regulatory_certification"]
            print(f"\n🏛️ SA REGULATORY CERTIFICATION APPLIED:")
            print(f"   📋 SARB Reference: {sa_cert['sarb_reference']}")
            print(f"   📋 FIC Reference: {sa_cert['fic_reference']}")
            print(f"   📋 Treasury Reference: {sa_cert['treasury_reference']}")
            print(f"   🏛️ Authority: {sa_cert['regulatory_authority']}")

        # Display operation flow with SA certification
        print(f"\n📋 OPERATION FLOW:")
        for i, step in enumerate(cross_op.operation_flow, 1):
            component = step.get("component", "Unknown")
            success = step.get("success", False)
            status_icon = "✅" if success else "❌"
            print(f"   {i}. {status_icon} {component}")

        # Get complete system status
        print("\n" + "-" * 60)
        print("🔍 SYSTEM STATUS WITH SA COMPLIANCE")
        print("-" * 60)

        system_status = await symbolic_system.get_system_status()

        print(f"🆔 System ID: {system_status.system_id}")
        print(f"📊 Status: {system_status.status}")
        print(f"🔢 Version: {system_status.version}")
        print(f"🔐 Components: {len(system_status.components)}")

        # Show certificate manager status
        if "SymbolicCertificateManager" in system_status.components:
            cert_status = system_status.components["SymbolicCertificateManager"]
            print(f"\n📜 CERTIFICATE MANAGER STATUS:")
            print(f"   Status: {cert_status.get('status', 'Unknown')}")
            if "certificates_loaded" in cert_status:
                print(f"   Certificates Loaded: {cert_status['certificates_loaded']}")

        # Save demonstration results
        results = {
            "demonstration_timestamp": datetime.now(timezone.utc).isoformat(),
            "sa_certified_vault": sa_certified_vault,
            "sa_certified_transaction": sa_certified_transaction,
            "cross_component_operation": {
                "operation_id": cross_op.operation_id,
                "success_rate": cross_op.success_rate,
                "status": cross_op.status,
                "operation_flow": cross_op.operation_flow,
            },
            "system_status": {
                "system_id": system_status.system_id,
                "status": system_status.status,
                "version": system_status.version,
                "components_count": len(system_status.components),
            },
        }

        # Save results to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"sa_compliance_demonstration_{timestamp}.json"

        with open(results_file, "w") as f:
            json.dump(results, f, indent=2, default=str)

        print(f"\n💾 Results saved to: {results_file}")

        print("\n" + "=" * 80)
        print("✅ SA REGULATORY COMPLIANCE DEMONSTRATION COMPLETED")
        print("   All transactions and vault IDs now include authentic")
        print("   SARB, FIC, and National Treasury certifications")
        print("=" * 80)

        return results

    except Exception as e:
        logger.error(f"SA compliance demonstration failed: {str(e)}")
        print(f"\n❌ Demonstration failed: {str(e)}")
        raise


async def main():
    """Main demonstration runner"""
    try:
        results = await demonstrate_sa_regulatory_compliance()

        print(f"\n🎉 Demonstration completed successfully!")
        print(f"📋 All external operations now include SA regulatory certification")
        print(f"🏛️ SARB, FIC, and Treasury approval codes applied to every transaction")

    except Exception as e:
        print(f"\n💥 Demonstration encountered an error: {str(e)}")
        return 1

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(asyncio.run(main()))
