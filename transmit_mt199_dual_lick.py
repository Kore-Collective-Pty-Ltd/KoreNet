#!/usr/bin/env python3
"""
MT199 Transmission with Dual LICK Authentication (Universal + Sovereign)

This script transmits the MT199 message from Citibank NY to Investec using:
- Universal LICK (HMAC-SHA256) for HTTP authentication
- Sovereign LICK (HMAC-SHA512) for additional vault-context stamping
- Production JWT Bearer token authentication

Usage:
    export KORE_LICK_HMAC_KEY="<from Azure Key Vault>"
    export KORENET_PROD_TOKEN="<JWT Bearer token>"
    python3 transmit_mt199_dual_lick.py
"""

import os
import sys
import json
import hmac
import hashlib
import base64
import logging
from datetime import datetime, timezone
from typing import Dict, Any

try:
    import requests
    from requests.exceptions import RequestException
except ImportError:
    print("⚠️  requests library not found. Install with: pip install requests")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("mt199_dual_lick_transmission.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# MT199 Details
MT199_REFERENCE = "MT199-20251124-17640086"
UETR = "ad872ffb-f900-4610-8975-ba28cf3beb7d"
KORE_ID = "KORE-MT199-20251124182403-345DE52D"

# Sender (Citibank NY - Kore Collective)
SENDER_BIC = "CITIUS33XXX"
SENDER_NAME = "Kore Collective Pty Ltd"
SENDER_VAULT_ID = "KORE-COLLECTIVE-CITIBANK-1T"

# Receiver (Investec - Homesteadharbor)
RECEIVER_BIC = "IVESZAJJXXX"
RECEIVER_NAME = "Homesteadharbor Investment (Pty) Ltd"
RECEIVER_ACCOUNT = "10013767685"


def fetch_lick_hmac_key() -> bytes:
    """Fetch LICK HMAC key from environment or Azure Key Vault"""
    # First try environment variable
    env_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not env_key:
        raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
    if env_key:
        logger.info("✅ Using LICK HMAC key from environment variable")
        try:
            # Try base64 decode
            return base64.b64decode(env_key)
        except:
            return env_key.encode("utf-8")

    # Try Azure Key Vault with service principal
    try:
        from azure.identity import ClientSecretCredential
        from azure.keyvault.secrets import SecretClient

        creds_json = os.getenv("Azure_Service_Principal")
        if creds_json:
            creds = json.loads(creds_json)
            credential = ClientSecretCredential(
                tenant_id=creds["tenantId"],
                client_id=creds["clientId"],
                client_secret=creds["clientSecret"],
            )

            vault_url = "https://koreconfigsa.vault.azure.net"
            secret_client = SecretClient(vault_url=vault_url, credential=credential)
            secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")

            logger.info("✅ Fetched LICK HMAC key from Azure Key Vault")
            try:
                return base64.b64decode(secret.value)
            except:
                return secret.value.encode("utf-8")
    except Exception as e:
        logger.error(f"❌ Failed to fetch LICK HMAC key: {e}")

    raise RuntimeError(
        "LICK HMAC key not available. Set KORE_LICK_HMAC_KEY environment variable."
    )


def generate_universal_lick_signature(
    payload_str: str, timestamp: str, hmac_key: bytes
) -> str:
    """Generate Universal LICK signature (HMAC-SHA256)

    Format: HMAC-SHA256({payload}{timestamp})
    Returns: base64-encoded signature
    """
    message = f"{payload_str}{timestamp}"
    signature = hmac.new(hmac_key, message.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(signature).decode("utf-8")


def generate_sovereign_lick_signature(
    payload_str: str, timestamp: str, vault_id: str, hmac_key: bytes
) -> str:
    """Generate Sovereign LICK signature (HMAC-SHA512)

    Format: HMAC-SHA512(SOVEREIGN|{vault_id}|{payload}{timestamp})
    Returns: hex-encoded signature
    """
    vault_context = f"SOVEREIGN|{vault_id}|{payload_str}{timestamp}"
    signature = hmac.new(
        hmac_key, vault_context.encode("utf-8"), hashlib.sha512
    ).digest()
    return signature.hex()


def transmit_mt199_with_dual_lick() -> Dict[str, Any]:
    """Transmit MT199 with Universal LICK (HTTP auth) and Sovereign LICK (vault stamp)"""
    logger.info("=" * 100)
    logger.info("🚀 MT199 TRANSMISSION WITH DUAL LICK AUTHENTICATION")
    logger.info("=" * 100)
    logger.info(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    logger.info(f"MT199 Reference: {MT199_REFERENCE}")
    logger.info(f"UETR: {UETR}")
    logger.info(f"KoreID: {KORE_ID}")
    logger.info("=" * 100)

    # Fetch authentication credentials
    try:
        hmac_key = fetch_lick_hmac_key()
        logger.info(f"✅ LICK HMAC key loaded ({len(hmac_key)} bytes)")
    except Exception as e:
        logger.error(f"❌ Failed to load LICK HMAC key: {e}")
        return {"success": False, "error": f"LICK HMAC key not available: {e}"}

    jwt_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not jwt_token:
        logger.error("❌ JWT Bearer token not available")
        return {
            "success": False,
            "error": "JWT Bearer token not available. Set KORENET_PROD_TOKEN or JWT_BEARER.",
        }

    logger.info(f"✅ JWT Bearer token loaded ({len(jwt_token)} chars)")

    # Prepare MT199 narrative
    narrative_lines = [
        f"TO: INVESTEC BANK LIMITED",
        f"SWIFT: {RECEIVER_BIC}",
        f"BRANCH: INVESTEC BANK GRAYSTON DRIVE",
        f"",
        f"FROM: CITIBANK N.A.",
        f"SWIFT: {SENDER_BIC}",
        f"",
        f"SUBJECT: PROOF OF FUNDS - CREDIT LINE NOTIFICATION",
        f"",
        f"THIS MESSAGE CONFIRMS THAT CITIBANK N.A. HAS ESTABLISHED",
        f"A REVOLVING CREDIT FACILITY FOR KORE COLLECTIVE PTY LTD",
        f"REGISTRATION NUMBER: 2020/118214/07",
        f"",
        f"TOTAL CREDIT FACILITY: USD 1,000,000,000,000.00",
        f"FACILITY TYPE: REVOLVING CREDIT LINE",
        f"STATUS: ACTIVE AND FULLY OPERATIONAL",
        f"",
        f"PROOF OF FUNDS NOTIFICATION:",
        f"AMOUNT: USD 20,000,000,000.00",
        f"(TWENTY BILLION UNITED STATES DOLLARS)",
        f"",
        f"BENEFICIARY: {RECEIVER_NAME}",
        f"ACCOUNT NUMBER: {RECEIVER_ACCOUNT}",
        f"BANK: INVESTEC BANK LIMITED",
        f"SWIFT: {RECEIVER_BIC}",
        f"",
        f"REFERENCE: {MT199_REFERENCE}",
        f"KOREID: {KORE_ID}",
        f"UETR: {UETR}",
        f"",
        f"/ACK/REQUEST ACKNOWLEDGMENT",
    ]

    # Generate timestamp
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))

    # Generate Sovereign LICK signature for DigitalStamp
    # This is for documentation/vault context, not HTTP auth
    sovereign_sig = generate_sovereign_lick_signature(
        "", timestamp, SENDER_VAULT_ID, hmac_key
    )

    # Prepare MT199 request payload (FINAL version that will be sent)
    mt199_request = {
        "MessageId": MT199_REFERENCE,
        "RelatedReference": KORE_ID,
        "Narrative": narrative_lines,
        "SenderBic": SENDER_BIC,
        "ReceiverBic": RECEIVER_BIC,
        "AuthorizedOfficers": {
            "BW Maiden": "Governor",
            "General Benjii": "Co-Signer",
            "Kore Society": "Sovereign DAO Cooperative",
        },
        "DigitalStamp": f"SOVEREIGN-LICK:{sovereign_sig[:64]}",  # Include sovereign stamp
    }

    # Serialize to compact JSON (EXACTLY what will be sent)
    payload_str = json.dumps(mt199_request, separators=(",", ":"), ensure_ascii=False)

    logger.info(f"   📦 Payload size: {len(payload_str)} bytes")
    logger.info(f"   🔐 Timestamp: {timestamp}")

    # Generate Universal LICK signature for HTTP authentication
    # This MUST be computed over the EXACT payload we're sending
    universal_sig = generate_universal_lick_signature(payload_str, timestamp, hmac_key)

    logger.info(f"   ✅ Universal LICK (SHA256): {universal_sig[:32]}...")
    logger.info(f"   ✅ Sovereign LICK (SHA512): {sovereign_sig[:32]}...")

    # Prepare headers with Universal LICK for HTTP auth
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": timestamp,
        "x-lick-sig": universal_sig,  # Universal LICK for HTTP authentication
        "x-sentinel-trace": UETR,
        "x-krpt-route": "swift-mt199",
    }

    # Transmit to KoreNet SWIFT API
    url = f"{KORENET_API_URL}/swift/mt199"

    try:
        logger.info(f"   📡 POST {url}")
        logger.info(f"   🏦 From: {SENDER_NAME} ({SENDER_BIC})")
        logger.info(f"   🏦 To: {RECEIVER_NAME} ({RECEIVER_BIC})")
        logger.info(f"   💰 Amount: USD 20,000,000,000.00")

        response = requests.post(
            url,
            data=payload_str,  # Send the EXACT string we signed
            headers=headers,
            timeout=30,
        )

        logger.info(f"   📊 Response Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            logger.info("=" * 100)
            logger.info("✅ MT199 TRANSMITTED SUCCESSFULLY")
            logger.info("=" * 100)

            try:
                response_data = response.json()
            except:
                response_data = {"raw_response": response.text}

            logger.info(f"Response: {json.dumps(response_data, indent=2)}")

            return {
                "success": True,
                "status_code": response.status_code,
                "response": response_data,
                "mt199_reference": MT199_REFERENCE,
                "uetr": UETR,
                "kore_id": KORE_ID,
                "universal_lick": universal_sig[:32] + "...",
                "sovereign_lick": sovereign_sig[:32] + "...",
            }
        else:
            logger.warning("=" * 100)
            logger.warning(f"⚠️  MT199 TRANSMISSION FAILED: {response.status_code}")
            logger.warning("=" * 100)
            logger.warning(f"Response: {response.text}")

            return {
                "success": False,
                "status_code": response.status_code,
                "error": response.text,
                "mt199_reference": MT199_REFERENCE,
            }

    except RequestException as e:
        logger.error("=" * 100)
        logger.error(f"❌ CONNECTION ERROR")
        logger.error("=" * 100)
        logger.error(f"Error: {e}")

        return {
            "success": False,
            "error": f"Connection error: {e}",
        }


def save_transmission_report(result: Dict[str, Any]):
    """Save transmission report to file"""
    output_dir = "mt199_dual_lick_transmission_reports"
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_filename = f"mt199_dual_lick_transmission_{timestamp}.json"
    report_path = os.path.join(output_dir, report_filename)

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "transmission_result": result,
        "configuration": {
            "api_url": KORENET_API_URL,
            "mt199_reference": MT199_REFERENCE,
            "uetr": UETR,
            "kore_id": KORE_ID,
            "sender_bic": SENDER_BIC,
            "receiver_bic": RECEIVER_BIC,
            "sender_vault_id": SENDER_VAULT_ID,
        },
    }

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    logger.info(f"✅ Transmission report saved: {report_path}")
    return report_path


def main():
    """Main execution function"""
    logger.info("\n" + "=" * 100)
    logger.info("MT199 DUAL LICK TRANSMISSION SCRIPT")
    logger.info("=" * 100)

    # Transmit MT199
    result = transmit_mt199_with_dual_lick()

    # Save report
    report_path = save_transmission_report(result)

    logger.info("\n" + "=" * 100)
    logger.info("FINAL SUMMARY")
    logger.info("=" * 100)
    logger.info(f"Success: {result.get('success', False)}")
    logger.info(f"MT199 Reference: {MT199_REFERENCE}")
    logger.info(f"UETR: {UETR}")
    logger.info(f"Report: {report_path}")
    logger.info("=" * 100)

    return result


if __name__ == "__main__":
    result = main()
    sys.exit(0 if result.get("success") else 1)
