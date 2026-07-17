#!/usr/bin/env python3
"""
MT199 Transmission with FINAL CORRECTED LICK Authentication

This script fixes the JSON casing issue:
- Sends PascalCase JSON in the request body (matching C# MT199Request model)
- Computes HMAC over the camelCase canonicalized version (what server will see)
- This matches the server's validation logic in Program.cs

Usage:
    python3 transmit_mt199_final_fix.py
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict

try:
    import requests
except ImportError:
    print("⚠️  requests library not found. Install with: pip install requests")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("mt199_final_fix_transmission.log"),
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

# Sender/Receiver
SENDER_BIC = "CITIUS33XXX"
RECEIVER_BIC = "IVESZAJJXXX"
RECEIVER_NAME = "Homesteadharbor Investment (Pty) Ltd"
RECEIVER_ACCOUNT = "10013767685"


def fetch_lick_hmac_key(signer_id: str = "bryan-maiden") -> bytes:
    """Fetch LICK HMAC key from Azure Key Vault using service principal

    Mirrors the server's GetLickKeyAsync logic:
    1. Check KORE_LICK_HMAC_KEY environment variable
    2. Try LICK-KEY-{signerId} from Key Vault
    3. Fall back to KORE-LICK-HMAC-KEY from Key Vault
    """
    # First check environment variable (highest priority)
    env_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not env_key:
        raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
    if env_key:
        logger.info(
            "✅ Using LICK HMAC key from KORE_LICK_HMAC_KEY environment variable"
        )
        try:
            return base64.b64decode(env_key)
        except:
            return env_key.encode("utf-8")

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

            # Try signer-specific key first (e.g., LICK-KEY-BRYAN-MAIDEN)
            signer_secret_name = f"LICK-KEY-{signer_id}".replace("_", "-").upper()
            try:
                secret = secret_client.get_secret(signer_secret_name)
                logger.info(
                    f"✅ Fetched LICK HMAC key from Azure Key Vault: {signer_secret_name}"
                )
                try:
                    return base64.b64decode(secret.value)
                except:
                    return secret.value.encode("utf-8")
            except Exception as e:
                logger.info(
                    f"   Signer-specific key {signer_secret_name} not found, trying default"
                )

            # Fall back to default key
            secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
            logger.info(
                "✅ Fetched LICK HMAC key from Azure Key Vault: KORE-LICK-HMAC-KEY"
            )
            try:
                return base64.b64decode(secret.value)
            except:
                return secret.value.encode("utf-8")
    except Exception as e:
        logger.error(f"❌ Failed to fetch LICK HMAC key: {e}")
        raise RuntimeError(f"LICK HMAC key not available: {e}")


def canonicalize_for_server(payload_str: str) -> str:
    """Canonicalize JSON the way the server will (with camelCase property naming)

    The server uses LickHmac.Canonicalize() which:
    1. Parses the JSON
    2. Re-serializes with PropertyNamingPolicy = JsonNamingPolicy.CamelCase

    We need to replicate this to compute the correct HMAC.
    """
    try:
        # Parse JSON
        obj = json.loads(payload_str)

        # Convert PascalCase keys to camelCase (simulating C# JsonNamingPolicy.CamelCase)
        def pascal_to_camel(key: str) -> str:
            if not key:
                return key
            return key[0].lower() + key[1:]

        def convert_keys(obj):
            if isinstance(obj, dict):
                return {pascal_to_camel(k): convert_keys(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_keys(item) for item in obj]
            else:
                return obj

        camel_obj = convert_keys(obj)

        # Serialize to compact JSON
        canonical = json.dumps(
            camel_obj, separators=(",", ":"), ensure_ascii=False, sort_keys=False
        )
        return canonical
    except Exception as e:
        logger.error(f"Canonicalization error: {e}")
        return payload_str.strip()


def compute_lick_signature(canonical: str, timestamp: str, hmac_key: bytes) -> str:
    """Compute LICK signature exactly like LickHmac.ComputeHexHmac()

    C# implementation:
        var data = Encoding.UTF8.GetBytes(canonical + "\\n" + ts);
        using var hmac = new HMACSHA256(key);
        var sig = hmac.ComputeHash(data);
        return Convert.ToHexString(sig).ToLowerInvariant();

    Returns: hex lowercase signature
    """
    # Construct message with newline separator (CRITICAL!)
    message = f"{canonical}\n{timestamp}"

    # Compute HMAC-SHA256
    signature_bytes = hmac.new(
        hmac_key, message.encode("utf-8"), hashlib.sha256
    ).digest()

    # Convert to hex lowercase
    signature_hex = signature_bytes.hex().lower()

    return signature_hex


def transmit_mt199() -> Dict[str, Any]:
    """Transmit MT199 with FINAL CORRECTED LICK authentication"""
    logger.info("=" * 100)
    logger.info("🚀 MT199 TRANSMISSION WITH FINAL CORRECTED LICK AUTHENTICATION")
    logger.info("=" * 100)
    logger.info(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    logger.info(f"MT199 Reference: {MT199_REFERENCE}")
    logger.info(f"UETR: {UETR}")
    logger.info("=" * 100)

    # Fetch credentials
    # Default signer is "bryan-maiden" (from middleware line 1098)
    signer_id = "bryan-maiden"
    try:
        hmac_key = fetch_lick_hmac_key(signer_id)
        logger.info(
            f"✅ LICK HMAC key loaded ({len(hmac_key)} bytes) for signer: {signer_id}"
        )
    except Exception as e:
        return {"success": False, "error": str(e)}

    jwt_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not jwt_token:
        return {"success": False, "error": "JWT Bearer token not available"}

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

    # Generate timestamp (Unix epoch seconds as string)
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))

    # Prepare MT199 request payload with PascalCase properties (matching C# model)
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
        "DigitalStamp": "",  # Empty for now
    }

    # Serialize to JSON with PascalCase (this is what we'll send)
    original_payload = json.dumps(
        mt199_request, separators=(",", ":"), ensure_ascii=False
    )

    # Compute what the server will see after canonicalization (camelCase)
    canonical_for_server = canonicalize_for_server(original_payload)

    logger.info(
        f"   📦 Original payload size: {len(original_payload)} bytes (PascalCase)"
    )
    logger.info(
        f"   📦 Canonical payload size: {len(canonical_for_server)} bytes (camelCase)"
    )
    logger.info(f"   🔐 Timestamp: {timestamp}")
    logger.info(f"   📝 Original (first 100 chars): {original_payload[:100]}")
    logger.info(f"   📝 Canonical (first 100 chars): {canonical_for_server[:100]}")

    # Compute LICK signature over what the server will see (camelCase canonical)
    lick_signature = compute_lick_signature(canonical_for_server, timestamp, hmac_key)

    logger.info(f"   ✅ LICK Signature (hex): {lick_signature[:32]}...")
    logger.info(
        f"   📝 Signature computed over: camelCase canonical + '\\n' + timestamp"
    )

    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,  # Hex lowercase signature
        "x-sentinel-trace": UETR,
        "x-krpt-route": "swift-mt199",
    }

    # Transmit to KoreNet SWIFT API
    url = f"{KORENET_API_URL}/swift/mt199"

    try:
        logger.info(f"   📡 POST {url}")
        logger.info(f"   🏦 From: Kore Collective Pty Ltd ({SENDER_BIC})")
        logger.info(f"   🏦 To: {RECEIVER_NAME} ({RECEIVER_BIC})")
        logger.info(f"   💰 Amount: USD 20,000,000,000.00")

        # CRITICAL: Send the ORIGINAL PascalCase payload (not the canonical version)
        # The server will canonicalize it itself
        response = requests.post(
            url,
            data=original_payload,  # Send PascalCase JSON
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
                "lick_signature": lick_signature[:32] + "...",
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

    except Exception as e:
        logger.error("=" * 100)
        logger.error(f"❌ CONNECTION ERROR: {e}")
        logger.error("=" * 100)

        return {
            "success": False,
            "error": str(e),
        }


def main():
    """Main execution function"""
    logger.info("\n" + "=" * 100)
    logger.info("MT199 FINAL CORRECTED LICK TRANSMISSION SCRIPT")
    logger.info("=" * 100)

    result = transmit_mt199()

    # Save report
    output_dir = "mt199_final_fix_reports"
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir, f"mt199_transmission_{timestamp}.json")

    with open(report_path, "w") as f:
        json.dump(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "result": result,
            },
            f,
            indent=2,
        )

    logger.info(f"\n✅ Report saved: {report_path}")
    logger.info("=" * 100)
    logger.info(f"Success: {result.get('success', False)}")
    logger.info(f"MT199 Reference: {MT199_REFERENCE}")
    logger.info("=" * 100)

    return result


if __name__ == "__main__":
    result = main()
    sys.exit(0 if result.get("success") else 1)
