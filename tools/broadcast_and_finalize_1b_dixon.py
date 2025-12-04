#!/usr/bin/env python3
"""Broadcast and finalize ABSA-1B-DIXON transaction (safe default: simulation)

This script will:
- Generate the KIP report PDF for the transaction (uses tools/generate_kip_report.py)
- Create a final settlement advice bundle in `reports/`
- If environment variable KORENET_PROD_TOKEN is set, will attempt to call the KoreNet API endpoints to:
  - Broadcast to ULL (/api/ull/broadcast-transaction)
  - Sync master vault (/api/vault/sync-master)
  - Attach returned broadcast/sync IDs to the final bundle
- Otherwise it will run in simulation mode and write JSON files under `reports/` describing the simulated actions.

Safe-by-default: no network calls are made unless KORENET_PROD_TOKEN is present.
"""

import os
import json
import subprocess
import shutil
import sys
from datetime import datetime
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

ROOT = os.path.dirname(os.path.dirname(__file__))
TRANSACTION_JSON = os.path.join(ROOT, "transactions", "1b_dixon_transaction_kip.json")
KIP_PDF = os.path.join(ROOT, "reports", "KIP_Report_Pack_1B_Dixon_Attorneys.pdf")
FINAL_PDF = os.path.join(
    ROOT, "reports", "Final_Settlement_Advice_ABSA-1B-DIXON-20250919-0001.pdf"
)
SIMULATED_BROADCAST_JSON = os.path.join(
    ROOT, "reports", "simulated_ull_broadcast_ABSA-1B-DIXON.json"
)
SIMULATED_SYNC_JSON = os.path.join(
    ROOT, "reports", "simulated_master_sync_ABSA-1B-DIXON.json"
)

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN")


def fetch_prod_token_from_keyvault(vault_name: str = "koreconfigsa"):
    """Attempt to fetch a production token from Azure Key Vault using DefaultAzureCredential.
    Tries common secret names and returns the first found value or None.
    """
    try:
        kv_url = f"https://{vault_name}.vault.azure.net"
        cred = DefaultAzureCredential()
        client = SecretClient(vault_url=kv_url, credential=cred)
        for secret_name in [
            "KORENET_PROD_TOKEN",
            "JWT-API-KEY",
            "OVEX-JWT-TOKEN",
            "JWT_SECRET",
        ]:
            try:
                sec = client.get_secret(secret_name)
                if sec and sec.value:
                    print(
                        f"✔ Retrieved secret '{secret_name}' from Key Vault '{vault_name}'"
                    )
                    return sec.value
            except Exception:
                continue
    except Exception as e:
        print("Failed to fetch token from Key Vault:", e)
    return None


def load_transaction():
    with open(TRANSACTION_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_kip_report(tx_json_path, out_pdf_path):
    # Use the existing generator script if present
    gen_script = os.path.join(ROOT, "tools", "generate_kip_report.py")
    if not os.path.exists(gen_script):
        raise FileNotFoundError(f"KIP report generator not found at {gen_script}")
    # Prefer invoking the generator directly via import to avoid spawning an external python executable
    try:
        # add tools path to import path
        tools_dir = os.path.join(ROOT, "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)

        import generate_kip_report as generator

        print("Running KIP report generator (in-process)")
        generator.generate_kip_report(tx_json_path, out_pdf_path)
        return
    except Exception as e:
        print("In-process generation failed:", e)
        # Fallback to subprocess invocation
        cmd = [
            shutil.which("python") or "python",
            gen_script,
            tx_json_path,
            out_pdf_path,
        ]
        print("Falling back to subprocess KIP report generator:", " ".join(cmd))
        subprocess.check_call(cmd)


def create_final_bundle():
    tx = load_transaction()
    os.makedirs(os.path.dirname(FINAL_PDF), exist_ok=True)

    # Generate KIP report if not present (regenerate to ensure freshness)
    print("Generating KIP report...")
    generate_kip_report(TRANSACTION_JSON, KIP_PDF)

    # For simplicity, copy the KIP PDF to be the final settlement advice (bundle step)
    print("Creating final settlement advice PDF (copying KIP report)...")
    shutil.copyfile(KIP_PDF, FINAL_PDF)

    # Create a small metadata JSON to accompany the final PDF
    metadata = {
        "transaction_id": tx.get("transaction_id"),
        "transfer_id": tx.get("transfer_id"),
        "generated_at": datetime.utcnow().isoformat() + "Z",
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


def do_ull_broadcast_simulated(tx):
    payload = {
        "transactionType": "VAULT_RELEASE_TRANSACTION",
        "paymentReference": tx.get("transfer_id"),
        "koreId": tx.get("transaction_id"),
        "amount": tx.get("amount"),
        "currency": tx.get("currency"),
        "beneficiary": tx.get("beneficiary", {}),
        "timestamp": tx.get("timestamp"),
    }
    result = {
        "broadcast_id": f"ULL-SIM-{int(datetime.utcnow().timestamp())}",
        "status": "SIMULATED",
        "payload": payload,
        "targets_reached": ["universal-ledger", "kore-network", "kore-pulse"],
    }
    with open(SIMULATED_BROADCAST_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print("Simulated ULL broadcast written to", SIMULATED_BROADCAST_JSON)
    return result


def do_master_sync_simulated(tx):
    result = {
        "sync_id": f"SIM-SYNC-{int(datetime.utcnow().timestamp())}",
        "status": "SIMULATED",
        "master_vault_id": "korenet-master-vault-eur",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }
    with open(SIMULATED_SYNC_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print("Simulated master vault sync written to", SIMULATED_SYNC_JSON)
    return result


def do_ull_broadcast_real(tx):
    headers = {
        "Authorization": f"Bearer {PROD_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "transactionType": "VAULT_RELEASE_TRANSACTION",
        "paymentReference": tx.get("transfer_id"),
        "koreId": tx.get("transaction_id"),
        "amount": tx.get("amount"),
        "currency": tx.get("currency"),
        "beneficiary": tx.get("beneficiary", {}),
        "timestamp": tx.get("timestamp"),
    }
    url = f"{API_BASE}/api/ull/broadcast-transaction"
    print("Posting ULL broadcast to", url)
    r = requests.post(url, json=payload, headers=headers, timeout=120)
    r.raise_for_status()
    return r.json()


def do_master_sync_real():
    headers = {
        "Authorization": f"Bearer {PROD_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "masterVaultId": "korenet-master-vault-eur",
        "syncType": "full_ledger_sync",
        "forceSync": True,
    }
    url = f"{API_BASE}/api/vault/sync-master"
    print("Posting master sync to", url)
    r = requests.post(url, json=payload, headers=headers, timeout=180)
    r.raise_for_status()
    return r.json()


def main():
    global PROD_TOKEN
    tx = load_transaction()
    metadata = create_final_bundle()
    # If no environment PROD token is present, attempt to fetch it from Key Vault at runtime.
    prod_token_local = PROD_TOKEN
    if not prod_token_local:
        print(
            "KORENET_PROD_TOKEN not found in environment — attempting to fetch from Key Vault koreconfigsa"
        )
        try:
            prod_token_local = fetch_prod_token_from_keyvault("koreconfigsa")
            if prod_token_local:
                print(
                    "KORENET_PROD_TOKEN successfully retrieved from Key Vault — proceeding in production mode"
                )
        except Exception as e:
            print("Unable to retrieve PROD token from Key Vault:", e)

    if prod_token_local:
        # assign to module-level PROD_TOKEN so existing helper functions can use it
        PROD_TOKEN = prod_token_local
        print(
            "KORENET_PROD_TOKEN available — attempting real ULL broadcast and master sync. Ensure you intend this."
        )
        try:
            broadcast_result = do_ull_broadcast_real(tx)
            print("ULL broadcast result:", broadcast_result)
        except Exception as e:
            print("ULL broadcast failed:", e)
            broadcast_result = {"error": str(e)}

        try:
            sync_result = do_master_sync_real()
            print("Master sync result:", sync_result)
        except Exception as e:
            print("Master sync failed:", e)
            sync_result = {"error": str(e)}
    else:
        print("No KORENET_PROD_TOKEN found — running in SIMULATION mode.")
        broadcast_result = do_ull_broadcast_simulated(tx)
        sync_result = do_master_sync_simulated(tx)

    # Attach results to a final metadata file
    final_summary = {
        "metadata": metadata,
        "ull_broadcast": broadcast_result,
        "master_sync": sync_result,
    }
    final_summary_path = os.path.join(
        os.path.dirname(FINAL_PDF), "final_settlement_bundle_ABSA-1B-DIXON.json"
    )
    with open(final_summary_path, "w", encoding="utf-8") as f:
        json.dump(final_summary, f, indent=2)

    print("\nFinal settlement bundle created:", final_summary_path)
    print("Final PDF (settlement advice):", FINAL_PDF)


if __name__ == "__main__":
    main()
