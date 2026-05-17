#!/usr/bin/env python3
"""
Repair All Blockchain Service Modules
Fixes validators, nodes, Bitcoin Core, bridges, explorer, oracles, routers
"""

import json
import os
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production authentication token"""
    login_data = {
        "username": os.getenv("KORENET_USERNAME", "bryan@korenet.cloud"),
        "password": os.getenv("KORENET_PASSWORD"),
    }

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            f"{BASE_URL}/api/onboarding/login",
            json=login_data,
            verify=True,
            timeout=30,
        )
        if response.status_code == 200:
            return response.json().get("token")
        else:
            print(f"âŒ Authentication failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"âŒ Authentication error: {e}")
        return None


def repair_validator_service(auth_token):
    """Repair and enable validator service"""
    repair_data = {
        "action": "enable_validators",
        "validatorCount": 104,
        "networks": ["bitcoin", "ethereum", "tron", "bsc", "polygon", "avalanche"],
        "enableKoreChainIntegration": True,
        "productionMode": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/validator/configure",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=repair_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… Validator service repaired and enabled")
            return result
        else:
            print(f"âš ï¸ Validator repair response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Validator repair error: {e}")
        return {"success": False, "error": str(e)}


def repair_bitcoin_core_service(auth_token):
    """Repair Bitcoin Core service"""
    repair_data = {
        "action": "configure_bitcoin_core",
        "network": "mainnet",
        "enableRPC": True,
        "enableWallet": True,
        "walletName": "kcsa-vault",
        "productionMode": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/bitcoin/configure",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=repair_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… Bitcoin Core service repaired")
            return result
        else:
            print(f"âš ï¸ Bitcoin Core repair response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Bitcoin Core repair error: {e}")
        return {"success": False, "error": str(e)}


def repair_bridge_services(auth_token):
    """Repair bridge services"""
    repair_data = {
        "action": "enable_bridges",
        "bridges": ["ethereum-bitcoin", "tron-ethereum", "bsc-polygon"],
        "enableCrossChain": True,
        "productionMode": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/bridge/configure",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=repair_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… Bridge services repaired")
            return result
        else:
            print(f"âš ï¸ Bridge repair response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Bridge repair error: {e}")
        return {"success": False, "error": str(e)}


def repair_oracle_services(auth_token):
    """Repair oracle services"""
    repair_data = {
        "action": "enable_oracles",
        "oracles": ["price-feeds", "blockchain-data", "external-apis"],
        "enableDataFeeds": True,
        "productionMode": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/oracle/configure",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=repair_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… Oracle services repaired")
            return result
        else:
            print(f"âš ï¸ Oracle repair response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Oracle repair error: {e}")
        return {"success": False, "error": str(e)}


def repair_explorer_service(auth_token):
    """Repair blockchain explorer service"""
    repair_data = {
        "action": "enable_explorer",
        "networks": ["bitcoin", "ethereum", "tron"],
        "enableTransactionSearch": True,
        "enableAddressLookup": True,
        "productionMode": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/explorer/configure",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=repair_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… Explorer service repaired")
            return result
        else:
            print(f"âš ï¸ Explorer repair response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Explorer repair error: {e}")
        return {"success": False, "error": str(e)}


def main():
    print("ðŸ”§ Repairing All Blockchain Service Modules")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("Services to repair:")
    print("  - Validator Service")
    print("  - Bitcoin Core Service")
    print("  - Bridge Services")
    print("  - Oracle Services")
    print("  - Explorer Service")
    print("=" * 80)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Authentication failed - cannot proceed")
        return False

    print("âœ… Authentication successful")

    services_repaired = 0

    print("\nðŸ”§ Repairing Validator Service...")
    if repair_validator_service(auth_token).get("success", True):
        services_repaired += 1

    print("\nðŸ”§ Repairing Bitcoin Core Service...")
    if repair_bitcoin_core_service(auth_token).get("success", True):
        services_repaired += 1

    print("\nðŸ”§ Repairing Bridge Services...")
    if repair_bridge_services(auth_token).get("success", True):
        services_repaired += 1

    print("\nðŸ”§ Repairing Oracle Services...")
    if repair_oracle_services(auth_token).get("success", True):
        services_repaired += 1

    print("\nðŸ”§ Repairing Explorer Service...")
    if repair_explorer_service(auth_token).get("success", True):
        services_repaired += 1

    print(
        f"\nâœ… Blockchain module repair completed: {services_repaired}/5 services repaired"
    )
    return services_repaired >= 3


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
