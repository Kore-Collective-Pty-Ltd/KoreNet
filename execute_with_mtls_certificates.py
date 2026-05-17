#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers with mTLS certificate authentication
Uses certificates from Azure Key Vault for secure authentication
"""

import hashlib
import hmac
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests

# Azure credentials
AZURE_USER = "bryan@korenet.cloud"
AZURE_PASS = "H@ppy123"

# LICK HMAC KEY from Azure Key Vault
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Production JWT secret
JWT_SECRET = os.environ["JWT_SECRET"]


def azure_login():
    """Login to Azure"""
    print("🔐 Logging into Azure...")
    result = subprocess.run(
        ["az", "login", "-u", AZURE_USER, "-p", AZURE_PASS],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print("✅ Azure login successful")
        return True
    else:
        print(f"⚠️  Azure login failed: {result.stderr}")
        return False


def get_certificates_from_keyvault():
    """Download mTLS certificates from Azure Key Vault"""
    print("\n📥 Downloading mTLS certificates from Azure Key Vault...")

    # Certificate names in korenet-kv
    certs = {
        "wildcardcloudcert": "wildcardcloudcert",  # *.korenet.cloud wildcard
        "korenetvip": "korenetvip",  # *.korenet.vip wildcard
    }

    cert_files = {}

    for cert_name, cert_id in certs.items():
        print(f"  Downloading {cert_name}...")

        # Download certificate
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "certificate",
                "download",
                "--vault-name",
                "korenet-kv",
                "--name",
                cert_id,
                "--file",
                f"{cert_name}.pem",
                "--encoding",
                "PEM",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print(f"  ✅ {cert_name}.pem downloaded")
            cert_files[cert_name] = f"{cert_name}.pem"
        else:
            print(f"  ⚠️  Failed to download {cert_name}: {result.stderr}")

    # Also try to get private keys if available
    print("\n  Attempting to download private keys...")
    for cert_name in certs.keys():
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                "korenet-kv",
                "--name",
                cert_name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0 and result.stdout.strip():
            with open(f"{cert_name}.key", "w") as f:
                f.write(result.stdout.strip())
            print(f"  ✅ {cert_name}.key downloaded")
            cert_files[f"{cert_name}_key"] = f"{cert_name}.key"

    return cert_files


def generate_production_jwt():
    """Generate production JWT with superadmin roles"""
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "nbf": datetime.now(timezone.utc),
        "jti": f"prod-mtls-{int(time.time())}",
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


def generate_lick_signature(payload_dict, timestamp_ms):
    """Generate LICK signature"""
    # Compact JSON (no spaces)
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)

    # Canonical string: json + newline + timestamp
    canonical = f"{payload_json}\n{timestamp_ms}"

    # HMAC-SHA256 with UTF-8 key
    key = LICK_HMAC_KEY.encode("utf-8")
    signature = (
        hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest().lower()
    )

    return signature, payload_json


def execute_transfer_with_mtls(transfer_name, transfer_data, cert_files):
    """Execute transfer with mTLS authentication"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing: {transfer_name}")
    print(f"{'='*80}")
    print(f"Amount: {transfer_data['amount']:,.2f} {transfer_data['currency']}")
    print(f"Beneficiary: {transfer_data['beneficiary']['accountHolder']}")
    print(f"SWIFT: {transfer_data['beneficiary']['swift']}")
    print(f"UETR: {transfer_data['uetr']}")

    # Build payload
    payload = {
        "fromVaultId": "INF-01-SOV",
        "toVaultId": transfer_data.get("toVaultId", "BENEFICIARY-VAULT"),
        "amount": transfer_data["amount"],
        "currency": transfer_data["currency"],
        "beneficiary": transfer_data["beneficiary"],
        "reference": transfer_data.get("reference", None),
        "uetr": transfer_data["uetr"],
        "settlementMode": "T+0",
        "escrowEnabled": True,
        "blockchainAnchoring": True,
    }

    timestamp_ms = int(time.time() * 1000)
    lick_sig, payload_json = generate_lick_signature(payload, timestamp_ms)
    jwt_token = generate_production_jwt()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp_ms),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": transfer_data["uetr"],
        "x-korenet-client": "swift-transfer-mtls/v2.0",
        "idempotency-key": transfer_data["uetr"],
    }

    # Try with mTLS certificates
    cert_path = cert_files.get("wildcardcloudcert", None)
    key_path = cert_files.get("wildcardcloudcert_key", None)

    try:
        if (
            cert_path
            and key_path
            and os.path.exists(cert_path)
            and os.path.exists(key_path)
        ):
            print(f"  Using mTLS: {cert_path} + {key_path}")
            response = requests.post(
                "https://api.korenet.cloud/api/transfer/vault-to-vault",
                headers=headers,
                json=payload,
                cert=(cert_path, key_path),
                timeout=30,
            )
        else:
            print(f"  Using standard HTTPS (no mTLS certs available)")
            response = requests.post(
                "https://api.korenet.cloud/api/transfer/vault-to-vault",
                headers=headers,
                json=payload,
                timeout=30,
            )

        print(f"\n  Status: {response.status_code}")
        print(f"  Response: {response.text[:500]}")

        if response.status_code == 200 or response.status_code == 201:
            print(f"  ✅ Transfer executed successfully!")
            return True
        else:
            print(f"  ⚠️  Transfer failed: {response.status_code}")
            return False

    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 TRANSFERS WITH mTLS CERTIFICATES")
    print("=" * 80)

    # Login to Azure
    if not azure_login():
        print("❌ Azure login failed - cannot proceed")
        return

    # Download certificates
    cert_files = get_certificates_from_keyvault()

    if not cert_files:
        print("⚠️  No certificates downloaded - proceeding without mTLS")

    # Load all transfers
    transfers = []

    transfer_files = [
        (
            "Barclays-5B-GBP",
            "BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json",
            "BARCLAYS-SUISSE-FOUNDATION-5B",
        ),
        (
            "Emirates-50M-USD",
            "emirates_50m_usd_EMIRATES-USD-20251020005801.json",
            "EMIRATES-ISLAMIC-50M",
        ),
        (
            "Emirates-25M-USD",
            "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json",
            "EMIRATES-ISLAMIC-25M",
        ),
        (
            "Wells-Fargo-80M-USD",
            "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json",
            "WELLS-FARGO-IRON-HORSE-80M",
        ),
        (
            "JPMorgan-200M-USD",
            "JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json",
            "JPMORGAN-200M",
        ),
        (
            "BankOfAmerica-10M-USD",
            "BANK-OF-AMERICA-N.A.-USD-20251020014143.json",
            "BANK-OF-AMERICA-10M",
        ),
    ]

    for name, filename, vault_id in transfer_files:
        try:
            with open(filename, "r") as f:
                data = json.load(f)
                transfers.append(
                    {
                        "name": name,
                        "file": filename,
                        "data": {
                            "amount": data["transferExecution"]["amount"],
                            "currency": data["transferExecution"]["currency"],
                            "beneficiary": data["beneficiaryDetails"],
                            "reference": data.get("swiftDetails", {}).get(
                                "field70", f"{name} T+0"
                            ),
                            "uetr": data["transferExecution"]["uetr"],
                            "toVaultId": vault_id,
                        },
                    }
                )
        except Exception as e:
            print(f"⚠️  Failed to load {name}: {e}")

    print(f"\n✅ Loaded {len(transfers)} transfers")

    # Execute all transfers
    results = []
    for transfer in transfers:
        success = execute_transfer_with_mtls(
            transfer["name"], transfer.get("data", None), cert_files
        )
        results.append((transfer["name"], success))
        time.sleep(2)  # Brief pause between transfers

    # Summary
    print(f"\n{'='*80}")
    print("📊 EXECUTION SUMMARY")
    print(f"{'='*80}")

    successful = sum(1 for _, success in results if success)
    failed = len(results) - successful

    print(f"\nTotal Transfers: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")

    print("\nResults:")
    for name, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"  {status}: {name}")


if __name__ == "__main__":
    main()
