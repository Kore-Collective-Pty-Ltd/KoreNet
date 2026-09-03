import json
import os
import subprocess
import sys

AZ = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
if not os.path.exists(AZ):
    AZ = "az"

AZ_PY = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"
if os.path.exists(AZ_PY):
    AZ_CMD = [AZ_PY, "-IBm", "azure.cli"]
else:
    AZ_CMD = [r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"]


def graph(url):
    # invoke the az python module directly: az.cmd is a batch file and cmd.exe
    # re-parses the URL, splitting it at '&'
    r = subprocess.run(AZ_CMD + ["rest", "--method", "GET", "--url", url, "--only-show-errors"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("  az rest failed:", (r.stderr or "").strip()[:300])
        sys.exit(1)
    return json.loads(r.stdout)


# %24 avoids cmd.exe expanding $select / $top
url = "https://graph.microsoft.com/v1.0/applications?%24select=id,appId,displayName,web,spa,publicClient"
apps = []
while url:
    data = graph(url)
    apps.extend(data.get("value", []))
    url = data.get("@odata.nextLink")
print(f"  total app registrations visible: {len(apps)}")


def uris(a):
    out = {}
    for k in ("web", "spa", "publicClient"):
        v = (a.get(k) or {}).get("redirectUris") or []
        if v:
            out[k] = v
    return out


hits = [a for a in apps if "kcm" in (a.get("displayName") or "").lower()]
print(f"\n  === registrations matching 'kcm' === ({len(hits)})")
for a in hits:
    u = uris(a)
    total = sum(len(v) for v in u.values())
    print(f"\n  {a.get('displayName')}")
    print(f"     appId        : {a.get('appId')}")
    print(f"     objectId     : {a.get('id')}")
    print(f"     redirectUris : {total}" + ("   <-- ZERO => AADSTS500113" if total == 0 else ""))
    for k, v in u.items():
        print(f"       {k}:")
        for x in v:
            print(f"         {x}")

if not hits:
    print("\n  no displayName contains 'kcm'. Apps with ZERO redirect URIs:")
    zero = [a for a in apps if not uris(a)]
    print(f"  ({len(zero)} of {len(apps)})")
    for a in zero[:30]:
        print(f"    {a.get('displayName'):<55} {a.get('appId')}")
