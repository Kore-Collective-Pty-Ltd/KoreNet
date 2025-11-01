#!/usr/bin/env python3
"""
Complete KoreNet Blockchain Infrastructure Deployment
Implements treasury module, repairs all blockchain services, sets up bank integrations,
and executes 250B USD infinity withdrawal as final step.
"""

import requests
import json
import os
import time
import subprocess
from datetime import datetime

BASE_URL = "https://api.korenet.cloud"
TREASURY_URL = "https://koretreasury.korenet.cloud"


def run_command(cmd, description):
    """Execute shell command with logging"""
    print(f"ðŸ”§ {description}")
    print(f"   Command: {cmd}")

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/repos/KoreNet",
        )
        if result.returncode == 0:
            print(f"   âœ… Success: {description}")
            if result.stdout.strip():
                print(f"   Output: {result.stdout.strip()}")
            return True
        else:
            print(f"   âŒ Failed: {description}")
            print(f"   Error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"   âŒ Exception: {str(e)}")
        return False


def get_auth_token():
    """Get authentication token for KoreNet API"""
    login_data = {
        "username": os.getenv("KORENET_USERNAME", "bryan@korenet.cloud"),
        "password": os.getenv("KORENET_PASSWORD", ""),
    }

    try:
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            f"{BASE_URL}/api/onboarding/login",
            json=login_data,
            verify=False,
            timeout=30,
        )
        if response.status_code == 200:
            return response.json().get("token")
    except Exception as e:
        print(f"âŒ Authentication failed: {str(e)}")
    return None


def deploy_treasury_module():
    """Deploy treasury module infrastructure"""
    print("ðŸ¦ STEP 1: Deploying Treasury Module Infrastructure")
    print("=" * 60)

    success = run_command(
        "chmod +x deploy-treasury-dashboard.sh && ./deploy-treasury-dashboard.sh",
        "Deploy treasury dashboard",
    )

    success &= run_command(
        "cd Infrastructure/helm/korenet-umbrella && helm dependency update",
        "Update Helm dependencies",
    )

    success &= run_command(
        "cd Infrastructure/helm/korenet-umbrella && helm upgrade korenet-enterprise . --namespace korenet --timeout 15m --create-namespace",
        "Deploy treasury module via Helm",
    )

    return success


def repair_blockchain_services():
    """Repair all blockchain service modules"""
    print("ðŸ”— STEP 2: Repairing All Blockchain Service Modules")
    print("=" * 60)

    success = run_command(
        'kubectl patch deployment korenet-api -n korenet -p \'{"spec":{"template":{"spec":{"containers":[{"name":"korenet-api","env":[{"name":"ENABLE_VALIDATOR_SERVICE","value":"true"},{"name":"KORECHAIN_INTEGRATION_ENABLED","value":"true"}]}]}}}}\'',
        "Enable validator service",
    )

    success &= run_command(
        "kubectl rollout restart deployment bitcoin-node -n korenet",
        "Restart Bitcoin Core service",
    )

    success &= run_command(
        "kubectl rollout restart deployment korebridge -n korenet",
        "Deploy bridge services",
    )

    success &= run_command(
        "kubectl rollout restart deployment koreoracle -n korenet",
        "Deploy oracle services",
    )

    success &= run_command(
        "kubectl rollout restart deployment korerouter -n korenet",
        "Deploy router services",
    )

    success &= run_command(
        "kubectl rollout restart deployment koredoctor -n korenet",
        "Restart doctor service",
    )

    return success


def setup_standard_bank_escrow(auth_token):
    """Set up Standard Bank escrow pairing with Bugan Jones"""
    print("ðŸ›ï¸ STEP 3: Setting up Standard Bank Escrow with Bugan Jones")
    print("=" * 60)

    escrow_data = {
        "bankName": "Standard Bank",
        "accountHolderName": "Bugan Jones",
        "accountNumber": "BUGAN-JONES-ESCROW-ZAR",
        "branchCode": "051001",
        "swiftCode": "SBZAZAJJ",
        "accountType": "ESCROW",
        "currency": "ZAR",
        "enableEscrow": True,
        "enableJointEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableVaultMesh": True,
        "enableInfinityFeatures": True,
        "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
        "reference": "Standard Bank Bugan Jones Escrow Integration",
    }

    headers = {"Authorization": f"Bearer {auth_token}"}
    try:
        response = requests.post(
            f"{BASE_URL}/api/institutional-vault/register-nostro-account",
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            json=escrow_data,
            headers=headers,
            verify=False,
            timeout=30,
        )
        if response.status_code == 200:
            print("âœ… Standard Bank escrow pairing successful")
            return response.json()
        else:
            print(f"âŒ Standard Bank escrow pairing failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"âŒ Standard Bank escrow pairing error: {str(e)}")
        return None


def setup_bank_of_america_iolta(auth_token):
    """Set up Bank of America IOLTA Media Law Group integration"""
    print("ðŸ‡ºðŸ‡¸ STEP 4: Setting up Bank of America IOLTA Integration")
    print("=" * 60)

    iolta_data = {
        "bankName": "Bank of America",
        "accountHolderName": "Media Law Group",
        "accountNumber": "IOLTA-MEDIA-LAW-GROUP-USD",
        "routingNumber": "026009593",
        "swiftCode": "BOFAUS3N",
        "accountType": "IOLTA",
        "currency": "USD",
        "legalEntityName": "Media Law Group",
        "enableEscrow": True,
        "enableJointEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableIOLTAServices": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
        "reference": "Bank of America IOLTA Media Law Group Integration",
    }

    headers = {"Authorization": f"Bearer {auth_token}"}
    try:
        response = requests.post(
            f"{BASE_URL}/api/institutional-vault/register-nostro-account",
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            json=iolta_data,
            headers=headers,
            verify=False,
            timeout=30,
        )
        if response.status_code == 200:
            print("âœ… Bank of America IOLTA integration successful")
            return response.json()
        else:
            print(
                f"âŒ Bank of America IOLTA integration failed: {response.status_code}"
            )
            return None
    except Exception as e:
        print(f"âŒ Bank of America IOLTA integration error: {str(e)}")
        return None


def join_vault_mesh(auth_token):
    """Join vault mesh for infinity sovereign collateral accounts"""
    print("ðŸŒ STEP 5: Joining Vault Mesh for Infinity Sovereign Collateral")
    print("=" * 60)

    vault_mesh_data = {
        "vaultType": "INFINITY_SOVEREIGN_COLLATERAL",
        "enableVaultMesh": True,
        "enableSharedOwnership": True,
        "enableGlobalCollateral": True,
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
        ],
        "sharedEscrowAccounts": [
            "Standard Bank Bugan Jones",
            "Bank of America IOLTA Media Law Group",
        ],
        "infinityAccountFeatures": True,
        "reference": "Vault Mesh Integration for Infinity Sovereign Collateral",
    }

    headers = {"Authorization": f"Bearer {auth_token}"}
    try:
        response = requests.post(
            f"{BASE_URL}/api/vault/join-vault-mesh",
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            json=vault_mesh_data,
            headers=headers,
            verify=False,
            timeout=30,
        )
        if response.status_code == 200:
            print("âœ… Vault mesh integration successful")
            return response.json()
        else:
            print(f"âŒ Vault mesh integration failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"âŒ Vault mesh integration error: {str(e)}")
        return None


def execute_250b_infinity_withdrawal(auth_token):
    """Execute 250B USD infinity account withdrawal - FINAL STEP"""
    print("ðŸ’° STEP 6: Executing 250B USD Infinity Account Withdrawal (FINAL STEP)")
    print("=" * 60)

    withdrawal_data = {
        "sourceVaultId": "infinity-sovereign-vault",
        "totalAmount": 250000000000.0,
        "currency": "USD",
        "distributions": [
            {
                "type": "vault_transfer",
                "amount": 210000000000.0,
                "destination": "primary-treasury-vault",
                "description": "Primary vault transfer",
            },
            {
                "type": "joint_escrow",
                "amount": 30000000000.0,
                "destination": "shared-escrow-facility",
                "description": "Joint escrow allocation",
            },
            {
                "type": "nostro_transfer",
                "amount": 10000000000.0,
                "currency": "ZAR",
                "destination": "standard-bank-nostro",
                "description": "ZAR nostro account transfer",
            },
        ],
        "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
        "infinityAccountFeatures": True,
        "bankIntegrations": [
            "Standard Bank Bugan Jones Escrow",
            "Bank of America IOLTA Media Law Group",
        ],
        "reference": "250B USD Infinity Account Withdrawal - Complete Infrastructure Deployment",
    }

    headers = {"Authorization": f"Bearer {auth_token}"}
    try:
        response = requests.post(
            f"{BASE_URL}/api/transfer/infinity-withdrawal",
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            json=withdrawal_data,
            headers=headers,
            verify=False,
            timeout=60,
        )
        if response.status_code == 200:
            print("âœ… 250B USD infinity withdrawal executed successfully")
            return response.json()
        else:
            print(f"âŒ 250B USD infinity withdrawal failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"âŒ 250B USD infinity withdrawal error: {str(e)}")
        return None


def verify_all_services():
    """Verify all services are operational after deployment"""
    print("ðŸ” STEP 7: Verifying All Services Are Operational")
    print("=" * 60)

    services = [
        ("Main API", f"{BASE_URL}/health"),
        ("Treasury Module", f"{TREASURY_URL}/api/treasury/status"),
        ("Validator Service", f"{BASE_URL}/api/validator/health"),
        ("Bitcoin Core", f"{BASE_URL}/api/bitcoin/health"),
        ("Bridge Services", f"{BASE_URL}/api/bridge/health"),
        ("Oracle Services", f"{BASE_URL}/api/oracle/health"),
        ("Router Services", f"{BASE_URL}/api/router/health"),
        ("Command Service", "https://command.korenet.cloud/health"),
        ("Watchdog Service", "https://watchdog.korenet.cloud/health"),
        ("Doctor Service", "https://doctor.korenet.cloud/health"),
    ]

    operational_count = 0
    for service_name, url in services:
        try:
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.get(url, verify=False, timeout=10)
            if response.status_code == 200 and response.text.strip():
                print(f"âœ… {service_name}: Operational")
                operational_count += 1
            else:
                print(f"âŒ {service_name}: Not responding properly")
        except Exception as e:
            print(f"âŒ {service_name}: Connection failed - {str(e)}")

    print(
        f"\nðŸ“Š Service Status: {operational_count}/{len(services)} services operational"
    )
    return operational_count == len(services)


def main():
    """Main deployment orchestration"""
    print("ðŸš€ KoreNet Complete Blockchain Infrastructure Deployment")
    print("=" * 80)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 80)

    if not deploy_treasury_module():
        print("âŒ Treasury module deployment failed")
        return False

    if not repair_blockchain_services():
        print("âŒ Blockchain service repair failed")
        return False

    print("â³ Waiting 60 seconds for services to stabilize...")
    time.sleep(60)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Authentication failed - cannot proceed with bank integrations")
        return False

    standard_bank_result = setup_standard_bank_escrow(auth_token)
    if not standard_bank_result:
        print("âŒ Standard Bank escrow setup failed")
        return False

    iolta_result = setup_bank_of_america_iolta(auth_token)
    if not iolta_result:
        print("âŒ Bank of America IOLTA setup failed")
        return False

    vault_mesh_result = join_vault_mesh(auth_token)
    if not vault_mesh_result:
        print("âŒ Vault mesh integration failed")
        return False

    withdrawal_result = execute_250b_infinity_withdrawal(auth_token)
    if not withdrawal_result:
        print("âŒ 250B USD infinity withdrawal failed")
        return False

    all_operational = verify_all_services()

    print("\n" + "=" * 80)
    print("ðŸŽ‰ DEPLOYMENT COMPLETE")
    print("=" * 80)
    print(f"âœ… Treasury Module: Deployed")
    print(f"âœ… Blockchain Services: Repaired")
    print(
        f"âœ… Standard Bank Escrow: {standard_bank_result.get('status', 'Configured')}"
    )
    print(f"âœ… Bank of America IOLTA: {iolta_result.get('status', 'Configured')}")
    print(f"âœ… Vault Mesh: {vault_mesh_result.get('status', 'Integrated')}")
    print(f"âœ… 250B USD Withdrawal: {withdrawal_result.get('status', 'Executed')}")
    print(
        f"âœ… All Services: {'Operational' if all_operational else 'Partially Operational'}"
    )
    print("=" * 80)

    return True


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
