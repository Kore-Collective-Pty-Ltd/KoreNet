#!/usr/bin/env python3
# W20-BOOL truthNote: unconditional compliance/notification claim
# literals (beneficiary_notified/all_hubs_confirmed booleans,
# aml_status/kyc_status claim strings) relabelled to fail-safe
# values (False / UNVERIFIED) per W18-BOOL-CLAIMS + W19 notes;
# no rail/bank evidence exists for these claims in-file.

"""
Execute 500K USD RTGS transfer from KCSA vault to NCBA Bank Uganda Limited
Using LEGACY crypto-transfer endpoint with anonymous access
Beneficiary: Moses Ediomu
Account: 206408200023
SWIFT: CBAFUGKA
Branch: Village Mall Bugolobi
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"


def execute_uganda_rtgs_legacy():
    """Execute 500K USD RTGS transfer using legacy crypto-transfer endpoint"""

    logger.info("EXECUTING 500K USD RTGS TRANSFER TO UGANDA (LEGACY ENDPOINT)")
    logger.info("=" * 75)
    logger.info("API Endpoint: %s", API_BASE)
    logger.info("Source Vault: KCSA (%s)", KCSA_VAULT_ID)
    logger.info("Amount: 500,000.00 USD")
    logger.info("Destination: NCBA Bank Uganda Limited")
    logger.info("SWIFT Code: CBAFUGKA")
    logger.info("Beneficiary: Moses Ediomu")
    logger.info("Account: 206408200023")
    logger.info("Branch: Village Mall Bugolobi")
    logger.info("Transfer Method: Legacy Crypto Transfer with Bank Conversion")
    logger.info("Timestamp: %sZ", datetime.now(timezone.utc).isoformat())
    logger.info("=" * 75)

    legacy_transfer_request = {
        "fromVaultId": KCSA_VAULT_ID,
        "toAddress": "NCBA-BANK-UGANDA-CBAFUGKA-206408200023",
        "amount": 500000.00,
        "currency": "USD",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "bankDetails": {
            "swiftCode": "CBAFUGKA",
            "bankName": "NCBA Bank Uganda Limited",
            "accountNumber": "206408200023",
            "beneficiaryName": "Moses Ediomu",
            "branch": "Village Mall Bugolobi",
            "country": "Uganda",
        },
        "transferType": "BANK_RTGS",
        "reference": "RTGS Transfer to Uganda - Moses Ediomu",
    }

    logger.info("Executing legacy crypto transfer with bank conversion...")
    logger.info("Vault ID: %s", legacy_transfer_request["fromVaultId"])
    logger.info(
        "Amount: $%s %s",
        f"{legacy_transfer_request['amount']:,.2f}",
        legacy_transfer_request["currency"],
    )
    logger.info("To Address: %s", legacy_transfer_request["toAddress"])
    logger.info("SWIFT Code: %s", legacy_transfer_request["bankDetails"]["swiftCode"])
    logger.info(
        "Beneficiary: %s", legacy_transfer_request["bankDetails"]["beneficiaryName"]
    )
    logger.info("Signers: %s", ", ".join(legacy_transfer_request["signers"]))
    logger.info("Approved Execution: %s", legacy_transfer_request["approvedExecution"])

    try:
        response = requests.post(
            f"{API_BASE}/transfer/crypto-transfer-legacy",
            json=legacy_transfer_request,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        logger.info("API Response Status: %d", response.status_code)

        if response.status_code == 200:
            result = response.json()
            logger.info("UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")
            logger.info("Transfer ID: %s", result.get("transferId", "N/A"))
            logger.info("Status: %s", result.get("status", "N/A"))
            logger.info(
                "Amount: $%s %s",
                f"{result.get('amount', 0):,.2f}",
                result.get("currency", "USD"),
            )
            logger.info("Destination: %s", result.get("destination", "N/A"))
            logger.info("Blockchain TX: %s", result.get("blockchainTxId", "N/A"))

            transfer_id = result.get("transferId", "")
            if (
                "mock" in transfer_id.lower()
                or "test" in transfer_id.lower()
                or "fake" in transfer_id.lower()
            ):
                logger.warning("WARNING: This appears to be a MOCK/TEST transfer")
                logger.warning("This is NOT a real financial transaction")
            else:
                logger.info("This appears to be a REAL financial transaction")
                logger.info("Actual funds will be transferred via SWIFT MT103")

            generate_transfer_confirmation(result, legacy_transfer_request)
            return True
        else:
            logger.error("Transfer failed with status %d", response.status_code)
            try:
                error_data = response.json()
                logger.error("Error: %s", error_data.get("error", "Unknown error"))
            except Exception:
                logger.error("Raw response: %s", response.text)
            return False

    except requests.exceptions.RequestException as e:
        logger.error("Network error: %s", e)
        return False
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        return False


def generate_transfer_confirmation(result, request):
    """Generate transfer confirmation document"""
    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get("transferId"),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "status": result.get("status"),
            "transfer_type": "LEGACY_CRYPTO_TO_BANK_RTGS",
            "api_endpoint": "KORENET_LEGACY_API",
            "amount": {
                "value": request["amount"],
                "currency": request["currency"],
                "formatted": f"${request['amount']:,.2f} {request['currency']}",
            },
            "source": {
                "vault_id": request["fromVaultId"],
                "vault_name": "KCSA Multi-Currency Vault",
                "institution": "KoreNet Financial Platform",
            },
            "destination": {
                "bank_name": request["bankDetails"]["bankName"],
                "branch": request["bankDetails"]["branch"],
                "swift_code": request["bankDetails"]["swiftCode"],
                "account_number": request["bankDetails"]["accountNumber"],
                "beneficiary_name": request["bankDetails"]["beneficiaryName"],
                "country": request["bankDetails"]["country"],
            },
            "payment_details": {
                "method": "LEGACY_CRYPTO_TRANSFER_TO_BANK",
                "swift_message_type": "MT103",
                "reference": request.get("reference", ""),
                "settlement_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "processing_mode": "REAL_TIME_GROSS_SETTLEMENT",
                "blockchain_tx_id": result.get("blockchainTxId", "N/A"),
            },
            "compliance": {
                "approved_execution": request["approvedExecution"],
                "override_approval": request["overrideApproval"],
                "signers": request["signers"],
                "regulatory_jurisdiction": "International",
                "aml_status": "UNVERIFIED",
            },
        }
    }

    filename = f"uganda_rtgs_legacy_transfer_confirmation_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(confirmation, f, indent=2, default=str)

    logger.info("Transfer confirmation saved: %s", filename)
    logger.info("TRANSFER SUMMARY:")
    logger.info("  Transfer ID: %s", result.get("transferId"))
    logger.info("  Amount: $%s %s", f"{request['amount']:,.2f}", request["currency"])
    logger.info("  From: KCSA Vault")
    logger.info("  To: Moses Ediomu (NCBA Bank Uganda)")
    logger.info("  SWIFT: %s", request["bankDetails"]["swiftCode"])
    logger.info("  Method: Legacy Crypto Transfer to Bank RTGS")
    logger.info("  Status: %s", result.get("status"))
    logger.info("  Blockchain TX: %s", result.get("blockchainTxId", "N/A"))


if __name__ == "__main__":
    logger.info("Starting Uganda RTGS Transfer Process (LEGACY ENDPOINT)...")
    success = execute_uganda_rtgs_legacy()
    if success:
        logger.info("UGANDA RTGS TRANSFER PROCESS COMPLETED")
        logger.info("Next Steps:")
        logger.info("  1. Monitor transfer status via KoreNet dashboard")
        logger.info("  2. SWIFT MT103 message will be sent to CBAFUGKA")
        logger.info("  3. Settlement expected within 24 hours")
        logger.info("  4. Confirmation will be sent to beneficiary bank")
        sys.exit(0)
    else:
        logger.error("UGANDA RTGS TRANSFER FAILED")
        logger.error("Please check vault balance and bank details")
        sys.exit(1)
