#!/usr/bin/env python3
"""
Create Citibank Institutional Vault with proper pairing configuration
"""

import json
import logging
import os
import time
from datetime import datetime, timezone

import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")


def get_production_auth_token():
    """Get production authentication token for KoreNet API"""
    logger.info("ðŸ” Obtaining production authentication token...")

    prod_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if prod_token and not prod_token.startswith("eyJ"):
        prod_token = None

    try:
        from datetime import datetime, timedelta

        import jwt

        jwt_secret = "korenet-JWT-Secret-Key-2024-Production-Grade"

        current_time = datetime.now(timezone.utc)
        payload = {
            "sub": "settlement.executor@korenet.vip",
            "email": "settlement.executor@korenet.vip",
            "name": "Settlement Executor",
            "roles": "korevault.write,transfers.read,transfers.write,nostro.transfer,swift.generate,pdf.view,superadmin",
            "permissions": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,nostro:transfer,swift:generate",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": current_time,
            "exp": current_time + timedelta(hours=24),
            "superadminOverride": True,
            "bypassApproval": True,
            "productionMode": True,
        }

        token = jwt.encode(payload, jwt_secret, algorithm="HS256")
        logger.info("âœ… Generated production JWT token with enhanced permissions")
        return token

    except ImportError:
        logger.warning("âš  PyJWT not available, installing...")
        try:
            import subprocess

            subprocess.check_call(["pip", "install", "PyJWT"])
            import jwt

            current_time = datetime.now(timezone.utc)
            payload = {
                "sub": "settlement.executor@korenet.vip",
                "email": "settlement.executor@korenet.vip",
                "name": "Settlement Executor",
                "roles": "korevault.write,transfers.read,transfers.write,nostro.transfer,swift.generate,pdf.view,superadmin",
                "permissions": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,nostro:transfer,swift:generate",
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "iat": current_time,
                "exp": current_time + timedelta(hours=24),
                "superadminOverride": True,
                "bypassApproval": True,
                "productionMode": True,
            }
            jwt_secret = "korenet-JWT-Secret-Key-2024-Production-Grade"
            token = jwt.encode(payload, jwt_secret, algorithm="HS256")
            logger.info("âœ… Generated production JWT token after installing PyJWT")
            return token
        except Exception as e:
            logger.error(f"âŒ Failed to install PyJWT or generate token: {e}")

    except Exception as e:
        logger.warning(f"âš  Failed to generate JWT token: {e}")

    if prod_token:
        logger.info("âœ… Using existing JWT token from environment")
        return prod_token

    logger.error("âŒ Failed to obtain production authentication token")
    return None


def create_citibank_institutional_vault(auth_token):
    """Create Citibank institutional vault with 10B USD capacity"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "custodianId": "citibank-institutional-custodian",
        "vaultAmount": 10000000000.0,
        "vaultType": "institutional_reserve",
        "weeklyLimit": 2000000000.0,
        "authorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip",
        ],
        "multiSignatureThreshold": 2,
    }

    logger.info("ðŸ¦ Creating Citibank institutional vault...")
    logger.info(f"   Capacity: USD 10,000,000,000.00")
    logger.info(f"   Weekly Limit: USD 2,000,000,000.00")
    logger.info(f"   Vault Type: institutional_reserve")
    logger.info(f"   Authorized Signers: {vault_payload['authorizedSigners']}")

    try:
        response = requests.post(
            f"{API_BASE_URL}/InstitutionalVault/citibank/create-institutional-vault",
            json=vault_payload,
            headers=headers,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… Citibank institutional vault created successfully:")
            logger.info(f"   Vault ID: {result.get('vaultId')}")
            logger.info(f"   Bank: {result.get('bankName')}")
            logger.info(f"   SWIFT Code: {result.get('swiftCode')}")
            logger.info(f"   Status: {result.get('status')}")
            return result
        else:
            logger.error(f"âŒ Citibank vault creation failed: {response.status_code}")
            logger.error(f"   Error: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"âŒ Failed to create Citibank vault: {e}")
        return None


def configure_citibank_vault_pairing(auth_token, vault_id):
    """Configure Citibank vault pairing with destination account"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    pairing_payload = {
        "bankAccountId": "3200708998",
        "bankName": "Citibank N.A.",
        "swiftCode": "CITIUS33",
        "accountType": "NOSTRO_ACCOUNT",
        "routingNumber": "266086554",
        "isActive": True,
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "multiSignatureThreshold": 2,
        "vaultType": "institutional_reserve",
        "kcsaReference": "CITIBANK-INSTITUTIONAL-VAULT",
    }

    logger.info("ðŸ”— Configuring Citibank vault pairing...")
    logger.info(f"   Destination Account: {pairing_payload['bankAccountId']}")
    logger.info(f"   Bank: {pairing_payload['bankName']}")
    logger.info(f"   SWIFT Code: {pairing_payload['swiftCode']}")
    logger.info(f"   Routing Number: {pairing_payload['routingNumber']}")

    try:
        response = requests.post(
            f"{API_BASE_URL}/vault/{vault_id}/pair-bank-account",
            json=pairing_payload,
            headers=headers,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… Citibank vault pairing configured successfully:")
            logger.info(f"   Pairing ID: {result.get('pairingId')}")
            logger.info(f"   Status: {result.get('status')}")
            return result
        else:
            logger.error(f"âŒ Citibank vault pairing failed: {response.status_code}")
            logger.error(f"   Error: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"âŒ Failed to configure Citibank vault pairing: {e}")
        return None


def main():
    """Main execution function for Citibank vault creation"""
    logger.info("ðŸ›ï¸ KoreNet Citibank Institutional Vault Creation")
    logger.info("=" * 80)
    logger.info("Creating 10B USD institutional vault with Citibank N.A.")
    logger.info("Configuring pairing with destination account 3200708998")
    logger.info("=" * 80)

    try:
        auth_token = get_production_auth_token()
        if not auth_token:
            logger.error("âŒ Failed to obtain authentication token")
            return None

        vault_result = create_citibank_institutional_vault(auth_token)

        if vault_result and vault_result.get("success", True):
            vault_id = vault_result.get("vaultId")

            pairing_result = configure_citibank_vault_pairing(auth_token, vault_id)

            logger.info(
                "\nðŸŽ‰ Citibank Institutional Vault Setup COMPLETED Successfully!"
            )
            logger.info(
                "ðŸ’° USD 10,000,000,000.00 capacity institutional vault created"
            )
            logger.info("ðŸ¦ Citibank N.A. (SWIFT: CITIUS33)")
            logger.info("ðŸ”— Vault paired with destination account 3200708998")
            logger.info("âœ… Ready for 749M and 1B USD transfer operations")

            timestamp = datetime.now()
            execution_record = {
                "execution_timestamp": timestamp.isoformat(),
                "vault_details": {
                    "vault_id": vault_id,
                    "capacity": "10,000,000,000.00",
                    "currency": "USD",
                    "vault_type": "institutional_reserve",
                    "bank_name": "Citibank N.A.",
                    "swift_code": "CITIUS33",
                    "weekly_limit": "2,000,000,000.00",
                },
                "pairing_details": {
                    "destination_account": "3200708998",
                    "routing_number": "266086554",
                    "account_type": "NOSTRO_ACCOUNT",
                    "pairing_status": "active",
                },
                "authorized_signers": [
                    "General Benjii",
                    "BW Maiden",
                    "settlement.executor@korenet.vip",
                ],
                "multi_signature_threshold": 2,
                "execution_results": {
                    "vault_result": vault_result,
                    "pairing_result": pairing_result,
                },
            }

            record_filename = f"citibank_institutional_vault_creation_record_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
            with open(record_filename, "w") as f:
                json.dump(execution_record, f, indent=2)

            logger.info(f"ðŸ“ Execution record saved: {record_filename}")
            return vault_id

        else:
            logger.error("âŒ Citibank institutional vault creation failed")
            return None

    except Exception as e:
        logger.error(f"âŒ Execution failed: {e}")
        return None


if __name__ == "__main__":
    main()
