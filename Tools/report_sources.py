import json
import sys


def bal(v):
    for k in ("availableBalance", "available_balance", "balance"):
        if k in v:
            try:
                return float(v[k])
            except Exception:
                pass
    return 0.0


def field(v, keys, default=""):
    for k in keys:
        if k in v and v[k]:
            return v[k]
    return default


def slim(v):
    return {
        "vaultId": field(v, ["vaultId", "id", "vault_id"]),
        "ownerId": field(v, ["ownerId", "owner", "owner_id"]),
        "bank": field(v, ["bank", "bankName", "name"]),
        "currency": (field(v, ["currency", "curr"], "") or "").upper(),
        "available_balance": bal(v),
        "accountNumber": field(v, ["accountNumber", "account", "iban"]),
        "status": field(v, ["status"], ""),
    }


def pick(vaults):
    usd = [
        v for v in vaults if (field(v, ["currency", "curr"], "") or "").upper() == "USD"
    ]
    zar = [
        v for v in vaults if (field(v, ["currency", "curr"], "") or "").upper() == "ZAR"
    ]
    usd_49m = [slim(v) for v in usd if 4.8e7 <= bal(v) <= 5.2e7]
    zar_90m = [slim(v) for v in zar if 8.5e7 <= bal(v) <= 9.5e7]
    top_usd = [slim(v) for v in sorted(usd, key=bal, reverse=True)[:5]]
    top_zar = [slim(v) for v in sorted(zar, key=bal, reverse=True)[:5]]
    return {
        "usd_49m_candidates": usd_49m,
        "zar_90m_candidates": zar_90m,
        "usd_top": top_usd,
        "zar_top": top_zar,
    }


def main():
    if len(sys.argv) < 2:
        print("usage: python Tools/report_sources.py /path/to/vault_dump.json")
        sys.exit(2)
    p = sys.argv[1]
    with open(p, "r") as f:
        data = json.load(f)
    if isinstance(data, dict):
        items = data.get("vaults") or data.get("items") or []
    elif isinstance(data, list):
        items = data
    else:
        items = []
    out = pick(items)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
