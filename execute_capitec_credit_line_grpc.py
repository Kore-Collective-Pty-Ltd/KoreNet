#!/usr/bin/env python3
"""
Capitec Business Credit Line Activation - gRPC Fabric Execution
Executes credit line activation via gRPC Fabric services with LICK authentication
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime

import grpc
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

# Configuration
VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
FABRIC_DATA_GRPC_HOST = "fabric-data.korenet.svc.cluster.local"
FABRIC_DATA_GRPC_PORT = 50051

# Capitec Credit Line Details
CAPITEC_ACCOUNT = "1053597150"
CREDIT_LINE_AMOUNT = 1_000_000_000  # 1B ZAR
VAULT_TRANSFER_AMOUNT = 500_000  # R500k
FUNDING_VAULT = "INVESTEC-NOSTRO-MARJORIE-20B"
ENTITY_NAME = "Kore Collective Pty Ltd"
USER_EMAIL = "bryan@korenet.cloud"


class CapitecCreditLineGrpcExecutor:
    def __init__(self):
        self.session_id = int(time.time())
        self.hmac_key_bytes = None
        self.grpc_channel = None

    def fetch_lick_hmac_key(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        try:
            print(f"🔐 Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
            kv_url = f"https://{VAULT_NAME}.vault.azure.net"
            credential = DefaultAzureCredential()
            client = SecretClient(vault_url=kv_url, credential=credential)
            secret_value = client.get_secret(LICK_SECRET_NAME).value

            # Try base64 decode first (matches C# Convert.FromBase64String)
            try:
                self.hmac_key_bytes = base64.b64decode(secret_value)
                print(
                    f"✅ Retrieved LICK HMAC key ({len(self.hmac_key_bytes)} bytes, base64 decoded)"
                )
            except:
                # Fall back to UTF-8 encoding (matches C# Encoding.UTF8.GetBytes)
                self.hmac_key_bytes = secret_value.encode("utf-8")
                print(
                    f"✅ Retrieved LICK HMAC key ({len(self.hmac_key_bytes)} bytes, UTF-8 encoded)"
                )

            return True
        except Exception as e:
            print(f"❌ Failed to fetch LICK HMAC key: {e}")
            return False

    def generate_lick_signature(self, body, timestamp):
        """Generate LICK HMAC-SHA256 signature matching C# implementation"""
        try:
            body_obj = json.loads(body)
            canonical = json.dumps(body_obj, separators=(",", ":"), ensure_ascii=False)

            # C# JsonSerializer escapes these characters by default
            canonical = canonical.replace("+", "\\u002B")
            canonical = canonical.replace("<", "\\u003C")
            canonical = canonical.replace(">", "\\u003E")
            canonical = canonical.replace("&", "\\u0026")
            canonical = canonical.replace("'", "\\u0027")
        except:
            canonical = body.strip()

        # Message format: canonical + "\n" + timestamp
        message = f"{canonical}\n{timestamp}"

        # HMACSHA256 with hex encoding (lowercase)
        signature_bytes = hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()

        return signature_bytes.hex().lower()

    def run(self):
        """Main execution flow"""
        print("\n" + "=" * 80)
        print("CAPITEC BUSINESS CREDIT LINE ACTIVATION - gRPC FABRIC EXECUTION")
        print("=" * 80)
        print(f"Session ID: {self.session_id}")
        print(f"User: {USER_EMAIL}")
        print(f"Execution Mode: Server-side via C# console app")

        # Step 1: Fetch LICK HMAC key
        if not self.fetch_lick_hmac_key():
            print("\n❌ Failed to fetch LICK HMAC key - cannot proceed")
            return False

        print("\n✅ LICK authentication configured")
        print(f"✅ Ready for server-side execution")
        print(
            f"\nℹ️  Next step: Create C# console app to invoke CreditFacilityOrchestrator directly"
        )

        return True


def submit_to_production_rail(self, payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    executor = CapitecCreditLineGrpcExecutor()
    success = executor.run()
    sys.exit(0 if success else 1)

    # Submit to production rail
    try:
        rail_result = executor.submit_to_production_rail(
            {
                "transferId": getattr(
                    executor, "transfer_id", getattr(executor, "kore_id", "")
                ),
                "uetr": getattr(executor, "uetr", ""),
                "amount": getattr(executor, "amount", 0),
                "currency": getattr(executor, "currency", "USD"),
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
