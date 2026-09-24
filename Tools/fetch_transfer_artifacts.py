import argparse
import datetime
import json
import os
import uuid

import requests

API_BASE = os.environ["KORENET_API_URL"]
TOKEN = os.environ.get("KORE_API_KEY") or os.environ["KORENET_PROD_TOKEN"]
TRACE_TAG = os.environ["TRACKING_ID"]
TLS_IGNORE = os.environ.get("TLS_IGNORE", "0") == "1"


def _headers():
    h = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {TOKEN}",
        "X-Trace-Tag": TRACE_TAG,
    }
    return h


def _session():
    s = requests.Session()
    if TLS_IGNORE:
        s.verify = False
        import urllib3

        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    return s


def fetch_mt103_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mt103"
    headers = _headers()
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    r = _session().post(url, headers=headers, json=payload, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"fetch_mt103 failed: {r.status_code} {r.text[:500]}")
    return r.text


def fetch_pacs008_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mx"
    headers = _headers()
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    r = _session().post(url, headers=headers, json=payload, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"fetch_pacs008 failed: {r.status_code} {r.text[:500]}")
    return r.text


def route_payment(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/route-payment"
    headers = _headers()
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    r = _session().post(url, headers=headers, json=payload, timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"route_payment failed: {r.status_code} {r.text[:500]}")
    return r.json()


def fetch_operator_audit(transfer_id: str):
    url = f"{API_BASE}/api/transfer/{transfer_id}/audit"
    r = _session().get(url, headers=_headers(), timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"fetch_operator_audit failed: {r.status_code} {r.text[:500]}"
        )
    return r.json()


def fetch_mt103_pdf_path(transfer_id: str):
    url = f"{API_BASE}/api/transfer/nostro/confirmations/mt103?transferId={transfer_id}"
    r = _session().get(url, headers=_headers(), timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"fetch_mt103_pdf_path failed: {r.status_code} {r.text[:500]}"
        )
    data = r.json()
    return data["pdfPath"]


def fetch_transfer_by_koreid(kore_id: str):
    url = f"{API_BASE}/api/transfer/lookup?koreId={kore_id}"
    r = _session().get(url, headers=_headers(), timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"fetch_transfer_by_koreid failed: {r.status_code} {r.text[:500]}"
        )
    return r.json()


def fetch_transfer_by_trn(trn: str):
    url = f"{API_BASE}/api/transfer/lookup?trn={trn}"
    r = _session().get(url, headers=_headers(), timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"fetch_transfer_by_trn failed: {r.status_code} {r.text[:500]}"
        )
    return r.json()


def fetch_transfer_by_uetr(uetr: str):
    url = f"{API_BASE}/api/transfer/lookup?uetr={uetr}"
    r = _session().get(url, headers=_headers(), timeout=15)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"fetch_transfer_by_uetr failed: {r.status_code} {r.text[:500]}"
        )
    return r.json()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--action", required=True)
    p.add_argument("--payload", type=str)
    p.add_argument("--transfer-id")
    p.add_argument("--kore-id")
    p.add_argument("--trn")
    p.add_argument("--uetr")
    args = p.parse_args()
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
        print(fetch_mt103_pdf_path(args.transfer_id))
    elif args.action == "lookup":
        if not args.kore_id:
            raise SystemExit("kore-id required")
        res = fetch_transfer_by_koreid(args.kore_id)
        print(json.dumps(res))
    elif args.action == "lookup_by_trn":
        if not args.trn:
            raise SystemExit("trn required")
        res = fetch_transfer_by_trn(args.trn)
        print(json.dumps(res))
    elif args.action == "lookup_by_uetr":
        if not args.uetr:
            raise SystemExit("uetr required")
        res = fetch_transfer_by_uetr(args.uetr)
        print(json.dumps(res))
    else:
        raise SystemExit("unknown action")


if __name__ == "__main__":
    main()
