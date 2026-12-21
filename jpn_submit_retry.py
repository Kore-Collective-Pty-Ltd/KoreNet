import json, urllib.request, sys, time

BASE = "http://korenet-api.korenet.svc.cluster.local:8080/api/unified-settlement"
ACTOR = "BENJII_PRIME"

def call(method, path, body=None, actor=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json", "X-Kore-Actor": actor or ""})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]
    except Exception as e:
        return -1, str(e)[:200]

# MF: DB already AUTHORIZED+route+auth -> just retry submit until a fresh worker takes it
mf = "INTL-ABNA-0C1C0ECF67EF4BCB"
kt = "INTL-ABNA-C1209C5D9B8E4F2B"

print("### MF submit retries")
for i in range(10):
    code, resp = call("POST", f"/{mf}/submit", {"actor": ACTOR}, actor=ACTOR)
    print(i, code, json.dumps(resp)[:400] if not isinstance(resp,str) else resp[:400], flush=True)
    if code == 200 and isinstance(resp, dict) and resp.get("state") not in ("AUTHORIZED","REVIEW","ROUTE_SELECTED"):
        break
    time.sleep(1)

print("### KT authorize+submit retries")
for i in range(12):
    c1, r1 = call("POST", f"/{kt}/authorize", {"maker":"DEVIN_AGENT","checker":"BENJII_PRIME"}, actor=ACTOR)
    c2, r2 = call("POST", f"/{kt}/submit", {"actor": ACTOR}, actor=ACTOR)
    print(i, "auth", c1, json.dumps(r1)[:200] if not isinstance(r1,str) else r1[:200],
          "| submit", c2, json.dumps(r2)[:400] if not isinstance(r2,str) else r2[:400], flush=True)
    if c2 == 200 and isinstance(r2, dict) and r2.get("state") not in ("AUTHORIZED","REVIEW","ROUTE_SELECTED"):
        break
    time.sleep(1)
