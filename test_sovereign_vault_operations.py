#!/usr/bin/env python3
"""
Test Sovereign Vault Operations
Comprehensive testing of Kore_Sasfin and Kore_Capitec vault functionality
"""

import json
import logging
import os
import sys
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
VAULT_URL = f"{API_BASE_URL}/vault"
TRANSFER_URL = f"{API_BASE_URL}/transfer"


def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("Missing KORENET_PROD_TOKEN environment variable")
        sys.exit(1)

    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Mode": "PRODUCTION",
    }


def test_vault_balance(vault_id, vault_name, expected_balance):
    """Test vault balance verification"""
    logger.info(f"ðŸ” Testing {vault_name} balance...")

    headers = get_auth_headers()

    try:
        response = requests.get(
            f"{VAULT_URL}/{vault_id}/balance",
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            balance = result.get("balance", 0)

            if balance >= expected_balance * 0.9:  # Allow 10% variance
                logger.info(f"âœ… {vault_name} Balance Test PASSED: R{balance:,.2f}")
                return True
            else:
                logger.error(
                    f"âŒ {vault_name} Balance Test FAILED: R{balance:,.2f} (Expected: R{expected_balance:,.2f})"
                )
                return False
        else:
            logger.error(f"âŒ {vault_name} Balance API Error: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"âŒ {vault_name} Balance Test Error: {str(e)}")
        return False


def test_card_transaction(vault_id, card_id):
    """Test card transaction processing"""
    logger.info("ðŸ’³ Testing Mastercard transaction...")

    headers = get_auth_headers()

    payload = {
        "cardId": card_id,
        "amount": 100.0,  # Small test amount
        "currency": "ZAR",
        "merchantName": "TEST_MERCHANT",
        "transactionType": "purchase",
        "authorizedSigners": ["General Benjii", "BW Maiden"],
    }

    try:
        response = requests.post(
            f"{VAULT_URL}/{vault_id}/card-transaction",
            json=payload,
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            transaction_id = result.get("transactionId")
            logger.info(f"âœ… Card Transaction Test PASSED: {transaction_id}")
            return True
        else:
            logger.warning(
                f"âš ï¸ Card Transaction Test: {response.status_code} - {response.text}"
            )
            return False

    except Exception as e:
        logger.warning(f"âš ï¸ Card Transaction Test Error: {str(e)}")
        return False


def test_vault_transfer(from_vault_id, to_vault_id):
    """Test vault-to-vault transfer"""
    logger.info("ðŸ’¸ Testing vault-to-vault transfer...")

    headers = get_auth_headers()

    payload = {
        "fromVaultId": from_vault_id,
        "toVaultId": to_vault_id,
        "amount": 1000.0,  # Small test amount
        "currency": "ZAR",
        "signers": ["General Benjii", "BW Maiden"],
        "reference": f"TEST_TRANSFER_{datetime.now().strftime('%Y%m%d%H%M%S')}",
    }

    try:
        response = requests.post(
            f"{TRANSFER_URL}/vault-to-vault",
            json=payload,
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            transfer_id = result.get("transferId")
            logger.info(f"âœ… Vault Transfer Test PASSED: {transfer_id}")
            return True
        else:
            logger.warning(
                f"âš ï¸ Vault Transfer Test: {response.status_code} - {response.text}"
            )
            return False

    except Exception as e:
        logger.warning(f"âš ï¸ Vault Transfer Test Error: {str(e)}")
        return False


def test_drawdown_functionality(vault_id):
    """Test drawdown functionality"""
    logger.info("ðŸ’° Testing drawdown functionality...")

    headers = get_auth_headers()

    payload = {
        "fromVaultId": vault_id,
        "amount": 500.0,  # Small test amount
        "currency": "ZAR",
        "settlementMode": "T+0",
        "realTimeSettlement": True,
        "purpose": "Test Drawdown",
        "authorizedSigners": ["General Benjii", "BW Maiden"],
    }

    try:
        response = requests.post(
            f"{TRANSFER_URL}/vault-drawdown",
            json=payload,
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            drawdown_id = result.get("transferId")
            logger.info(f"âœ… Drawdown Test PASSED: {drawdown_id}")
            return True
        else:
            logger.warning(
                f"âš ï¸ Drawdown Test: {response.status_code} - {response.text}"
            )
            return False

    except Exception as e:
        logger.warning(f"âš ï¸ Drawdown Test Error: {str(e)}")
        return False


def run_comprehensive_tests():
    """Run comprehensive test suite"""
    logger.info("ðŸ§ª COMPREHENSIVE SOVEREIGN VAULT TESTING")
    logger.info("=" * 60)

    test_vaults = {
        "Kore_Sasfin": {
            "vault_id": "sasfin-sovereign_perpetual_vault-78602509692",
            "expected_balance": 10000000000.0,
        },
        "Kore_Capitec": {
            "vault_id": "capitec-sovereign_perpetual_vault-1560706447",
            "expected_balance": 10000000000.0,
            "card_id": "mastercard-paired",
        },
    }

    test_results = {}

    logger.info("\nðŸ“ TEST 1: Vault Balance Verification")
    for vault_name, vault_data in test_vaults.items():
        result = test_vault_balance(
            vault_data["vault_id"], vault_name, vault_data["expected_balance"]
        )
        test_results[f"{vault_name}_balance"] = result

    logger.info("\nðŸ“ TEST 2: Card Transaction Processing")
    if "card_id" in test_vaults["Kore_Capitec"]:
        result = test_card_transaction(
            test_vaults["Kore_Capitec"]["vault_id"],
            test_vaults["Kore_Capitec"]["card_id"],
        )
        test_results["card_transaction"] = result

    logger.info("\nðŸ“ TEST 3: Vault-to-Vault Transfer")
    result = test_vault_transfer(
        test_vaults["Kore_Sasfin"]["vault_id"], test_vaults["Kore_Capitec"]["vault_id"]
    )
    test_results["vault_transfer"] = result

    logger.info("\nðŸ“ TEST 4: Drawdown Functionality")
    result = test_drawdown_functionality(test_vaults["Kore_Capitec"]["vault_id"])
    test_results["drawdown"] = result

    logger.info("\n" + "=" * 60)
    logger.info("ðŸ“Š TEST RESULTS SUMMARY")
    logger.info("=" * 60)

    passed_tests = sum(1 for result in test_results.values() if result)
    total_tests = len(test_results)

    for test_name, result in test_results.items():
        status = "âœ… PASSED" if result else "âŒ FAILED"
        logger.info(f"{test_name}: {status}")

    logger.info("=" * 60)
    logger.info(f"OVERALL: {passed_tests}/{total_tests} tests passed")

    if passed_tests == total_tests:
        logger.info("ðŸŽ¯ ALL TESTS PASSED - Sovereign vaults fully operational!")
        return True
    else:
        logger.warning(
            f"âš ï¸ {total_tests - passed_tests} tests failed - Review implementation"
        )
        return False


if __name__ == "__main__":
    success = run_comprehensive_tests()
    sys.exit(0 if success else 1)
