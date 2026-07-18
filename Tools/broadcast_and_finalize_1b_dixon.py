#!/usr/bin/env python3
"""Broadcast and finalize ABSA-1B-DIXON transaction - PRODUCTION ONLY

This script will:
- Generate the KIP report PDF for the transaction (uses tools/generate_kip_report.py)
- Create a final settlement advice bundle in `reports/`
- Call the KoreNet API endpoints to:
  - Broadcast to ULL (/api/ull/broadcast-transaction)
  - Sync master vault (/api/vault/sync-master)
  - Attach returned broadcast/sync IDs to the final bundle

REQUIRES: KORENET_PROD_TOKEN environment variable or Azure Key Vault access.
"""

import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

ROOT = os.path.dirname(os.path.dirname(__file__))
TRANSACTION_JSON = os.path.join(ROOT, "transactions", "1b_dixon_transaction_kip.json")
KIP_PDF = os.path.join(ROOT, "reports", "KIP_Report_Pack_1B_Dixon_Attorneys.pdf")
FINAL_PDF = os.path.join(
    ROOT,
    "reports",
    "Final_Settlement_Advice_ABSA-1B-DIXON-20250919-0001.pdf",
)

API_BASE = os.environ["KORENET_API_URL"]
PROD_TOKEN = os.environ.get("KORENET_PROD_TOKEN")


def fetch_prod_token_from_keyvault(vault_name: str = "koreconfigsa"):
    kv_url = f"https://{vault_name}.vault.azure.net"
    cred = DefaultAzureCredential()
    client = SecretClient(vault_url=kv_url, credential=cred)
    for secret_name in [
        "KORENET_PROD_TOKEN",
        "JWT-API-KEY",
        "OVEX-JWT-TOKEN",
        "JWT_SECRET",
    ]:
        sec = client.get_secret(secret_name)
        if sec and sec.value:
            print(f"Retrieved secret '{secret_name}' from Key Vault '{vault_name}'")
            return sec.value
    raise RuntimeError(f"No valid token found in Key Vault '{vault_name}'")


def load_transaction():
    with open(TRANSACTION_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_kip_report(tx_json_path, out_pdf_path):
    gen_script = os.path.join(ROOT, "tools", "generate_kip_report.py")
    if not os.path.exists(gen_script):
        raise FileNotFoundError(f"KIP report generator not found at {gen_script}")
    tools_dir = os.path.join(ROOT, "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)

    import generate_kip_report as generator

    print("Running KIP report generator (in-process)")
    generator.generate_kip_report(tx_json_path, out_pdf_path)


def create_final_bundle():
    tx = load_transaction()
    os.makedirs(os.path.dirname(FINAL_PDF), exist_ok=True)

    print("Generating KIP report...")
    generate_kip_report(TRANSACTION_JSON, KIP_PDF)

    print("Creating final settlement advice PDF (copying KIP report)...")
    shutil.copyfile(KIP_PDF, FINAL_PDF)

    metadata = {
        "transaction_id": tx["transaction_id"],
        "transfer_id": tx["transfer_id"],
        "generated_at": datetime.now(timezone.utc).isoformat() + "Z",
        "final_pdf": os.path.relpath(FINAL_PDF, ROOT),
    }
    with open(
        os.path.join(
            os.path.dirname(FINAL_PDF),
            "final_settlement_advice_metadata_ABSA-1B-DIXON.json",
        ),
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(metadata, f, indent=2)

    print("Final settlement advice created:", FINAL_PDF)
    return metadata


def do_ull_broadcast(tx):
    headers = {
        "Authorization": f"Bearer {PROD_TOKEN}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    payload = {
        "transactionType": "VAULT_RELEASE_TRANSACTION",
        "paymentReference": tx["transfer_id"],
        "koreId": tx["transaction_id"],
        "amount": tx["amount"],
        "currency": tx["currency"],
        "beneficiary": tx["beneficiary"],
        "timestamp": tx["timestamp"],
    }
    url = f"{API_BASE}/api/ull/broadcast-transaction"
    print("Posting ULL broadcast to", url)
    r = requests.post(url, json=payload, headers=headers, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"ULL broadcast failed: {r.status_code} {r.text[:500]}")
    return r.json()


def do_master_sync():
    headers = {
        "Authorization": f"Bearer {PROD_TOKEN}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    payload = {
        "masterVaultId": "korenet-master-vault-eur",
        "syncType": "full_ledger_sync",
        "forceSync": True,
    }
    url = f"{API_BASE}/api/vault/sync-master"
    print("Posting master sync to", url)
    r = requests.post(url, json=payload, headers=headers, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"Master sync failed: {r.status_code} {r.text[:500]}")
    return r.json()


def main():
    global PROD_TOKEN
    tx = load_transaction()
    metadata = create_final_bundle()
    prod_token_local = PROD_TOKEN
    if not prod_token_local:
        print("KORENET_PROD_TOKEN not found in environment - attempting Key Vault")
        prod_token_local = fetch_prod_token_from_keyvault("koreconfigsa")

    if not prod_token_local:
        raise RuntimeError(
            "KORENET_PROD_TOKEN not available from environment or Key Vault"
        )

    PROD_TOKEN = prod_token_local
    print(
        "KORENET_PROD_TOKEN available - executing real ULL broadcast and master sync."
    )

    broadcast_result = do_ull_broadcast(tx)
    print("ULL broadcast result:", broadcast_result)

    sync_result = do_master_sync()
    print("Master sync result:", sync_result)

    final_summary = {
        "metadata": metadata,
        "ull_broadcast": broadcast_result,
        "master_sync": sync_result,
    }
    final_summary_path = os.path.join(
        os.path.dirname(FINAL_PDF),
        "final_settlement_bundle_ABSA-1B-DIXON.json",
    )
    with open(final_summary_path, "w", encoding="utf-8") as f:
        json.dump(final_summary, f, indent=2)

    print("\nFinal settlement bundle created:", final_summary_path)
    print("Final PDF (settlement advice):", FINAL_PDF)


if __name__ == "__main__":
    main()
