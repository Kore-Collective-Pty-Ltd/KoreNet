"""Find frontend hosts that serve JSON instead of a SPA.

Probes every ingress hostname and classifies the response. A host is flagged when its name
implies a UI (portal/dashboard/admin/console/ui/app/web/one/unify...) but the body is JSON.
Read-only.
"""
import concurrent.futures as cf
import json
import re
import ssl
import subprocess
import urllib.request

UI_WORDS = re.compile(
    r"(portal|dashboard|admin|console|ui\b|app\b|web|one|unify|unified|frontend|"
    r"hub|centre|center|command|control|crm|desk|studio|home|site)", re.I)
API_WORDS = re.compile(r"(^api\.|-api\.|grpc|mcp-|webhook|callback|gateway|backend|svc|events?\.)", re.I)

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

ings = json.loads(subprocess.run(
    ["kubectl", "get", "ing", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

hosts = sorted({r.get("host") for i in ings for r in (i["spec"].get("rules") or [])
                if r.get("host") and "*" not in r["host"]})


def probe(h):
    req = urllib.request.Request(f"https://{h}/", headers={"User-Agent": "korenet-audit"})
    try:
        with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
            body = r.read(4096).decode("utf-8", "replace")
            code = r.status
    except urllib.error.HTTPError as e:
        body = e.read(2048).decode("utf-8", "replace")
        code = e.code
    except Exception as e:
        return {"host": h, "code": None, "kind": "ERR", "detail": type(e).__name__}
    s = body.lstrip()
    if s.startswith(("{", "[")):
        kind = "JSON"
    elif "<html" in s.lower() or "<!doctype" in s.lower():
        kind = "HTML"
    else:
        kind = "OTHER"
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    if m:
        title = m.group(1).strip()[:48]
    return {"host": h, "code": code, "kind": kind,
            "detail": title or re.sub(r"\s+", " ", s)[:70]}


with cf.ThreadPoolExecutor(max_workers=24) as ex:
    results = list(ex.map(probe, hosts))

flagged = [r for r in results
           if r["kind"] == "JSON"
           and UI_WORDS.search(r["host"].split(".")[0])
           and not API_WORDS.search(r["host"])]

print(f"probed {len(results)} hosts\n")
print(f"=== FRONTEND-NAMED HOSTS SERVING JSON — {len(flagged)} ===")
for r in sorted(flagged, key=lambda x: x["host"]):
    print(f"  {r['host']:<44} {r['code']}  {r['detail']}")

by = {}
for r in results:
    by[r["kind"]] = by.get(r["kind"], 0) + 1
print(f"\nbreakdown: {by}")

json.dump({"all": results, "flagged": flagged},
          open("_frontend_json_audit.json", "w", encoding="utf-8"), indent=2)
print("wrote _frontend_json_audit.json")
