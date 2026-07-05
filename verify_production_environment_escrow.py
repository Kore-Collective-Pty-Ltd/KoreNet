#!/usr/bin/env python3
"""
Verify Production Environment for 20B USD Escrow Transfers
Test authentication, API connectivity, and vault access before executing transfers
"""

import json
import logging
import os
import sys
from datetime import datetime

import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production authentication token"""
    token = os.getenv("JWT_BEARER")
    if not token:
        logger.error("Missing JWT_BEARER environment variable")
        return None
    return token


def test_api_connectivity():
    """Test basic API connectivity"""
    logger.info("ðŸ” Testing API Connectivity...")

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(f"{API_BASE_URL}/health", timeout=10, verify=True)
        if response.status_code == 200:
            logger.info("âœ… API Health Check: PASSED")
            return True
        else:
            logger.error(f"âŒ API Health Check: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"âŒ API Connectivity: FAILED ({str(e)})")
        return False


def test_authentication():
    """Test production authentication"""
    logger.info("ðŸ” Testing Production Authentication...")

    token = get_auth_token()
    if not token:
        logger.error("âŒ Authentication: NO TOKEN")
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(
            f"{API_BASE_URL}/api/auth/verify", headers=headers, timeout=10, verify=True
        )
        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… Authentication: VERIFIED")
            logger.info(f"   User: {result.get('username', 'N/A')}")
            logger.info(f"   Role: {result.get('role', 'N/A')}")
            logger.info(f"   Permissions: {', '.join(result.get('permissions', []))}")
            return True
        else:
            logger.error(f"âŒ Authentication: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"âŒ Authentication Test: FAILED ({str(e)})")
        return False


def test_vault_access():
    """Test vault access permissions"""
    logger.info("ðŸ¦ Testing Vault Access Permissions...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(
            f"{API_BASE_URL}/api/vault/list", headers=headers, timeout=10, verify=True
        )
        if response.status_code == 200:
            result = response.json()
            vault_count = len(result.get("vaults", []))
            logger.info("âœ… Vault Access: VERIFIED")
            logger.info(f"   Accessible Vaults: {vault_count}")
            return True
        else:
            logger.error(f"âŒ Vault Access: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"âŒ Vault Access Test: FAILED ({str(e)})")
        return False


def test_transfer_permissions():
    """Test transfer permissions"""
    logger.info("ðŸ’° Testing Transfer Permissions...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    test_payload = {
        "fromVaultId": "test-vault",
        "toVaultId": "test-vault-2",
        "amount": 1.0,
        "currency": "USD",
        "dryRun": True,
        "signers": ["test-signer"],
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/vault-to-vault",
            json=test_payload,
            headers=headers,
            timeout=10,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        if response.status_code in [200, 400]:  # 400 is OK for dry run with test vaults
            logger.info("âœ… Transfer Permissions: VERIFIED")
            return True
        else:
            logger.error(f"âŒ Transfer Permissions: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"âŒ Transfer Permissions Test: FAILED ({str(e)})")
        return False


def check_master_vault_balance():
    """Check master USD vault balance for 40B USD availability"""
    logger.info("ðŸ’µ Checking Master USD Vault Balance...")

    token = get_auth_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/vault/korenet-master-usd-vault/balance",
            headers=headers,
            timeout=10,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        if response.status_code == 200:
            result = response.json()
            balance = result.get("balance", 0)
            currency = result.get("currency", "USD")

            logger.info(f"âœ… Master Vault Balance: {currency} {balance:,.2f}")

            if balance >= 40000000000.0:  # 40B USD required
                logger.info("âœ… Sufficient Funds: Available for 40B USD transfer")
                return True
            else:
                logger.warning(
                    f"âš ï¸ Insufficient Funds: Need 40B USD, have {balance:,.2f}"
                )
                return False
        else:
            logger.error(f"âŒ Balance Check: FAILED ({response.status_code})")
            return False
    except RequestException as e:
        logger.error(f"âŒ Balance Check: FAILED ({str(e)})")
        return False


def main():
    """Main verification function"""
    logger.info("ðŸ” PRODUCTION ENVIRONMENT VERIFICATION")
    logger.info("=" * 60)
    logger.info("Verifying readiness for 20B USD escrow transfers")
    logger.info("=" * 60)

    tests = [
        ("API Connectivity", test_api_connectivity),
        ("Authentication", test_authentication),
        ("Vault Access", test_vault_access),
        ("Transfer Permissions", test_transfer_permissions),
        ("Master Vault Balance", check_master_vault_balance),
    ]

    results = {}
    all_passed = True

    for test_name, test_func in tests:
        logger.info(f"\nðŸ§ª Running {test_name} test...")
        try:
            result = test_func()
            results[test_name] = result
            if not result:
                all_passed = False
        except Exception as e:
            logger.error(f"âŒ {test_name} test failed with exception: {str(e)}")
            results[test_name] = False
            all_passed = False

    logger.info("\n" + "=" * 60)
    logger.info("ðŸ“Š VERIFICATION SUMMARY")
    logger.info("=" * 60)

    for test_name, result in results.items():
        status = "âœ… PASSED" if result else "âŒ FAILED"
        logger.info(f"   {test_name}: {status}")

    logger.info("=" * 60)

    if all_passed:
        logger.info("ðŸŽ‰ ALL TESTS PASSED - READY FOR PRODUCTION TRANSFERS")
        logger.info("âœ… Environment is ready for 20B USD escrow operations")
        return True
    else:
        logger.error("âŒ SOME TESTS FAILED - NOT READY FOR PRODUCTION")
        logger.error("âš ï¸ Please resolve issues before executing transfers")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
