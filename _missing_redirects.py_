import json
import os
import subprocess

AZ_PY = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"
AZ = [AZ_PY, "-IBm", "azure.cli"] if os.path.exists(AZ_PY) else ["az"]
APP = "806affba-91cf-427b-b5bd-2442e24b4961"

os.environ["PATH"] = (os.path.expanduser(r"~\.azure-kubectl") + ";" +
                      os.path.expanduser(r"~\.azure-kubelogin") + ";" + os.environ["PATH"])

# 1. every ingress host in the cluster, with its backend service
r = subprocess.run(["kubectl", "get", "ingress", "-A", "-o", "json", "--request-timeout=90s"],
                   capture_output=True, text=True)
ing = json.loads(r.stdout)
host_backends = {}
for i in ing.get("items", []):
    ns = i["metadata"]["namespace"]
    for rule in (i.get("spec", {}).get("rules") or []):
        h = rule.get("host")
        if not h:
            continue
        svcs = set()
        for p in ((rule.get("http") or {}).get("paths") or []):
            s = ((p.get("backend") or {}).get("service") or {}).get("name")
            if s:
                svcs.add(f"{ns}/{s}")
        host_backends.setdefault(h, set()).update(svcs)

print(f"  distinct ingress hosts: {len(host_backends)}")

# 2. which services actually consume korenet-portal-auth (i.e. would do this sign-in)
r2 = subprocess.run(["kubectl", "get", "deploy", "-A", "-o", "json", "--request-timeout=120s"],
                    capture_output=True, text=True)
dep = json.loads(r2.stdout)
portal_auth_svcs = set()
for d in dep.get("items", []):
    ns = d["metadata"]["namespace"]
    name = d["metadata"]["name"]
    blob = json.dumps(d["spec"]["template"]["spec"])
    if "korenet-portal-auth" in blob:
        portal_auth_svcs.add(f"{ns}/{name}")
print(f"  workloads using korenet-portal-auth: {len(portal_auth_svcs)}")

# 3. registered redirect URIs
r3 = subprocess.run(AZ + ["rest", "--method", "GET", "--url",
                          f"https://graph.microsoft.com/v1.0/applications(appId='{APP}')",
                          "--only-show-errors"], capture_output=True, text=True)
app = json.loads(r3.stdout)
uris = list((app.get("web") or {}).get("redirectUris") or [])
registered_hosts = {u.split("//", 1)[1].split("/", 1)[0].lower() for u in uris if "//" in u}
print(f"  registered redirect URIs: {len(uris)}  ({len(registered_hosts)} hosts)")

# 4. hosts whose backend uses portal auth but have NO redirect URI
print("\n  === hosts that will throw AADSTS500113 ===")
missing = []
for h, svcs in sorted(host_backends.items()):
    if h.lower() in registered_hosts:
        continue
    # match backend name loosely against portal-auth workloads
    hit = [s for s in svcs if any(s.split("/")[-1] in p or p.split("/")[-1] in s.split("/")[-1]
                                  for p in portal_auth_svcs)]
    if hit:
        missing.append((h, sorted(svcs)))
        print(f"    {h:<44} -> {', '.join(sorted(svcs))}")
if not missing:
    print("    none")

print("\n  === card-portal related hosts (any auth) ===")
for h, svcs in sorted(host_backends.items()):
    if any("card" in s.lower() for s in svcs) or "card" in h.lower():
        state = "REGISTERED" if h.lower() in registered_hosts else "*** MISSING ***"
        print(f"    {h:<44} {state:<16} -> {', '.join(sorted(svcs))}")

json.dump([m[0] for m in missing], open(os.path.join(os.environ["TEMP"], "missing_redirect_hosts.json"), "w"), indent=2)
print(f"\n  candidate list written to %TEMP%\\missing_redirect_hosts.json ({len(missing)})")
