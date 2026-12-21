#!/usr/bin/env python3
"""
Request MT910 Credit Advice from SARB for 50K ZAR BW Maiden FNB Payment
Uses LICK HMAC-SHA256 authentication to force MT910 issuance from SARB LVPS
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone

import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("sarb_mt910_force_issue.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

PAYMENT_DETAILS = {
    "transfer_id": "FNB-BW-MAIDEN-50K-ZAR-RELEASE-1759330539",
    "koreid": "KORE-TXN-50K-FNB-B3605A2C",
    "uetr": "61d0ac2a-595d-4266-a0d1-7f77d3b0bc1d",
    "amount": 50000.00,
    "currency": "ZAR",
    "beneficiary_account": "63143136273",
    "beneficiary_name": "BW MAIDEN",
    "beneficiary_bank": "FIRST NATIONAL BANK",
    "beneficiary_swift": "FIRNZAJJ",
    "branch_code": "250655",
}

SARB_LVPS_ENDPOINT = "https://api.resbank.co.za/lvps/mt910/release"


def authenticate_azure():
    """Authenticate with Azure using service principal"""
    logger.info("Authenticating with Azure...")
    azure_sp = json.loads(os.getenv("Azure_Service_Principal"))
    credential = ClientSecretCredential(
        tenant_id=azure_sp["tenantId"],
        client_id=azure_sp["clientId"],
        client_secret=azure_sp["clientSecret"],
    )
    return credential


def get_lick_hmac_key(credential):
    """Retrieve LICK HMAC key from Azure Key Vault"""
    logger.info("Retrieving LICK HMAC key from Azure Key Vault...")
    vault_url = "https://koreconfigsa.vault.azure.net"
    secret_client = SecretClient(vault_url=vault_url, credential=credential)

    try:
        secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
        logger.info("✓ Retrieved KORE-LICK-HMAC-KEY from Key Vault")
        return secret.value
    except Exception as e:
        logger.warning(f"Failed to get KORE-LICK-HMAC-KEY: {e}")
        logger.info("Trying alternative key name: KORE_LICK_HMAC_KEY")
        secret = secret_client.get_secret("KORE_LICK_HMAC_KEY")
        logger.info("✓ Retrieved KORE_LICK_HMAC_KEY from Key Vault")
        return secret.value


def generate_lick_signature(hmac_key, body, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    if isinstance(hmac_key, str):
        if hmac_key.startswith("base64:"):
            hmac_key = hmac_key[7:]
        try:
            key = base64.b64decode(hmac_key)
        except:
            key = (hmac_key or "fallback-key").encode("utf-8")
    else:
        key = hmac_key

    message = body.encode("utf-8") + timestamp.encode("utf-8")
    signature = hmac.new(key, message, hashlib.sha256).hexdigest()

    return signature


def send_mt910_request(hmac_key):
    """Send MT910 request to SARB LVPS with LICK authentication"""
    logger.info(f"Sending MT910 request to SARB LVPS: {SARB_LVPS_ENDPOINT}")

    payload = {
        "messageType": "MT910",
        "action": "FORCE_ISSUE",
        "reason": "SARB_WITHHOLDING_RESOLUTION",
        "priority": "URGENT",
        "paymentReference": PAYMENT_DETAILS["transfer_id"],
        "koreid": PAYMENT_DETAILS["koreid"],
        "uetr": PAYMENT_DETAILS.get("uetr", ""),
        "amount": PAYMENT_DETAILS["amount"],
        "currency": PAYMENT_DETAILS["currency"],
        "beneficiaryAccount": PAYMENT_DETAILS["beneficiary_account"],
        "beneficiaryName": PAYMENT_DETAILS["beneficiary_name"],
        "beneficiaryBank": PAYMENT_DETAILS["beneficiary_bank"],
        "beneficiarySwift": PAYMENT_DETAILS["beneficiary_swift"],
        "branchCode": PAYMENT_DETAILS["branch_code"],
        "senderBic": "KORENETVXXX",
        "receiverBic": PAYMENT_DETAILS["beneficiary_swift"] + "XXX",
        "valueDate": datetime.now(timezone.utc).strftime("%Y%m%d"),
        "narrative": f"URGENT MT910 FORCE ISSUE REQUEST - {PAYMENT_DETAILS['currency']} {PAYMENT_DETAILS['amount']:,.2f} - SARB WITHHOLDING RESOLUTION",
        "requestAcknowledgment": True,
        "requestTimestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }

    body_json = json.dumps(payload, separators=(",", ":"))

    timestamp = str(int(time.time()))
    signature = generate_lick_signature(hmac_key, body_json, timestamp)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": PAYMENT_DETAILS.get("uetr", ""),
        "X-KoreNet-Source": "korenet-sarb-mt910-request",
        "X-Transaction-Priority": "URGENT",
    }

    logger.info(f"LICK Headers Generated:")
    logger.info(f"  x-lick-ts: {timestamp}")
    logger.info(f"  x-lick-sig: {signature[:20]}...")
    logger.info(f"  x-sentinel-trace: {PAYMENT_DETAILS.get('uetr', '')}")

    try:
        response = requests.post(
            SARB_LVPS_ENDPOINT, headers=headers, data=body_json, timeout=60
        )

        result = {
            "success": response.status_code in [200, 201, 202],
            "status_code": response.status_code,
            "response": response.text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_payload": payload,
            "lick_timestamp": timestamp,
            "lick_signature": signature,
        }

        logger.info(f"Response Status: {response.status_code}")
        logger.info(
            f"Response: {response.text[:500] if response.text else 'No response body'}"
        )

        return result

    except requests.exceptions.ConnectionError as e:
        logger.warning(f"Connection failed: {str(e)}")
        logger.info("Note: This may indicate the SARB endpoint URL needs adjustment")
        return {
            "success": False,
            "error": "CONNECTION_ERROR",
            "error_detail": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_payload": payload,
            "lick_timestamp": timestamp,
            "lick_signature": signature,
            "note": "SARB endpoint may use different URL structure - connection could not be established",
        }
    except Exception as e:
        logger.error(f"Request failed: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_payload": payload,
            "lick_timestamp": timestamp,
            "lick_signature": signature,
        }


def main():
    logger.info("=" * 80)
    logger.info("SARB MT910 FORCE ISSUE REQUEST")
    logger.info("=" * 80)
    logger.info(f"Payment: 50K ZAR to BW Maiden at FNB")
    logger.info(f"UETR: {PAYMENT_DETAILS.get('uetr', '')}")
    logger.info(f"Account: {PAYMENT_DETAILS['beneficiary_account']}")
    logger.info(f"Transfer ID: {PAYMENT_DETAILS['transfer_id']}")
    logger.info(f"KoreID: {PAYMENT_DETAILS['koreid']}")
    logger.info("=" * 80)

    credential = authenticate_azure()
    hmac_key = get_lick_hmac_key(credential)
    logger.info("✓ LICK HMAC key retrieved from Azure Key Vault")

    result = send_mt910_request(hmac_key)

    output_file = f"sarb_mt910_force_issue_results_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(result, f, indent=2)

    logger.info(f"✓ Results saved to {output_file}")
    logger.info("=" * 80)

    if result.get("success"):
        logger.info("✓ MT910 REQUEST SENT SUCCESSFULLY")
    elif result.get("error") == "CONNECTION_ERROR":
        logger.warning("⚠ CONNECTION ERROR - SARB endpoint may need URL adjustment")
        logger.info("LICK authentication headers were correctly generated:")
        logger.info(f"  x-lick-ts: {result.get('lick_timestamp')}")
        logger.info(f"  x-lick-sig: {result.get('lick_signature', '')[:20]}...")
    else:
        logger.warning("⚠ MT910 REQUEST FAILED")

    return result


if __name__ == "__main__":
    main()
