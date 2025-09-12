import os
import json
import argparse
import datetime
import requests

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER")

def _headers():
    return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

def fetch_mt103_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mt103"
    r = requests.post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.text

def fetch_pacs008_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mx"
    r = requests.post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.text

def route_payment(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/route-payment"
    r = requests.post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.json()

def fetch_operator_audit(transfer_id: str):
    url = f"{API_BASE}/api/transfer/{transfer_id}/audit"
    r = requests.get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return r.json()

def fetch_mt103_pdf_path(transfer_id: str):
    url = f"{API_BASE}/api/transfer/nostro/confirmations/mt103?transferId={transfer_id}"
    r = requests.get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    data = r.json()
    return data.get("pdfPath")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--action", required=True)
    p.add_argument("--payload", type=str)
    p.add_argument("--transfer-id")
    args = p.parse_args()
    if not TOKEN:
        raise SystemExit("Missing KORENET_PROD_TOKEN or JWT_BEARER")
    if args.action == "mt103":
        payload = json.loads(args.payload)
        print(fetch_mt103_by_payload(payload))
    elif args.action == "pacs008":
        payload = json.loads(args.payload)
        print(fetch_pacs008_by_payload(payload))
    elif args.action == "route":
        payload = json.loads(args.payload)
        print(json.dumps(route_payment(payload)))
    elif args.action == "audit":
        if not args.transfer_id:
            raise SystemExit("transfer-id required")
        print(json.dumps(fetch_operator_audit(args.transfer_id)))
    elif args.action == "mt103pdf":
        if not args.transfer_id:
            raise SystemExit("transfer-id required")
        print(fetch_mt103_pdf_path(args.transfer_id) or "")
    else:
        raise SystemExit("unknown action")

if __name__ == "__main__":
    main()
