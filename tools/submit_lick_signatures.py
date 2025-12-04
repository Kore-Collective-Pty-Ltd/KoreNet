"""Scaffold script to submit LICK signatures to KoreHQ API.

Usage:
  python tools/submit_lick_signatures.py --input transactions/1b_dixon_transaction_kip.json --dry-run

This script does not call production endpoints unless `--dry-run` is not provided and environment vars
`KOREHQ_API_URL` and `KOREHQ_API_TOKEN` are set. It supports a minimal JSON payload derived from the transaction file.
"""

import os
import json
import argparse
import requests
from typing import Dict


def load_tx(path: str) -> Dict:
    with open(path, "r") as f:
        return json.load(f)


def build_payload(tx: Dict) -> Dict:
    payload = {
        "transaction_id": tx.get("transaction_id"),
        "lick_signatures": tx.get("lick_signatures", {}),
        "authorization_trail": tx.get("authorization_trail", {}),
    }
    return payload


def submit_payload(api_url: str, token: str, payload: Dict):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    resp = requests.post(
        api_url.rstrip("/") + "/api/v1/lick/signatures",
        headers=headers,
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to transaction JSON")
    parser.add_argument(
        "--dry-run", action="store_true", help="If set, do not call the API"
    )
    args = parser.parse_args()

    tx = load_tx(args.input)
    payload = build_payload(tx)

    api_url = os.environ.get("KOREHQ_API_URL")
    api_token = os.environ.get("KOREHQ_API_TOKEN")

    print("Prepared payload:")
    print(json.dumps(payload, indent=2))

    if args.dry_run:
        print("Dry run; not submitting to KoreHQ.")
    else:
        if not api_url or not api_token:
            raise SystemExit(
                "KOREHQ_API_URL and KOREHQ_API_TOKEN must be set to submit"
            )
        print(f"Submitting to {api_url} ...")
        res = submit_payload(api_url, api_token, payload)
        print("Response:")
        print(json.dumps(res, indent=2))
