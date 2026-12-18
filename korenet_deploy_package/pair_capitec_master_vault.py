#!/usr/bin/env python3
import os
import sys
import json
import time
from typing import Dict
import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "20"))


def req(method: str, path: str, **kwargs):
    url = f"{API_BASE_URL}{path}"
    try:
        resp = requests.request(method, url, timeout=TIMEOUT, **kwargs)
        resp.raise_for_status()
        return (
            resp.json()
            if resp.headers.get("Content-Type", "").startswith("application/json")
            else resp.text
        )
    except requests.exceptions.RequestException as e:
        print(f"HTTP error for {method} {url}: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    token = os.getenv("KORE_JWT")
    if not token:
        print("KORE_JWT env var required for pairing", file=sys.stderr)
        sys.exit(2)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    payload = {
        "bank": "Capitec",
        "vault": "KV-MASTER-EUR-500B",
        "pairing_mode": "wise_production",
        "callback_url": "https://command.korenet.cloud/hooks/pairing",
    }

    print("Initiating pairing for Capitec master vault...")
    data = req("POST", "/vaults/pair", headers=headers, data=json.dumps(payload))
    print("Pairing initiated:", data)

    pid = data.get("pairing_id") if isinstance(data, dict) else None
    if not pid:
        print("No pairing_id returned; exiting", file=sys.stderr)
        sys.exit(3)

    for _ in range(30):
        status = req("GET", f"/vaults/pair/{pid}", headers=headers)
        print("Status:", status)
        if isinstance(status, dict) and status.get("state") in ("paired", "failed"):
            break
        time.sleep(2)

    print("Done.")


if __name__ == "__main__":
    main()
