import urllib.request, json, sys
JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImV4cCI6MTgxMDY4ODQ3NywiaWF0IjoxNzc5MTUyNDc3LCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwibmFtZSI6ImtvcmVuZXQtc3VwZXJhZG1pbiIsIm5iZiI6MTc3OTE1MjQ0NywicGVybWlzc2lvbiI6InNlbnRpbmVsLmFkbWluIiwicGVybWlzc2lvbnMiOlsic2VudGluZWwuYWRtaW4iLCJzdXBlcmFkbWluIiwicG5yLmV4ZWN1dGUiXSwicm9sZSI6InN1cGVyYWRtaW4iLCJzdWIiOiJrb3JlbmV0LXN1cGVyYWRtaW4ifQ.Ua1KihiQKhpe9KEm6zYNvZI9ro6nnFA9cfPb4RoX1Rk"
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
