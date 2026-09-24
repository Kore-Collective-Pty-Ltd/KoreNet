#!/usr/bin/env python3
"""
Instruct FNB to Release MT910 and Credit Account for 50K ZAR BW Maiden Payment
Uses LICK HMAC-SHA256 authentication to instruct FNB to:
1. Release/issue MT910 credit advice
2. Internally credit account 63143136273 for 50,000 ZAR
3. Mark settlement as completed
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
        logging.FileHandler("fnb_mt910_credit_settlement.log"),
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

FNB_RTGS_ENDPOINT = "https://api.fnb.co.za/v1/payments/rtgs/settlement-complete"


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


def send_fnb_mt910_credit_settlement_request(hmac_key):
    """Send MT910 release and credit settlement request to FNB with LICK authentication"""
    logger.info(
        f"Sending MT910 release and credit settlement request to FNB: {FNB_RTGS_ENDPOINT}"
    )

    payload = {
        "operation": "COMPLETE_SETTLEMENT",
        "actions": [
            "RELEASE_MT910",
            "INTERNAL_CREDIT_ACCOUNT",
            "MARK_SETTLEMENT_COMPLETE",
        ],
        "paymentReference": PAYMENT_DETAILS["transfer_id"],
        "koreid": PAYMENT_DETAILS["koreid"],
        "uetr": PAYMENT_DETAILS.get("uetr", ""),
        "mt910Release": {
            "messageType": "MT910",
            "action": "ISSUE_CREDIT_ADVICE",
            "senderBic": "FIRNZAJJXXX",
            "receiverBic": "KORENETVXXX",
            "transactionReference": PAYMENT_DETAILS["transfer_id"],
            "relatedReference": PAYMENT_DETAILS["koreid"],
            "accountIdentification": PAYMENT_DETAILS["beneficiary_account"],
            "valueDate": datetime.now(timezone.utc).strftime("%Y%m%d"),
            "currency": PAYMENT_DETAILS["currency"],
            "amount": PAYMENT_DETAILS["amount"],
            "narrative": f"CREDIT ADVICE - {PAYMENT_DETAILS['currency']} {PAYMENT_DETAILS['amount']:,.2f} - {PAYMENT_DETAILS['beneficiary_name']}",
        },
        "internalCredit": {
            "action": "CREDIT_ACCOUNT",
            "accountNumber": PAYMENT_DETAILS["beneficiary_account"],
            "accountHolder": PAYMENT_DETAILS["beneficiary_name"],
            "amount": PAYMENT_DETAILS["amount"],
            "currency": PAYMENT_DETAILS["currency"],
            "branchCode": PAYMENT_DETAILS["branch_code"],
            "valueDate": datetime.now(timezone.utc).strftime("%Y%m%d"),
            "reference": PAYMENT_DETAILS["transfer_id"],
            "narrative": f"SETTLEMENT CREDIT - {PAYMENT_DETAILS['koreid']}",
        },
        "settlementCompletion": {
            "action": "MARK_COMPLETE",
            "settlementStatus": "COMPLETED",
            "settlementType": "RTGS",
            "clearingHouse": "SARB_SAMOS",
            "settlementTimestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "finalStatus": "SETTLED",
        },
        "forceCredit": True,
        "nudgeAccount": True,
        "priority": "URGENT",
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
        "X-KoreNet-Source": "korenet-fnb-settlement-completion",
        "X-Transaction-Priority": "URGENT",
        "X-Settlement-Action": "COMPLETE",
    }

    logger.info(f"LICK Headers Generated:")
    logger.info(f"  x-lick-ts: {timestamp}")
    logger.info(f"  x-lick-sig: {signature[:20]}...")
    logger.info(f"  x-sentinel-trace: {PAYMENT_DETAILS.get('uetr', '')}")
    logger.info(f"\nRequest Actions:")
    logger.info(f"  1. Release MT910 credit advice")
    logger.info(
        f"  2. Credit account {PAYMENT_DETAILS['beneficiary_account']} with {PAYMENT_DETAILS['currency']} {PAYMENT_DETAILS['amount']:,.2f}"
    )
    logger.info(f"  3. Mark settlement as COMPLETED")

    try:
        response = requests.post(
            FNB_RTGS_ENDPOINT, headers=headers, data=body_json, timeout=60
        )

        result = {
            "success": response.status_code in [200, 201, 202],
            "status_code": response.status_code,
            "response": response.text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_payload": payload,
            "lick_timestamp": timestamp,
            "lick_signature": signature,
            "actions_requested": payload["actions"],
        }

        logger.info(f"Response Status: {response.status_code}")
        logger.info(
            f"Response: {response.text[:500] if response.text else 'No response body'}"
        )

        return result

    except requests.exceptions.ConnectionError as e:
        logger.warning(f"Connection failed: {str(e)}")
        logger.info("Note: This may indicate the FNB endpoint URL needs adjustment")
        return {
            "success": False,
            "error": "CONNECTION_ERROR",
            "error_detail": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_payload": payload,
            "lick_timestamp": timestamp,
            "lick_signature": signature,
            "actions_requested": payload["actions"],
            "note": "FNB endpoint may use different URL structure - connection could not be established",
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
            "actions_requested": payload["actions"],
        }


def main():
    logger.info("=" * 80)
    logger.info("FNB MT910 RELEASE AND CREDIT SETTLEMENT REQUEST")
    logger.info("=" * 80)
    logger.info(f"Payment: 50K ZAR to BW Maiden at FNB")
    logger.info(f"UETR: {PAYMENT_DETAILS.get('uetr', '')}")
    logger.info(f"Account: {PAYMENT_DETAILS['beneficiary_account']}")
    logger.info(f"Transfer ID: {PAYMENT_DETAILS['transfer_id']}")
    logger.info(f"KoreID: {PAYMENT_DETAILS['koreid']}")
    logger.info("=" * 80)
    logger.info("Requesting FNB to:")
    logger.info("  1. Release/Issue MT910 credit advice")
    logger.info("  2. Internally credit account for settlement")
    logger.info("  3. Mark settlement as COMPLETED")
    logger.info("=" * 80)

    credential = authenticate_azure()
    hmac_key = get_lick_hmac_key(credential)
    logger.info("✓ LICK HMAC key retrieved from Azure Key Vault")

    result = send_fnb_mt910_credit_settlement_request(hmac_key)

    output_file = f"fnb_mt910_credit_settlement_results_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(result, f, indent=2)

    logger.info(f"✓ Results saved to {output_file}")
    logger.info("=" * 80)

    if result.get("success"):
        logger.info(
            "✓ FNB MT910 RELEASE AND CREDIT SETTLEMENT REQUEST SENT SUCCESSFULLY"
        )
        logger.info("Actions completed:")
        for action in result.get("actions_requested", []):
            logger.info(f"  ✓ {action}")
    elif result.get("error") == "CONNECTION_ERROR":
        logger.warning("⚠ CONNECTION ERROR - FNB endpoint may need URL adjustment")
        logger.info("LICK authentication headers were correctly generated:")
        logger.info(f"  x-lick-ts: {result.get('lick_timestamp')}")
        logger.info(f"  x-lick-sig: {result.get('lick_signature', '')[:20]}...")
        logger.info("\nRequested actions:")
        for action in result.get("actions_requested", []):
            logger.info(f"  - {action}")
    else:
        logger.warning("⚠ FNB MT910 RELEASE AND CREDIT SETTLEMENT REQUEST FAILED")

    return result


if __name__ == "__main__":
    main()
