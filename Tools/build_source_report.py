import json
import os
import sys
import time


def pick_source_from_lookup(resp):
    if not isinstance(resp, dict):
        return None
    data = resp.get("data") or {}
    if isinstance(data, dict):
        for key in ("source", "holding", "account", "swiftRecord"):
            if isinstance(data.get(key), dict):
                return data.get(key)
        if "records" in data and isinstance(data["records"], list) and data["records"]:
            return data["records"][0]
    return None


def main():
    if len(sys.argv) < 4:
        print(
            "usage: python Tools/build_source_report.py <usd_lookup.json> <zar_lookup.json> <out.json>"
        )
        sys.exit(2)
    usd_lookup = sys.argv[1]
    zar_lookup = sys.argv[2]
    outp = sys.argv[3]
    with open(usd_lookup, "r") as f:
        usd = json.load(f)
    with open(zar_lookup, "r") as f:
        zar = json.load(f)
    usd_res = None
    for r in usd.get("results", []):
        s = pick_source_from_lookup(r)
        if s:
            usd_res = s
            break
    zar_res = None
    for r in zar.get("results", []):
        s = pick_source_from_lookup(r)
        if s:
            zar_res = s
            break
    report = {
        "USD_49M": usd_res,
        "ZAR_90M": zar_res,
        "evidence": {
            "usd_lookup_file": os.path.abspath(usd_lookup),
            "zar_lookup_file": os.path.abspath(zar_lookup),
        },
        "ts": int(time.time()),
    }
    with open(outp, "w") as f:
        json.dump(report, f, indent=2)
    print(outp)


if __name__ == "__main__":
    main()
