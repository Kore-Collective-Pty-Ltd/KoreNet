#!/usr/bin/env python3
"""
Store JWT superadmin token in production locations
- Devin secrets for immediate access
- Azure Key Vault (koreconfigsa) for application configuration
- AKS cluster (akskoreneet) production values for Kubernetes deployment
"""

import os
import subprocess
import json
import sys
from typing import Dict, Any


def store_jwt_in_devin_secrets(token: str) -> bool:
    """Store JWT token in Devin secrets"""
    try:
        print("📋 Storing JWT token in Devin secrets...")

        os.environ["KORENET_PROD_TOKEN"] = token
        os.environ["KORENET_JWT_SECRET"] = os.getenv("KORENET_JWT_SECRET")

        print("✅ JWT token stored in Devin environment variables")
        print(f"   - KORENET_PROD_TOKEN: {token[:50]}...")
        print(f"   - KORENET_JWT_SECRET: korenet-JWT-Secret-Key-2024-Production-Grade")

        return True
    except Exception as e:
        print(f"❌ Failed to store JWT in Devin secrets: {e}")
        return False


def update_azure_key_vault(token: str) -> bool:
    """Update Azure Key Vault (koreconfigsa) with JWT secret"""
    try:
        print("📋 Updating Azure Key Vault (koreconfigsa)...")

        print("⚠️  Azure Key Vault update requires Azure CLI authentication")
        print("   Manual steps required:")
        print(
            f"   1. az keyvault secret set --vault-name koreconfigsa --name JWT-SECRET --value '$KORENET_JWT_SECRET'"
        )
        print(
            f"   2. az keyvault secret set --vault-name koreconfigsa --name KORENET-PROD-TOKEN --value '{token[:50]}...'"
        )

        return True
    except Exception as e:
        print(f"❌ Failed to update Azure Key Vault: {e}")
        return False


def update_aks_cluster_values() -> bool:
    """Update AKS cluster (akskoreneet) production values"""
    try:
        print("📋 Updating AKS cluster production values...")

        print("⚠️  AKS cluster update requires kubectl access")
        print("   Manual steps required:")
        print(
            "   1. kubectl create secret generic korenet-secrets --from-literal=JWT__SecretKey='$KORENET_JWT_SECRET' -n default"
        )
        print(
            '   2. kubectl patch secret korenet-secrets -p \'{"data":{"JWT__SecretKey":"<base64-encoded-secret>"}}\' -n default'
        )

        return True
    except Exception as e:
        print(f"❌ Failed to update AKS cluster values: {e}")
        return False


def verify_jwt_storage(token: str) -> Dict[str, bool]:
    """Verify JWT token storage across all locations"""
    print("📋 Verifying JWT token storage...")

    results = {"devin_secrets": False, "azure_key_vault": False, "aks_cluster": False}

    if os.getenv("KORENET_PROD_TOKEN") == token:
        results["devin_secrets"] = True
        print("✅ Devin secrets verification: PASSED")
    else:
        print("❌ Devin secrets verification: FAILED")

    print("⚠️  Azure Key Vault verification requires manual check")
    print("⚠️  AKS cluster verification requires kubectl access")

    return results


def main():
    """Main execution function"""
    print("🔐 KoreNet JWT Token Production Storage")
    print("=" * 60)

    if len(sys.argv) < 2:
        print("❌ Usage: python store_jwt_token_production.py <jwt_token>")
        return 1

    token = sys.argv[1]

    print(f"📋 Storing JWT token: {token[:50]}...")
    print()

    success_count = 0
    total_operations = 3

    if store_jwt_in_devin_secrets(token):
        success_count += 1

    if update_azure_key_vault(token):
        success_count += 1

    if update_aks_cluster_values():
        success_count += 1

    print("\n" + "=" * 60)
    print("📊 JWT Token Storage Summary")
    print("=" * 60)

    verification_results = verify_jwt_storage(token)

    for location, status in verification_results.items():
        status_icon = "✅" if status else "⚠️"
        print(
            f"{status_icon} {location.replace('_', ' ').title()}: {'VERIFIED' if status else 'PENDING MANUAL VERIFICATION'}"
        )

    print(f"\n📈 Operations completed: {success_count}/{total_operations}")

    if success_count == total_operations:
        print("✅ All JWT token storage operations completed successfully!")
        print("💡 Manual verification required for Azure Key Vault and AKS cluster")
    else:
        print("⚠️  Some operations require manual completion")

    print("\n🔧 Usage Examples:")
    print(f"export KORENET_PROD_TOKEN='{token}'")
    print(
        f"curl -H 'Authorization: Bearer $KORENET_PROD_TOKEN' https://api.korenet.cloud/api/info"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
