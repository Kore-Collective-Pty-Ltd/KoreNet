#!/usr/bin/env python3
import os
import sys
import json
import time
from datetime import datetime
import argparse
import requests

from payment_idempotency import (
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
)

DEFAULT_API = (
    os.getenv("KORE_VAULT_ENDPOINT")
    or os.getenv("KORENET_API_URL")
    or "https://api.korenet.cloud/api"
)


def load_token(token_path: str) -> str:
    if token_path and os.path.exists(token_path):
        with open(token_path, "r") as f:
            return f.read().strip()
    # prefer KORE_API_KEY
    env_tok = os.getenv("KORE_API_KEY") or os.getenv("KORENET_PROD_TOKEN")
    if env_tok:
        return env_tok
    raise SystemExit(
        "Missing bearer token. Provide --token or KORENET_PROD_TOKEN or a token file with --token-file"
    )


def req(method: str, url: str, token: str, **kwargs):
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"
    headers["Content-Type"] = "application/json"
    timeout = kwargs.pop("timeout", 30)
    verify = kwargs.pop("verify", True)
    try:
        r = requests.request(
            method, url, headers=headers, timeout=timeout, verify=verify, **kwargs
        )
        return r
    except requests.exceptions.RequestException as e:
        raise SystemExit(f"Request failed: {e}")


def check_health(api_base: str, token: str):
    urls = [
        f"{api_base.rstrip('/')}/health",
        f"{api_base.rstrip('/')}/info",
    ]
    results = {}
    for u in urls:
        r = req("GET", u, token, timeout=15)
        results[u] = (r.status_code, r.text[:500])
    return results


def post_wise_gbp(api_base: str, token: str, payload: dict):
    url = f"{api_base.rstrip('/')}/Transfer/wise-gbp"
    # Durable idempotency keyed on (payment_id, instruction_hash) — a retry
    # after an ambiguous timeout must not dispatch a second Wise transfer.
    import hashlib

    pid_src = (
        f"wise-gbp|{payload.get('Iban')}|{payload.get('Amount')}|"
        f"{payload.get('Currency')}|{payload.get('Reference')}"
    )
    payment_id = "wise-gbp-" + hashlib.sha256(pid_src.encode()).hexdigest()[:16]
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    try:
        return payment_post(
            url,
            payment_id=payment_id,
            instruction=payload,
            data=json.dumps(payload),
            headers=headers,
            timeout=60,
        )
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as e:
        raise SystemExit(f"Payment not dispatched (idempotency guard): {e}")


def fetch_mt103_pdf(api_base: str, token: str, transfer_id: str, out_path: str):
    candidates = [
        f"{api_base.rstrip('/')}/Transfer/nostro/{transfer_id}/mt103-pdf",
        f"{api_base.rstrip('/')}/Transfer/{transfer_id}/mt103-pdf",
        f"{api_base.rstrip('/')}/KoreVaultMaster/swift/mt103?transferId={transfer_id}",
    ]
    for url in candidates:
        r = req("GET", url, token, timeout=60)
        if r.status_code == 200 and r.headers.get(
            "content-type", ""
        ).lower().startswith("application/pdf"):
            with open(out_path, "wb") as f:
                f.write(r.content)
            return url
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default=DEFAULT_API)
    parser.add_argument("--token", default="", help="Bearer token string")
    parser.add_argument("--token-file", default="/tmp/korenet_prod_jwt.txt")
    parser.add_argument("--amount", type=float, default=250000)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--reference", default="Blackstone UK Invest")
    parser.add_argument("--out-pdf", default=f"/tmp/mt103_{int(time.time())}.pdf")
    parser.add_argument("--insecure", action="store_true")
    args = parser.parse_args()

    token = args.token.strip() or load_token(args.token_file)

    health = check_health(args.api, token)
    for k, v in health.items():
        code, _ = v
        print(f"{k} -> {code}")

    payload = {
        "AccountHolder": "BLACKSTONE UK INVESTMENTS LIMITED",
        "Iban": "GB13 TRWI 2308 0192 4614 00",
        "SwiftBic": "TRWIGB2LXXX",
        "AccountNumber": "92461400",
        "SortCode": "23-08-01",
        "BankName": "Wise Payments Limited",
        "BankAddress": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "Currency": "GBP",
        "Amount": args.amount,
        "Reference": args.reference,
        "FlashSettle": True,
        "Anchoring": True,
        "SourceBridge": "vale",
        "PayoutRoute": "boc->wise-gbp",
        "Signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "ApprovedExecution": True,
        "DryRun": bool(args.dry_run),
    }

    r = post_wise_gbp(args.api, token, payload)
    print(f"POST /Transfer/wise-gbp -> {r.status_code}")
    body = {}
    try:
        body = r.json()
    except Exception:
        print(r.text[:1000])
        sys.exit(1)

    print(json.dumps(body, indent=2))
    if r.status_code >= 300:
        sys.exit(1)

    transfer_id = str(
        body.get("transferId") or body.get("TransferId") or body.get("id") or ""
    )
    if not transfer_id:
        sys.exit("No transferId returned")

    if args.dry_run:
        print("Dry-run: skipping MT103 fetch")
        print(f"transferId={transfer_id}")
        sys.exit(0)

    time.sleep(2)
    pdf_url = fetch_mt103_pdf(args.api, token, transfer_id, args.out_pdf)
    if pdf_url:
        print(f"MT103 PDF saved to {args.out_pdf} via {pdf_url}")
        print(f"transferId={transfer_id}")
        sys.exit(0)
    else:
        print("MT103 PDF not available yet")
        print(f"transferId={transfer_id}")
        sys.exit(2)


if __name__ == "__main__":
    main()
