#!/usr/bin/env python3
import os
import sys
import json
import argparse
import glob
import re
from typing import Any, Dict, Optional, List
import requests
from requests.exceptions import RequestException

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


def headers():
    h = {"Content-Type": "application/json"}
    if TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    return h


def try_get(path: str, params: Optional[dict] = None):
    try:
        r = requests.get(
            f"{API_BASE}{path}", headers=headers(), params=params or {}, timeout=60
        )
        if r.status_code == 404:
            return None, 404, "not_found"
        r.raise_for_status()
        if "application/json" in r.headers.get("content-type", "").lower():
            return r.json(), r.status_code, "ok"
        return r.text, r.status_code, "ok"
    except RequestException as e:
        return {"error": str(e)}, 0, "error"


def api_lookup_transfer_by_koreid(kore_id: str) -> Optional[Dict[str, Any]]:
    for ep in ("/api/transfer/lookup", "/api/Transfer/lookup"):
        data, code, status = try_get(ep, params={"koreId": kore_id})
        if status == "ok" and isinstance(data, dict) and data:
            return data
    return None


def api_get_transfer_by_trn(trn: str) -> Optional[Dict[str, Any]]:
    for ep in ("/api/transfer/lookup", "/api/Transfer/lookup"):
        data, code, status = try_get(ep, params={"trn": trn})
        if status == "ok" and isinstance(data, dict) and data:
            return data
    return None


def api_get_transfer_by_uetr(uetr: str) -> Optional[Dict[str, Any]]:
    for ep in ("/api/transfer/lookup", "/api/Transfer/lookup"):
        data, code, status = try_get(ep, params={"uetr": uetr})
        if status == "ok" and isinstance(data, dict) and data:
            return data
    return None


def api_list_vaults() -> List[Dict[str, Any]]:
    for ep in ("/api/vault/list", "/api/vaults"):
        data, code, status = try_get(ep)
        if status == "ok" and isinstance(data, list):
            return data
    return []


def find_equity_uganda_vault_id(
    candidates: Optional[List[Dict[str, Any]]] = None
) -> Optional[str]:
    items = candidates or api_list_vaults()
    for v in items:
        vid = v.get("vaultId") or v.get("id") or v.get("vault_id") or ""
        name = (v.get("name") or v.get("bankName") or v.get("label") or "").lower()
        if "equity" in name and "uganda" in name:
            return vid or None
        if "investec" in name and "treasury" in name:
            return vid or None
        if isinstance(vid, str):
            low = vid.lower()
            if "equity" in low and "uganda" in low:
                return vid
            if "investec" in low and "treasury" in low:
                return vid
    for p in glob.glob("equity_uganda_*vault*_documentation_*.json"):
        try:
            with open(p, "r") as f:
                j = json.load(f)
            for k in j.keys():
                if "vault" in k and isinstance(j[k], dict):
                    cand = j[k].get("vault_id") or j[k].get("vaultId")
                    if cand:
                        return cand
        except Exception:
            pass
    return None


def scan_tmp_for_transfer(basis: Optional[str] = None) -> Optional[Dict[str, Any]]:
    paths = sorted(glob.glob("/tmp/transfer_*.json"), reverse=True)
    pat = basis or ""
    for p in paths:
        try:
            with open(p, "r") as f:
                j = json.load(f)
            s = json.dumps(j)
            if not pat or pat in s:
                return j
        except Exception:
            continue
    return None


def extract_transfer_id(obj: Dict[str, Any]) -> Optional[str]:
    for k in ("transferId", "id", "transfer_id"):
        if k in obj and isinstance(obj[k], (str, int)):
            return str(obj[k])
    for k, v in obj.items():
        if isinstance(v, dict):
            tid = extract_transfer_id(v)
            if tid:
                return tid
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kore-id", help="KoreID to resolve transfer", default="")
    ap.add_argument("--trn", help="TRN to resolve transfer", default="")
    ap.add_argument("--uetr", help="UETR to resolve transfer", default="")
    ap.add_argument("--print", action="store_true", help="Print concise values")
    args = ap.parse_args()

    result: Dict[str, Any] = {
        "source": "resolver",
        "transfer": None,
        "transferId": None,
        "vaultId": None,
        "lookups": {},
    }

    transfer: Optional[Dict[str, Any]] = None

    if args.kore_id:
        t = api_lookup_transfer_by_koreid(args.kore_id)
        result["lookups"]["byKoreId"] = bool(t)
        if t:
            transfer = t

    if not transfer and args.trn:
        t = api_get_transfer_by_trn(args.trn)
        result["lookups"]["byTrn"] = bool(t)
        if t:
            transfer = t

    if not transfer and args.uetr:
        t = api_get_transfer_by_uetr(args.uetr)
        result["lookups"]["byUetr"] = bool(t)
        if t:
            transfer = t

    if not transfer:
        t = scan_tmp_for_transfer(args.kore_id or args.trn or args.uetr)
        result["lookups"]["localTmp"] = bool(t)
        if t:
            transfer = t

    if transfer:
        result["transfer"] = transfer
        tid = extract_transfer_id(transfer)
        result["transferId"] = tid

    vaults = api_list_vaults()
    vid = find_equity_uganda_vault_id(vaults)
    result["vaultId"] = vid

    if args.print:
        print((result.get("transferId") or "") + "," + (result.get("vaultId") or ""))
        return

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
