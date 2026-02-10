#!/usr/bin/env python3
import os
import sys
import json
import glob
import argparse
import requests
from requests.exceptions import RequestException

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER")


def headers():
    if TOKEN:
        return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    return {"Content-Type": "application/json"}


def try_get(path, params=None):
    try:
        r = requests.get(
            f"{API_BASE}{path}", headers=headers(), params=params or {}, timeout=30
        )
        if r.status_code == 404:
            return None, 404, "not_found"
        r.raise_for_status()
        return (
            (
                r.json()
                if "application/json" in r.headers.get("content-type", "").lower()
                else r.text
            ),
            r.status_code,
            "ok",
        )
    except RequestException as e:
        return {"error": str(e)}, 0, "error"


def search_local_equity_docs():
    out = []
    for p in glob.glob("equity_uganda_*vault*_documentation_*.json"):
        try:
            with open(p, "r") as f:
                j = json.load(f)
            k = "equity_uganda_vault_escrow_workflow"
            if k in j:
                v = j[k].get("vault_creation", {}).get("vault_id")
                if v:
                    out.append({"source": p, "vaultId": v})
        except Exception:
            pass
    return out


def filter_candidates(items, needle):
    res = []
    for it in items:
        s = json.dumps(it).lower()
        if needle.lower() in s:
            res.append(it)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keyword", default="equity uganda")
    ap.add_argument("--print-first", action="store_true")
    args = ap.parse_args()

    results = {"api": [], "local": []}

    data, code, status = try_get("/api/vault/list")
    if status == "ok" and isinstance(data, list):
        results["api"] = data
    else:
        data2, code2, status2 = try_get("/api/vaults")
        if status2 == "ok" and isinstance(data2, list):
            results["api"] = data2

    locals_ = search_local_equity_docs()
    results["local"] = locals_

    candidates = []
    if isinstance(results["api"], list):
        for v in results["api"]:
            vid = v.get("vaultId") or v.get("id") or v.get("vault_id")
            name = v.get("name") or v.get("bankName") or v.get("label") or ""
            record = {"vaultId": vid, "name": name, "raw": v}
            candidates.append(record)

    for loc in locals_:
        candidates.append(
            {
                "vaultId": loc["vaultId"],
                "name": "local_equity_uganda_doc",
                "raw": {"source": loc["source"]},
            }
        )

    filtered = (
        filter_candidates(candidates, args.keyword) if args.keyword else candidates
    )

    if args.print_first and filtered:
        print(filtered[0]["vaultId"] or "")
        return

    print(json.dumps({"keyword": args.keyword, "candidates": filtered}, indent=2))


if __name__ == "__main__":
    main()
