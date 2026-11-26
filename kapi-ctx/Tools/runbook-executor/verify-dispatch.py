import sys, json
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_lick_client import lick_headers_for_method
from korenet_production_jwt import resolve_production_bearer
bearer, src = resolve_production_bearer()

def get(path):
    h = lick_headers_for_method({},"GET")
    h["Authorization"] = f"Bearer {bearer}"
    req = urllib.request.Request("https://api.korenet.cloud" + path, headers=h, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()[:1500]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:1500]
    except Exception as e:
        return "ERR", str(e)[:200]

for p in ["/api/nostro/NSTT-E66FDBD1/balance", "/api/nostro/50023258486/balance", "/api/nostro/accounts"]:
    s, b = get(p)
    print(p, "->", s, b[:400])

