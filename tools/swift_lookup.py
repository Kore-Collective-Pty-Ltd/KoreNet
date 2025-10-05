import os, sys, json, urllib.parse, time
import requests
import re

API_BASE = os.environ.get("KORE_VAULT_ENDPOINT") or os.environ.get("KORENET_API_URL") or "https://api.korenet.cloud"

def _sanitize_token(raw: str) -> str:
    if not raw:
        return ""
    s = raw.strip()
    if "\n" in s:
        s = s.splitlines()[0].strip()
    if s.startswith("export "):
        m = re.search(r"KORENET_PROD_TOKEN=['\"]([^'\"]+)['\"]", s)
        if m:
            s = m.group(1)
    if s.lower().startswith("bearer "):
        s = s[7:].strip()
    return s

def auth_header():
    # prefer KORE_API_KEY
    tok = _sanitize_token(os.environ.get("KORE_API_KEY") or os.environ.get("KORENET_PROD_TOKEN", ""))
    return {"Authorization": f"Bearer {tok}"} if tok else {}

def try_get(url):
    h = {"Accept":"application/json"}
    h.update(auth_header())
    try:
        r = requests.get(url, headers=h, timeout=60)
        try:
            data = r.json()
        except Exception:
            data = {"text": r.text}
        return {"url": url, "status": r.status_code, "data": data}
    except Exception as e:
        return {"url": url, "status": 0, "error": str(e)}

def build_urls(ids):
    qs = []
    if ids.get("koreId"):
        qs.append(("/api/transfer/lookup", {"koreId": ids["koreId"]}))
    if ids.get("uetr"):
        qs.append(("/api/transfer/lookup", {"uetr": ids["uetr"]}))
    if ids.get("trn"):
        qs.append(("/api/transfer/lookup", {"trn": ids["trn"]}))
    urls = []
    for path, params in qs:
        enc = urllib.parse.urlencode(params)
        urls.append(f"{API_BASE}{path}?{enc}")
    return urls

def main():
    if len(sys.argv) < 3:
        print("usage: python tools/swift_lookup.py <ids.json> <out.json>")
        sys.exit(2)
    ids_path = sys.argv[1]
    outp = sys.argv[2]
    with open(ids_path, "r") as f:
        ids = json.load(f)
    urls = build_urls(ids)
    results = []
    for u in urls:
        results.append(try_get(u))
    out = {
        "ids": ids,
        "attempted": urls,
        "results": results,
        "ts": int(time.time())
    }
    with open(outp, "w") as f:
        json.dump(out, f, indent=2)
    print(outp)

if __name__ == "__main__":
    main()
