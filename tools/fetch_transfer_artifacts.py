import os
import json
import argparse
import datetime
import requests

API_BASE = (
    os.environ.get("KORE_VAULT_ENDPOINT")
    or os.environ.get("KORENET_API_BASE")
    or "https://api.korenet.cloud"
)
# Prefer KORE_API_KEY when present
TOKEN = (
    os.environ.get("KORE_API_KEY")
    or os.environ.get("KORENET_PROD_TOKEN")
    or os.environ.get("JWT_BEARER")
)
TRACE_TAG = os.environ.get("TRACKING_ID", "D1872087387637")
TLS_IGNORE = os.environ.get("TLS_IGNORE", "0") == "1"


def _headers():
    h = {"Content-Type": "application/json"}
    if TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    if TRACE_TAG:
        h["X-Trace-Tag"] = TRACE_TAG
    return h


def _session():
    s = requests.Session()
    if TLS_IGNORE:
        s.verify = False
        try:
            import urllib3

            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        except Exception:
            pass
    return s


def fetch_mt103_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mt103"
    r = _session().post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.text


def fetch_pacs008_by_payload(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/mx"
    r = _session().post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.text


def route_payment(payload: dict):
    url = f"{API_BASE}/api/KoreVaultMaster/swift/route-payment"
    r = _session().post(url, headers=_headers(), json=payload, timeout=60)
    r.raise_for_status()
    return r.json()


def fetch_operator_audit(transfer_id: str):
    url = f"{API_BASE}/api/transfer/{transfer_id}/audit"
    r = _session().get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return r.json()


def fetch_mt103_pdf_path(transfer_id: str):
    url = f"{API_BASE}/api/transfer/nostro/confirmations/mt103?transferId={transfer_id}"
    r = _session().get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    data = r.json()
    return data.get("pdfPath")


def fetch_transfer_by_koreid(kore_id: str):
    url = f"{API_BASE}/api/transfer/lookup?koreId={kore_id}"
    r = _session().get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def fetch_transfer_by_trn(trn: str):
    url = f"{API_BASE}/api/transfer/lookup?trn={trn}"
    r = _session().get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def fetch_transfer_by_uetr(uetr: str):
    url = f"{API_BASE}/api/transfer/lookup?uetr={uetr}"
    r = _session().get(url, headers=_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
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
    if not TOKEN:
        raise SystemExit("Missing KORE_API_KEY or KORENET_PROD_TOKEN or JWT_BEARER")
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
    elif args.action == "lookup":
        if not args.kore_id:
            raise SystemExit("kore-id required")
        res = fetch_transfer_by_koreid(args.kore_id)
        print(json.dumps(res) if res is not None else "")
    elif args.action == "lookup_by_trn":
        if not args.trn:
            raise SystemExit("trn required")
        res = fetch_transfer_by_trn(args.trn)
        print(json.dumps(res) if res is not None else "")
    elif args.action == "lookup_by_uetr":
        if not args.uetr:
            raise SystemExit("uetr required")
        res = fetch_transfer_by_uetr(args.uetr)
        print(json.dumps(res) if res is not None else "")
    else:
        raise SystemExit("unknown action")


if __name__ == "__main__":
    main()
