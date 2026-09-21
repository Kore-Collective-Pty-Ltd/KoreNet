import base64
import json
import os
import subprocess

AZ_PY = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"
AZ = [AZ_PY, "-IBm", "azure.cli"] if os.path.exists(AZ_PY) else ["az"]

kube = os.path.expanduser(r"~\.azure-kubectl")
os.environ["PATH"] = kube + ";" + os.path.expanduser(r"~\.azure-kubelogin") + ";" + os.environ["PATH"]

out = subprocess.run(
    ["kubectl", "get", "secret", "korenet-portal-auth", "-n", "default", "-o", "json",
     "--request-timeout=40s"], capture_output=True, text=True)
if out.returncode != 0:
    print("  cannot read korenet-portal-auth:", out.stderr.strip()[:200])
    raise SystemExit(1)

data = json.loads(out.stdout)["data"]
client_id = base64.b64decode(data["AZURE_CLIENT_ID"]).decode().strip()
tenant = base64.b64decode(data["AZURE_TENANT_ID"]).decode().strip()
print(f"  portal AZURE_CLIENT_ID : {client_id}")
print(f"  portal AZURE_TENANT_ID : {tenant}")
print(f"  (client id is an identifier, not a credential)")

r = subprocess.run(AZ + ["rest", "--method", "GET", "--url",
                         f"https://graph.microsoft.com/v1.0/applications(appId='{client_id}')",
                         "--only-show-errors"], capture_output=True, text=True)
if r.returncode != 0:
    print("\n  Graph lookup failed:", (r.stderr or "").strip()[:300])
    raise SystemExit(1)

app = json.loads(r.stdout)
print(f"\n  === the app that kcm2 sign-in actually uses ===")
print(f"   displayName : {app.get('displayName')}")
print(f"   appId       : {app.get('appId')}")
print(f"   objectId    : {app.get('id')}")
print(f"   signInAudience: {app.get('signInAudience')}")

total = 0
for k in ("web", "spa", "publicClient"):
    uris = (app.get(k) or {}).get("redirectUris") or []
    total += len(uris)
    if uris:
        print(f"   {k}.redirectUris ({len(uris)}):")
        for u in uris:
            mark = "   <-- kcm2" if "kcm2" in u.lower() else ""
            print(f"      {u}{mark}")
print(f"\n   TOTAL redirectUris: {total}")
has_kcm2 = any("kcm2" in u.lower()
               for k in ("web", "spa", "publicClient")
               for u in ((app.get(k) or {}).get("redirectUris") or []))
print(f"   kcm2.korenet.cloud present: {has_kcm2}   <-- False explains AADSTS500113")
