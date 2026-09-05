"""Submit LICK signatures to KoreHQ API.

Usage:
  python Tools/submit_lick_signatures.py --input transactions/1b_dixon_transaction_kip.json
"""

import argparse
import json
import os
import uuid
from typing import Dict

import requests

API_BASE = os.environ["KORENET_API_URL"]


def load_tx(path: str) -> Dict:
    with open(path, "r") as f:
        return json.load(f)


def build_payload(tx: Dict) -> Dict:
    payload = {
        "transaction_id": tx["transaction_id"],
        "lick_signatures": tx["lick_signatures"],
        "authorization_trail": tx["authorization_trail"],
    }
    return payload


def submit_payload(api_url: str, token: str, payload: Dict):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    resp = requests.post(
        api_url.rstrip("/") + "/api/v1/lick/signatures",
        headers=headers,
        json=payload,
        timeout=15,
    )
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(f"LICK submit failed: {resp.status_code} {resp.text[:500]}")
    return resp.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to transaction JSON")
    args = parser.parse_args()

    tx = load_tx(args.input)
    payload = build_payload(tx)

    api_url = os.environ.get("KOREHQ_API_URL") or API_BASE
    api_token = (
        os.environ.get("KOREHQ_API_TOKEN")
        or os.environ.get("KORE_API_KEY")
        or os.environ["KORENET_PROD_TOKEN"]
    )

    print("Prepared payload:")
    print(json.dumps(payload, indent=2))

    print(f"Submitting to {api_url} ...")
    res = submit_payload(api_url, api_token, payload)
    print("Response:")
    print(json.dumps(res, indent=2))
