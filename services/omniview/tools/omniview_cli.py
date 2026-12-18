"""Simple CLI helper for Omni-View.Api (v2).

Usage examples (after adapting BASE_URL):

- List recent visibility records
- Post a test record
- Fetch repair plan
- Fetch SSI for a KoreId
"""

import json
import uuid
from datetime import datetime, timezone

import requests

BASE_URL = "https://omniview.korenet.cloud"  # adjust for your env

def list_visibility(take: int = 50):
    r = requests.get(f"{BASE_URL}/api/visibility", params={"take": take}, timeout=30)
    r.raise_for_status()
    print(json.dumps(r.json(), indent=2))

def post_test_record():
    payload = {
        "id": str(uuid.uuid4()),
        "sourceSystem": "KoreVault",
        "vaultId": "VAULT-DEMO-001",
        "bankAccountNumber": "1234567890",
        "bankName": "DemoBank",
        "swiftOrIban": "DEMOBANK-IBAN",
        "koreId": "KORE-ZA-FNB-0001",
        "uetr": "UETR-DEMO-001",
        "amount": 1000000.00,
        "currency": "ZAR",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "direction": "Out",
        "status": "Pending",
        "errorCode": "BANK_VISIBILITY_DELAY",
        "errorDescription": "Funds not yet visible in client UI."
    }
    r = requests.post(f"{BASE_URL}/api/visibility", json=payload, timeout=30)
    r.raise_for_status()
    print(json.dumps(r.json(), indent=2))

def repair_plan():
    r = requests.get(f"{BASE_URL}/api/visibility/repair-plan", timeout=30)
    r.raise_for_status()
    print(json.dumps(r.json(), indent=2))

def ssi_from_koreid(kore_id: str):
    r = requests.get(f"{BASE_URL}/api/ssi/from-koreid", params={"koreId": kore_id}, timeout=30)
    if r.status_code == 404:
        print("No SSI mapping found for", kore_id)
        return
    r.raise_for_status()
    print(json.dumps(r.json(), indent=2))

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["list", "post-test", "repair-plan", "ssi-from-koreid"])
    parser.add_argument("--take", type=int, default=50)
    parser.add_argument("--koreid", type=str, default="KORE-ZA-FNB-0001")
    args = parser.parse_args()

    if args.command == "list":
        list_visibility(args.take)
    elif args.command == "post-test":
        post_test_record()
    elif args.command == "repair-plan":
        repair_plan()
    elif args.command == "ssi-from-koreid":
        ssi_from_koreid(args.koreid)
