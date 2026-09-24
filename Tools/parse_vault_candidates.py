import json
import sys


def bal(v):
    for k in ("availableBalance", "available_balance", "balance"):
        if k in v:
            return float(v[k])
    return 0.0


def field(v, keys, default=""):
    for k in keys:
        if k in v and v[k]:
            return v[k]
    return default


def slim(v):
    return {
        "vaultId": field(v, ["vaultId", "id", "vault_id"]),
        "bank": field(v, ["bank", "bankName", "name"]),
        "currency": field(v, ["currency", "curr"], "").upper(),
        "available_balance": bal(v),
        "accountNumber": field(v, ["accountNumber", "account", "iban"]),
    }


def main():
    if len(sys.argv) < 2:
        print("usage: python tools/parse_vault_candidates.py /path/to/vault_all.json")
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
    usd = [v for v in items if field(v, ["currency", "curr"], "").upper() == "USD"]
    zar = [v for v in items if field(v, ["currency", "curr"], "").upper() == "ZAR"]
    usd_match = [v for v in usd if 4.8e7 <= bal(v) <= 5.2e7]
    zar_match = [v for v in zar if 8.5e7 <= bal(v) <= 9.5e7]
    usd_top = sorted(usd, key=bal, reverse=True)[:3]
    zar_top = sorted(zar, key=bal, reverse=True)[:3]
    out = {
        "usd_49m_candidates": [slim(v) for v in usd_match][:5],
        "zar_90m_candidates": [slim(v) for v in zar_match][:5],
        "usd_top": [slim(v) for v in usd_top],
        "zar_top": [slim(v) for v in zar_top],
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
