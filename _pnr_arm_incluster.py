import urllib.request, json, os, sys
# W26 credential scrub: the previously embedded superadmin JWT (valid to
# 2027-05, grants pnr.execute+superadmin) is removed. Supply a freshly minted
# token via env — never commit bearer tokens. Fail closed when unset.
JWT = os.environ.get("KORENET_SUPERADMIN_JWT") or os.environ.get("KORENET_PNR_ARM_JWT")
if not JWT:
    raise RuntimeError(
        "KORENET_SUPERADMIN_JWT (or KORENET_PNR_ARM_JWT) env var is required — "
        "no embedded bearer token fallback permitted (W26)."
    )
BASE = "http://korenet-akskoreneet-koreops.korenet.svc.cluster.local:80"
H = {"Authorization": f"Bearer {JWT}", "Content-Type": "application/json"}

def get(path):
    req = urllib.request.Request(f"{BASE}{path}", headers=H)
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, r.read().decode()
    except Exception as e:
        return 0, str(e)

def post(path, data):
    payload = json.dumps(data).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=payload, headers=H, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return 0, str(e)

sc, body = get("/api/v1/pnr/go-live/status")
print(f"STATUS {sc}: {body[:300]}")

sc2, body2 = post("/api/v1/pnr/go-live/arm", {
    "armed_by": "superadmin",
    "confirmation": "SOVEREIGN_GATE_ARM",
    "reason": "Full stack sync CRM+M365+KoreNet"
})
print(f"ARM {sc2}: {body2[:300]}")

sc3, body3 = get("/api/v1/pnr/go-live/status")
print(f"VERIFY {sc3}: {body3[:300]}")
