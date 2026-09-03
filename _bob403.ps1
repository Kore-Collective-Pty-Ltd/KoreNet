#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

$env:PATH = "$env:USERPROFILE\.azure-kubectl;$env:USERPROFILE\.azure-kubelogin;$env:PATH"
$b64 = kubectl get secret korenet-agent-auth-key -n default -o jsonpath='{.data.KORENET_AGENT_AUTH_KEY}' --request-timeout=40s
$env:KN_KEY = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
$env:KN_SPEC = 'C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\bob-the-builder\korenet-tools-openapi.json'

C:\Python313\python.exe -c @'
import json, os, ssl, urllib.request, urllib.error
from collections import Counter

spec = json.load(open(os.environ["KN_SPEC"], encoding="utf-8-sig"))
key = os.environ["KN_KEY"]
base = "https://api.korenet.cloud"

targets = []
for path, item in spec.get("paths", {}).items():
    op = item.get("get")
    if not op:
        continue
    if [p for p in op.get("parameters", []) if p.get("required")]:
        continue
    targets.append((op.get("operationId"), path))
targets.sort(key=lambda x: x[1])
print(f"  probing {len(targets)} parameterless GETs with 'Authorization: Bearer <vault-style key>'\n")

ctx = ssl.create_default_context()
res = []
for opid, path in targets:
    req = urllib.request.Request(base + path, method="GET")
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("X-Correlation-Id", "bob-403-triage")
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
            res.append((r.status, opid, path, ""))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(240).decode("utf-8", "replace").replace("\n", " ")
        except Exception:
            pass
        res.append((e.code, opid, path, body))
    except Exception as e:
        res.append((0, opid, path, type(e).__name__))

c = Counter(r[0] for r in res)
print("  === status distribution ===")
for code in sorted(c):
    print(f"    {code or 'ERR'}  x{c[code]}")

print("\n  === 403 FORBIDDEN (the reported symptom) ===")
got403 = [r for r in res if r[0] == 403]
if not got403:
    print("    none reproduced with this key")
for code, opid, path, body in got403:
    print(f"    {opid}  {path}")
    if body:
        print(f"       {body[:200]}")

print("\n  === other non-200 ===")
for code, opid, path, body in sorted(res):
    if code not in (200, 403):
        print(f"    {code:<4} {opid:<32} {path}")
'@ 2>&1

Remove-Item Env:KN_KEY, Env:KN_SPEC -EA SilentlyContinue
