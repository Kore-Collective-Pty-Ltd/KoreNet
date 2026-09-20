import json
import os
import sys
import time
from typing import Any, Dict, List


def _num(v):
    return float(v)


def summarize(vaults: List[Dict[str, Any]]):
    cur = {}
    for v in vaults:
        c = (v.get("currency") or "").upper()
        cur[c] = cur.get(c, 0) + 1
    return cur


def pick_candidates(vaults: List[Dict[str, Any]]):
    usd = [v for v in vaults if (v.get("currency") or "").upper() == "USD"]
    zar = [v for v in vaults if (v.get("currency") or "").upper() == "ZAR"]

    def bal(v):
        for k in (
            "availableBalance",
            "available_balance",
            "balance",
        ):
            if k in v:
                return _num(v[k])
        return 0.0

    usd_49m = [v for v in usd if 4.8e7 <= bal(v) <= 5.2e7]
    zar_90m = [v for v in zar if 8.5e7 <= bal(v) <= 9.5e7]

    def slim(v):
        return {
            "vaultId": v.get("vaultId") or v.get("id") or v.get("vault_id"),
            "ownerId": v.get("ownerId") or v.get("owner") or v.get("owner_id"),
            "vaultType": v.get("vaultType"),
            "bank": v.get("bank") or v.get("bankName") or v.get("name"),
            "currency": (v.get("currency") or "").upper(),
            "available_balance": bal(v),
            "accountNumber": v.get("accountNumber")
            or v.get("account")
            or v.get("iban"),
            "status": v.get("status"),
        }

    top_usd = [
        slim(v)
        for v in sorted(
            usd,
            key=lambda x: _num(x.get("balance") or x.get("availableBalance") or 0),
            reverse=True,
        )[:5]
    ]
    top_zar = [
        slim(v)
        for v in sorted(
            zar,
            key=lambda x: _num(x.get("balance") or x.get("availableBalance") or 0),
            reverse=True,
        )[:5]
    ]
    return {
        "usd_49m_candidates": [slim(v) for v in usd_49m],
        "zar_90m_candidates": [slim(v) for v in zar_90m],
        "usd_top": top_usd,
        "zar_top": top_zar,
    }


def main():
    if len(sys.argv) < 2:
        print("usage: python tools/find_holdings.py /path/to/vault_all.json")
        sys.exit(2)
    p = sys.argv[1]
    with open(p, "r") as f:
        data = json.load(f)
    if isinstance(data, dict):
        items = data.get("vaults") or []
    elif isinstance(data, list):
        items = data
    else:
        items = []
    out = {
        "summary": summarize(items),
        "candidates": pick_candidates(items),
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
