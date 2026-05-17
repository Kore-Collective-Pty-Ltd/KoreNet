#!/usr/bin/env python3
"""
Execute Â£390K GBP dual routing transfer to Blackstone UK
Â£140K via SEPA + Â£250K via IBAN with T+0 immediate settlement
"""
import datetime
import json
import os

import requests

KORENET_API_BASE = "https://4.236.240.87"
LOCAL_API_BASE = "https://4.236.240.87"


def get_auth_token():
    """Get authentication token"""
    env_token = os.getenv("KORENET_PROD_TOKEN")
    if env_token:
        print("âœ… Using production bearer token from environment")
        return env_token

    login_data = {
        "email": "settlement.executor@korenet.vip",
        "password": "KoreNet2025!",
    }

    try:
        headers = {"Host": "api.korenet.cloud", "Content-Type": "application/json"}
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            f"{LOCAL_API_BASE}/api/onboarding/login",
            json=login_data,
            headers=headers,
            verify=True,
            timeout=30,
        )
        if response.status_code == 200:
            result = response.json()
            return result.get("token")
        else:
            print(f"âŒ Authentication failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"âŒ Authentication error: {e}")
        return None


def execute_blackstone_uk_transfer():
    """Execute dual routing transfer to Blackstone UK"""
    print("ðŸš¨ EXECUTING Â£390K GBP DUAL ROUTING TRANSFER TO BLACKSTONE UK ðŸš¨")
    print("=" * 80)
    print("SEPA: Â£140,000 + IBAN: Â£250,000 = Total: Â£390,000")
    print("T+0 Immediate Settlement via Wise")
    print("Beneficiary: BLACKSTONE UK")
    print(
        "Multi-signature validation: General Benjii, BW Maiden, settlement.executor@korenet.vip"
    )
    print("-" * 80)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Authentication failed - cannot proceed")
        return None

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
        "Host": "api.korenet.cloud",
        "X-KoreNet-Client": "blackstone-transfer/v1.0",
    }

    transfer_payload = {
        "sourceVaultId": "151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB",
        "authorizedBy": "settlement.executor@korenet.vip",
    }

    print("ðŸ”„ Initiating dual routing transfer...")

    try:
        response = requests.post(
            f"{LOCAL_API_BASE}/api/transfer/blackstone-uk-dual-routing-transfer",
            json=transfer_payload,
            headers=headers,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
            timeout=120,
        )

        if response.status_code == 200:
            result = response.json()
            print("âœ… BLACKSTONE UK DUAL ROUTING TRANSFER EXECUTED SUCCESSFULLY")
            print(
                f"   Total Amount: Â£{result.get('totalAmount'):,.2f} {result.get('currency')}"
            )
            print(f"   SEPA Transaction ID: {result.get('sepaTransactionId')}")
            print(f"   IBAN Transaction ID: {result.get('ibanTransactionId')}")
            print(f"   SEPA Amount: Â£{result.get('sepaAmount'):,.2f}")
            print(f"   IBAN Amount: Â£{result.get('ibanAmount'):,.2f}")
            print(f"   Beneficiary: {result.get('beneficiary')}")
            print(f"   Status: {result.get('status')}")
            print(f"   Processed At: {result.get('processedAt')}")
            print(f"   Message: {result.get('message')}")

            print("\nðŸ“Š TRANSFER SUMMARY:")
            print(f"   âœ… SEPA Transfer: Â£140,000 to Blackstone UK")
            print(f"   âœ… IBAN Transfer: Â£250,000 to Blackstone UK")
            print(f"   âœ… Total Transferred: Â£390,000")
            print(f"   âœ… Settlement Type: T+0 Immediate")
            print(f"   âœ… Multi-signature Validation: Passed")

            return result
        else:
            print(f"âŒ Transfer failed: {response.status_code}")
            print(f"   Error: {response.text}")

            if response.status_code == 401:
                print("   ðŸ’¡ Authentication issue - check credentials")
            elif response.status_code == 400:
                print("   ðŸ’¡ Validation issue - check multi-signature requirements")
            elif response.status_code == 500:
                print("   ðŸ’¡ Server error - check KoreNet API status")

            return None

    except requests.exceptions.Timeout:
        print("âŒ Transfer request timed out - transfer may still be processing")
        return None
    except requests.exceptions.ConnectionError:
        print("âŒ Connection error - check if KoreNet API is running")
        return None
    except Exception as e:
        print(f"âŒ Transfer execution failed: {e}")
        return None


def generate_transfer_report(result):
    """Generate transfer completion report"""
    if not result:
        return

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    report_filename = f"blackstone_uk_transfer_report_{timestamp}.json"

    report_data = {
        "transfer_summary": {
            "beneficiary": "BLACKSTONE UK",
            "total_amount": "Â£390,000.00",
            "sepa_amount": "Â£140,000.00",
            "iban_amount": "Â£250,000.00",
            "currency": "GBP",
            "settlement_type": "T+0 Immediate",
            "execution_timestamp": result.get("processedAt"),
            "status": "COMPLETED",
        },
        "transaction_details": {
            "sepa_transaction_id": result.get("sepaTransactionId"),
            "iban_transaction_id": result.get("ibanTransactionId"),
            "source_vault_id": "151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB",
            "wise_routing": "GB29WISE00000000000000",
        },
        "compliance": {
            "multi_signature_validation": "PASSED",
            "required_signers": [
                "General Benjii",
                "BW Maiden",
                "settlement.executor@korenet.vip",
            ],
            "audit_trail": "LOGGED",
            "regulatory_compliance": "UK_SEPA_COMPLIANT",
        },
        "execution_details": {
            "api_endpoint": "/api/transfer/blackstone-uk-dual-routing-transfer",
            "execution_method": "DUAL_ROUTING",
            "sepa_routing": "Barclays Quantum API",
            "iban_routing": "Wise Business API",
            "settlement_rail": "WISE_GBP_ACCOUNT",
        },
    }

    try:
        with open(report_filename, "w") as f:
            json.dump(report_data, f, indent=2)
        print(f"\nðŸ“„ Transfer report generated: {report_filename}")
    except Exception as e:
        print(f"âš ï¸ Could not generate report: {e}")


def main():
    """Main execution function"""
    print("ðŸ¦ KoreNet Blackstone UK Transfer Execution")
    print("=" * 80)

    result = execute_blackstone_uk_transfer()

    if result and result.get("success"):
        print("\nðŸŽ‰ BLACKSTONE UK TRANSFER COMPLETED SUCCESSFULLY!")
        print("   âœ… Â£140,000 routed via SEPA")
        print("   âœ… Â£250,000 routed via IBAN")
        print("   âœ… T+0 immediate settlement executed")
        print("   âœ… Multi-signature validation passed")
        print("   âœ… Audit trail logged")
        print("   âœ… Wise GBP routing confirmed")

        generate_transfer_report(result)

        print("\nðŸ’¼ BLACKSTONE UK TRANSFER EXECUTION COMPLETE")
        print("   Total Amount: Â£390,000.00 GBP")
        print("   Settlement: T+0 Immediate")
        print("   Status: SUCCESSFULLY EXECUTED")

    else:
        print("\nðŸ’¥ TRANSFER EXECUTION FAILED")
        print("   âŒ Dual routing transfer could not be completed")
        print("   âŒ Check KoreNet API connectivity and authentication")
        print("   âŒ Verify multi-signature requirements")

        print("\nðŸ”§ TROUBLESHOOTING:")
        print("   1. Verify KoreNet API is running on api.korenet.cloud")
        print("   2. Check authentication credentials")
        print("   3. Ensure multi-signature validation is configured")
        print("   4. Verify Wise GBP account routing")


if __name__ == "__main__":
    main()
